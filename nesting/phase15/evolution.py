"""One joint inventory. Only the export view drops extra copies."""
from dataclasses import dataclass
from collections import OrderedDict
from time import monotonic
import numpy as np
from scipy.spatial import cKDTree
from nesting.phase15.configuration import Contact,FreeRegion
from nesting.phase15.patterns import Patterns
from nesting.phase15.lattice import coupled,mixed,in_sheet,motif,balanced
from nesting.phase15.configuration import Board
from nesting.phase15.grid_genes import encode_grids,surviving
from nesting.phase15.rigid import W,H
from nesting.phase15.continuous import joint_fit

@dataclass(eq=False)
class Member:
    poses:list
    count:np.ndarray
    fit:tuple
    signature:tuple
    gene:np.ndarray
    kind:str
    density:np.ndarray
    empty:np.ndarray
    grids:tuple=()
    last_target:int=-1
    deficit:tuple=()
    blocked:float=0.
    order:tuple=()

def describe(p,poses,gene,kind,grids=()):
    z=np.asarray(poses)
    ids=z[:,0].astype(int)
    count=np.bincount(ids,minlength=len(p.q))
    n=int((count//p.q).min())
    need=np.maximum(0,(n+1)*p.q-count)
    missing=float(p.area@need)
    # Spatial moments and local mass estimate. These only guide selection.
    xy=z[:,1:3]
    mass=p.area[ids]
    tree=cKDTree(xy)
    k=min(9,len(poses))
    dist,nei=tree.query(xy,k=list(range(1,k+1)))
    density=mass[nei].sum(1)/(1+np.pi*dist[:,-1]**2+mass[nei].max(1))
    # Estimate residual capacity with distances to nearby anchors and enclosing radii.
    points=np.mgrid[60:W:135,60:H:125].reshape(2,-1).T
    dist,nei=tree.query(points,k=list(range(1,k+1)))
    clearance=np.minimum(points,[W,H]-points).min(1)
    clearance=np.minimum(clearance,(dist-p.reach[ids[nei]]).min(1))
    demand=np.argmax(need*p.area)
    capacity=float(np.minimum(np.maximum(clearance,0),p.reach[demand]).sum())
    empty=points[clearance.argsort()[-min(16,len(points)):]]
    moment=float(mass@((xy[:,0]/W)**2)/mass.sum())
    signature=tuple(sorted((int(i),int(x/125),int(y/125),int((a%6.2831853)*4)) for i,x,y,a in poses))
    grids=surviving(grids,poses)
    signature=(signature,tuple((g.traits(),g.active) for g in grids))
    return Member(poses,count,(n,-missing,-int(need.sum()),capacity,-moment,float(density.mean())),
                  signature,gene,kind,density,empty,grids)

def retain(group,m,limit):
    if m.signature in group:return False
    group[m.signature]=m
    if len(group)>limit:
        # Prefer a rare shape arrangement at equal completion and deficit.
        pool=list(group.values())
        low=min(v.fit[:3] for v in pool)
        tied=[v for v in pool if v.fit[:3]==low]
        def score(v):
            peers=sum(v.kind==u.kind for u in pool)
            return (*v.fit,-peers)
        del group[min(tied,key=score).signature]
    return m.signature in group

class Search:
    def __init__(self,p,start,end,seed,omit):
        self.p=p;self.start=start;self.end=end;self.omit=omit
        self.rng=np.random.default_rng(seed)
        self.order_rng=np.random.default_rng([seed,11])
        self.prefix_cache=OrderedDict()
        self.tails={}
        self.queue_compaction=True
        self.edge={}
        self.split_rng=np.random.default_rng([seed,15])
        self.tail_rng=np.random.default_rng([seed,16])
        self.contact=Contact(p);self.patterns=Patterns(p)
        self.n=0;self.best=[];self.raw=p.encode([])
        self.on_best=None  # gọi (n, raw) mỗi khi có nghiệm đã kiểm tốt hơn
        self.complete={};self.partial={};self.islands=[{} for _ in range(3)]
        self.groups=[dict(order=tuple((int(i),0) for i in np.argsort(-v)))
                     for v in (p.area,self.patterns.length,p.area*p.q)]
        self.stats=dict(grouped=dict(calls=0,won=0,reused=0,seconds=0.,crosses=0,pruned=0,
            hits=0,split=0,split_wins=0,feedback=0),history=[],initializers={},operators={},migrations=0,proposals=0,
            insertion_gains=0,
            rejects=0,targets={},validations=0,repair_s=0.,seed=seed,
            squeeze=dict(calls=0,success=0,seconds=0.,best_miss=None,passes=[]))
        self.region=FreeRegion(p,self.stats)
    def admit(self,m,k,op):
        n=m.fit[0];p=self.p
        if hasattr(self,'focus') and 'archive' not in self.omit:
            deficit=np.maximum(0,(n+1)*p.q-m.count)
            m.deficit=tuple(map(int,deficit))
            m.blocked=self.focus.blocker_cost(m,deficit)
            m.fit=(n,-self.focus.distance(m,n+1),-m.blocked,*m.fit[1:])
            m.signature=tuple(sorted(m.poses))
        partial=bool(np.any(m.count!=p.q*n))
        chosen=m.poses
        if partial and n and n>=self.n:
            left=p.q*n;chosen=[]
            for v in m.poses:
                if left[v[0]]:chosen.append(v);left[v[0]]-=1
        if n>self.n:
            raw=p.encode(chosen)
            try:
                self.stats['validations']+=1
                if p.check(raw)!=n:raise ValueError('incomplete')
            except ValueError:
                self.stats['rejects']+=1
                return False
            self.n=n;self.best=chosen;self.raw=raw
            if self.on_best:self.on_best(n,raw)
            self.stats['history'].append((monotonic()-self.start,n,op))
        if n and n>=self.n:
            complete=describe(p,chosen,m.gene,m.kind,m.grids) if partial else m
            complete.order=m.order
            retain(self.complete,complete,12)
        if partial:retain(self.partial,m,18)
        return retain(self.islands[k],m,8)
    def split_order(self,state,order,need):
        # The first block holds a quota. Its later sibling takes the remainder.
        rng=self.split_rng
        genes=[(i,m,int(need[i]),10.) for i,m in order]
        if len(order)<2:return tuple(genes)
        missing=state.get('short')
        if missing is not None and missing.any() and rng.random()<.48:
            j=int(np.argmax(missing*self.p.area))
            index=next(t for t,g in enumerate(genes) if g[0]==j)
            if index:
                genes.insert(int(rng.integers(index)),genes.pop(index))
                self.stats['grouped']['feedback']+=1
        runs=state.get('runs')
        if runs and rng.random()<.54:
            genes=list(runs)
            a=int(rng.integers(len(genes)))
            i,mode,n,w=genes[a]
            if rng.random()<.5:
                genes[a]=(i,int(rng.integers(len(self.patterns.modes[i]))),n,float(rng.choice([1.,3.,10.])))
            else:
                genes.insert(int(rng.integers(len(genes))),genes.pop(a))
        elif rng.random()<.7:
            mass=np.array([self.p.area[i]*n if n>1 else 0 for i,_,n,_ in genes[:-1]])
            if mass.sum():
                a=int(rng.choice(len(mass),p=mass/mass.sum()))
                i,m,n,w=genes[a]
                cut=int(rng.integers(1,n))
                genes[a]=(i,m,cut,w)
                genes.insert(int(rng.integers(a+2,len(genes)+1)),(i,int(rng.integers(len(self.patterns.modes[i]))),n-cut,w))
        return tuple(genes)

    def grouped(self,k,target,until,donor=(),initial=False):
        """One structural offspring. The first retained placement anchors later decodes."""
        p=self.p;stats=self.stats['grouped'];rng=self.order_rng
        t=monotonic()
        state=self.groups[k]
        if not initial and not state.get('anchor'):return None
        if state.get('target')!=target:
            state.update(target=target,seen=set(),loss=np.inf,short=None,runs=None)
        order=state['order']
        adaptive=not initial and k==2 and 'split' not in self.omit
        if not initial and order in state['seen']:
            for attempt in range(20):
                alt=list(state['order'])
                if donor and not attempt and rng.random()<.35:
                    cut=int(rng.integers(1,len(alt)+1))
                    used={i for i,_ in alt[:cut]}
                    alt=alt[:cut]+[x for x in donor if x[0] not in used]
                    stats['crosses']+=1
                else:
                    i=min(len(alt)-1,int(rng.exponential(.4*len(alt))))
                    if len(alt)>1 and rng.random()<.48:
                        j=(i+int(rng.choice([-2,-1,1,2])))%len(alt)
                        alt[i],alt[j]=alt[j],alt[i]
                    else:
                        idx,_=alt[i]
                        alt[i]=(idx,int(rng.integers(len(self.patterns.modes[idx]))))
                order=tuple(alt)
                if order not in state['seen']:break
            else:
                if not adaptive:return None
        stats['calls']+=1
        need=p.q*target
        anchor=state.get('anchor',[])
        if anchor:need[anchor[0][0]]-=1
        if adaptive:
            runs=self.split_order(state,order,need)
            if runs in state['seen']:return None
            stats['split']+=int(len(runs)>len(order))
        else:
            runs=tuple((i,m,int(need[i]),10.) for i,m in order)
        cache=self.prefix_cache
        base=(target,tuple(anchor))
        layout=list(anchor);loss=0.;prev=-1;match=0
        if not initial and 'prefix' not in self.omit:
            for h in range(len(runs),0,-1):
                key=(base,runs[:h])
                if key in cache:
                    cache.move_to_end(key)
                    layout,loss,prev=cache[key]
                    match=h
                    stats['hits']+=1
                    break
        stats['reused']+=len(layout)-len(anchor)
        for h in range(match,len(runs)):
            if monotonic()>=until:return None
            i,mode,n,weight=runs[h]
            if n:
                old=len(layout)
                if initial and h==0 and k==2 and 'region_nfp' not in self.omit:
                    first=np.zeros_like(need);first[i]=need[i]
                    layout=self.region.insert(layout,first,self.patterns,min(until,t+1.5))
                amount=need.copy();amount[i]=n
                plan,angles=self.patterns.blocks(amount,[(i,mode)],weight)
                skip=len(layout)-old
                save=-1
                if not initial and h+1<len(runs) and 'prefix' not in self.omit:
                    save=len(cache) if len(cache)<192 else cache.popitem(last=False)[1][2]
                layout=self.contact.fill(layout,plan[skip:],angles[skip:],until,prev=prev,save=save)
                if monotonic()>=until:
                    # A timed-out extend can leave its reserved slot unwritten.
                    if save>=0:cache.clear()
                    return None
                prev=save
                loss+=(n-len(layout)+old)*p.area[i]
                if save>=0:
                    cache[base,runs[:h+1]]=layout,loss,save
            if loss>state['loss'] and 'prune' not in self.omit:
                state['seen'].add(order)
                if adaptive:state['seen'].add(runs)
                stats['pruned']+=1
                stats['seconds']+=monotonic()-t
                return None
        if not layout:return None
        if initial:
            state['anchor']=layout[:1]
        state['seen'].add(order)
        if adaptive:state['seen'].add(runs)
        if loss<=state['loss']:
            if adaptive:
                state['short']=np.maximum(0,p.q*target-np.bincount([a[0] for a in layout],minlength=len(p.q)))
                state['runs']=runs
                order=tuple(dict((i,m) for i,m,_,_ in runs).items())
                stats['split_wins']+=int(len(runs)>len(order))
            state.update(loss=loss,order=order)
            stats['won']+=1
        stats['seconds']+=monotonic()-t
        m=describe(p,layout,np.zeros(len(p.q)),'contact')
        m.order=order
        if self.queue_compaction and not initial and loss>0 and loss<=p.unit and monotonic()<until:
            self.queue_tail(m,target,until)
        return m

    def queue_tail(self,m,target,until):
        need=np.maximum(0,target*self.p.q-m.count)
        if not need.any():return
        plan,angles,_=self.patterns.plan(need,'contact',self.tail_rng,m.gene,True)
        trial=self.contact.fill(m.poses,plan,angles,until,True,1,W+max(350.,self.p.unit/H))
        if len(trial)!=target*sum(self.p.q):return
        span=W
        for i,x,y,a in trial:
            if x+self.p.reach[i]<=span:continue
            if (i,a) not in self.edge:self.edge[i,a]=W-self.p.limits(i,a)[1][0]
            span=max(span,x+self.edge[i,a])
        queue=self.tails.setdefault(target,{})
        queue[round(span,3)]=(span,trial)
        if len(queue)>8:del queue[max(queue)]

    def salvage(self,result,log,until):
        conflicts=Board(self.p,result,use_hash=False).pairs()
        log['conflicts']=len(conflicts)
        removed=set()
        while conflicts:
            if len(removed)>=self.p.q.sum() or monotonic()>=until:return None
            degree={}
            for a,b in conflicts:
                for j in (a,b):degree[j]=degree.get(j,0)+1
            j=max(degree,key=lambda i:degree[i]/self.focus.hard[result[i][0]])
            removed.add(j)
            conflicts=[edge for edge in conflicts if j not in edge]
        log['removed']=sorted(removed)
        kept=[v for i,v in enumerate(result) if i not in removed]
        if kept:return describe(self.p,kept,np.zeros(len(self.p.q)),'contact')

    def tighten_tail(self,target,until):
        queue=self.tails.get(target)
        if not queue:return None
        span,trial=queue.pop(min(queue))
        log=self.stats.setdefault('joint_fit',[])
        result=joint_fit(self.contact,trial,span,min(until,monotonic()+7.),log)
        log[-1]['target']=int(target)
        if result is None:return None
        return self.salvage(result,log[-1],until)

    def repair(self,kept,target,kind,gene,until,flex,course=False,slide=False,structural=False,grids=(),stage=None,original=None,order=()):
        p=self.p
        if structural and kept and 'mixed' not in self.omit and monotonic()<until:
            need=np.maximum(0,p.q*target-np.bincount([v[0] for v in kept],minlength=len(p.q)))
            old=len(kept)
            kept=motif(p,self.contact,kept,need,self.patterns.angles,self.rng,until)
            self.stats['joint_moves']=self.stats.get('joint_moves',0)+int(len(kept)>old)
        before=np.bincount([v[0] for v in kept],minlength=len(p.q))
        def add(layout,missing):
            plan,angles,beam=self.patterns.plan(missing,kind,self.rng,gene,flex,course)
            pockets='pockets' not in self.omit
            result=self.contact.fill(layout,plan,angles,until,pockets,beam)
            if not slide or len(result)==len(layout)+len(plan) or monotonic()>=until:return result
            # Only the tentative tail can escape the sheet. Never admit it uncompressed.
            deficit=missing-np.bincount([v[0] for v in result[len(layout):]],minlength=len(p.q))
            t=monotonic()
            q,a,_=self.patterns.plan(deficit,'contact',self.rng,gene,True)
            trial=self.contact.fill(result,q,a,until,pockets,1,W+240)
            if len(trial)!=len(layout)+len(plan) or monotonic()>=until:return result
            return compress(trial,result,t)
        def compress(trial,result,t):
            st=self.stats['squeeze'];st['calls']+=1
            fixed,step,lengths=self.contact.squeeze(trial,min(until,t+.65))
            st['seconds']+=monotonic()-t
            if not step:
                if lengths[1]>W:st['best_miss']=min(st['best_miss'] or np.inf,lengths[1]-W)
                return result
            st['success']+=1
            st['passes'].append((step,*lengths))
            return fixed
        tick=monotonic()
        tried=self.stats['targets']
        tried[target]=tried.get(target,0)+1
        need=np.maximum(0,p.q*target-before)
        layout=kept
        joint=stage in ('lns','repair') and 'joint_repair' not in self.omit
        if joint and need.any():
            fraction=.78 if need.sum()<=p.q.sum() else .45
            layout=self.focus.joint(kept,target,tick+fraction*(until-tick),original if stage=='lns' else None)
        if stage=='chain' and 'chain' not in self.omit:
            layout=self.focus.chain(kept,target,until,self.focus.stall)
        remaining=np.maximum(0,target*p.q-np.bincount([v[0] for v in layout],minlength=len(p.q)))
        result=add(layout,remaining) if remaining.any() and monotonic()<until else layout
        if stage and need.any() and monotonic()<until:
            def quality(z):
                count=np.bincount([u[0] for u in z],minlength=len(p.q))
                return int(min(count//p.q)),-float(np.maximum(target*p.q-count,0)@self.focus.hard)
            if joint and stage=='lns':
                plan,angles,beam=self.patterns.plan(need,'contact',self.focus.rng,np.zeros(len(p.q)),False)
                for weight in (None,*self.focus.recombine_rng.uniform(.45,2.,3)):
                    if monotonic()>=until or quality(result)[0]>=target:break
                    if weight is not None:plan[:,3]=weight
                    alt=self.contact.fill(kept,plan,angles,until,True,beam)
                    self.focus.stats['cut_trials']+=1
                    if quality(alt)>quality(result):result=alt
            if course and 'grouped' not in self.omit and quality(result)[0]<target:
                order=order or self.groups[0]['order']
                alt=self.contact.fill(kept,*self.patterns.blocks(need,order),until)
                if quality(alt)>quality(result):result=alt
        if 'region_nfp' not in self.omit and stage in ('chain','repair','lns') and monotonic()<until:
            gap=np.maximum(0,p.q*target-np.bincount([q[0] for q in result],minlength=len(p.q)))
            if 0<gap.sum()<=max(2,np.sqrt(p.q.sum())):
                result=self.region.insert(result,gap,self.patterns,until)
        if not stage and len(result)==len(kept)+need.sum() and 'joint' not in self.omit:
            used=before+need
            while monotonic()<until and target<p.bound:
                # Request a shared inventory for the residual material, not one kit at a time.
                potential=int((W*H-p.area@used)/p.unit)
                target=min(p.bound,target+max(1,potential//3))
                extra=np.maximum(0,p.q*target-used)
                tried[target]=tried.get(target,0)+1
                prev=len(result)
                result=add(result,extra)
                if len(result)<prev+extra.sum():break
                used+=extra
        self.stats['repair_s']+=monotonic()-tick
        if not result:return None
        child=describe(p,result,gene,kind,grids)
        child.order=order
        return child
    def initialize(self,deadline):
        p=self.p;stats=self.stats;t=monotonic()
        contact=stats['initializers']['adaptive_contact']=dict(calls=0,n=0,seconds=0.)
        lattice=stats['initializers']['joint_lattice']=dict(calls=0,n=0,seconds=0.,seam_trials=0,seams=[],mixed=[])
        def seed(kept,target,mode,record,flex=False):
            start=monotonic()
            if start>=until or self.n==p.bound:return
            slot=record['calls']
            gene=np.zeros(len(p.q)) if not slot or mode=='lattice' else self.rng.normal(0,.13,len(p.q))
            grids=encode_grids(kept) if 'genes' not in self.omit else ()
            m=self.repair(kept,min(p.bound,int(target)),mode,gene,min(until,start+max(.35,(self.end-start)*.1)),flex,grids=grids)
            if m and grids:
                record.setdefault('seed_grids',[]).append([g.traits() for g in m.grids])
            if m:
                tag='contact' if record is contact else 'joint_lattice'
                self.admit(m,(contact['calls']+lattice['calls'])%3,'init/'+tag)
                record['n']=max(record['n'],m.fit[0])
            record['calls']+=1;record['seconds']+=monotonic()-start
        # Leave time for the first grouped parents before the initialization cutoff.
        until=max(t,deadline-3.)
        seed([],max(1,round(.73*W*H/p.unit)),'contact',contact)
        if monotonic()<until and self.n<p.bound and 'lattice' not in self.omit:
            start=monotonic()
            if 'mixed' not in self.omit:
                for poses,n in coupled(p,self.contact,min(until,start+min(4.,(until-start)*.55)),self.n,lattice):
                    seed(poses,n,'contact',lattice,True)
            order=np.argsort(-p.area*p.q)
            target=min(p.bound,max(self.n+1,int(.82*W*H/p.unit)))
            if len(order)>1 and monotonic()<until and 'mixed' not in self.omit:
                pair=mixed(p,self.contact,order[:2],self.patterns.contact_angles,p.q*target,min(until,monotonic()+.55))
                if pair and not Board(p,pair[1],use_hash=False).pairs() and in_sheet(p,pair[1]):
                    lattice['mixed'].append(pair[2])
                    seed(pair[1],target,'lattice',lattice)
            if 'mixed' not in self.omit and monotonic()<until:
                poses,n=balanced(p,order,min(until,monotonic()+.9))
                if poses and n>=self.n:
                    lattice['balanced_target']=n
                    seed(poses,n,'lattice',lattice)
            elif 'mixed' in self.omit and monotonic()<until:
                # Control: keep same-type opposition and suppress cross-type assembly.
                poses,n=balanced(p,order[:1],min(until,monotonic()+.9))
                if poses and n:seed(poses,n,'contact',lattice)
            lattice['seconds']=monotonic()-start
        if monotonic()<until:seed([],max(1,self.n+1),'adaptive',contact,True)

        until=deadline
        if 'grouped' not in self.omit:
            for k in range(len(self.groups)):
                if self.n>=p.bound or monotonic()>=until:break
                m=self.grouped(k,self.n+1,until,initial=True)
                if m:self.admit(m,k,'init/grouped')
        stats['prefix']=self.n;stats['prefix_s']=monotonic()-t
        stats['initial_diversity']=len(set().union(*self.islands))
