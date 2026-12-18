import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import json, csv, time, math, psutil, hashlib
from pathlib import Path
import numpy as np
from numba import njit
import shapely as s
from pairs import search, profile

G=1.00001
modes=['BL_area','BL_length','BL_fixed','BL_OBB','BL_union','BL_exact','mixed','fill','tile1','tile2','tile3','pairs','fill_OBB']

@njit(cache=True)
def skyline(order, boxes, width, fill):
    # Half-open rectangles include a gap at top and right only.
    n=len(order)
    x=np.zeros(n+2)
    h=np.zeros(n+2)
    x[1]=width+G
    m=1
    holes=np.zeros((4*n+2,4))
    nh=0
    out=np.empty((n,4))
    for t in range(n):
        i=order[t]
        best=1.e8
        left=1.e8
        choice=-1
        hole=-1
        start=0
        for a in range(boxes.shape[1]):
            w,b=boxes[i,a]+G
            if fill:
                for j in range(nh):
                    u,v,r,l=holes[j]
                    if w<=r and b<=l and (v<best or (v==best and u<left)):
                        best,left,choice,hole=v,u,a,j
            for j in range(m):
                end=x[j]+w
                if end>width+G: break
                y=h[j]
                k=j+1
                while k<m and x[k]<end and y<=best:
                    y=max(y,h[k])
                    k+=1
                if y+b<=1500+G and (y<best or (y==best and x[j]<left)):
                    best,left,choice,hole,start=y,x[j],a,-1,j
        if choice<0: return out[:t]
        out[t,0]=i
        out[t,1]=choice
        out[t,2]=left
        out[t,3]=best
        w,b=boxes[i,choice]+G
        if hole>=0:
            u,v,r,l=holes[hole]
            holes[hole]=(u+w,v,r-w,b)
            holes[nh]=(u,v+b,r,l-b)
            nh+=1
            continue
        end=left+w
        k=start
        while k<m and x[k]<end:
            if fill and h[k]<best:
                holes[nh]=(x[k],h[k],min(x[k+1],end)-x[k],best-h[k])
                nh+=1
            k+=1
        old=h[k-1]
        if x[k]>end:
            dest=start+2
            if dest>k:
                for j in range(m,k-1,-1):
                    x[j+1],h[j+1]=x[j],h[j]
                m+=1
            elif dest<k:
                for j in range(k,m+1):
                    x[dest+j-k],h[dest+j-k]=x[j],h[j]
                m+=dest-k
            x[start+1],h[start+1]=end,old
        else:
            for j in range(k,m+1):
                x[start+1+j-k],h[start+1+j-k]=x[j],h[j]
            m+=start+1-k
        h[start]=best+b
    return out

def paired(source,area,q,ub,box,z,origin):
    vertices=[]
    profiles=[]
    for i,v in enumerate(source):
        long=int(np.argmax(box[i,:,0]))
        a=v*z[i,long]-origin[i,long]
        vertices.append(a)
        profiles.append([profile(np.c_[p.real,p.imag]) for p in [a,a.real.max()+1j*a.imag.max()-a]])
    options=[]
    for i,a in enumerate(vertices):
        for j,b in enumerate(vertices):
            if area[i]<area[j] or (area[i]==area[j] and i<j):continue
            w,h,u,v=a.real.max(),a.imag.max(),b.real.max(),b.imag.max()
            size,x,y,_,turn=min((*search(profiles[i][0][1],profiles[j][t][0],w,h,u,v),t) for t in [0,1])
            saving=w*h+u*v-size
            if saving>0:
                aa=a-min(0,x)-1j*min(0,y)
                bb=(u+1j*v-b if turn else b)+max(0,x)+1j*max(0,y)
                options.append((saving,i,j,aa,bb))
    options.sort(key=lambda r:-r[0])
    groups=[[(i,a)] for i,a in enumerate(vertices)]+[[(i,a),(j,b)] for _,i,j,a,b in options]
    sides=np.array([[max(a.real.max() for _,a in g),max(a.imag.max() for _,a in g)] for g in groups])
    dims=np.stack([sides,sides[:,::-1]],axis=1)
    sort=np.argsort([-sum(area[i] for i,_ in g) for g in groups],kind='stable')
    for n in range(ub,0,-1):
        counts=np.zeros(len(groups),dtype=np.int64)
        counts[:len(q)]=q*n
        for k,(_,i,j,_,_) in enumerate(options,len(q)):
            take=min(counts[i],counts[j]) if i!=j else counts[i]//2
            counts[i]-=take
            counts[j]-=take
            counts[k]=take
        order=np.repeat(sort,counts[sort])
        out=skyline(order,dims,6000.,True)
        if len(out)==len(order):break
    else: raise ValueError('no feasible paired layout')
    blocks=[[] for _ in q]
    for k in np.flatnonzero(counts):
        rows=out[out[:,0]==k]
        turns=rows[:,1,None]
        t=rows[:,2,None]+1j*rows[:,3,None]+turns*sides[k,1]
        for i,a in groups[k]:
            blocks[i].append(a*(1-turns+1j*turns)+t)
    return n,area@q,[(np.repeat(np.arange(n),q[i]),np.vstack(g)) for i,g in enumerate(blocks)]

def solve(P,q,mode):
    raw=[np.array(p['vertices']) for p in P]
    poly=[s.Polygon(v) for v in raw]
    area=s.area(poly)
    ub=int(9e6/(area@q))
    ang=np.zeros(len(P))
    if mode not in modes[:3]:
        for i,r in enumerate(s.oriented_envelope(poly)):
            d=np.diff(np.array(r.exterior.coords)[:2],axis=0)[0]
            ang[i]=-np.arctan2(d[1],d[0])%(np.pi/2)
    if mode in ['BL_exact','BL_union','mixed','fill'] or mode.startswith('tile'):
        ang=np.stack([np.zeros(len(P)),ang],1)
    else: ang=ang[:,None]
    if mode!='BL_fixed': ang=np.c_[ang,ang+np.pi/2]
    z=np.exp(1j*ang)
    source=[v[:,0]+1j*v[:,1] for v in raw]
    box=np.empty(z.shape+(2,))
    origin=np.empty_like(z)
    for i,v in enumerate(source):
        if mode=='BL_exact':
            u=np.rint(raw[i]*1000).astype(np.int64)
            e=u-np.roll(u,1,0)
            v=v[(e[:,0]*np.roll(e[:,1],-1)-e[:,1]*np.roll(e[:,0],-1))!=0]
        a=z[i,:,None]*v
        box[i,:,0]=np.ptp(a.real,axis=1)
        box[i,:,1]=np.ptp(a.imag,axis=1)
        origin[i]=a.real.min(1)+1j*a.imag.min(1)
    ids=np.argsort(-(box[:,0].max(1) if mode=='BL_length' else area),kind='stable')
    unit=np.repeat(ids,q[ids])
    if mode=='pairs':return paired(source,area,q,ub,box,z,origin)
    if mode.startswith('tile'):
        r=int(mode[-1])
        best=0
        out=np.empty((0,4))
        for width in [1500.,3000.,6000.]:
            a=skyline(np.repeat(unit,r),box,width,False)
            if len(a)<len(unit)*r: continue
            sides=box[a[:,0].astype(int),a[:,1].astype(int)]
            dx,dy=np.max(a[:,2:]+sides,axis=0)+G
            nx,ny=int((6000+G)/dx),int((1500+G)/dy)
            if nx*ny*r>best:
                best=nx*ny*r
                out=np.vstack([a+[0,0,i*dx,j*dy] for i in range(nx) for j in range(ny)])
        n=best
    elif mode in ['mixed','fill','fill_OBB']:
        for n in range(ub,0,-1):
            out=skyline(np.repeat(unit,n),box,6000.,mode!='mixed')
            if len(out)==len(unit)*n: break
        else: n=0
    else:
        out=skyline(np.tile(unit,ub),box,6000.,False)
        n=len(out)//len(unit)
    out=out[:n*len(unit)]
    placed=[]
    for i,v in enumerate(source):
        b=out[out[:,0]==i]
        k=b[:,1].astype(int)
        final=v*z[i,k,None]+(b[:,2]+1j*b[:,3]-origin[i,k])[:,None]
        placed.append((np.repeat(np.arange(n),q[i]),final))
    return n,area@q,placed

def check(P,n,placed):
    # Independent least-squares complex rigid fit, preserving input order.
    assert len(placed)==len(P)
    if n==0:
        assert all(len(v)==0 for _,v in placed)
        return 0,0
    polygons=[]
    for p,(ids,v) in zip(P,placed,strict=True):
        assert np.array_equal(np.sort(ids),np.repeat(np.arange(n),p['quantity']))
        a=np.array(p['vertices'])
        u=a[:,0]+1j*a[:,1]
        u-=u.mean()
        assert v.shape==(len(ids),len(u))
        c=v.mean(1,keepdims=True)
        rot=((v-c)*u.conj()).sum(1,keepdims=True)
        fit=c+u*(rot/abs(rot))
        assert np.max(abs(fit-v))<=1e-6
        polygons.extend(s.polygons(np.stack((fit.real,fit.imag),axis=-1)))
    geom=np.array(polygons)
    bounds=s.bounds(geom)
    assert (bounds[:,:2]>=-1e-6).all() and (bounds[:,2:]<=[6000+1e-6,1500+1e-6]).all()
    i,j=s.STRtree(geom).query(s.box(*(bounds+[-1,-1,1,1]).T))
    mask=i<j
    assert (s.distance(geom[i[mask]],geom[j[mask]])>=1-1e-6).all()
    return len(geom),int(mask.sum())

if __name__=='__main__':
    assert __debug__
    proc=psutil.Process()
    paths=sorted(Path('../ITHackathon/train').glob('*.json'))
    assert len(paths)==1000
    def load(path):
        p=json.loads(path.read_bytes())['pieces']
        assert all('vertices' in x for x in p)
        return p,np.array([x['quantity'] for x in p])
    for m in modes:
        p,q=load(paths[0])
        n,_,pl=solve(p,q,m)
        check(p,n,pl)
    with open('benchmark_results.csv','w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('file method n WA utilization solve_s check_s runtime_s peak_RSS_MiB valid placements near_pairs layout_sha256'.split())
        for k,path in enumerate(paths):
            for m in np.random.default_rng(2026+k).permutation(modes):
                t=time.perf_counter()
                p,q=load(path)
                n,A,pl=solve(p,q,m)
                mid=time.perf_counter()
                count,near=check(p,n,pl)
                end=time.perf_counter()
                assert end-t<=120
                digest=hashlib.sha256(b''.join(ids.tobytes()+v.tobytes() for ids,v in pl)).hexdigest()
                writer.writerow([path.name,m,n,9e6-n*A,n*A/9e6,mid-t,end-mid,end-t,proc.memory_info().peak_wset/2**20,True,count,near,digest])
            if k%50==0:
                print(k,time.ctime(),flush=True)
                f.flush()
