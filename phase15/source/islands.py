"""Grouped search and global compaction share the same island archive."""
from time import monotonic, process_time
import numpy as np
from evolution import Search, retain
from target import Target
from configuration import Board
from lattice import in_sheet

# Absolute times from process start. No separate repair windows.
WINDOWS = (('grouped',45), ('compact',55), ('grouped',86), ('compact',116))


class IslandSearch(Search):
    def run(self):
        self.initialize(min(self.end, self.start + 14))
        self.focus = Target(self)
        for pool in self.islands:
            for m in pool.values():
                self.focus.record(m, self.n+1, 'init')
        stats = self.stats
        stats['init_elapsed'] = monotonic()-self.start
        stats['windows'] = []
        stats['inner'] = {key:dict(calls=0,seconds=0.,sets=0,restored=0,improved=0)
                          for key in ('lns','repair','chain')}
        anchors = [j for j,g in enumerate(self.groups) if g.get('anchor')]
        for mode, stop in WINDOWS:
            deadline = min(self.end, self.start+stop)
            if mode in self.omit:continue
            while self.n < self.p.bound and monotonic() < deadline:
                # Refill the queue only while there is no full inventory to compress.
                op = mode if self.tails.get(self.n+1) else 'grouped'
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

    def compact(self,target,deadline):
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

    def propose(self,op,k,pool,record,anchors,deadline):
        target = self.n+1
        finisher=None
        if op=='compact':
            child,finisher=self.compact(target,deadline)
        else:
            parents=sorted(pool.values(),key=lambda m:m.fit,reverse=True)
            parent=parents[min(int(self.rng.exponential(1.4)),len(parents)-1)]
            idx=anchors[record['calls']%len(anchors)]
            donor=parent.order or self.groups[(idx+1)%len(self.groups)]['order']
            child=self.grouped(idx,target,min(deadline,monotonic()+2.4),donor)
        if not child:return
        record['successful']+=int(self.admit(child,k,op))
        if self.n>=target:
            if finisher:self.stats['inner'][finisher]['sets']+=self.n-target+1
            self.focus.archive.clear()
            self.focus.failures.clear()
            self.focus.region_level=self.focus.stall=0
        elif child.fit[0]<target:
            self.focus.record(child,target,op)
