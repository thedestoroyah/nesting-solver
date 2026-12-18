from common import *
import csv
from engine import Trial,dims
def features(a):
    return a,*dims(a),*profile(xy(a))
def edge(v):
    e=np.roll(v,-1)-v
    return zero(v*np.exp(-1j*np.angle(e[np.argmax(abs(e))])))
def run():
    B=old('piece_statistics')
    C=old('pairwise_compatibility')
    with open('poses.csv','w',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow('pair mode angle_a angle_b dx dy width height gap valid saved density pocket_use guest_inside time_us'.split())
        timings=[];clusters=[]
        for k,((file,b),(_,rows)) in enumerate(zip(B.groupby('file'),C.groupby('file'))):
            P=load(file)
            t0=clock()
            info={}
            for m,p in zip(b.itertuples(),P):
                a=tocomplex(p['vertices'])
                e=edge(a)
                v=tocomplex(rotate(p['vertices'],m.obb_deg))
                info[m.piece_id]=(m,a,[features(z) for z in [v,zero(-v),zero(1j*v),zero(-1j*v),e,zero(-e)]])
            candidates=[]
            for row in rows.itertuples():
                i,raw,aa=info[row.piece_a]
                j,rb,bb=info[row.piece_b]
                for mode in range(6):
                    start=clock()
                    a,w,h,_,hi=aa[0 if mode<4 else 4]
                    b,u,v,lo,_=bb[mode]
                    _,x,y,_=search(hi,lo,w,h,u,v)
                    width=max(w,x+u)-min(0,x)
                    height=max(h,y+v)-min(0,y)
                    angle=lambda a,v: np.angle((a[1]-a[0])/(v[1]-v[0]),deg=True)%360
                    poly=s.Polygon(xy(a))
                    guest=s.Polygon(xy(b+x+1j*y))
                    gap=poly.distance(guest)
                    cover=poly.convex_hull.intersection(guest).area if gap>=1 else 0
                    area=width*height
                    candidates.append([row.Index,mode,angle(a,raw),angle(b,rb),x,y,width,height,gap,int(gap>=1),
                        i.obb+j.obb-area,(i.area+j.area)/area,cover/(i.hull_area-i.area) if i.hull_area-i.area>1e-7 else 0,
                        cover/j.area,(clock()-start)*1e6])
            writer.writerows(candidates)
            timings.append(dict(file=file,poses=len(candidates),seconds=clock()-t0))
            model=Trial(P,'multi')
            for l,g in enumerate(model.groups[model.base:],model.base):
                w,h=model.sides[l]
                polys=[s.Polygon(xy(v)) for _,v in g]
                gap=min(polys[i].distance(polys[j]) for i in range(len(g)) for j in range(i))
                assert gap>=1
                pose=[]
                for i,v in g:
                    u=tocomplex(P[i]['vertices'])
                    angle=float(np.angle((v[1]-v[0])/(u[1]-u[0]),deg=True)%360)
                    pose.append([P[i]['id'],angle,v[0].real,v[0].imag])
                clusters.append(dict(file=file,cluster=l,count=len(g),poses=json.dumps(pose),same_type=len(set(i for i,_ in g))==1,
                    large_small=bool(min(model.area[i] for i,_ in g)<.1*max(model.area[i] for i,_ in g)),width=w,height=h,
                    gap=gap,saving=model.value[l],density=model.total[l]/(w*h),sets_needed=max(math.ceil(n/model.q[i]) for i,n in model.members[l].items())))
            if k%100==0:print(k,flush=True)
    save(timings,'pair_times')
    save(clusters,'clusters')
if __name__=='__main__':run()
