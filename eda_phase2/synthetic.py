from common import *
from scipy.spatial import cKDTree
from collections import Counter
folder=Path('synthetic')
def build():
    folder.mkdir(exist_ok=True)
    def box(x,y):return [[0,0],[x,0],[x,y],[0,y]]
    def star(n,r):
        theta=np.arange(n)*2*np.pi/n
        return xy((1-.29*(np.arange(n)%2))*r*np.exp(1j*theta)+r*(1+1j)).round(6).tolist()
    L=[[0,0],[570,0],[570,85],[130,85],[130,352],[0,352]]
    cases={'equal':[(85,10)],'radii':[(310,1),(113,3),(74,6),(31,10)],'mixed':[(L,2),(box(300,160),3),(98,5)],
        'tiny_fill':[(L,3),(box(420,221),2),(22,20)],'dominant':[(700,1),(box(120,140),3),(36,4)],
        'few_circles':[(star(64,135),3),(box(221,95),8),(48,1)],'many_circles':[(L,1),(70,21),(39,12)],
        'limit':[(star(256,154),1)]+[(box(100+i*3,35+i),1) for i in range(14)]+[(15+i,1+(i<10)) for i in range(15)],
        'peaks':[(star(256,341),2),([[0,0],[1100,0],[.02,.01],[0,.01]],2),(box(2200,4),1),(1,4),(57,4)],
        'edge':[(750,1)],'tight':[(box(6000,749.5),2)],'border':[(box(6000,1500),1)],
        'oversize':[(751,1)],'long':[(box(5999,33),2),(103,4),(L,1)]}
    for name,case in cases.items():
        P=[dict(id=f'p{i}',quantity=int(q),**({'radius':v} if isinstance(v,int) else {'vertices':v})) for i,(v,q) in enumerate(case)]
        assert len(P)<=30 and sum(x['quantity'] for x in P)<=40
        for p in P:
            if 'vertices' in p:
                g=s.Polygon(p['vertices'])
                assert g.is_valid and g.exterior.is_ccw and 3<=len(p['vertices'])<=256
            else:assert p['radius']>=1 and type(p['radius'])==int
        (folder/(name+'.json')).write_text(json.dumps(dict(L=6000,W=1500,pieces=P)),encoding='utf8')
def validate(P,n,placed):
    assert len(P)==len(placed)
    poly=[];centers=[];rr=[]
    for p,v in zip(P,placed):
        assert len(v)==n*p['quantity']
        if not len(v):continue
        if 'radius' in p:
            centers.extend(v);rr.extend([p['radius']]*len(v))
        else:
            u=tocomplex(p['vertices'])
            u-=u.mean()
            v=np.array(v)
            assert v.shape[1]==len(u)
            fit=v.mean(1)[:,None]+u*np.exp(1j*np.angle(((v-v.mean(1)[:,None])*u.conj()).sum(1)))[:,None]
            assert abs(v-fit).max()<=1e-6
            poly.extend(s.polygons(np.stack((fit.real,fit.imag),-1)))
    if poly:
        assert s.covered_by(poly,s.box(-1e-6,-1e-6,6000.000001,1500.000001)).all()
        i,j=s.STRtree(poly).query(poly,predicate='dwithin',distance=.99999899999)
        assert (i==j).all()
    if centers:
        c=np.array(centers);r=np.array(rr)
        assert (c.real>=r-1e-6).all() and (c.imag>=r-1e-6).all() and (c.real<=6000-r+1e-6).all() and (c.imag<=1500-r+1e-6).all()
        u,v=cKDTree(xy(c)).query_pairs(2*r.max()+1,output_type='ndarray').T
        assert (abs(c[u]-c[v])>=r[u]+r[v]+1-1e-6).all()
        if poly:
            pts=s.points(xy(c))
            i,j=s.STRtree(poly).query(pts,predicate='dwithin',distance=r+1)
            assert (s.distance(pts[i],np.array(poly)[j])>=r[i]+1-1e-6).all()
def tile(P,n,mixed,hybrid):
    q=np.array([p['quantity']*n for p in P])
    radii=np.array([p.get('radius',0) for p in P])
    src=[tocomplex(p['vertices']) if not r else np.array([0j,2*r+2j*r]) for p,r in zip(P,radii)]
    sides=np.array([[np.ptp(z.real),np.ptp(z.imag)] for z in src])
    placed=[[] for p in P]
    take=(radii>0)&(radii<=92) if hybrid else np.zeros(len(P),bool)
    if take.all():take[:]=False
    dims=np.stack([sides,sides[:,::-1]],axis=1)
    ids=np.argsort(-sides.prod(1),kind='stable')
    order=np.repeat(ids,q[ids]*(~take[ids]))
    out=skyline(order,dims,6000.,mixed)
    if len(order)!=len(out):return
    shapes=[];cs=[];rs=[]
    for idx,j,x,y in out:
        i=int(idx);r=radii[i]
        if r:
            z=x+r+1j*(y+r)
            placed[i].append(z);cs.append(z);rs.append(r)
        else:
            v=src[i]*(1j if j else 1)
            v=zero(v)+x+1j*y
            placed[i].append(v)
            if hybrid:shapes.append(s.Polygon(xy(v)))
    for i in ids[take[ids]]:
        r=radii[i]
        if r<5:
            pitch=2*r+G
            candidates=[complex(x,y) for y in [r,1500-r] for x in np.arange(r,6000-r+.00001,pitch)][:5000]
        else:candidates=grid(r,True)
        v=np.asarray(candidates)
        if shapes:
            pts=s.points(xy(v))
            idx,_=s.STRtree(shapes).query(pts,predicate='dwithin',distance=r+1.000001)
            v=np.delete(v,np.unique(idx))
        if cs:
            ii,jj=cKDTree(xy(v)).sparse_distance_matrix(cKDTree(xy(np.array(cs))),max(rs)+r+G,output_type='coo_matrix').nonzero()
            v=np.delete(v,np.unique(ii[abs(v[ii]-np.array(cs)[jj])<np.array(rs)[jj]+r+G]))
            v=v[~np.isin(v,cs)]
        if len(v)<q[i]:return
        placed[i]=list(v[:q[i]])
        cs.extend(placed[i]);rs.extend([r]*q[i])
    return placed
def grid(r,hexagonal):
    p=2*r+G
    dy=p*np.sqrt(.75) if hexagonal else p
    return [x+1j*y for j,y in enumerate(np.arange(r,1500-r+1e-9,dy)) for x in np.arange(r+(j%2)*p/2*hexagonal,6000-r+1e-9,p)]
def run():
    build()
    rows=[]
    for f in sorted(folder.glob('*.json')):
        P=json.loads(f.read_bytes())['pieces']
        A=sum(p['quantity']*(np.pi*p['radius']**2 if 'radius' in p else s.Polygon(p['vertices']).area) for p in P)
        uniform=len(P)==1 and 'radius' in P[0]
        for method in (['square','hex'] if uniform else ['box','mixed_radius','hybrid']):
            begin=clock()
            if uniform:
                pts=grid(P[0]['radius'],method=='hex')
                q=P[0]['quantity']
                n=len(pts)//q
                placed=[pts[:q*n]]
            else:
                for n in range(int(9e6/A),0,-1):
                    placed=tile(P,n,method!='box',method=='hybrid')
                    if placed:break
                else:n=0;placed=[[] for _ in P]
            mid=clock()
            validate(P,n,placed)
            end=clock()
            assert end-begin<120
            rows.append(dict(file=f.name,method=method,n=n,WA=9e6-n*A,utilization=n*A/9e6,valid=True,runtime_s=end-begin,check_s=end-mid,peak_MiB=proc_mem()[1]))
            (folder/(f.stem+'_'+method+'.layout')).write_text(json.dumps(dict(placements=[dict(set_id=j//p['quantity']+1,piece_id=p['id'],**({'center':[z.real,z.imag]} if 'radius' in p else {'vertices':xy(z).tolist()})) for p,ls in zip(P,placed) for j,z in enumerate(ls)])))
    save(rows,'synthetic_results')
    tests=[]
    for gap in [1,1.00001,.9999995,.999998]:
        for kind in ['cc','cp','pp']:
            rect=dict(vertices=[[0,0],[20,0],[20,20],[0,20]],quantity=1)
            circle=dict(radius=10,quantity=1)
            P=[circle if key=='c' else rect for key in kind]
            pl=[[10+10j+i*(20+gap)] if key=='c' else [tocomplex(rect['vertices'])+i*(20+gap)] for i,key in enumerate(kind)]
            good=True
            try:validate(P,1,pl)
            except AssertionError:good=False
            assert good==(gap>=1-1e-6)
            tests.append(dict(kind=kind,gap=gap,accept=good))
    save(tests,'thresholds')
if __name__=='__main__':run()
