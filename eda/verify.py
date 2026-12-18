"""Replay the stored layout hashes, checking raw coordinates with a second broad phase."""
import hashlib,json
from pathlib import Path
import numpy as np
import shapely as s
from benchmark import solve
from statistics_eda import M,D

def verify():
    assert __debug__
    for k,(name,rows) in enumerate(M.groupby('file')):
        raw=(Path('../ITHackathon/train')/name).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==D.loc[name,'sha256']
        P=json.loads(raw)['pieces']
        q=np.array([p['quantity'] for p in P])
        for row in rows.itertuples():
            n,A,placed=solve(P,q,row.method)
            assert row.n==n and abs(row.WA-(9e6-A*n))<1e-6
            assert hashlib.sha256(b''.join(ids.tobytes()+v.tobytes() for ids,v in placed)).hexdigest()==row.layout_sha256
            polygons=[]
            for p,(ids,v) in zip(P,placed,strict=True):
                assert len(ids)==len(v) and np.array_equal(np.bincount(ids),np.full(n,p['quantity']))
                u=np.array(p['vertices'])
                z=u[:,0]+1j*u[:,1]
                assert v.shape[1]==len(z)
                far=np.argmax(abs(z-z[0]))
                turn=np.angle((v[:,far]-v[:,0])/(z[far]-z[0]))
                assert abs((v-v[:,:1])-(z-z[0])*np.exp(1j*turn[:,None])).max()<1e-6
                polygons.extend(s.polygons(np.stack((v.real,v.imag),-1)))
            shapes=np.array(polygons)
            assert s.covered_by(shapes,s.box(-1e-6,-1e-6,6000+1e-6,1500+1e-6)).all()
            i,j=s.STRtree(shapes).query(shapes,predicate='dwithin',distance=1-1e-6)
            assert (i==j).all()
        if k%100==0:print(k,flush=True)
    print('PASS',len(M),M.placements.sum(),flush=True)
if __name__=='__main__':verify()
