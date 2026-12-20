"""Stage 2 moves. No creation of an empty parent or unverified archive entries."""
import math
from time import monotonic
import numpy as np
import shapely as sh
from nesting.phase15.configuration import Board,nfp_section
from nesting.phase15.rigid import W,H,rotate
from nesting.phase15.continuous import relax
from nesting.phase15.grid_genes import key

def counts(p,l):
    return np.bincount([q[0] for q in l],minlength=len(p.q))

def difficulty(p):
    return np.sqrt(p.area)*(1+np.array([0 if not d else d['concavity'] for d in p.desc]))+p.reach*.5

class Target:
    def __init__(self,search):
        self.s=search
        self.p=p=search.p
        self.hard=difficulty(p)
        self.rng=np.random.default_rng(search.stats['seed'])
        self.stats=search.stats['target_search']=dict(regions=[],rollback=0,nodes=0,deepest=0,
            moved=[],chain_success=0,sweeps=0,contacts=0,nfp=0,relaxed=0,cut_trials=0,
            best_partial={},joint_groups=0,chain_s=0.,lns_s=0.,joint_s=0.)
        self.stall=0
        self.failures={}
        self.frontier={}
        self.region_level=0
        self.recombine_rng=np.random.default_rng(search.stats['seed'])
        self.costs={}
        self.stats['types']=[v['id'] for v in p.p]
        self.stats['joint_selected']=0
        self.weights=self.hard/self.hard.mean()
        self.archive={}

    def record(self,m,n,op):
        p=self.p
        if n<=m.fit[0]:return
        miss=np.maximum(n*p.q-m.count,0)
        d=int(miss.sum())
        if not d:return
        cost=float(miss@self.hard)
        saved=self.stats['best_partial']
        score=(d,cost,self.blocker_cost(m,miss))
        if str(n) not in saved or score<tuple(saved[str(n)]['score']):
            self.frontier[n]=self.distance(m,n)
            saved[str(n)]=dict(score=score,deficit=miss.tolist(),placed=int((p.q*n-miss).sum()),
                time=monotonic()-self.s.start,method=op,blocker_cost=score[2])
        if 'archive' in self.s.omit or n!=self.s.n+1:return
        if d>=p.q.sum() and m.fit[0]<self.s.n:return
        if m.signature not in self.archive:
            self.archive[m.signature]=m
            if len(self.archive)>12:
                worst=max(self.archive,key=lambda k:self.distance(self.archive[k],n))
                del self.archive[worst]

    def blocker_cost(self,m,diff):
        observed=self.costs.get(hash(tuple(m.poses)),{})
        return float(sum(observed.get(j,self.weights[j])*diff[j] for j in np.flatnonzero(diff)))

    def distance(self,m,n):
        diff=np.maximum(n*self.p.q-m.count,0)
        return float(diff@self.weights+.7*diff.sum()+min(3.,self.blocker_cost(m,diff)))

    def probe(self,poses,i,until,deep=False,locked=()):
        p=self.p
        if monotonic()>=until:return []
        ids=np.array([q[0] for q in poses],int)
        slack=np.maximum(counts(p,poses)-(self.s.n+1)*p.q,0)
        weights=(self.weights[ids]**1.4+.25)/(1+slack[ids])
        if locked:weights[list(locked)]=1e6
        board=Board(p,poses)
        options=self.s.patterns.angles[i][:4]+self.s.patterns.contact_angles[i][:4]
        if deep and p.desc[i]:
            options+=self.s.patterns.angles[i][4:8]
            options.extend([float(self.rng.choice(p.desc[i]['edges'])),self.rng.uniform(-math.pi,math.pi)])
        candidates=[];seen=set()
        def consider(q):
            if q is None:return
            ix=key(q)
            if ix in seen:return
            seen.add(ix)
            hits=tuple(sorted(board.collisions(-1,q)))
            if any(j in locked for j in hits):return
            penalty=sum(weights[j] for j in hits)+.32*len(hits)
            candidates.append((float(penalty),q,hits))
        # Reserve time for NFP candidates and the next link in the chain.
        sweep_end=monotonic()+.53*(until-monotonic()) if deep else until
        for a in dict.fromkeys(round(a%(2*math.pi),10) for a in options):
            if monotonic()>=sweep_end:break
            trials=self.s.contact.sweep(poses,weights,i,a,4 if deep else 6,sweep_end)
            self.stats['sweeps']+=1
            if len(trials)==0:continue
            order=np.argsort(trials[:,2]+self.rng.random(len(trials))*.005)
            for x,y,_ in trials[order[:12 if deep else 4]]:
                consider(p.project((i,x,y,a)))
            if any(not q[2] for q in candidates):break
        candidates.sort(key=lambda q:q[0])
        if not candidates:return []
        if deep and candidates[0][2]:
            # Clip contact proposals against exact profile sections and NFP rings,
            # including reflex vertices of concave blockers.
            for cost,q,hit in candidates[:3]:
                if monotonic()>=until:break
                _,x,y,a=q
                j=min(hit,key=lambda z:weights[z])
                anchor=poses[j];t,u,v,b=anchor
                for vert in (False,True):
                    edge=self.s.contact.after([anchor],i,a,x if vert else y,vert)
                    consider(p.project((i,x,edge,a) if vert else (i,edge,y,a)))
                    self.stats['contacts']+=1
                if p.desc[t] and not p.desc[t]['convex']:
                    ring=p.vertices(anchor)
                    sign=1 if sh.is_ccw(sh.LinearRing(ring)) else -1
                    e=ring-np.roll(ring,1,axis=0)
                    h=np.roll(e,-1,axis=0)
                    reflex=ring[sign*(e[:,0]*h[:,1]-e[:,1]*h[:,0])<0]
                    for point in reflex[::max(1,len(reflex)//4)]:
                        consider(p.project((i,*point,a)))
                for axis in (0,1):
                    if monotonic()>=until:break
                    steps=nfp_section(p,anchor,q,axis)
                    self.stats['nfp']+=1
                    if not len(steps):continue
                    for step in np.unique(np.r_[steps[[0,-1]],steps[np.argsort(abs(steps))[:3]]]):
                        candidate=list(q)
                        candidate[axis+1]+=step
                        consider(p.project(tuple(candidate)))
        candidates.sort(key=lambda q:q[0])
        if not locked:
            self.costs.setdefault(hash(tuple(poses)),{})[i]=candidates[0][0]
        return candidates

    def region(self,m,missing,until,expand=False):
        tick=monotonic()
        poses=m.poses
        p=self.p
        probes=[]
        for i in np.argsort(-self.hard*missing)[:3]:
            if not missing[i] or monotonic()>=until:break
            options=self.probe(poses,int(i),min(until,monotonic()+.085))
            if options:
                probes.append((missing[i]*self.hard[i]*(1+options[0][0]),int(i),options))
        if not probes:return list(poses)
        _,i,options=max(probes,key=lambda t:t[0])
        if expand:
            # A nearly complete island can need a different packing frontier
            # even when a single requested copy already fits.
            level=1+self.region_level%10
            cost,q,hit=options[(level-1)%min(5,len(options))]
            xy=np.asarray([v[1:3] for v in poses])
            geom=[p.geom(v) for v in poses]
            radii=p.r[[v[0] for v in poses]]
            gap=sh.distance(geom,p.geom(q))-radii-p.r[i]
            indices=set(hit)
            blocked={key(poses[j]) for j in hit}
            for grid in m.grids:
                cells={key(grid.pose(j)) for j in grid.active}
                if cells & blocked:
                    indices.update(j for j,v in enumerate(poses) if key(v) in cells)
            anchor=indices or {int(gap.argmin())}
            center=xy[list(anchor),0].mean()
            patch=sh.GeometryCollection([geom[j] for j in anchor])
            dist=sh.distance(geom,patch)-radii
            indices.update(np.flatnonzero(dist<=1.5))
            radius=p.reach[i]*(.45+.35*level)
            if level%3:
                cut=np.clip(min(center,q[1])-radius,*np.quantile(xy[:,0],[.08,.98-.075*level]))
                indices.update(np.flatnonzero((xy[:,0]>=cut)&(dist<=radius+H+abs(center-cut))))
            else:
                indices.update(np.flatnonzero(dist<=radius))
            if len(indices)==len(poses):indices.discard(int(gap.argmax()))
            self.stats['regions'].append(dict(type=i,blocked=list(hit),pose=q,cost=cost,
                                              removed=len(indices),scale=level,frontier=True))
            self.stats['lns_s']+=monotonic()-tick
            return [v for j,v in enumerate(poses) if j not in indices]
        # Reserve the probed pose. Never tear down a row to use a free contact.
        strength=self.region_level%8
        cost,q,hit=options[0 if not options[0][2] else strength%min(len(options),5)]
        indices=set(hit)
        if hit and strength>=2:
            patch=sh.GeometryCollection([p.geom(poses[j]) for j in hit]+[p.geom(q)])
            dist=sh.distance([p.geom(v) for v in poses],patch)-p.r[[v[0] for v in poses]]
            for j in np.argsort(dist):
                if len(indices)>=len(hit)+2**(strength//2) or dist[j]>p.reach[i]:break
                indices.add(int(j))
        if len(indices)>=len(poses):return list(poses)
        self.stats['regions'].append(dict(type=i,blocked=list(hit),pose=q,cost=cost,
            removed=len(indices),scale=strength))
        self.stats['lns_s']+=monotonic()-tick
        return [v for j,v in enumerate(poses) if j not in indices]+[q]

    def chain(self,layout,target,end,effort):
        # Fixed keys in a branch are protected. Copy-on-write makes a failed
        # recursive call a rollback of every displacement in that branch.
        start=monotonic();p=self.p
        missing=np.maximum(0,target*p.q-counts(p,layout))
        depth=min(8,2+int(math.log2(1+effort))+int(missing.sum()<=2))
        seen=set()
        def visit(l,todo,protected,path):
            if not todo:return l,path
            if len(path)>=depth or monotonic()>=end:return None
            self.stats['nodes']+=1
            self.stats['deepest']=max(self.stats['deepest'],len(path)+1)
            i,old=todo[0]
            locked={j for j,v in enumerate(l) if key(v) in protected}
            left=end-monotonic()
            options=self.probe(l,i,min(end,monotonic()+min(.19,left/max(1,len(todo)+1))),True,locked)
            tried=set()
            for cost,q,hit in options:
                if monotonic()>=end:break
                if len(hit)+len(todo)+len(path)>depth:continue
                # Same blockers may be freed by very different contact poses.
                branch=(hit,round(q[1]/max(1,p.reach[i])),round(q[2]/max(1,p.reach[i])),round(q[3],6))
                if branch in tried:continue
                tried.add(branch)
                state=(tuple(sorted(l)),q,tuple(t[0] for t in todo),frozenset(protected))
                if state in seen:continue
                seen.add(state)
                blockers=sorted([(l[j][0],l[j]) for j in hit],key=lambda x:-self.hard[x[0]])
                moved=[v for j,v in enumerate(l) if j not in hit]+[q]
                result=visit(moved,blockers+todo[1:],protected|{key(q)},path+[(i,old,q,len(hit))])
                if result:return result
                self.stats['rollback']+=1
                if len(tried)>=2+depth:break
            return None
        out=layout
        for i in np.argsort(-missing*self.hard):
            for _ in range(int(missing[i])):
                if monotonic()>=end:break
                result=visit(out,[(int(i),None)],set(),[])
                if not result:break
                child,path=result
                if len(child)!=len(out)+1 or Board(p,child,use_hash=False).pairs():break
                out=child
                self.stats['chain_success']+=1
                self.stats['moved'].append(dict(target=int(target),depth=len(path),insert=int(i),
                    changes=[dict(piece=int(k),old=before,new=after,blockers=h) for k,before,after,h in path]))
        self.stats['chain_s']+=monotonic()-start
        return out

    def joint(self,layout,target,end,original=None):
        """Choose a compatible set of placements before evicting any blockers."""
        tick=monotonic();p=self.p
        need=np.maximum(target*p.q-counts(p,layout),0)
        if not need.any() or tick>=end:return layout
        choices={}
        beam=[(0.,[],frozenset())]
        # Interleave the displaced inventory with the original deficit.
        demand=need if original is None else np.minimum(need,original)
        pools=[list(np.argsort(-self.hard*a)[0:np.count_nonzero(a)]) for a in (demand,need-demand)]
        ids=[a[k] for k in range(2) for a in pools if k<len(a)]
        for i in np.argsort(-self.hard*need):
            ids.extend([i]*(int(need[i])-ids.count(i)))
        for i in ids:
            if monotonic()>=end:break
            if i not in choices:choices[i]=self.probe(layout,int(i),min(end,monotonic()+.10))
            pool=[]
            for _,fixed,hits in beam:
                for _,q,idx in choices[i][:12]:
                    if monotonic()>=end:break
                    if original is not None and idx:continue
                    if any(p.geom(t).distance(p.geom(q))<1+p.r[t[0]]+p.r[q[0]] for t in fixed):continue
                    blocked=hits.union(idx)
                    cost=sum(self.weights[layout[k][0]] for k in blocked)
                    pool.append((cost,fixed+[q],blocked))
            if not pool:break
            beam=sorted(pool,key=lambda z:z[0])[:5]
        cost,fixed,hits=beam[0]
        if len(fixed)<2 and original is not None:return layout
        if not fixed or len(hits)>=len(layout):return layout
        if len(fixed)>1:self.stats['joint_groups']+=1
        rest=[v for j,v in enumerate(layout) if j not in hits]
        trial=rest+fixed
        # Try rigid relocation of displaced pieces as a group before splitting.
        old=[layout[j] for j in sorted(hits)]
        if old and monotonic()<end:
            board=Board(p,trial)
            origin=np.mean([v[1:3] for v in old],axis=0)
            for angle in (0.,math.pi/2,math.pi):
                if monotonic()>=end:break
                opts=self.probe(trial,old[0][0],min(end,monotonic()+.18*(end-monotonic())))
                if not opts:break
                shift=opts[0][1][1:3]-rotate(np.asarray([old[0][1:3]])-origin,angle)[0]
                group=[(t,*(rotate(np.asarray([[x,y]])-origin,angle)[0]+shift),a+angle) for t,x,y,a in old]
                if all(p.project(q) is not None and np.allclose(p.project(q)[1:3],q[1:3],atol=1e-8,rtol=0)
                       and not board.collisions(-1,q) for q in group):
                    trial+=group
                    break
            if len(trial)<len(layout)+len(fixed) and end-monotonic()>.018:
                relaxed=relax(p,trial+old,min(end,monotonic()+.20),1.01)
                self.stats['relaxed']+=1
                if not Board(p,relaxed,use_hash=False).pairs():trial=relaxed
            if len(trial)<len(layout)+len(fixed) and monotonic()<end:
                plan,angles,beam=self.s.patterns.plan(np.maximum(target*p.q-counts(p,trial),0),
                                 'contact',self.rng,np.zeros(len(p.q)),True)
                trial=self.s.contact.fill(trial,plan,angles,end,True,beam)
        self.stats['joint_s']+=monotonic()-tick
        def quality(l):
            count=counts(p,l)
            return int(min(count//p.q)),-float(np.maximum(target*p.q-count,0)@self.hard)
        if quality(trial)>quality(layout) and not Board(p,trial,use_hash=False).pairs():
            self.stats['joint_selected']+=1
            return trial
        return layout
