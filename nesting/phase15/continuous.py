"""Signed contact forces for all pose variables in joint repair."""
import numpy as np
import math
import shapely as sh
from scipy.optimize import minimize
from time import monotonic
from nesting.phase15.configuration import components
from nesting.phase15.rigid import rotate,W,H

def joint_fit(contact,poses,span,end,log):
    """Compress center spacings, keeping every source vertex rigid."""
    import ctypes as ct
    from scipy.optimize import fmin_l_bfgs_b
    start=monotonic()
    native=contact.dll.contact_energy
    native.argtypes=[ct.c_void_p,ct.c_int,*([ct.c_void_p]*4),ct.c_double,ct.c_double]
    native.restype=ct.c_double
    arr=np.asarray(poses,float)
    ids=np.ascontiguousarray(arr[:,0],np.int32)
    inv=1/np.maximum(1.,contact.p.reach[ids])
    z=arr[:,1:].copy()
    z[:,2]/=inv
    record=dict(width=span,evals=0,seconds=0.,loss=None,steps=[])
    log.append(record)
    best=None
    def objective(x):
        nonlocal best
        if monotonic()>=end:raise TimeoutError
        grad=np.empty_like(x)
        cost=native(contact.obj,len(ids),ids.ctypes.data,inv.ctypes.data,
                    x.ctypes.data,grad.ctypes.data,float(length),1.012)
        record['evals']+=1
        if best is None or cost<record['loss']:
            best=x.copy()
            record['loss']=cost
        return cost,grad
    previous=span
    for length in np.linspace(span,W,max(1,int(np.ceil((span-W)/22)))+1)[1:]:
        z[:,0]*=length/previous
        best=None
        try:
            fmin_l_bfgs_b(objective,z.ravel(),m=12,factr=100.,
                          pgtol=.0003 if length==W else .04,maxiter=1400 if length==W else 55)
        except TimeoutError:
            pass
        if best is None:break
        record['steps'].append((float(length),record['loss']))
        previous=length
        z=best.reshape(-1,3).copy()
        if monotonic()>=end:break
    record['seconds']=monotonic()-start
    # A projected trial still needs exact conflict detection in tighten_tail.
    if best is None or previous>W:return None
    z=best.reshape(-1,3)
    z[:,2]*=inv
    result=[contact.p.project((int(i),*q)) for i,q in zip(ids,z)]
    if any(v is None for v in result):return None
    return result

def torque(arm,force):
    return arm[0]*force[1]-arm[1]*force[0]

def fragment_gap(a,b):
    """Signed distance and support points for convex pieces, including points."""
    ga=sh.Point(a[0]) if len(a)==1 else sh.Polygon(a)
    gb=sh.Point(b[0]) if len(b)==1 else sh.Polygon(b)
    if ga.disjoint(gb):
        x,y=sh.get_coordinates(sh.shortest_line(ga,gb))
        d=np.linalg.norm(x-y)
        if d>1e-12:return d,(x-y)/d,x,y
    if len(a)==len(b)==1:return 0.,np.array([1.,0.]),a[0],b[0]
    edges=np.vstack([np.roll(z,1,axis=0)-z for z in (a,b) if len(z)>1])
    normals=edges[:,::-1]*np.array([1.,-1.])
    lengths=np.linalg.norm(normals,axis=1)
    owner_a=np.arange(len(edges))<(len(a) if len(a)>1 else 0)
    owner_a=owner_a[lengths>0]
    normals=normals[lengths>0]/lengths[lengths>0,None]
    normals=np.vstack([normals,-normals])
    pa=a@normals.T;pb=b@normals.T
    gaps=pa.min(0)-pb.max(0)
    k=int(gaps.argmax())
    f=normals[k]
    x=a[pa[:,k].argmin()];y=b[pb[:,k].argmax()]
    # Differentiate the rotating separating axis at the opposing support point.
    if owner_a[k%len(owner_a)]:x=y+gaps[k]*f
    else:y=x-gaps[k]*f
    return gaps[k],f,x,y

class Energy:
    def __init__(self,p,poses,deadline,margin):
        self.p=p;self.deadline=deadline;self.margin=margin
        self.types=np.array([z[0] for z in poses],int)
        self.size=np.maximum(1.,p.reach[self.types])
        self.initial=np.array([z[1:] for z in poses],float)
        self.initial[:,2]*=self.size
        if not hasattr(p,'parts'):p.parts={}
        self.parts=p.parts
        self.best=self.initial.copy();self.minval=math.inf
    def unpack(self,v):
        return [(int(i),x,y,a/r) for i,(x,y,a),r in zip(self.types,v.reshape(-1,3),self.size)]
    def __call__(self,x):
        if monotonic()>self.deadline:raise TimeoutError
        poses=self.unpack(x)
        grad=np.zeros((len(poses),3));cost=0.
        p=self.p
        shapes=[];world={}
        for k,(i,u,v,a) in enumerate(poses):
            points=p.vertices(poses[k]);radius=p.r[i]
            low=np.minimum(points-radius,0)
            high=np.maximum(points+radius-[W,H],0)
            force=2*(low+high)
            cost+=(low*low+high*high).sum()
            grad[k,:2]=force.sum(0)
            grad[k,2]=((points[:,0]-u)*force[:,1]-(points[:,1]-v)*force[:,0]).sum()
            shapes.append(sh.Point(points[0]) if radius else sh.Polygon(points))
        rad=p.r[self.types]
        ix,jx=sh.STRtree(shapes).query(shapes,predicate='dwithin',distance=self.margin+rad+rad.max())
        for k,h in zip(ix,jx):
            if k>=h:continue
            if monotonic()>=self.deadline:raise TimeoutError
            gap=rad[k]+rad[h]+self.margin
            # Disjoint shapes have an exact nearest-feature gradient without decomposition.
            if shapes[k].disjoint(shapes[h]):
                qa,qb=sh.get_coordinates(sh.shortest_line(shapes[k],shapes[h]))
                delta=qa-qb
                sep=np.linalg.norm(delta)
                if 0<sep<gap:
                    depth=gap-sep
                    force=(-2*depth/sep)*delta
                    cost+=depth*depth
                    grad[k,:2]+=force;grad[h,:2]-=force
                    grad[k,2]+=torque(qa-poses[k][1:3],force)
                    grad[h,2]+=torque(qb-poses[h][1:3],force)
                continue
            for m in [k,h]:
                if m not in world:
                    i,u,v,a=poses[m]
                    if i not in self.parts:self.parts[i]=components(p.local[i])
                    world[m]=[rotate(b,a)+[u,v] for b in self.parts[i]]
            for a in world[k]:
                if monotonic()>=self.deadline:raise TimeoutError
                for b in world[h]:
                    if np.any(a.max(0)+gap<b.min(0)) or np.any(b.max(0)+gap<a.min(0)):continue
                    sep,f,qa,qb=fragment_gap(a,b)
                    if sep>=gap:continue
                    depth=gap-sep
                    force=-2*depth*f
                    cost+=depth*depth
                    grad[k,:2]+=force;grad[h,:2]-=force
                    grad[k,2]+=torque(qa-poses[k][1:3],force)
                    grad[h,2]-=torque(qb-poses[h][1:3],force)
        grad[:,2]/=self.size
        if cost<self.minval:self.best=x.copy();self.minval=float(cost)
        return float(cost),grad.ravel()

def relax(p,poses,until,margin=1.005):
    if not poses or monotonic()>=until:return poses
    engine=Energy(p,poses,until,margin)
    try:
        minimize(engine,engine.initial.ravel(),jac=True,method='L-BFGS-B',
                 options={'gtol':1e-9,'ftol':1e-14,'maxls':16})
    except TimeoutError:pass
    projected=[p.project(v) for v in engine.unpack(engine.best)]
    return poses if any(v is None for v in projected) else projected
