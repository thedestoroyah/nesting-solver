"""Joint lattice engine. Every group is expanded to free poses before admission."""
from time import monotonic
from math import pi,ceil
import numpy as np
from nesting.phase15.configuration import Board
from nesting.phase15.rigid import W,H,rotate

G=1.01

def profile(p,i,a):
    z=rotate(p.local[i],a)
    low=z.min(axis=0)-p.r[i]
    return -low,z.max(axis=0)+p.r[i]-low

def flip(rows):
    return [(i,W-x,H-y,a+pi) for i,x,y,a in rows]

def paired(p,c,i,a,rows,cols,count,height,phase,side=()):
    # Columns slide up to both preceding columns, including adjacent repeats.
    (x0,y0),(w,h)=profile(p,i,a)
    pitch=(height+G)/rows
    if pitch<h+G-1.e-8:return []
    off=(pitch-h-G)*phase
    line=list(side)
    blocks=[]
    for col in range(cols):
        s=col%2
        angle=a+pi*s
        anchor=(h-y0 if s else y0)+max(0.,off if s else -off)
        n=min(rows,count-len(blocks))
        if not n:break
        ys=anchor+pitch*np.arange(n)
        if not side and col>=3 and n==rows:
            x=blocks[(col-2)*rows][1]+period
        else:
            x=max(c.after(line,i,angle,y) for y in ys)
        if col==2:period=x-blocks[0][1]
        part=[(i,float(x),float(y),angle) for y in ys]
        blocks+=part
        line=part+line[:rows]
    return blocks

def in_sheet(p,l):
    return all((v:=p.project(t)) is not None and abs(v[1]-t[1])+abs(v[2]-t[2])<1.e-7 for t in l)

def stack(p,c,i,a,n,alternating):
    col=[]
    for j in range(n):
        ang=a+pi*(j%2)*alternating
        (x,_),(_,h)=profile(p,i,ang)
        y=c.after(col[-1:],i,ang,x,True)
        col.append((i,x,y,ang))
    return col

def coupled(p,c,until,floor,stats):
    """Close two incomplete trains jointly by rotating part of a third inventory.
    Row count, phase, both seams and end capacity all depend on that allocation.
    """
    order=[int(i) for i in np.argsort(-p.area*p.q) if not p.r[i]]
    if len(order)<3:return
    i,j,k=order[:3]
    if p.area[i]<p.area[j]:i,j=j,i
    def along(t):
        return pi/2 if np.ptp(p.local[t][:,1])>np.ptp(p.local[t][:,0]) else 0.
    a,b,d=along(i)+3*pi/2,p.desc[j]['edges'][0],along(k)
    _,(short,long)=profile(p,i,a)
    _,(wk,hk)=profile(p,k,d)
    _,(_,hj)=profile(p,j,b)
    if not (long>short and wk>hk):return
    rmax=int((H+G)/(hj+G))
    mmax=int((H+G)/(hk+G))
    if not rmax or not mmax:return
    mid=stack(p,c,k,d,mmax,False)
    mid_h=mid[-1][2]+hk-mid[0][2]
    top=int((W+G)/(long+G))
    # Enumerate joint count allocations at each seam. A rejection is local only.
    for n in range(p.bound,floor,-1):
        if monotonic()>=until:return
        na,nb,nc=(int(p.q[t])*n for t in (i,j,k))
        if not (na and nb and nc>len(mid)):continue
        m=int(round(na*long/W+(W*H-na*p.area[i])/max(1,W*H)))
        low=max(1,int(na*p.area[i]/(H*(long+G))))
        high=min(top,int((W-(nb*p.area[j]+nc*p.area[k])/H)/(long+G))+1,na)
        for cols in sorted(range(low,high+1),key=lambda r:abs(r-m)):
            rows=ceil(na/cols)
            if rows<2 or cols<2 or rows*short<H*.5:continue
            slack=rows*cols-na
            if slack==0 or slack>=rows:continue
            # Opposite phases turn the unused last column into a shared seam.
            for sign in (-1,1):
                if monotonic()>=until:return
                span=cols*(long+G)
                major=paired(p,c,i,a,cols,rows,rows*cols,span,sign)
                A=[(t,y,H-x,u-pi/2) for z,(t,x,y,u) in enumerate(major)
                   if z%cols!=cols-1 or z//cols<rows-slack]
                if len(A)!=na or not in_sheet(p,A):continue
                edge=max(p.vertices(t)[:,0].max() for t in A)
                cut=max(p.vertices(t)[:,0].max() for t in A[(rows-slack)*cols:])
                for rb in range(rmax,1,-1):
                    pairs,tail=divmod(nb,2*rb)
                    if not pairs or not tail or tail%2:continue
                    if monotonic()>=until:return
                    end_h=H-wk-2*G
                    if end_h+G<(hj+G)*(tail//2):continue
                    if edge+(nb*p.area[j]/H)+wk>W+short:continue
                    B=paired(p,c,j,b,rb,2*pairs,2*pairs*rb,H,1)
                    if not B:continue
                    # Short outer columns make room for transposed copies of k.
                    part=paired(p,c,j,b,tail//2,2,tail,end_h,1,B[-2*rb:])
                    if not part:continue
                    joined=B[:]
                    for t,_,y,u in part:
                        joined.append((t,c.after(joined[-2*rb:],t,u,y),y,u))
                    right=flip(joined)
                    if not in_sheet(p,right):continue
                    lip=min(p.vertices(v)[:,0].min() for v in right[:-tail])
                    if lip-edge<wk:continue
                    for across in range(int((lip-edge-wk-G)/(hk+G)),0,-1):
                        left=nc-len(mid)-across
                        if left<0:continue
                        lanes=int((edge-cut)/(wk+G))
                        if not lanes or ceil(left/lanes)>mmax:continue
                        if monotonic()>=until:return
                        # Fit auxiliary trains by contour contact, not by reserved rectangles.
                        small=[]
                        for h in range(lanes):
                            col=stack(p,c,k,d,left//lanes+int(h<left%lanes),True)
                            if not col:break
                            base=max(c.after(A+small,t,u,y)-x for t,x,y,u in col)
                            small.extend((t,x+base,y,u) for t,x,y,u in col)
                        if len(small)!=left:continue
                        (u,v),_=profile(p,k,d+pi/2)
                        start=edge+wk+G+(lip-edge-wk-across*(hk+G))/2
                        cross=[(k,start+u+h*(hk+G),v,d+pi/2) for h in range(across)]
                        fixed=A+right+small+cross
                        if not in_sheet(p,fixed) or Board(p,fixed,use_hash=False).pairs():continue
                        for shift in np.linspace(0,max(0,H-mid_h),11):
                            if monotonic()>=until:return
                            bridge=[(t,c.after(A+small,t,u,y+shift),y+shift,u) for t,x,y,u in mid]
                            trial=fixed+bridge
                            stats['seam_trials']+=1
                            if not in_sheet(p,bridge) or Board(p,trial,use_hash=False).pairs():continue
                            stats['seams'].append(dict(types=[i,j,k],target=n,counts=[na,nb,nc],
                                rows=rows,cols=cols,phase=sign,pair_rows=rb,tail=tail,across=across,offset=shift))
                            yield trial,n
                            return

def mixed(p,c,types,angles,need,until):
    """Enumerate a unit of two different profiles with independently repeated rows."""
    i,j=map(int,types)
    best=None
    for a in angles[i]:
        (ax,ay),(aw,ah)=profile(p,i,a)
        nr=min(int(need[i]),int((H+G)/(ah+G)))
        if not nr:continue
        for b in angles[j]:
            (bx,by),(bw,bh)=profile(p,j,b)
            ns=min(int(need[j]),int((H+G)/(bh+G)))
            if not ns:continue
            for r,s in {(nr,ns),(nr,max(1,ns-1)),(max(1,nr-1),ns)}:
                if monotonic()>=until:return best
                # Sampling relative phase changes both cross-type supports.
                for phase in (0.,1.,-1.):
                    pa,pb=(H+G)/r,(H+G)/s
                    fa=ay+max(0.,-phase)*(pa-ah-G)
                    fb=by+max(0.,phase)*(pb-bh-G)
                    A=[(i,ax,fa+t*pa,a) for t in range(r)]
                    B=[(j,bx,fb+t*pb,b) for t in range(s)]
                    dx=max(c.after(A,j,b,y) for _,_,y,_ in B)-bx
                    pitch=max(dx+max(c.after(B,i,a,y) for _,_,y,_ in A)-ax,aw+G,bw+G)
                    if max(aw,dx+bw)>W:continue
                    count=min(need[i]//r,need[j]//s,1+int((W-max(aw,dx+bw))/pitch))
                    if count<=0:continue
                    efficiency=(r*p.area[i]+s*p.area[j])*count/(H*((count-1)*pitch+max(aw,dx+bw)))
                    if best and efficiency<=best[0]:continue
                    poses=[(t,x+q*pitch+(dx if t==j else 0),y,u)
                           for q in range(count) for t,x,y,u in A+B]
                    best=(efficiency,poses,(r,s,float(pitch),phase,a,b))
    return best

def motif(p,c,layout,need,angles,rng,until):
    # Replace only the released neighbourhood. Accept a two-type move atomically.
    types=np.argsort(-need*p.area)
    if len(types)<2 or not need[types[1]] or not layout:return layout
    i,j=map(int,types[:2])
    if rng.random()<.5:i,j=j,i
    sample=lambda t:float(rng.choice(angles[t]))
    a,b=sample(i),sample(j)
    (ax,ay),(_,ha)=profile(p,i,a)
    (bx,by),(_,hb)=profile(p,j,b)
    if max(ha,hb)>H:return layout
    # Use real free-space anchors and optimize both members at the seam.
    board=Board(p,layout)
    ys=[ay,H-ha+ay]
    ys.extend(t[2] for t in rng.permutation(np.asarray(layout))[:6])
    best=None
    for y in ys:
        if monotonic()>=until:break
        if not ay<=y<=H-ha+ay:continue
        for shift in (0.,(ha-hb)/2,ha-hb):
            z=y-ay+by+shift
            if not by<=z<=H-hb+by:continue
            dx=c.after([(i,ax,y,a)],j,b,z)-ax
            x=max(c.after(layout,i,a,y),c.after(layout,j,b,z)-dx)
            pair=[(i,x,y,a),(j,x+dx,z,b)]
            if not in_sheet(p,pair):continue
            if best is None or x<best[0]:best=x,pair
    if best is not None and not any(board.collisions(-1,t) for t in best[1]) and not Board(p,best[1]).pairs():
        return list(layout)+best[1]
    return layout

def balanced(p,order,until):
    """Select facing repeats with a joint material budget and a movable seam."""
    from nesting.phase15.patterns import opposed_lattice
    types=[int(i) for i in order if not p.r[i]][:2]
    if not types:return [],0
    groups=[]
    material=cost=0.
    for i in types:
        if monotonic()>=until:return [],0
        part,density=opposed_lattice(p,i,int(p.bound*p.q[i]),until)
        if not part or density<=0:return [],0
        groups.append(part)
        material+=p.area[i]*p.q[i]
        cost+=p.area[i]*p.q[i]/density
    # A capacity estimate guides the common demand of both profiles, never the bound.
    fill_cost=cost+(p.unit-material)/.8
    goal=min(p.bound,max(1,round(W*H/fill_cost)),*(len(part)//p.q[i] for i,part in zip(types,groups)))
    if len(types)==1:return groups[0][:goal*p.q[types[0]]],int(goal)
    i,j=types
    left,right=groups
    for n in range(int(goal),0,-1):
        if monotonic()>=until:break
        a=left[:n*p.q[i]]
        b=flip(right[:n*p.q[j]])
        both=a+b
        if in_sheet(p,both) and not Board(p,both,use_hash=False).pairs():
            return both,n
    return [],0
