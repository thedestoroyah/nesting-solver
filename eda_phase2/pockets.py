from common import *
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from shapely.affinity import scale
def mic(p):
    if p.is_empty:return 0j,0.
    if p.geom_type!='Polygon':
        return max([mic(x) for x in s.get_parts(p)],key=lambda r:r[1])
    z=tocomplex(p.exterior.coords)[:-1]
    if len(z)==3:
        e=abs(np.roll(z,1)-np.roll(z,-1))
        c=(z*e).sum()/e.sum()
    else:
        u=s.maximum_inscribed_circle(p,tolerance=.01)
        c=tocomplex(u.coords)[0]
    point=s.Point(c.real,c.imag)
    return c,point.distance(p.boundary) if p.contains(point) else 0.
def rect(p,c,r,d):
    if r<=0:return 0,0,0
    w=h=r*math.sqrt(2)*.999999
    for k in [2,4,8,16,32]:
        a=np.array([-1-1j,1-1j,1+1j,-1+1j])
        b=c+(a.real*k+a.imag*1j)*r*.65*d
        if k*1.3**2*r**2>w*h and s.covers(p,s.Polygon(xy(b))):w,h=k*1.3*r,1.3*r
    return w,h,w*h
def test_fit(p,void,c,d,r,small):
    # Test poses on a mouth-aligned lattice. Every accepted placement is checked on the original.
    if r<.1 or void.area<small[0][0]:return []
    z=tocomplex(void.convex_hull.exterior.coords)/d
    x,y=z.real,z.imag
    placed=[]
    for area,pid,v,theta in small:
        if area>void.area-sum(g.area for g in placed):break
        for j in range(2):
            a=v*(1j**j)
            w,h=np.ptp(a.real),np.ptp(a.imag)
            if w>x.ptp()+1e-7 or h>y.ptp()+1e-7:continue
            a=zero(a)-(w+1j*h)/2
            u=np.r_[c/d,[i+1j*t for i in np.linspace(x.min()+w/2,x.max()-w/2,7) for t in np.linspace(y.min()+h/2,y.max()-h/2,5)]]
            vtx=(a[None,:]+u[:,None])*d
            shapes=s.polygons(np.stack([vtx.real,vtx.imag],-1))
            ids=np.flatnonzero(s.covers(void,shapes)&(s.distance(shapes,p)>=1))
            for i in ids:
                if all(shapes[i].distance(g)>=1 for g in placed):
                    placed.append(shapes[i])
                    yield pid,area,float((theta+j*90+np.rad2deg(np.angle(d)))%360),vtx[i,0]
                    if len(placed)==4:return
def run():
    B=old('piece_statistics')
    H=old('shape_clusters')
    feats=[];pockets=[];fits=[]
    for k,(file,b) in enumerate(B.groupby('file')):
        P=load(file)
        small=sorted((t.area,t.piece_id,tocomplex(rotate(p['vertices'],t.obb_deg)),t.obb_deg) for t,p in zip(b.itertuples(),P))
        for t,m in zip(b.itertuples(),P):
            raw=np.array(m['vertices'])
            u=np.rint(raw*1000).astype('int64')
            p=s.Polygon(raw)
            pg=s.Polygon(u)
            hu=pg.convex_hull
            e=np.roll(u,-1,axis=0)-u
            z=tocomplex(e)
            turn=np.angle(z/np.roll(z,1),deg=True)
            edges=e[np.cross(e,np.roll(e,1,0))!=0]
            parallel=sum(np.cross(edges[:2],edges[2:])==0) if len(edges)==4 else 0
            rectangle=parallel==2 and edges[0]@edges[1]==0
            hv=tocomplex(hu.exterior.coords)[:-1]/1000
            width=np.ptp((hv[:,None]*np.exp(-1j*np.angle(hv-np.roll(hv,1)))).imag,axis=0).min()
            start=len(pockets)
            if not t.convex:
                expanded=p.buffer(1,quad_segs=32)
                for g in s.get_parts(hu.difference(pg)):
                    if g.area==0:continue
                    a=scale(g,.001,.001,origin=(0,0))
                    v=tocomplex(a.exterior.coords)[:-1]
                    # Endpoints of hull chord are consecutive hull vertices.
                    hit=[i for i,x in enumerate(v) if np.min(abs(hv-x))<1e-8]
                    if len(hit)!=2:
                        hit=[i for i,x in enumerate(v) if hu.boundary.distance(s.Point(round(x.real*1000),round(x.imag*1000)))<1e-7]
                    ii,jj=max(((i,j) for i in hit for j in hit),key=lambda ij:abs(v[ij[0]]-v[ij[1]]))
                    w=abs(v[jj]-v[ii])
                    assert w>0
                    d=(v[jj]-v[ii])/w
                    depth=((v-v[ii])/d).imag
                    if abs(depth.min())>abs(depth.max()):d=-d
                    opening=np.angle(-1j*d,deg=True)%360
                    center,r=mic(a)
                    rw,rh,ra=rect(a,center,r,d)
                    safe=a.difference(expanded)
                    c,r0=mic(safe)
                    sw,sh,sa=rect(safe,c,r0,d)
                    key=dict(file=file,piece_id=t.piece_id,pocket=len(pockets)-start)
                    loc=list(test_fit(p,a,c,d,r0,small))
                    for pid,area,angle,x in loc:
                        fits.append(dict(**key,guest=pid,area=area,angle=angle,x0=x.real,y0=x.imag))
                    pockets.append(dict(**key,area=a.area,fraction=a.area/t.area,mouth=w,depth=max(abs(depth)),opening=opening,
                       depth_width=max(abs(depth))/w,compactness=4*np.pi*a.area/a.length**2,
                       radius=r,cx=center.real,cy=center.imag,rect_w=rw,rect_h=rh,rect_area=ra,safe_area=safe.area,safe_radius=r0,
                       sx=c.real,sy=c.imag,safe_rect_w=sw,safe_rect_h=sh,safe_rect_area=sa,guests=len(loc),used=sum(f[1] for f in loc)))
            group=pockets[start:]
            assert abs(sum(g['area'] for g in group)-(t.hull_area-t.area))<1e-5
            significant=sum(g['fraction']>=.01 for g in group)
            family=('rectangle' if rectangle else 'trapezoid' if t.convex and parallel else 'convex_other' if t.convex else
                    'arc_band' if t.solidity<.65 and t.aspect>3 else 'multi' if significant>=2 else 'deep' if t.concavity>=.1 else 'mild')
            feats.append(dict(family=family,parallel_pairs=parallel,thin=t.aspect>=8,min_width=width,
              pockets=len(group),major_pockets=significant,pocket_available=sum(g['safe_area'] for g in group),
              pocket_fit=sum(g['guests'] for g in group),turn_total=abs(turn).sum(),curvature=abs(turn).sum()/p.length,
              protrusions=sum(turn>30),short_edges=sum(abs(z)<1000),symmetry=H.rotation_order[t.Index],mirror=H.mirror_symmetric[t.Index],
              template=H.cluster[t.Index]))
        if k%100==0:print(k,len(pockets),len(fits),flush=True)
    B=pd.concat([B,pd.DataFrame(feats)],axis=1)
    save(pockets,'pockets')
    save(pd.DataFrame(fits,columns='file piece_id pocket guest area angle x0 y0'.split()),'pocket_placements')
    X=np.log(B[['area','obb_long','min_width']])
    labels=KMeans(4,n_init=10,random_state=2026).fit_predict(StandardScaler().fit_transform(X))
    order=np.argsort([B.area[labels==k].median() for k in range(4)])
    B['size']=np.argsort(order)[labels]+1
    B['relative_size']=B.area/B.groupby('file').area.transform('max')
    B['rank_share']=B.groupby('file').share.rank(method='first',ascending=False)
    B['filler']=B.relative_size<.1
    B['material']=B.area*B.quantity
    save(B,'pieces')
    size=[]
    for f,g in B.groupby('file'):
        h=g.sort_values('share',ascending=False)
        line=dict(file=f,dominant=h.piece_id.iloc[0],max_min=g.area.max()/g.area.min(),filler_share=g.share[g.filler].sum(),
                **{f'top{k}':h.share.iloc[:k].sum() for k in [1,2,3]})
        for col in 'area obb_long obb_short width height aabb obb diameter perimeter min_width'.split():
            line.update({col+'_min':g[col].min(),col+'_max':g[col].max(),col+'_type':g[col].mean(),col+'_copy':np.average(g[col],weights=g.quantity)})
        size.append(line)
    save(size,'sizes')
    save(B.groupby(['size','family','convex',pd.cut(B.concavity,[-1,.01,.1,.3,1])],observed=True).agg(types=('file','size'),copies=('quantity','sum'),material=('material','sum'),vertices=('vertices','mean'),mean_area=('area','mean')).reset_index(),'size_family')
if __name__=='__main__':run()
