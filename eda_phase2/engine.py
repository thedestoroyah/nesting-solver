from common import *
from collections import Counter
def dims(a):return a.real.max(),a.imag.max()
def prepare(P,wide=False):
    src=[tocomplex(p['vertices']) for p in P]
    poly=[s.Polygon(xy(v)) for v in src]
    area=s.area(poly)
    q=np.array([p['quantity'] for p in P])
    ub=math.floor(9e6/(area@q))
    vs=[]
    for a,box in zip(src,s.oriented_envelope(poly)):
        d=np.diff(tocomplex(box.exterior.coords))
        ang=-np.angle(d[0])%(np.pi/2)
        v=zero(a*np.exp(1j*ang))
        if v.imag.max()>v.real.max():v=zero(a*np.exp(1j*(ang+np.pi/2)))
        vs.append(v)
    groups=[[(i,v)] for i,v in enumerate(vs)]
    rotations=[1,-1,1j,-1j] if wide else [1,-1]
    highs=[profile(xy(v))[1] for v in vs]
    lows=[[(b,profile(xy(b))[0]) for m in rotations for b in [zero(v*m)]] for v in vs]
    opts=[]
    for i,a in enumerate(vs):
        w,h=dims(a)
        for j,b0 in enumerate(vs):
            if area[i]<area[j] or (area[i]==area[j] and i<j):continue
            for t,(b,lo) in enumerate(lows[j]):
                u,v=dims(b)
                size,x,y,_=search(highs[i],lo,w,h,u,v)
                saving=w*h+u*v-size
                if saving>1e-7:
                    aa=a-min(0,x)-1j*min(0,y)
                    bb=b+max(0,x)+1j*max(0,y)
                    opts.append((saving,i,j,t,[(i,aa),(j,bb)]))
    opts.sort(key=lambda x:-x[0])
    groups.extend(x[-1] for x in opts)
    return q,area,ub,groups,opts,lows
def extend(model):
    q,area,ub,groups,opts,lows=model
    base=len(groups)
    # Grow an envelope of multiple contours, retaining the gap between constituents.
    for option in opts[:min(len(opts),2*len(q))]:
        g=option[-1]
        for r in range(2):
            w,h=np.max([dims(a) for _,a in g],axis=0)
            hi=np.full(int(np.ceil((w+G)/2)),-np.inf)
            for _,a in g:
                top=profile(xy(a))[1]
                hi[:len(top)]=np.maximum(top,hi[:len(top)])
            best=0
            for j,ls in enumerate(lows):
                for t,(b,lo) in enumerate(ls[:2]):
                    u,v=dims(b)
                    size,x,y,_=search(hi,lo,w,h,u,v)
                    gain=w*h+u*v-size
                    if gain>best:
                        best=gain
                        ng=[(i,a-min(0,x)-1j*min(0,y)) for i,a in g]+[(j,b+max(0,x)+1j*max(0,y))]
            if best==0:break
            g=ng
            groups.append(g)
    return base
def placements(groups,order,out,n,q,sides):
    blocks=[[] for _ in q]
    for k in np.unique(order):
        rows=out[out[:,0]==k]
        turn=rows[:,1,None]
        t=rows[:,2,None]+1j*rows[:,3,None]+turn*sides[k,1]
        for i,a in groups[k]:
            blocks[i].append(a*(1-turn+1j*turn)+t)
    return [(np.repeat(np.arange(n),q[i]),np.vstack(g)) for i,g in enumerate(blocks)]
class Trial:
    def __init__(self,P,mode):
        self.mode=mode
        q,area,ub,groups,opts,lows=model=prepare(P,mode in ['wide','adaptive','multi','reserve','hard','scale_prior'])
        self.base=extend(model) if mode in ['multi','adaptive'] else len(groups)
        self.groups=groups
        self.q,self.area,self.ub=q,area,ub
        self.A=area@q
        self.sides=np.array([np.max([dims(v) for _,v in g],0) for g in groups])
        self.box=np.stack([self.sides,self.sides[:,::-1]],1)
        self.members=[Counter(i for i,_ in g) for g in groups]
        self.total=np.array([sum(area[i] for i,_ in g) for g in groups])
        boxarea=self.sides.prod(1)
        self.value=np.array([sum(boxarea[i] for i,_ in g)-boxarea[k] for k,g in enumerate(groups)])
        self.sort=self.total.copy()
        if mode=='hard':self.sort*=np.sqrt(boxarea/self.total)*(1+np.max(self.sides,axis=1)/600)
        if mode=='self':self.value[[len(x)>1 for x in self.members]]=0
        if mode in ['sequential','round','group','no_fill']:self.value[:]=0
        self.small=area<.1*area.max()
        self.rank=np.argsort(-self.value,kind='stable')
        self.arrange=np.argsort(-self.sort,kind='stable')
    def order(self,n,rng=None):
        T=len(self.q)
        if self.mode=='sequential':
            ids=np.argsort(-self.area,kind='stable')
            return np.tile(np.repeat(ids,self.q[ids]),n)
        if self.mode=='round':
            ids=np.argsort(-self.area,kind='stable')
            return np.tile(np.concatenate([ids[self.q[ids]>i] for i in range(max(self.q))]),n)
        counts=np.zeros(len(self.groups),dtype=np.int64)
        counts[:T]=self.q*n
        reserve=(self.q*n//2)*self.small if self.mode=='reserve' else np.zeros(T,dtype=int)
        if rng is not None:
            rank=np.argsort(-self.value*rng.lognormal(0,rng.choice([.05,.3,1.]),len(counts)))
            arrange=np.argsort(-self.sort*rng.lognormal(0,rng.uniform(0,.6),len(counts)))
            fraction=rng.choice([.5,.8,1,1,1])
        else:rank,arrange,fraction=self.rank,self.arrange,1.
        for k in rank:
            if self.value[k]<=0:break
            take=min((counts[i]-reserve[i])//num for i,num in self.members[k].items())
            if take<=0:continue
            if rng is not None:take=math.ceil(take*fraction)
            for i,num in self.members[k].items():counts[i]-=take*num
            counts[k]=take
        return np.repeat(arrange,counts[arrange])
    def run(self,n,rng=None):
        order=self.order(n,rng)
        out=skyline(order,self.box,6000.,self.mode!='no_fill')
        return order,out
    def finish(self,n,order,out):
        return placements(self.groups,order,out,n,self.q,self.sides)
    def best(self):
        for n in range(self.ub,0,-1):
            order,out=self.run(n)
            if len(order)==len(out):return n,self.A,self.finish(n,order,out)
        raise ValueError('no placement')
def timed(file,budget=110):
    t=clock()
    P=load(file)
    q=np.array([p['quantity'] for p in P])
    best=0
    history=[]
    rng=np.random.default_rng(2026)
    for mode in ['pairs','fill_OBB','wide','adaptive']:
        if mode in ['pairs','fill_OBB']:n,A,pl=solve(P,q,mode)
        else:
            trial=Trial(P,mode)
            n,A,pl=trial.best()
        if n>best:
            check(P,n,pl)
            history.append((clock()-t,n,mode,digest(pl)))
            best=n
    attempt=0
    curve=[]
    for limit in [1,5,10,30,60,110]:
        while clock()-t<limit-.03 and best<trial.ub:
            n=best+1
            order,out=trial.run(n,rng)
            attempt+=1
            if len(order)==len(out):
                pl=trial.finish(n,order,out)
                check(P,n,pl)
                history.append((clock()-t,n,'perturb',digest(pl)))
                best=n
        sec,n,source,sha=max([e for e in history if e[0]<=limit],key=lambda x:x[1])
        curve.append(dict(file=file,budget_s=limit,n=n,WA=9e6-n*A,utilization=n*A/9e6,solution_s=sec,elapsed_s=clock()-t,attempts=attempt,source=source,valid=True,sha=sha,peak_MiB=proc_mem()[1]))
    return curve
if __name__=='__main__':
    trial=Trial(load(paths[0].name),'adaptive')
    trial.best()
    rows=[]
    for file in screen():
        print(file,flush=True)
        rows+=timed(file)
        save(rows,'anytime')
