import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.neighbors import NearestNeighbors

B=pd.read_csv('piece_statistics.csv')
H=pd.read_csv('shape_clusters.csv')
X=StandardScaler().fit_transform(pd.concat([H.filter(regex='^fft'),B[['aspect','solidity','compactness','rectangularity']]],axis=1))
V=[]
for file in B.file.unique():
    for p in json.loads((Path('../ITHackathon/train')/file).read_bytes())['pieces']:
        a=np.array(p['vertices'])
        z=a[:,0]+1j*a[:,1]
        V.append(z-z.mean())
out=[]
for n,g in B.groupby('vertices'):
    test=g.index[H.split[g.index]=='valid']
    train=g.index[H.split[g.index]=='train']
    assert len(train)>8
    nearest=train.to_numpy()[NearestNeighbors(n_neighbors=8).fit(X[train]).kneighbors(X[test],return_distance=False)]
    within=[(i,j) for _,rows in g.groupby('file') for i in rows.index for j in rows.index if i<j]
    for split,pairs in [('cross',np.c_[np.repeat(test,8),nearest.ravel()]),('within',np.array(within))]:
        if len(pairs)==0:continue
        I,J=pairs.T
        a,b=(np.array([V[k] for k in idx]) for idx in (I,J))
        for mirror in (False,True):
            y=b[:,::-1].conj() if mirror else b
            corr=np.fft.ifft(np.fft.fft(a)*np.fft.fft(y).conj())
            shift=abs(corr).argmax(1)
            rot=corr[np.arange(len(I)),shift]
            aligned=y[np.arange(len(I))[:,None],(np.arange(n)-shift[:,None])%n]*(rot/abs(rot))[:,None]
            scale=abs(rot)/(abs(y)**2).sum(1)
            rigid=abs(a-aligned).max(1)
            error=abs(a-aligned*scale[:,None]).max(1)
            for i,j,t,k,r,d in zip(I,J,shift,scale,rigid,error):
                out.append((split,i,j,mirror,t,k,r,d,d/B.diameter[i]))
A=pd.DataFrame(out,columns='pool i j mirror shift scale rigid_max_mm scaled_max_mm relative'.split())
for k in ['i','j']:
    for col in ['file','piece_id']:
        A[k+'_'+col]=B[col].to_numpy()[A[k]]
A=A.sort_values('relative').drop_duplicates(['pool','i','mirror'])
A.to_csv('shape_neighbors.csv',index=False)
print(A.groupby(['pool','mirror']).relative.describe().to_string())
print(A.groupby(['pool','mirror']).rigid_max_mm.min())
