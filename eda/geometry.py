import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
from pathlib import Path
import hashlib, json, math, collections
from decimal import Decimal
import numpy as np
import pandas as pd
import shapely as s
from scipy.spatial.distance import pdist
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import NearestNeighbors

ROOT=Path('../ITHackathon/train')
S=1000
def signature(v):
    e=np.roll(v,-1,0)-v
    f=np.roll(e,-1,0)
    tokens=np.column_stack(((e*e).sum(1),(e*f).sum(1),e[:,0]*f[:,1]-e[:,1]*f[:,0]))
    def canon(t):
        a=list(map(tuple,t.tolist()))
        candidates=[a[i:]+a[:i] for i in range(len(a)) if a[i]==min_token]
        low=min(candidates)
        return hashlib.sha256(str(low).encode()).hexdigest(),candidates.count(low)
    min_token=min(map(tuple,tokens.tolist()))
    rigid,order=canon(tokens)
    div=np.gcd.reduce(np.abs(tokens.ravel()))
    min_token=tuple(x//int(div) for x in min_token)
    return rigid,order,canon(tokens//div)[0]

def measure(v,key):
    xy=v/S
    p=s.Polygon(xy)
    e=v-np.roll(v,1,0)
    nxt=np.roll(e,-1,0)
    cross=e[:,0]*nxt[:,1]-e[:,1]*nxt[:,0]
    dot=(e*nxt).sum(1)
    twice=int((v[:,0]*e[:,1]-v[:,1]*e[:,0]).sum())
    assert twice>0 and p.is_valid and p.exterior.is_simple and len(set(map(tuple,v)))==len(v)
    A=twice/(2*S*S)
    assert math.isclose(A,p.area,rel_tol=1e-11)
    lengths=np.linalg.norm(e,axis=1)/S
    angles=180-np.degrees(np.arctan2(cross,dot))
    assert lengths.min()>0 and np.all(dot[cross==0]>0)
    keep=cross!=0
    minimal=v[keep]
    exact=s.Polygon(minimal)
    assert exact.equals(s.Polygon(v))
    hull=p.convex_hull
    h=np.asarray(hull.exterior.coords)[:-1]
    rect=p.minimum_rotated_rectangle
    d=np.diff(np.asarray(rect.exterior.coords),axis=0)
    sides=np.linalg.norm(d,axis=1)
    a,b=sides.max(),sides.min()
    obb=(-np.degrees(np.arctan2(*d[sides.argmax()][::-1])))%180
    alpha=(-np.degrees(np.arctan2(*e[lengths.argmax()][::-1])))%180
    theta=np.r_[np.arange(0,180,.5),alpha,obb]
    z=np.exp(1j*np.deg2rad(theta))[:,None]*(h[:,0]+1j*h[:,1])
    X,Y=np.ptp(z.real,1),np.ptp(z.imag,1)
    assert np.isclose(a*b,X[-1]*Y[-1],rtol=1e-8)
    rotations=[]
    for label,ix in [('0',[0]),('90',[180]),('180',[0]),('270',[180]),('edge',[360]),('OBB',[361])]+[(f'grid{g}',np.arange(0,360,int(2*g))) for g in [90,15,5,1,.5]]:
        k=ix[np.argmin(X[ix]*Y[ix])]
        rotations.append(dict(**key,method=label,angle_deg=theta[k] if label not in ['180','270'] else float(label),
            width=X[k],height=Y[k],long_side=max(X[k],Y[k]),short_side=min(X[k],Y[k]),box_area=X[k]*Y[k],excess=X[k]*Y[k]/(a*b)-1))
    simpl=[]
    for tol in [0,.05,.1,.25,.5,1,2]:
        r=s.Polygon(minimal/S) if tol==0 else p.simplify(tol,preserve_topology=True)
        assert r.is_valid
        simpl.append(dict(**key,tol_mm=tol,vertices=len(r.exterior.coords)-1,
            hausdorff_mm=s.hausdorff_distance(p.boundary,r.boundary,densify=.25),
            delta_area=r.area-A,abs_rel_error=abs(r.area-A)/A))
    rigid,order,scale=signature(minimal)
    mirror,_,mscale=signature(minimal[::-1]*[-1,1])
    depth=s.distance(s.points(xy),hull.boundary)
    # Uniform arclength samples of the centroid distance for a coarse descriptor.
    points=s.get_coordinates(s.line_interpolate_point(p.exterior,np.arange(128)/128,normalized=True))
    radii=np.linalg.norm(points-np.array(p.centroid.coords)[0],axis=1)
    fft=abs(np.fft.rfft(radii))
    shape=dict(**key,rigid=rigid,mirror=mirror,scale=scale,mirror_scale=mscale,
               mirror_symmetric=rigid==mirror,rotation_order=order,period_deg=360/order,
               **{f'fft{i}':fft[i]/fft[0] for i in range(1,13)})
    row=dict(**key,vertices=len(v),edges=len(v),area=A,perimeter=p.length,width=X[0],height=Y[0],
        diameter=pdist(h).max(),aabb=X[0]*Y[0],obb=a*b,obb_long=a,obb_short=b,obb_deg=obb,
        hull_area=hull.area,hull_perimeter=hull.length,aspect=a/b,compactness=4*np.pi*A/p.length**2,
        rectangularity=A/(a*b),rect_aabb=A/(X[0]*Y[0]),solidity=A/hull.area,convexity=hull.length/p.length,
        concavity=1-A/hull.area,convex=bool((cross>=0).all()),reflex=int((cross<0).sum()),
        collinear=int((~keep).sum()),vertices_exact=len(minimal),min_edge=lengths.min(),min_angle=angles.min(),
        max_angle=angles.max(),depth=depth.max(),gap_proxy=.5*p.length/A,
        gap_buffer=(p.buffer(.5,quad_segs=32).area-A)/A,orientation='CCW',twice_area_grid=twice)
    return row,shape,rotations,simpl,angles,lengths

def unique(items):
    assert len(items)==len(dict(items))
    return dict(items)

def run():
    files=sorted(ROOT.glob('*.json'))
    assert [f.name for f in files]==[f'set_{k:06d}.json' for k in range(1000)]
    rows,shapes,sets,issues,rots,simpl,angles,edges,weights=[],[],[],[],[],[],[],[],[]
    for file in files:
        raw=file.read_bytes()
        data=json.loads(raw,parse_float=Decimal,object_pairs_hook=unique)
        assert set(data)=={'L','W','pieces'} and all(type(data[k]) is int for k in ['L','W'])
        assert (data['L'],data['W'])==(6000,1500)
        P=data['pieces']
        assert type(P)==list and 0<len(P)<=30 and len(set(p['id'] for p in P))==len(P)
        start=len(rows)
        for p in P:
            assert set(p)=={'id','quantity','vertices'} and type(p['id']) is str and p['id']
            q=p['quantity']
            assert type(q) is int and q>0
            vs=p['vertices']
            assert type(vs)==list and 3<=len(vs)<=256 and all(type(v)==list and len(v)==2 for v in vs)
            digits=max(-Decimal(c).as_tuple().exponent for v in vs for c in v)
            assert digits<=3 and all(type(c) in (int,Decimal) and abs(c)<10000 for v in vs for c in v)
            v=np.array([[int(c*S) for c in xy] for xy in vs],dtype=np.int64)
            key=dict(file=file.name,piece_id=p['id'])
            row,shape,r,si,an,le=measure(v,key)
            rows.append(dict(**row,quantity=q,decimals=digits))
            shapes.append(shape)
            rots.extend(r)
            simpl.extend(si)
            angles.extend(an)
            edges.extend(le)
            weights.extend([q]*len(an))
            for label,value in [('collinear',row['collinear']),('edge_lt_1mm',int((le<1).sum())),('angle_lt_30deg',int((an<30).sum()))]:
                if value: issues.append(dict(**key,level='info',feature=label,count=value))
        part=rows[start:]
        Q=sum(t['quantity'] for t in part)
        assert Q==len([1 for p in P for _ in range(p['quantity'])])<=40
        def total(k):return sum(t[k]*t['quantity'] for t in part)
        num=total('twice_area_grid')
        A=num/(2*S*S)
        crossA=math.fsum(s.Polygon(p['vertices']).area for p in P for _ in range(p['quantity']))
        ub=9000000*2*S*S//num
        assert math.isclose(A,crossA,rel_tol=1e-11) and ub==math.floor(9e6/crossA) and ub*A<=9e6<(ub+1)*A
        for t in part:t['share']=t['area']*t['quantity']/A
        n=Q*ub
        V=total('vertices')
        T=len(P)
        rec=dict(file=file.name,sha256=hashlib.sha256(raw).hexdigest(),L=6000,W=1500,types=T,pieces=Q,vertices=V,
            vertices_exact=total('vertices_exact'),A_set=A,perimeter=total('perimeter'),UB=ub,WA_UB=9e6-ub*A,
            pieces_UB=n,vertices_UB=V*ub,WA_gain=A,largest_share=max(t['share'] for t in part),
            box_fill=A/total('obb'),aabb_fill=A/total('aabb'),hull_fill=A/total('hull_area'),
            gap_proxy=.5*total('perimeter')/A,gap_buffer=sum(t['gap_buffer']*t['share'] for t in part),
            reflex=total('reflex'),max_diameter=max(t['diameter'] for t in part),pairs_UB=n*(n-1)//2,
            edge_tests_UB=((V*ub)**2-ub*sum(t['vertices']**2*t['quantity'] for t in part))//2)
        for g in [90,15,5,1,.5]:
            k=int(360/g)
            rec[f'nfp_abs_{k}']=T*T*k*k
            rec[f'nfp_rel_{k}']=T*T*k
            rec[f'nfp_work_{k}']=sum(t['vertices_exact'] for t in part)**2*k
            rec[f'nfp_MiB_{k}']=T*T*k*128*16/2**20
        for pct in range(60,91,5):
            rec[f'target_{pct}']=(90000*pct*2*S*S+num-1)//num
        sets.append(rec)
        if len(sets)%100==0:print(len(sets),flush=True)
    D=pd.DataFrame(sets)
    assert D.sha256.is_unique
    B=pd.DataFrame(rows)
    H=pd.DataFrame(shapes)
    H['family']=H[['scale','mirror_scale']].min(axis=1)
    for key in ['rigid','family','scale']:
        H[key+'_files']=H.groupby(key).file.transform('nunique')
    H['mirror_present']=H.mirror.isin(H.rigid)&~H.mirror_symmetric
    H['mirror_in_file']=[(f,m) in pool and m!=r for pool in [set(zip(H.file,H.rigid))] for f,m,r in zip(H.file,H.mirror,H.rigid)]
    X=StandardScaler().fit_transform(pd.concat([H.filter(regex='^fft'),B[['aspect','solidity','compactness','rectangularity']]],axis=1))
    H['cluster']=KMeans(12,random_state=2026,n_init=10).fit_predict(X)
    valid=H.file.isin(D.file.sample(200,random_state=2026))
    H['split']=np.where(valid,'valid','train')
    for key in ['rigid','scale','family','cluster']:
        H[key+'_seen']=valid&H[key].isin(H.loc[~valid,key])
    nn=NearestNeighbors(n_neighbors=1).fit(X[~valid])
    dist,ind=nn.kneighbors(X[valid])
    H.loc[valid,'NN_dist']=dist[:,0]
    H.loc[valid,'NN_train']=(H.file+'/'+H.piece_id)[~valid].iloc[ind[:,0]].to_numpy()
    H['unique_angles_90']=4//np.gcd(4,H.rotation_order)
    for k in [4,24,72,360,720]:
        n=k//np.gcd(k,H.rotation_order)
        D[f'nfp_sym_{k}']=k*H.assign(n=n).groupby('file').n.sum().to_numpy()/k*D.types
    D['stress']=np.select([D.vertices_UB>=D.vertices_UB.quantile(.9),D.box_fill<=D.box_fill.quantile(.1),D.largest_share>=D.largest_share.quantile(.9)],['complex','voids','dominant'],'regular')
    assert np.allclose(B.groupby('file').share.sum(),1)
    for name,df in [('dataset_statistics',D),('piece_statistics',B),('shape_clusters',H),('rotations',pd.DataFrame(rots)),('simplification',pd.DataFrame(simpl)),('data_quality_report',pd.DataFrame(issues))]:
        df.to_csv(name+'.csv',index=False)
    np.savez_compressed('vertex_distributions.npz',angle=angles,edge=edges,quantity=weights)

if __name__=='__main__':
    run()
