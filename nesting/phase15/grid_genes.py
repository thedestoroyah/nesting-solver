"""Heritable placement grids. A missing cell is a vacancy, never an implicit copy."""
from dataclasses import dataclass,replace
from math import pi, remainder
import numpy as np
from nesting.phase15.configuration import Board
from nesting.phase15.lattice import in_sheet

@dataclass(frozen=True)
class Grid:
    piece:int
    origin:tuple
    angle:float
    rows:int
    cols:int
    pitch_x:float
    pitch_y:float
    offset_x:float
    offset_y:float
    turn:float
    active:tuple

    def pose(self,k):
        col,row=divmod(k,self.rows)
        odd=col%2
        return (self.piece,self.origin[0]+col*self.pitch_x+odd*self.offset_x,
                self.origin[1]+row*self.pitch_y+odd*self.offset_y,self.angle+odd*self.turn)

    def traits(self):
        return (self.piece,self.rows,self.cols,self.pitch_x,self.pitch_y,self.offset_x,self.offset_y,self.turn)

def key(q):
    return (q[0],round(float(q[1]),6),round(float(q[2]),6),
            round(remainder(float(q[3]),2*pi)% (2*pi),7) % round(2*pi,7))

def encode_grids(poses):
    # Run once on generated repeats. Descendants use inherited parameters and vacancies.
    by_type={}
    for v in poses:by_type.setdefault(v[0],[]).append(v)
    grids=[]
    for i,seq in by_type.items():
        columns=[]
        for v in seq:
            if not columns or abs(v[1]-columns[-1][0][1])>1e-7 or abs(v[3]-columns[-1][0][3])>1e-7:
                columns.append([])
            columns[-1].append(v)
        z=0
        while z+1<len(columns):
            first,second=columns[z:z+2]
            if len(first)<2 or len(second)<2:
                z+=1
                continue
            _,x,y,a=first[0]
            _,sx,sy,b=second[0]
            py=first[1][2]-y
            px=(columns[z+2][0][1]-x)/2 if z+2<len(columns) else sx-x
            if abs(px)<1.e-7 or abs(py)<1.e-7:
                z+=1
                continue
            grid=Grid(int(i),(x,y),a,len(first),0,px,py,sx-x-px,sy-y,b-a,())
            slots=[]
            n=0
            for col in columns[z:]:
                ids=[n*grid.rows+r for r in range(len(col))]
                if len(col)>grid.rows or any(key(grid.pose(k))!=key(v) for k,v in zip(ids,col)):break
                slots.extend(ids)
                n+=1
            if n>=2:
                grids.append(replace(grid,cols=n,active=tuple(slots)))
            z+=max(1,n)
    return tuple(grids)

def surviving(grids,poses):
    if not grids:return ()
    placed={key(q) for q in poses}
    result=[]
    for g in grids:
        live=tuple(k for k in g.active if key(g.pose(k)) in placed)
        if len(live)<2:continue
        result.append(g if live==g.active else replace(g,active=live))
        placed.difference_update(key(g.pose(k)) for k in live)
    return tuple(result)

def variants(g,rng):
    # Preserve the occupied span when changing row count. Mutation can also
    # open a vacancy without stretching any physical piece.
    new_rows=g.rows+int(rng.choice([-1,1]))
    if new_rows>1:
        yield replace(g,rows=new_rows,pitch_y=g.pitch_y*(g.rows-1)/(new_rows-1))
    yield replace(g,cols=g.cols+1)
    if g.cols>1:yield replace(g,cols=g.cols-1)
    yield replace(g,offset_y=g.offset_y+rng.uniform(-.09,.09)*g.pitch_y)
    yield replace(g,pitch_x=g.pitch_x*rng.uniform(.975,1.025))
    yield replace(g,pitch_y=g.pitch_y*rng.uniform(.99,1.01))
    yield replace(g,offset_x=g.offset_x+rng.uniform(-.05,.05)*g.pitch_x)

def install(p,parent,old,new,target):
    # Remove one old structure. Keep all other poses unless they actually conflict.
    remove={key(old.pose(k)) for k in old.active} if old else set()
    rest=[v for v in parent.poses if key(v) not in remove]
    if not rest:return None
    indices=[];patch=[]
    max_copies=int(target*p.q[new.piece])
    for k in new.active:
        v=new.pose(k)
        if in_sheet(p,[v]):
            indices.append(k);patch.append(v)
        if len(patch)==max_copies:break
    if len(patch)<2:return None
    length=len(patch)
    eject=set()
    for i,j in Board(p,patch+rest,use_hash=False).pairs():
        if j<length:return None
        if i<length:eject.add(j-length)
    spare=max_copies-length
    kept=[]
    for j,v in enumerate(rest):
        if j in eject:continue
        if v[0]==new.piece:
            if spare<=0:continue
            spare-=1
        kept.append(v)
    if not kept:return None
    reborn=replace(new,active=tuple(indices))
    if old and {key(v) for v in patch}==remove:return None
    carried=(reborn,)+tuple(g for g in parent.grids if g is not old)
    return kept+patch,carried,reborn

def inherit(p,parent,donor,target,rng):
    # Pass an entire repeat between layouts, or recombine row and column parameters.
    source=donor if donor is not None else parent
    if not source.grids:return None
    g=source.grids[int(rng.integers(len(source.grids)))]
    if donor is None:
        options=list(variants(g,rng))
        rng.shuffle(options)
        for candidate in options[:3]:
            new=replace(candidate,active=tuple(range(candidate.cols*candidate.rows)))
            if candidate.cols>g.cols and len(g.active)>=target*p.q[g.piece]:continue
            yield_move=install(p,parent,g,new,target)
            if yield_move:return (*yield_move,g)
    else:
        host=next((x for x in parent.grids if x.piece==g.piece),None)
        if host and host.traits()!=g.traits():
            cross=replace(host,rows=g.rows,pitch_y=g.pitch_y,offset_y=g.offset_y,
                          active=tuple(range(g.rows*host.cols)))
            move=install(p,parent,host,cross,target)
            if move:return (*move,g)
        move=install(p,parent,host,g,target)
        if move:return (*move,g)
    return None
