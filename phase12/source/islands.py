"""Persistent layout islands. All post-seed offspring descend from an existing layout."""
from time import monotonic,process_time
from target import Target
import math
import numpy as np
from configuration import Board
from evolution import Search,retain
from rigid import W,H

from lattice import in_sheet
from grid_genes import inherit

def family(p,m,root):
    # A contact pair, its local neighbours and its repeated translation class.
    from scipy.spatial import cKDTree
    a=m.poses[root]
    xy=np.asarray([q[1:3] for q in m.poses])
    tree=cKDTree(xy)
    _,near=tree.query(xy[root],k=min(len(xy),12))
    g=p.geom(a)
    peers=sorted((g.distance(p.geom(m.poses[h]))-p.r[a[0]]-p.r[m.poses[h][0]],int(h))
                 for h in np.atleast_1d(near) if h!=root)
    pair={root}
    if peers:pair.add(peers[0][1])
    group=pair|{h for gap,h in peers if gap<.06*p.reach[a[0]]+1.}
    band=set(group)
    repeat=next((h for _,h in peers if m.poses[h][0]==a[0] and
                 abs(math.remainder(m.poses[h][3]-a[3],math.pi))<.025),None)
    if repeat is not None:
        delta=xy[repeat]-xy[root]
        for sign in (-1,1):
            for j in range(1,len(xy)):
                dist,h=tree.query(xy[root]+j*sign*delta)
                if dist>1.+.05*np.linalg.norm(delta) or m.poses[h][0]!=a[0]:break
                band.add(int(h))
    return pair,group,band

def restructure(p,m,rng):
    if len(m.poses)<3:return list(m.poses)
    root=int(rng.integers(len(m.poses)))
    group=family(p,m,root)[int(rng.integers(3))]
    if len(group)==len(m.poses):return list(m.poses)
    rest=[v for j,v in enumerate(m.poses) if j not in group]
    picked=[m.poses[j] for j in sorted(group)]
    src=np.mean([v[1:3] for v in picked],axis=0)
    target=m.empty[-1] if rng.random()<.5 else src
    turn=float(rng.choice([math.pi/2,-math.pi/2,math.pi,rng.normal(0,.08)]))
    rot=np.array([[math.cos(turn),math.sin(turn)],[-math.sin(turn),math.cos(turn)]])
    trial=[(i,*((np.array([x,y])-src)@rot+target),a+turn) for i,x,y,a in picked]
    if not in_sheet(p,trial):return rest
    board=Board(p,rest)
    blocked={j for q in trial for j in board.collisions(-1,q)}
    if len(blocked)==len(rest):return rest
    return [v for j,v in enumerate(rest) if j not in blocked]+trial

def crossover(p,a,b,rng):
    # Preserve the donor's dense connected neighbourhood and the host outside it.
    xy=np.array([v[1:3] for v in b.poses])
    root=int(rng.choice(np.argsort(b.density)[-max(1,len(xy)//6):]))
    center=xy[root];rad=max(p.reach[b.poses[root][0]],rng.uniform(.12,.58)*H)
    cluster=family(p,b,root)[-1]
    donor=[v for j,(v,d) in enumerate(zip(b.poses,np.linalg.norm(xy-center,axis=1))) if d<=rad or j in cluster]
    board=Board(p,donor)
    limit=np.maximum(a.count,b.count)
    left=limit-np.bincount([v[0] for v in donor],minlength=len(p.q))
    for v in a.poses:
        i,x,y,_=v
        if left[i] and math.hypot(x-center[0],y-center[1])>rad and not board.collisions(-1,v):
            left[i]-=1;donor.append(v)
    return donor

def destroy(p,a,missing,rng,mutation,focus,until):
    if focus is not None and missing.any() and len(a.poses)>1:
        if not mutation:return focus.region(a,missing,until)
        if 'chain' not in focus.s.omit:
            target=int(min((missing+a.count)//p.q))
            return focus.chain(a.poses,target,until,focus.stall)
    poses=a.poses
    if len(poses)<2:return list(poses)
    i=int(np.argmax(missing*p.area))
    xy=np.array([v[1:3] for v in poses])
    if mutation:
        # Eject the cheapest blockers of an actual missing copy.
        board=Board(p,poses)
        if missing[i] and rng.random()<.76:
            best=None
            for point in a.empty[-4:]:
                for angle in ([0.] if p.r[i] else p.desc[i]['edges'][:2]+[0.,math.pi/2]):
                    v=p.project((i,*point,angle))
                    if v is None:continue
                    hit=board.collisions(-1,v)
                    loss=sum(p.area[poses[h][0]]/(1+max(0,a.count[poses[h][0]]-p.q[poses[h][0]]*(a.fit[0]+1))) for h in hit)
                    if best is None or loss<best[0]:best=loss,v,hit
            if best and len(best[2])<len(poses):
                return [v for idx,v in enumerate(poses) if idx not in best[2]]+[best[1]]
        center=a.empty[-1]
        near=np.linalg.norm(xy-center,axis=1)
        ids=[k for k,v in enumerate(poses) if v[0]==i]
        k=int(rng.choice(ids)) if ids and rng.random()<.6 else int(np.argmin(near))
        t,x,y,theta=poses[k]
        pose=p.project((t,x,y,theta+float(rng.choice([math.pi,math.pi/2,rng.normal(0,.15)]))))
        if pose is None:return list(poses)
        blockers=set(board.collisions(k,pose))
        return [pose if j==k else v for j,v in enumerate(poses) if j not in blockers]
    if rng.random()<.55:
        # Free a prefix-preserving swath for a mixed rebuild across several copies.
        # Small fillers far to the right block deep repairs. Anchor at a dense column.
        candidates=np.flatnonzero(xy[:,0] < rng.uniform(.08,.86)*W)
        if len(candidates):
            cut=xy[candidates[a.density[candidates].argmax()],0]
        else:cut=np.median(xy[:,0])
        dist=cut-xy[:,0]
    else:
        k=int(rng.choice(np.argsort(a.density)[:max(1,len(xy)//4)]))
        center=xy[k] if rng.random()<.5 else a.empty[int(rng.integers(len(a.empty)))]
        dist=np.linalg.norm(xy-center,axis=1)-p.reach[i]*rng.uniform(1.5,5.)
    keep=dist>0
    if keep.all():keep[dist.argmin()]=False
    if not keep.any():keep[dist.argmax()]=True
    return [v for v,ok in zip(poses,keep) if ok]

class IslandSearch(Search):

    def run(self):
        self.initialize()
        p=self.p;rng=self.rng;stats=self.stats
        self.focus=Target(self)
        focus=self.focus
        for m in [x for g in self.islands for x in g.values()]:
            focus.record(m,self.n+1,'init')
        ops=['insertion','crossover','mutation','lns']
        if any(g.get('anchor') for g in self.groups):ops.append('grouped')
        if 'patterns' not in self.omit and len(p.q)>1:ops.append('course')
        if 'slide' not in self.omit:ops.append('slide')
        if 'chain' not in self.omit:ops.append('chain')
        if 'joint_repair' not in self.omit:ops.append('repair')
        records=stats['operators']
        trace=stats['grid_inheritance']={name:dict(trials=0,decoded=0,retained=0,gains=0,examples=[],changes={})
                                          for name in ('mutation','crossover')}
        for op in ops:
            if op not in self.omit:records[op]=dict(calls=0,seconds=0.,sets=0,successful=0,reward=0.,cpu_s=0.,dry=0,progress=0.)
        if not records:raise ValueError('no operator')
        while self.n<p.bound and monotonic()<self.end:
            all_members=[m for pool in self.islands for m in pool.values()]
            if not all_members:break
            step=stats['proposals'];k=step%3;group=self.islands[k]
            pool=sorted(group.values() if group else all_members,key=lambda m:m.fit,reverse=True)
            limit=self.n+1
            partial=sorted(focus.archive.values(),key=lambda m:focus.distance(m,limit)+
                           min(8,focus.failures.get(m.signature,0))*.65)
            near=bool(partial and np.maximum(limit*p.q-partial[0].count,0).sum()<=max(2,np.sqrt(sum(p.q))))
            adaptive='budget' not in self.omit
            def rate(op):
                v=records[op]
                if adaptive:
                    benefit=(v['progress']+4*v['sets'])/(.35+v['cpu_s'])
                    explore=math.sqrt(math.log(step+2)/(1+v['cpu_s']))
                    priority=(2.2 if near and op in ('repair','chain') else
                              (2. if near else 3.) if op=='lns' else 3. if op=='grouped' else 1.)
                    return priority*(benefit+explore)/(1+.08*v['dry'])
                return (.25+v['reward'])/(1+v['seconds'])+.65*math.sqrt(math.log(step+2)/(1+v['seconds']))
            untried=[x for x in records if not records[x]['calls']]
            op=untried[0] if untried else max(records,key=lambda o:rate(o)*rng.uniform(.85,1.15))
            if adaptive and not untried and rng.random()<.12:op=str(rng.choice(list(records)))
            if adaptive and not untried and 'lns' in records:
                active=sum(q['cpu_s'] for q in records.values())
                # Preserve regional exploration while the displacement chain stagnates.
                floor=.18 if near and focus.stall<4 else .38
                if records['lns']['cpu_s']<active*floor:op='lns'
            if partial and op in ('chain','repair') and 'archive' not in self.omit:
                pool=partial[:3]
            elif self.complete and op=='lns' and 'region' not in self.omit:
                pool=sorted(self.complete.values(),key=lambda m:m.fit,reverse=True)
            elif self.complete and rng.random()<(.55 if op in ('insertion','lns') else .18):pool=sorted(self.complete.values(),key=lambda v:v.fit,reverse=True)
            elif self.partial and rng.random()<.18:pool=sorted(self.partial.values(),key=lambda v:v.fit,reverse=True)
            parent=pool[min(int(rng.exponential(1.4)),len(pool)-1)]
            # Replaying a stalled contact on the same parent rarely changes its capacity.
            if op=='insertion' and 'lns' in records and 'repeat' not in self.omit:
                if parent.last_target==self.n:
                    op=max((x for x in records if x!='insertion'),key=lambda o:rate(o)*rng.uniform(.85,1.15))
                else:parent.last_target=self.n
            t=monotonic();cpu=process_time();before=self.n;stats['proposals']+=1
            v=records[op];v['calls']+=1
            target=min(p.bound,max(1,self.n+1))
            slice_s=2.4
            if adaptive:
                slice_s=max(.45,2.4/(1+.13*v['dry']))
                if op in ('repair','chain'):
                    if op=='chain':
                        slice_s=min(slice_s,1.5 if near else .88)
                    else:slice_s=min(slice_s,1.35 if near else .52)
                if op=='lns':slice_s=max(1.5,slice_s)
            until=min(self.end,t+slice_s)
            if op in ('mutation','insertion','crossover') and 'joint' not in self.omit and rng.random()<.25:target=min(p.bound,target+1)
            previous=focus.frontier.get(target,focus.distance(parent,target))
            missing=np.maximum(0,target*p.q-parent.count)
            gene=parent.gene.copy();kind=parent.kind
            grids=parent.grids
            change=None
            if op=='crossover':
                other=list(self.islands[(k+1)%3].values()) or all_members
                donor=other[int(rng.integers(len(other)))]
                if donor is not parent and donor.grids:
                    trace[op]['trials']+=1
                    change=inherit(p,parent,donor,target,rng)
                if change:kept,grids,updated,source=change
                else:
                    kept=crossover(p,parent,donor,rng)
                    grids=donor.grids+parent.grids
                gene=np.where(rng.random(len(gene))<.5,gene,donor.gene)
                kind=donor.kind
            elif op=='course':
                # Keep the left contact group, then rebuild across types at shared ratios.
                cut=rng.uniform(.05,.55)*W
                kept=[a for a in parent.poses if a[1]<=cut]
                if not kept:kept=[min(parent.poses,key=lambda a:a[1])]
                gene=np.clip(.5*gene+rng.normal(0,.22,len(gene)),-1.,1.)
                kind='contact'
            elif op in ('mutation','lns'):
                if op=='mutation' and parent.grids:
                    trace[op]['trials']+=1
                    change=inherit(p,parent,None,target,rng)
                if change:kept,grids,updated,source=change
                elif op=='mutation' and rng.random()<.5:kept=restructure(p,parent,rng)
                else:
                    aim=focus if (op=='lns' and 'region' not in self.omit) or (op=='mutation' and 'chain' not in self.omit) else None
                    kept=destroy(p,parent,missing,rng,op=='mutation',aim,min(until,t+.35))
                if op=='lns' and 'region' not in self.omit:
                    gene.fill(0.)
                    kind='contact'
                else:
                    gene=np.clip(gene+rng.normal(0,.29,len(gene)),-1.,1.)
                    gene[int(np.argmax(missing*p.area))]+=.22
                    if 'patterns' not in self.omit and rng.random()<.65:kind=str(rng.choice(['contact','adaptive','lattice']))

            else:kept=parent.poses
            # Never clear an island or construct a new individual from an empty sheet.
            if not kept:kept=parent.poses
            retained=int((np.bincount([z[0] for z in kept],minlength=len(p.q))//p.q).min())
            if op=='lns' and rng.random()<.45:kind='contact'
            if op=='grouped':
                idx=records[op]['calls']%len(self.groups)
                child=self.grouped(idx,target,until,parent.order or self.groups[(idx+1)%3]['order'])
                if child is None:
                    v['dry']+=1
                    v['seconds']+=monotonic()-t
                    v['cpu_s']+=process_time()-cpu
                    continue
            else:
                child=self.repair(kept,target,kind,gene,until,op!='lns' and rng.random()<.23,
                                  course=op=='course',slide=op=='slide',structural=op in ('crossover','mutation','repair'),
                                  grids=grids,stage=op,original=missing,order=parent.order)
            if child:
                accepted=self.admit(child,k,op)
                gain=self.n-before
                if gain:
                    focus.archive.clear();focus.failures.clear();focus.region_level=0
                    focus.stall=0
                elif op in ('lns','repair','chain'):
                    focus.stall=0 if focus.distance(child,target)<previous else focus.stall+1
                if target>child.fit[0]:focus.record(child,target,op)
                if target!=self.n+1 and child.fit[0]<=self.n:focus.record(child,self.n+1,op)
                progress=max(0.,previous-focus.distance(child,target))/(1.+previous)
                if op=='lns' and 'region' not in self.omit and focus.stats['regions']:
                    focus.stats['regions'][-1].update(gain=gain,remaining=np.maximum(0,target*p.q-child.count).tolist())
                    if not gain and progress<=0:focus.region_level+=1
                if not gain and op in ('repair','chain') and not progress:
                    focus.failures[parent.signature]=focus.failures.get(parent.signature,0)+1
                v['progress']+=progress
                v['dry']=0 if gain or (accepted and progress>.02) else v['dry']+1
                if change and any(g==updated for g in child.grids):
                    event=trace[op]
                    event['decoded']+=1
                    event['retained']+=int(accepted)
                    event['gains']+=gain
                    for field in ('rows','cols','pitch_x','pitch_y','offset_x','offset_y'):
                        if getattr(source,field)!=getattr(updated,field):
                            event['changes'][field]=event['changes'].get(field,0)+1
                    if len(event['examples'])<4:
                        event['examples'].append(dict(source=source.traits(),child=updated.traits(),
                            cells=len(updated.active),accepted=accepted,n=child.fit[0]))
                v['sets']+=gain
                stats['insertion_gains']+=max(0,self.n-max(retained,before))
                if accepted:
                    v['successful']+=1
                    v['reward']+=.08*(child.fit[:3]>parent.fit[:3])
                v['reward']+=gain
            v['seconds']+=monotonic()-t
            v['cpu_s']+=process_time()-cpu
            if 'migration' not in self.omit and step%7==6 and group:
                leader=max(group.values(),key=lambda v:v.fit)
                if retain(self.islands[(k+1)%3],leader,8):stats['migrations']+=1
        stats['best_complete']=self.n
        stats['grid_members']=sum(bool(m.grids) for pool in self.islands for m in pool.values())
        stats['populations']=[len(g) for g in self.islands]
        stats['diversity']=len(set().union(*self.islands))
        stats['complete_archive']=len(self.complete)
        stats['partial_archive']=len(self.partial)
