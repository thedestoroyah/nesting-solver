from engine import *
from scipy.ndimage import label
@njit(cache=True)
def maxrect(cells):
    h=np.zeros(cells.shape[1]+1,dtype=np.int64)
    stack=np.empty(len(h),dtype=np.int64)
    best=0;w=0;b=0
    for row in cells:
        for j in range(len(row)):h[j]=h[j]+1 if row[j] else 0
        n=0
        for j in range(len(h)):
            while n and h[stack[n-1]]>h[j]:
                n-=1
                height=h[stack[n]]
                width=j-stack[n-1]-1 if n else j
                if height*width>best:best=height*width;w=width;b=height
            stack[n]=j
            n+=1
    return w,b
def voids(out,sides):
    free=np.ones((150,600),dtype=np.bool_)
    for k,j,x,y in out:
        w,h=sides[int(k),int(j)]
        free[max(0,int((y-1)//10)):math.ceil((y+h+1)/10),max(0,int((x-1)//10)):math.ceil((x+w+1)/10)]=False
    w,h=maxrect(free)
    comp,n=label(free)
    return free.sum()*100,n,np.bincount(comp.ravel())[1:].max(initial=0)*100,w*10,h*10
def run():
    M=old('benchmark_results').query('method=="pairs"').set_index('file')
    B=[];missing=[];repairs=[]
    for k,path in enumerate(paths):
        file=path.name
        P=load(file)
        t=Trial(P,'pairs')
        n=int(M.n[file])+1
        order,out=t.run(n)
        assert len(order)>len(out)
        rem=Counter(i for j in order[len(out):] for i,_ in t.groups[j])
        first=order[len(out)]
        for i,v in rem.items():
            missing.append(dict(file=file,piece_id=P[i]['id'],missing=v,first=i in t.members[first],area=v*t.area[i]))
        free,count,largest,w,h=voids(out,t.box)
        a,b=t.sides[first]
        occupied=t.total[order[:len(out)]].sum()
        area=t.sides[order].prod(axis=1).sum()
        B.append(dict(file=file,target=n,required=n*t.A,slack=9e6-n*t.A,box_sum=area,box_excess=area>9e6,
            placed_groups=len(out),missing_units=sum(rem.values()),first_w=a,first_h=b,first_cluster=len(t.groups[first]),
            open_actual=9e6-occupied,grid_free=free,components=count,largest_component=largest,rect_w=w,rect_h=h,
            first_fits_rect=(a<=w and b<=h) or (a<=h and b<=w)))
        for mode in ['reorder','unpair','angle','rematch']:
            start=clock()
            trial=t if mode=='reorder' else Trial(P,{'unpair':'group','angle':'wide','rematch':'multi'}[mode])
            rng=np.random.default_rng(2026)
            attempts=12 if mode in ['reorder','rematch'] else 1
            success=False;sha=''
            for r in range(attempts):
                if mode=='reorder':
                    perm=np.argsort(-t.sort*rng.lognormal(0,.25,len(t.sort)))
                    seq=np.repeat(perm,np.bincount(order,minlength=len(perm))[perm])
                    aout=skyline(seq,t.box,6000.,True)
                else:seq,aout=trial.run(n,rng if mode=='rematch' else None)
                if len(seq)==len(aout):
                    pl=trial.finish(n,seq,aout)
                    check(P,n,pl)
                    sha=digest(pl)
                    success=True
                    break
            sec=clock()-start
            assert sec<120
            repairs.append(dict(file=file,mode=mode,n_target=n,reached=success,attempts=r+1,extra_s=sec,sha=sha))
        if k%100==0:print(k,flush=True)
    save(B,'bottlenecks');save(missing,'missing');save(repairs,'repairs')
if __name__=='__main__':run()
