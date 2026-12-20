"""Grouped search and global compaction share the same island archive."""
from time import monotonic, process_time
import numpy as np
from nesting.phase15.evolution import Search, retain
from nesting.phase15.target import Target
from nesting.phase15.configuration import Board
from nesting.phase15.lattice import in_sheet

# Absolute deadlines. Only the Phase 15 profile nests repair inside compaction.
WINDOWS = (('grouped',45), ('compact',55), ('grouped',86), ('compact',116))
_ORDER = ('grouped','lns','grouped','lns','chain','repair','grouped','lns','chain','repair')
PROFILES = {
    '15': WINDOWS,
    '14A': tuple(zip(_ORDER,(45,48,85,89,91,93,105,108,111,114))),
    '14B': tuple(zip(_ORDER,(40,44,76,82,86,90,100,104,109,114))),
    '14C': (('grouped',114),),
}


class IslandSearch(Search):
    def run(self,profile='15'):
        schedule=PROFILES[profile]
        self.stats['profile']=profile
        self.queue_compaction=profile=='15'
        self.initialize(min(self.end, self.start + 14))
        self.focus = Target(self)
        for pool in self.islands:
            for m in pool.values():
                self.focus.record(m, self.n+1, 'init')
        stats = self.stats
        stats['init_elapsed'] = monotonic()-self.start
        stats['windows'] = []
        stats['frontier'] = dict(calls=0,sets=0,seconds=0.,chain_calls=0)
        stats['inner'] = {key:dict(calls=0,seconds=0.,sets=0,restored=0,improved=0)
                          for key in ('lns','repair','chain')}
        anchors = [j for j,g in enumerate(self.groups) if g.get('anchor')]
        for mode, stop in schedule:
            deadline = min(self.end, self.start+stop)
            if mode in self.omit:continue
            while self.n < self.p.bound and monotonic() < deadline:
                op = mode
                if mode=='compact' and not self.tails.get(self.n+1):
                    if not self.complete or 'frontier' in self.omit or self.focus.stall%4==3:
                        op='grouped'
                        self.focus.stall+=1
                if op=='grouped' and (not anchors or op in self.omit):break
                k = stats['proposals'] % len(self.islands)
                pool = self.islands[k] or self.complete or self.partial
                if not pool:break
                start, tick, before = monotonic(), process_time(), self.n
                v=stats['operators'].setdefault(op,dict(calls=0,seconds=0.,cpu_s=0.,sets=0,successful=0))
                v['calls'] += 1
                stats['proposals'] += 1
                self.propose(op,k,pool,v,anchors,deadline)
                if stats['proposals']%7==0 and self.islands[k]:
                    leader = max(self.islands[k].values(),key=lambda m:m.fit)
                    if retain(self.islands[(k+1)%len(self.islands)],leader,8):
                        stats['migrations'] += 1
                end=monotonic()
                v['cpu_s'] += process_time()-tick
                v['seconds'] += end-start
                v['sets'] += self.n-before
                windows=stats['windows']
                if not windows or (windows[-1]['op'],windows[-1]['stop'])!=(op,stop):
                    windows.append(dict(op=op,start=start-self.start,stop=stop,calls=0,sets=0))
                windows[-1]['end']=end-self.start
                windows[-1]['calls']+=1
                windows[-1]['sets']+=self.n-before
        stats['best_complete'] = self.n
        stats['grid_members'] = sum(bool(m.grids) for pool in self.islands for m in pool.values())
        stats['populations'] = [len(g) for g in self.islands]
        stats['diversity'] = len(set().union(*self.islands))
        stats['complete_archive'] = len(self.complete)
        stats['partial_archive'] = len(self.partial)

    def rebuild_frontier(self,target,deadline):
        start=monotonic()
        focus=self.focus
        trace=self.stats['frontier']
        trace['calls']+=1
        near=[m for m in focus.archive.values() if
              0<np.maximum(target*self.p.q-m.count,0).sum()<=3]
        if near and 'chain' not in self.omit and focus.stall%4==0:
            m=min(near,key=lambda v:focus.distance(v,target))
            stage='chain'
            trace['chain_calls']+=1
            kept=m.poses
        else:
            parents=sorted(self.complete.values(),key=lambda v:v.fit,reverse=True)
            m=parents[min(int(self.rng.exponential(1.4)),len(parents)-1)]
            stage='lns'
            kept=focus.region(m,np.maximum(target*self.p.q-m.count,0),
                              min(deadline,start+.35),expand=True)
        missing=np.maximum(target*self.p.q-m.count,0)
        before=int(missing.sum())
        child=self.repair(kept,target,'contact',np.zeros(len(self.p.q)),min(deadline,start+1.8),
                          False,stage=stage,original=missing,grids=m.grids,order=m.order)
        elapsed=monotonic()-start
        trace['seconds']+=elapsed
        v=self.stats['inner'][stage]
        v['calls']+=1
        v['seconds']+=elapsed
        if child:
            after=int(np.maximum(target*self.p.q-child.count,0).sum())
            v['improved']+=int(after<before)
            v['restored']+=max(0,before-after)
        if not child or child.fit[0]<target:
            focus.stall+=1
            if stage=='lns':focus.region_level+=1
        return child,stage

    def compact(self,target,deadline):
        if not self.tails.get(target):
            return self.rebuild_frontier(target,deadline)
        m=self.tighten_tail(target,deadline)
        log=self.stats['joint_fit'][-1]
        p,focus=self.p,self.focus
        if m is None:
            candidates=[v for v in focus.archive.values() if v.signature not in focus.failures
                        and 0<np.maximum(target*p.q-v.count,0).sum()<=3]
            if not candidates or monotonic()>=deadline:return None,None
            m=min(candidates,key=lambda v:focus.distance(v,target))
            focus.failures[m.signature]=1
            log['from_archive']=True
        if m.fit[0]>=target:return m,None
        remaining=len(self.tails[target])
        now=monotonic()
        stop=min(deadline,now+min(2.,(deadline-now)/(remaining+1)))
        last=None
        log['rescue']=[]
        missing=np.maximum(target*p.q-m.count,0)
        # Give short chains first refusal on a single blocker, then try a new patch.
        stages=('lns','repair','chain') if missing.sum()>1 else ('chain','lns','repair')
        for stage in stages:
            start=monotonic()
            if start>=stop or m.fit[0]>=target:break
            if stage in self.omit or (stage=='chain' and missing.sum()>3):continue
            until=min(stop,start+(.65 if stage=='chain' else .45 if stage=='lns' else .90))
            kept=m.poses
            if stage=='lns':
                kept=focus.region(m,missing,min(until,start+.18))
            child=self.repair(kept,target,'contact',m.gene.copy(),until,True,
                              structural=stage=='repair',slide=stage=='repair',
                              stage=stage,original=missing)
            prev=int(missing.sum())
            improved=False
            gap=np.maximum(target*p.q-child.count,0) if child else None
            if child and gap.sum()<=prev and focus.distance(child,target)<focus.distance(m,target):
                if in_sheet(p,child.poses) and not Board(p,child.poses,use_hash=False).pairs():
                    m,last=child,stage
                    missing=gap
                    improved=True
            if stage=='lns' and not improved:focus.region_level+=1
            elapsed=monotonic()-start
            v=self.stats['inner'][stage]
            v['calls']+=1
            v['seconds']+=elapsed
            v['improved']+=int(improved)
            v['restored']+=prev-int(missing.sum())
            log['rescue'].append(dict(stage=stage,before=prev,after=int(missing.sum()),
                                      seconds=elapsed,improved=improved))
        if missing.any():
            state=self.groups[2]
            if state.get('target')==target:state['short']=missing.copy()
            focus.stall+=1
        if log.get('from_archive') and not last:return None,None
        return m,last

    def timed_repair(self,op,pool,target,deadline):
        focus=self.focus
        if op in ('chain','repair') and focus.archive:
            def cost(m):
                return focus.distance(m,target)+.65*min(8,focus.failures.get(m.signature,0))
            parents=sorted(focus.archive.values(),key=cost)[:3]
        else:
            if op=='lns' and self.complete:pool=self.complete
            parents=sorted(pool.values(),key=lambda m:m.fit,reverse=True)
        parent=parents[min(int(self.rng.exponential(1.4)),len(parents)-1)]
        missing=np.maximum(0,target*self.p.q-parent.count)
        until=min(deadline,monotonic()+(1.35 if op=='repair' else 1.5))
        kept,gene,kind=parent.poses,parent.gene.copy(),parent.kind
        if op=='lns':
            kept=focus.region(parent,missing,min(until,monotonic()+.35)) or kept
            gene.fill(0.)
            kind='contact'
        child=self.repair(kept,target,kind,gene,until,op!='lns' and self.rng.random()<.23,
                          structural=op=='repair',grids=parent.grids,stage=op,
                          original=missing,order=parent.order)
        if child and child.fit[0]<target:
            best=focus.frontier.get(target,focus.distance(parent,target))
            improved=focus.distance(child,target)<best
            focus.stall=0 if improved else focus.stall+1
            if not improved:
                if op=='lns':focus.region_level+=1
                else:focus.failures[parent.signature]=focus.failures.get(parent.signature,0)+1
        return child

    def propose(self,op,k,pool,record,anchors,deadline):
        target = self.n+1
        finisher=None
        if op=='compact':
            frontier=not self.tails.get(target)
            child,finisher=self.compact(target,deadline)
        elif op!='grouped':
            child=self.timed_repair(op,pool,target,deadline)
        else:
            parents=sorted(pool.values(),key=lambda m:m.fit,reverse=True)
            parent=parents[min(int(self.rng.exponential(1.4)),len(parents)-1)]
            idx=anchors[record['calls']%len(anchors)]
            donor=parent.order or self.groups[(idx+1)%len(self.groups)]['order']
            child=self.grouped(idx,target,min(deadline,monotonic()+2.4),donor)
        if not child:return
        record['successful']+=int(self.admit(child,k,op))
        if self.n>=target:
            if op=='compact' and frontier:self.stats['frontier']['sets']+=self.n-target+1
            if finisher:self.stats['inner'][finisher]['sets']+=self.n-target+1
            self.focus.archive.clear()
            self.focus.failures.clear()
            self.focus.region_level=self.focus.stall=0
        elif child.fit[0]<target:
            self.focus.record(child,target,op)
