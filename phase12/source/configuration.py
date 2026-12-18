"""Configuration-space obstacles for continuous contact placement and separation."""
from time import monotonic
from collections import defaultdict,OrderedDict
import math
import numpy as np
import shapely as sh
from rigid import W,H,rotate

def obstacle(a,b):
    """Boundary convolution in the fixed piece's frame. Circles contribute their radii later."""
    if len(b)==1:return sh.Point(a[0]) if len(a)==1 else sh.Polygon(a)
    if len(a)==1:return sh.Polygon(b)
    def ccw(v):return v if sh.is_ccw(sh.LinearRing(v)) else v[::-1]
    def cross(u,v):return u[...,0]*v[...,1]-u[...,1]*v[...,0]
    def traces(u,v):
        edge=np.roll(u,-1,0)-u
        left=v-np.roll(v,1,0);right=np.roll(v,-1,0)-v
        i,j=np.nonzero((cross(left,right)>0)&(cross(left,edge[:,None])>=-1e-8)&
                       (cross(edge[:,None],right)>=-1e-8))
        return np.stack([u[i]+v[j],u[(i+1)%len(u)]+v[j]],axis=1)
    a,b=ccw(a),ccw(b)
    traces_ab=np.concatenate([traces(a,b),traces(b,a)])
    network=sh.union_all(sh.linestrings(traces_ab),grid_size=1e-7)
    faces=sh.get_parts(sh.polygonize([network]))
    at=sh.get_coordinates(sh.point_on_surface(faces))
    fixed=sh.Polygon(a)
    sh.prepare(fixed)
    occupied=sh.intersects(fixed,sh.polygons(at[:,None,:]-b))
    result=sh.union_all(faces[occupied])
    if result.is_empty or not result.is_valid:
        return sh.convex_hull(sh.multipoints((a[:,None]+b).reshape(-1,2)))
    return result

class FreeRegion:
    """Incremental feasible translations. The original shapes decide acceptance."""
    def __init__(self,p,stats):
        self.p=p;self.cache=OrderedDict();self.free=OrderedDict()
        self.stats=stats['free_region']=dict(calls=0,hits=0,builds=0,skipped=0,placed=0,seconds=0.,errors=0)
    def forbidden(self,fixed,j,theta):
        i,x,y,a=fixed;p=self.p
        period=p.desc[j]['period'] if p.desc[j] else 2*math.pi
        delta=(theta-a)%period if not p.r[j] else 0.
        key=(i,j,round(delta,11))
        if key not in self.cache:
            region=obstacle(p.local[i],-rotate(p.local[j],delta))
            gap=(1.0001+p.r[i]+p.r[j])/math.cos(math.pi/64)
            self.cache[key]=sh.buffer(region,gap,quad_segs=16)
            self.stats['builds']+=1
            if len(self.cache)>512:self.cache.popitem(last=False)
        else:
            self.cache.move_to_end(key)
            self.stats['hits']+=1
        return sh.transform(self.cache[key],lambda points:rotate(points,a)+[x,y])
    def insert(self,layout,need,patterns,end):
        start=monotonic();p=self.p;out=list(layout)
        self.stats['calls']+=1
        try:
            board=Board(p,out)
            for i in np.argsort(-p.area*need):
                i=int(i)
                for _ in range(int(need[i])):
                    best=None
                    for a in dict.fromkeys(patterns.modes[i][0]+patterns.angles[i][:4]):
                        if monotonic()>=end:return out
                        lo,hi=p.limits(i,a)
                        if np.any(lo>hi):continue
                        key=(i,a)
                        old,free=self.free.pop(key,((),None))
                        if free is None or tuple(out[:len(old)])!=old:
                            old=();free=sh.box(*(lo-1e-8),*(hi+1e-8))
                        self.stats['skipped']+=len(old)
                        batch=[]
                        for h in range(len(old),len(out)):
                            if monotonic()>=end:return out
                            batch.append(self.forbidden(out[h],i,a))
                            if len(batch)==32 or h==len(out)-1:
                                free=sh.difference(free,sh.union_all(batch))
                                batch.clear()
                                if free.is_empty:break
                        self.free[key]=tuple(out),free
                        if len(self.free)>32:self.free.popitem(last=False)
                        xy=sh.get_coordinates(free)
                        for u in np.lexsort((xy[:,1],xy[:,0])):
                            if monotonic()>=end:return out
                            q=(i,*np.clip(xy[u],lo,hi),a)
                            if not board.collisions(-1,q):
                                score=(q[1]+W-hi[0],q[2]-lo[1])
                                if best is None or score<best[0]:best=score,q
                                break
                    if best is None:break
                    board.put(len(out),best[1]);out.append(best[1])
                    self.stats['placed']+=1
        except sh.GEOSException:
            self.stats['errors']+=1
        finally:self.stats['seconds']+=monotonic()-start
        return out

def components(v):
    if len(v)==1:return [v]
    g=sh.Polygon(v)
    if g.equals(g.convex_hull):return [v]
    # Merge adjacent triangles while convexity holds, to reduce Minkowski products.
    blocks=list(sh.get_parts(sh.constrained_delaunay_triangles(g)))
    if len(blocks)<50:
        for i in range(len(blocks)):
            if blocks[i] is None:continue
            for j in range(i+1,len(blocks)):
                if blocks[j] is None or not blocks[i].touches(blocks[j]):continue
                hull=sh.convex_hull(sh.union(blocks[i],blocks[j]))
                if hull.area-blocks[i].area-blocks[j].area<1e-8:
                    blocks[i]=hull;blocks[j]=None
    return [np.asarray(b.exterior.coords)[:-1] for b in blocks if b is not None]

def nfp_section(p,anchor,q,axis):
    """Candidates on an axis through q from the edge/vertex offset curves of A-B."""
    # The outside extrema are true contacts. Interior branches may be hidden
    # by another edge, so the caller checks the entire original geometry.
    a=p.vertices(anchor)[:,[axis,1-axis]]
    b=-p.vertices(q)[:,[axis,1-axis]]
    r=1.0001+p.r[anchor[0]]+p.r[q[0]]
    delta=a[:,None,:]+b[None,:,:]
    x,y=delta.reshape(-1,2).T
    valid=np.abs(y)<=r
    cap=np.sqrt(np.maximum(0.,r*r-y[valid]**2))
    ends=[x[valid]-cap,x[valid]+cap]
    for edges,points in ((a,b),(b,a)):
        v=np.roll(edges,-1,axis=0)-edges
        mask=np.abs(v[:,1])>1e-12
        if not mask.any():continue
        dx,dy=v[mask].T
        step=r/np.hypot(dx,dy)
        for sign in (-1.,1.):
            offset=edges[mask]+sign*np.column_stack((-dy*step,dx*step))
            t=-(offset[:,None,1]+points[None,:,1])/dy[:,None]
            i,j=np.nonzero((t>=0)&(t<=1))
            ends.append(offset[i,0]+points[j,0]+dx[i]*t[i,j])
    return np.unique(np.concatenate(ends))

class Board:
    def __init__(self,pieces,initial=(),use_hash=True):
        self.p=pieces;self.pose={};self.objects={};self.bins=defaultdict(set)
        self.hashed=use_hash
        self.pitch=max(30.,float(np.median(pieces.reach)))
        for k,v in enumerate(initial):self.put(k,v)
    def bins_for(self,pose):
        i,x,y,a=pose;r=self.p.r[i]+.51
        if self.p.r[i]:x0=x1=x;y0=y1=y
        else:x0,y0,x1,y1=self.p.geom(pose).bounds
        for u in range(math.floor((x0-r)/self.pitch),math.floor((x1+r)/self.pitch)+1):
            for v in range(math.floor((y0-r)/self.pitch),math.floor((y1+r)/self.pitch)+1):
                yield u,v
    def put(self,k,pose):
        if k in self.pose:
            if self.hashed:
                for b in self.bins_for(self.pose[k]):self.bins[b].discard(k)
            del self.objects[k],self.pose[k]
        if pose is not None:
            self.pose[k]=pose;self.objects[k]=self.p.geom(pose)
            if self.hashed:
                for b in self.bins_for(pose):self.bins[b].add(k)
    def collisions(self,k,pose):
        tick=monotonic()
        self.p.checks+=1
        try:return self._collisions(k,pose)
        finally:self.p.collision_s+=monotonic()-tick
    def _collisions(self,k,pose):
        candidates=set().union(*(self.bins.get(b,()) for b in self.bins_for(pose))) if self.hashed else set(self.pose)
        candidates.discard(k)
        if not candidates:return []
        idx=list(candidates)
        probe=self.p.geom(pose)
        x,y,u,v=probe.bounds
        def near(h):
            a,b,c,d=self.objects[h].bounds
            return max(x-c,y-d,a-u,b-v)<1+self.p.r[pose[0]]+self.p.r[self.pose[h][0]]
        if len(idx)>8:idx=[h for h in idx if near(h)]
        ds=sh.distance(probe,[self.objects[h] for h in idx])
        return [h for h,d in zip(idx,ds) if d<1.+self.p.r[pose[0]]+self.p.r[self.pose[h][0]]-1e-8]
    def pairs(self,tree=True):
        if not tree:return [(i,j) for i,v in self.pose.items() for j in self.collisions(i,v) if i<j]
        keys=list(self.pose)
        if not keys:return []
        shapes=np.array([self.objects[k] for k in keys])
        radii=np.array([self.p.r[self.pose[k][0]] for k in keys])
        u,v=sh.STRtree(shapes).query(shapes,predicate='dwithin',distance=1.+radii+radii.max())
        hit=(u<v)&(sh.distance(shapes[u],shapes[v])<1.+radii[u]+radii[v]-1e-8)
        return [(keys[i],keys[j]) for i,j in zip(u[hit],v[hit])]



class Contact:
    """Cache rotated contact sections across all islands of one job."""
    def __init__(self,p):
        import ctypes as ct
        from pathlib import Path
        self.p=p
        dll=ct.CDLL(str(Path(__file__).with_name('contact.so')))
        self.dll=dll
        ptr=ct.c_void_p
        I=ct.c_int
        dll.create.argtypes=[I,ptr,ptr,ptr];dll.create.restype=ptr
        dll.release.argtypes=[ptr];dll.release.restype=None
        dll.obstacles.argtypes=[ptr,I,ptr,ptr,I,ct.c_double,I,ct.c_double,ptr]
        dll.obstacles.restype=I
        dll.after.argtypes=[ptr,I,ptr,ptr,I];dll.after.restype=ct.c_double
        dll.extend.argtypes=[ptr,I,ptr,I,ptr,ptr,I,ct.c_double,I,I,ptr,ct.c_double,I,I]
        dll.squeeze.argtypes=[ptr,I,ptr,ct.c_double,ptr]
        lens=np.array([len(v) for v in p.local],np.int32)
        points=np.ascontiguousarray(np.vstack(p.local),np.float64)
        self.obj=dll.create(len(lens),lens.ctypes.data,p.r.ctypes.data,points.ctypes.data)
        self.seconds=0.;self.attempts=0
    def sweep(self,poses,weights,i,angle,stride,until):
        states=np.ascontiguousarray(poses,dtype=float)
        costs=np.ascontiguousarray(weights,dtype=float)
        assert len(states)==len(costs) and stride>=1
        result=np.empty((601,3))
        n=self.dll.obstacles(self.obj,len(states),states.ctypes.data,costs.ctypes.data,
                             i,angle,stride,until,result.ctypes.data)
        return result[:n]
    def close(self):
        if self.obj:self.dll.release(self.obj);self.obj=None
    def after(self,fixed,i,a,transverse,vertical=False):
        u=np.ascontiguousarray(fixed,dtype=np.float64)
        v=np.array([i,transverse,transverse,a],float)
        return self.dll.after(self.obj,len(u),u.ctypes.data,v.ctypes.data,int(vertical))
    def squeeze(self,layout,end):
        poses=np.array(layout,dtype=np.float64,order='C')
        lengths=np.zeros(2)
        step=self.dll.squeeze(self.obj,len(layout),poses.ctypes.data,end,lengths.ctypes.data)
        if not step:return None,0,lengths
        candidate=[(int(i),x,y,a) for i,x,y,a in poses]
        if Board(self.p,candidate,use_hash=False).pairs():return None,0,lengths
        return candidate,step,lengths
    def fill(self,parent,plan,rotations,end,pockets=True,beam=1,limit=W,prev=-1,save=-1):
        if not len(plan) or monotonic()>=end:return list(parent)
        tick=monotonic()
        plan=np.ascontiguousarray(plan,dtype=np.float64)
        angles=np.ascontiguousarray(rotations,dtype=np.float64)
        failed=np.zeros(len(self.p.q),np.int32)
        m=len(parent)
        poses=np.empty((m+len(plan),4))
        if m:poses[:m]=parent
        n=self.dll.extend(self.obj,m,poses.ctypes.data,len(plan),plan.ctypes.data,angles.ctypes.data,
                          angles.shape[1],end,int(pockets),beam,failed.ctypes.data,limit,prev,save)
        self.seconds+=monotonic()-tick;self.attempts+=len(plan)
        return list(parent)+[(int(i),x,y,a) for i,x,y,a in poses[m:n]]

