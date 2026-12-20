"""Shape-conditioned preferences for a single, quantity-constrained placement operator."""
import math
import numpy as np
from nesting.phase15.rigid import H

def orientations(d):
    if not d:return [0.]
    angles=[]
    for a in (d['angle'],0.,d['edges'][0],d['principal'],*d['edges']):
        if all(abs(math.remainder(a-b,math.pi/2))>.012 for b in angles):
            angles.append(a)
        if len(angles)>=4:break
    poses=[]
    for a in angles:
        for k in range(4):
            t=a+k*math.pi/2
            if all(abs(math.remainder(t-b,d['period']))>1e-7 for b in poses):poses.append(t)
    return poses

def fitting(p,i):
    """Góc (bước 0,25°) đặt vừa tấm cho mảnh không vừa ở mọi góc thường, ưu tiên khung bao nhỏ; rỗng nếu không có."""
    found=[]
    for a in np.arange(0.,math.pi,math.pi/720):
        lo,hi=p.limits(i,a)
        if np.all(lo<=hi):found.append((float(np.prod([6000.,H]-(hi-lo))),float(a)))
    found.sort()
    if not found:return []
    first=found[0][1]
    other=next((a for _,a in found if abs(math.remainder(a-first,math.pi))>.08),None)
    return [a+k*math.pi for a in (first,other) if a is not None for k in range(2)]

class Patterns:
    def __init__(self,p):
        self.p=p
        self.scale=np.sqrt(p.area)
        self.concavity=np.array([d['concavity'] if d else 0 for d in p.desc])
        self.angles=[orientations(d) for d in p.desc]
        self.contact_angles=[]
        for d,v in zip(p.desc,p.local):
            if not d:
                self.contact_angles.append([0.])
                continue
            edges=np.roll(v,-1,axis=0)-v
            xx,xy,_,yy=(edges.T@edges).ravel()
            axis=-.5*math.atan2(2*xy,xx-yy)
            bases=[]
            for a in (0.,d['edges'][0],axis):
                if all(abs(math.remainder(a-b,math.pi/2))>.006 for b in bases):bases.append(a)
            self.contact_angles.append([a+k*math.pi/2 for a in bases for k in range(4)])
        # Mảnh dài hơn khổ chỉ đặt chéo được (vd. 6100 × 10 mm): thiếu các góc này thì cả đề ra 0 bộ.
        for i,d in enumerate(p.desc):
            if d and all(p.project((i,0.,0.,a)) is None for a in self.angles[i]+self.contact_angles[i]):
                extra=fitting(p,i)
                if extra:self.angles[i]=extra;self.contact_angles[i]=list(extra)
        self.length=np.array([d['long'] if d else 2*r for d,r in zip(p.desc,p.r)])
        self.thin=self.length/self.scale
        self.hard=np.log(p.area)+.8*self.concavity+.08*np.log(self.thin)
        self.modes=[]
        for i,angles in enumerate(self.contact_angles):
            period=p.desc[i]['period'] if p.desc[i] else 2*math.pi
            modes={}
            for opts in (angles[:4],self.angles[i][:4],angles[:8],angles[:4:2],angles[1:4:2]):
                unique={}
                for a in opts:
                    unique.setdefault(round((a/period)%1,10)%1,a)
                if unique:modes.setdefault(tuple(sorted(unique)),list(unique.values()))
            self.modes.append(list(modes.values()))
    def blocks(self,need,order,weight=1.):
        rows=[];angles=[]
        for i,mode in order:
            if need[i]==0:continue
            a=self.modes[i][mode]
            rows.extend([(i,len(a),self.scale[i],weight,-1.,0.,0.,0.,0.)]*int(need[i]))
            angles.extend([a+[0.]*(8-len(a))]*int(need[i]))
        return rows,angles
    def plan(self,need,kind,rng,bias,flex=False,course=False):
        p=self.p
        ids=np.repeat(np.arange(len(need)),need)
        if not len(ids):return [],[],1
        seq=np.arange(len(ids))-np.repeat(np.cumsum(need)-need,need)
        ratio=(seq+.5)/need[ids]
        key=(self.hard+bias)[ids]-.46*ratio
        lane=np.full(len(ids),-1.)
        cost=np.zeros(len(ids))
        step=np.zeros(len(ids))
        alignment=np.zeros(len(ids))
        preferred=np.zeros(len(ids))
        weight=rng.uniform(.72,1.95)
        beam=1
        if course:
            rank=np.argsort(-(p.area*need*(1+self.concavity)*np.exp(bias)))
            lead=rank[0]
            batch=int(rng.choice([1,p.q[lead],2*p.q[lead]]))
            for slot,i in enumerate(rank[:3]):
                pick=ids==i
                key[pick]=1e6-3*((seq[pick]*p.q[lead])//(batch*p.q[i]))-slot
            weight=rng.uniform(.22,1.12)
        elif kind=='adaptive':
            # Change the probe per inventory, not via independent shelf passes.
            small=self.scale[ids]<np.median(self.scale[ids])
            curved=self.concavity[ids]>np.mean(self.concavity)
            key+=self.concavity[ids]-.25*ratio*curved
            lane=np.where(small,H*np.floor(3*ratio)/3,np.where(seq%2,H,0.))
            cost=np.where(small,.015,.035)
            beam=3 if len(ids)<len(p.q)*3 else 2 if curved.any() else 1
        elif kind=='lattice':
            step[:]=np.maximum(1,np.rint(600/np.maximum(1,np.rint(H/(self.scale[ids]+1)))))
            lane[:]=((seq*step+(seq//np.maximum(1,np.rint(600/step))%2)*step*.5)%600)*(H/600)
            cost[:]=.07
        order=np.argsort(-key,kind='stable')
        angles=[a.copy() for a in self.contact_angles] if course else [a[:8] if flex else a[:4] for a in self.angles]
        if kind=='lattice':
            for i in range(len(angles)):
                if not p.r[i]:angles[i]=[k*math.pi/2 for k in range(4)]+(angles[i][:4] if flex else [])
        if flex:
            for i,options in enumerate(angles):
                if p.r[i]:continue
                d=float(rng.choice([.045,-.045,.10,-.10]))
                options.extend(options[0]+d+k*math.pi/2 for k in range(4))
        grid=np.zeros((len(need),max(map(len,angles))))
        for i,a in enumerate(angles):grid[i,:len(a)]=a
        plan=np.column_stack((ids,np.array(list(map(len,angles)))[ids],self.scale[ids],
                         np.full(len(ids),weight),lane,cost,preferred,alignment,step))
        return plan[order],grid[ids[order]],beam

def contact_pitch(vertices,dy,clearance=1.04):
    """Directional NFP for a polygon facing its half-turn at vertical offset dy.

    The Minkowski sum uses P+P. For either extreme on a horizontal slice,
    a supporting edge endpoint of at least one operand suffices.
    """
    v=vertices
    a=v[:,None,1]+v[None,:,1]
    b=v[:,None,0]+v[None,:,0]
    lo=np.roll(a,-1,axis=1);hi=np.roll(b,-1,axis=1)
    rising=a<lo
    low=np.minimum(a,lo);high=np.maximum(a,lo)
    u=np.where(rising,b,hi);w=np.where(rising,hi,b)
    slope=(w-u)/np.maximum(1e-12,high-low)
    result=[]
    for offset in dy:
        active=(low<=offset+clearance)&(high>=offset-clearance)
        # Extrema over the full square clearance neighbourhood, including horizontal edges.
        begin=u+slope*np.maximum(0.,offset-clearance-low)
        end=w-slope*np.maximum(0.,high-offset-clearance)
        result.append((np.maximum(begin,end)[active].max()+clearance,
                       -np.minimum(begin,end)[active].min()+clearance))
    return np.asarray(result)

def opposed_lattice(p,i,copies,until):
    from time import monotonic
    from nesting.phase15.rigid import rotate,W
    if p.r[i] or copies<2:return [],0.
    d=p.desc[i]
    opts=[]
    for a in [d['edges'][0],0.,d['angle'],d['principal'],*d['edges'][1:4]]:
        if not any(abs(math.remainder(a-b,math.pi/2))<.002 for b in opts):opts.append(a)
    winner=[];score=0.
    for base in opts:
        for theta in [base,base+math.pi/2]:
            if monotonic()>=until:return winner,score
            pts=rotate(p.local[i],theta)
            ymin,ymax=pts[:,1].min(),pts[:,1].max()
            xmin,xmax=pts[:,0].min(),pts[:,0].max()
            h=ymax-ymin
            rows=min(copies,int((H+1.04)//(h+1.04)))
            if rows<1:continue
            slack=(H+1.04)/rows-h-1.04
            dd=np.linspace(-min(h*.48,slack),min(h*.48,slack),9)
            sep=contact_pitch(pts,dd+ymin+ymax)
            pitch=np.maximum(sep.sum(1),xmax-xmin+1.04)
            k=int(np.argmin(pitch))
            rho=2*p.area[i]*rows/(H*pitch[k])
            if rho<=score:continue
            block=[]
            for c in range(math.ceil(copies/rows)):
                flip=c%2;dx=(c//2)*pitch[k]+flip*sep[k,0]
                x=-xmin+dx
                if x+(xmax if not flip else -xmin)>W:break
                for j in range(rows):
                    y=j*((H+1.04)/rows)+max(0.,dd[k] if flip else -dd[k])
                    block.append((int(i),x,y+(ymax if flip else -ymin),theta+flip*math.pi))
                    if len(block)==copies:break
            if block and all(x+(-xmax if flip_angle!=theta else xmin)>=-1e-8 for _,x,_,flip_angle in block):
                winner=block;score=rho
    return winner,score

