"""Numerically robust rigid contact refinement, independent of the website."""
from time import monotonic
import math
import numpy as np
import shapely as sh
from nesting.phase15.rigid import W,H

def parallel_neighbors(p,layout):
    edges=[];owner=[]
    for j,z in enumerate(layout):
        if p.r[z[0]]:continue
        v=p.vertices(z)
        for a,b in zip(v,np.roll(v,-1,axis=0)):
            if min(abs(a-b))>1e-8:
                edges.append((a,b));owner.append(j)
    if not edges:return []
    edges=np.array(edges);owner=np.array(owner)
    segments=sh.linestrings(edges)
    i,j=sh.STRtree(segments).query(segments)
    keep=(owner[i]<owner[j])
    i,j=i[keep],j[keep]
    vec=edges[:,1]-edges[:,0]
    vec/=np.linalg.norm(vec,axis=1)[:,None]
    parallel=np.abs(vec[i,0]*vec[j,1]-vec[i,1]*vec[j,0])<1e-9
    return sorted(set(zip(owner[i[parallel]],owner[j[parallel]])))

def stabilize(p,poses,until):
    result=list(poses)
    pairs=parallel_neighbors(p,result)
    if not pairs:return result
    # The rotation radius is limited by measured slack to every neighbour.
    g=np.array([p.geom(v) for v in result])
    r=p.r[[v[0] for v in result]]
    adjusted=set()
    tree=sh.STRtree(g)
    # A rotation by t moves a point by at most t*reach, projection can double it.
    padding=2*math.pi/90*p.reach.max()+2*r.max()+2
    for left,right in pairs:
        if left in adjusted and right in adjusted:continue
        if monotonic()>=until:break
        best=None
        for k in (left,right):
            if k in adjusted:continue
            i,x,y,a=result[k]
            x0,y0,x1,y1=g[k].bounds
            ids=tree.query(sh.box(x0-padding,y0-padding,x1+padding,y1+padding))
            ids=ids[ids!=k]
            distances=sh.distance(g[k],g[ids])-r[ids]-r[k]
            near=distances.min(initial=padding)
            if near<=1.+1e-8:continue
            reach=p.reach[i]
            # A rotation and its sheet projection together move every point by at most twice the arc.
            turn=min(math.pi/90,(near-1.)/(3*reach))/(1.+(k+1)/(len(result)+1))
            for angle in (a+turn,a-turn):
                v=p.project((i,x,y,angle))
                if v is None:continue
                shape=p.geom(v)
                gaps=sh.distance(shape,g[ids])-r[ids]-r[k]
                nearest=gaps.min(initial=padding)
                if nearest<=1.:continue
                quality=(min(2.,nearest),turn)
                if best is None or quality>best[0]:best=quality,k,v,shape
        if best:
            _,k,result_pose,shape=best
            result[k]=result_pose;g[k]=shape;adjusted.add(k)
    return result

def finish(p,poses,n,deadline):
    # Resolve parallel edge ambiguity with bounded rigid rotations and recheck all gaps.
    if n and not p.r.all() and monotonic()<deadline:
        trial=[]
        for j,v in enumerate(poses):
            i,x,y,a=v
            delta=1e-4*(((j+1)*.61803398875)%1-.5)/max(p.reach[i],1.)
            trial.append(v if p.r[i] else (p.project((i,x,y,a+delta)) or v))
        blob=p.encode(trial)
        try:
            if p.check(blob)==n:return blob
        except ValueError:
            pass
    raw=p.encode(poses)
    if p.check(raw)!=n:raise ValueError('inconsistent starting layout')
    if not n or p.r.all() or monotonic()>=deadline:return raw
    original=poses
    try:
        result=stabilize(p,poses,deadline)
        if parallel_neighbors(p,result) and monotonic()<deadline:
            result=stabilize(p,result,deadline)
        # Never introduce more ambiguous contacts than the verified parent.
        if len(parallel_neighbors(p,result))>len(parallel_neighbors(p,original)):
            result=stabilize(p,original,deadline)
        blob=p.encode(result)
        if p.check(blob)==n:return blob
    except (ValueError,TimeoutError,ArithmeticError,sh.GEOSException,MemoryError):pass
    return raw
