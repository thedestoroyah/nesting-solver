from common import *
def run():
    B=read('pieces')
    rows=[];contacts=[];repeat=[]
    C=old('pairwise_compatibility')
    for k,((file,b),(_,pairs)) in enumerate(zip(B.groupby('file'),C.groupby('file'))):
        P=load(file)
        params={p['id']:p['vertices'] for p in P}
        for m in b.itertuples():
            v=np.array(params[m.piece_id])
            poly=s.Polygon(v)
            times={}
            for name,fn in [('aabb',lambda:poly.bounds),('obb',lambda:poly.minimum_rotated_rectangle),('hull',lambda:poly.convex_hull),('simplify',lambda:poly.simplify(.25)),('CDT',lambda:s.constrained_delaunay_triangles(poly))]:
                start=clock()
                for _ in range(3):out=fn()
                times[name]=(clock()-start)*1e6/3
            assert abs(out.area-poly.area)<1e-5
            start=clock()
            cache={i:zero(tocomplex(v)*np.exp(1j*i*np.pi/12)) for i in range(24)}
            build=clock()-start
            start=clock()
            for j in range(240):z=cache[j%24]
            hot=clock()-start
            u=tocomplex(v)
            w=u*np.exp(1j*1.15)+5300+750j
            restored=(w-(5300+750j))*np.exp(-1j*1.15)
            rows.append(dict(file=file,piece_id=m.piece_id,triangles=len(out.geoms),**times,build24_us=build*1e6,lookup240_us=hot*1e6,
                        roundtrip_error=abs(u-restored).max(),**{f'error_{d}':abs(np.round(w,d)-w).max() for d in [3,6,9]}))
        # Slide along the current centre line up to first detected gap, with exact endpoint check.
        src=[tocomplex(rotate(params[r.piece_a],r.angle_a)) for r in pairs.itertuples()]
        dst=[tocomplex(rotate(params[r.piece_b],r.angle_b))+r.dx+1j*r.dy for r in pairs.itertuples()]
        start=clock()
        left=np.array([s.Polygon(xy(v)) for v in src])
        right=np.array([s.Polygon(xy(v)) for v in dst])
        axis=np.array([v.mean()-w.mean() for v,w in zip(src,dst)])
        axis/=abs(axis)
        low=np.zeros(len(src));high=np.minimum(120,pairs.gap.to_numpy()*3)
        coords,ids=s.get_coordinates(right,return_index=True)
        for _ in range(9):
            mid=(low+high)/2
            moved=s.set_coordinates(right.copy(),coords+xy(axis*mid)[ids])
            safe=s.distance(left,moved)>=G
            low=np.where(safe,mid,low)
            high=np.where(safe,high,mid)
        right=s.set_coordinates(right.copy(),coords+xy(axis*low)[ids])
        gap=s.distance(left,right)
        assert gap.min()>=1
        points=s.get_coordinates(s.shortest_line(left,right)).reshape(-1,2,2)
        sec=clock()-start
        for l,(r,v,w) in enumerate(zip(pairs.itertuples(),src,dst)):
            shift=low[l]*axis[l]
            w=w+shift
            a1,a2=tocomplex(points[l])
            ev1=min(abs(v-a1))<1e-6
            ev2=min(abs(w-a2))<1e-6
            def tangent(z,point):
                e=np.roll(z,-1)-z
                rel=(point-z)/e
                return e[(abs(rel.imag)<1e-7)&(rel.real>=-1e-7)&(rel.real<=1+1e-7)]
            ee=tangent(v,a1)[:,None]/tangent(w,a2)[None,:]
            parallel=(abs(ee.imag/abs(ee))<1e-7).any() and not(ev1 and ev2)
            kind='edge_edge' if parallel else 'vertex_vertex' if ev1 and ev2 else 'vertex_edge'
            width=np.ptp(np.r_[v,w].real)
            height=np.ptp(np.r_[v,w].imag)
            A=left[l].area+right[l].area
            contacts.append(dict(pair=r.Index,kind=kind,dx=r.dx+shift.real,dy=r.dy+shift.imag,gap=gap[l],density=A/(width*height),old_density=r.density,
                           area_saved=A/r.density-width*height,us_per_pair=sec*1e6/len(src)))
            if r.piece_a==r.piece_b:
                def capacity(a,b):return int((6000+G)/(a+G))*int((1500+G)/(b+G))
                u,h=np.ptp(v.real),np.ptp(v.imag)
                repeat.append(dict(file=file,piece_id=r.piece_a,rows=capacity(u,h),columns=capacity(h,u),
                  doubled_rows=2*capacity(width,height),doubled_columns=2*capacity(height,width),staggered=r.staggered,turned=r.turned))
        if k%200==0:print(k,flush=True)
    save(rows,'micro');save(contacts,'contacts');save(repeat,'periodic')
if __name__=='__main__':run()
