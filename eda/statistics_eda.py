import numpy as np
import pandas as pd
from pathlib import Path

def read(name):return pd.read_csv(name+'.csv')
D,B,H,R,S,M,C,N,Q=map(read,'dataset_statistics piece_statistics shape_clusters rotations simplification benchmark_results pairwise_compatibility shape_neighbors data_quality_report'.split())
F=B.loc[B.index.repeat(B.quantity)].reset_index(drop=True)
A=np.load('vertex_distributions.npz')
W=M.pivot(index='file',columns='method',values='n')
G=M.pivot(index='file',columns='method',values='utilization')
D=D.set_index('file',drop=False)
feats='area quantity vertices concavity diameter width height perimeter compactness depth gap_buffer'.split()
def stats():
    assert len(D)==1000 and len(B)==len(H)==D.types.sum() and len(F)==D.pieces.sum()
    assert np.array_equal(B[['file','piece_id']],H[['file','piece_id']])
    assert (C.groupby('file').size()==D.types*(D.types+1)//2).all()
    assert (C.gap>=1).all() and C[['file','piece_a','piece_b']].duplicated().sum()==0
    assert len(R)==11*len(B) and len(S)==7*len(B) and len(M)==13000
    assert M.valid.all() and not W.isna().any().any() and (W.max(axis=1)<=D.UB).all()
    assert (M.placements==M.n*D.pieces.loc[M.file].to_numpy()).all() and M.runtime_s.max()<120
    assert np.allclose(M.WA,9e6-M.n*D.A_set.loc[M.file].to_numpy(),rtol=0,atol=1e-6)
    assert np.allclose(1-M.WA/9e6,M.utilization)
    assert np.allclose(F.groupby('file').area.sum(),D.A_set) and (9e6//D.A_set==D.UB).all()
    assert (D.WA_UB>=0).all() and (D.WA_UB<D.A_set).all()
    assert (D.vertices_UB==D.vertices*D.UB).all()
    assert (R.excess>=-1e-8).all()
    assert np.array_equal(W.BL_exact,W.BL_union)
    for pct in range(60,91,5):
        assert np.array_equal(np.ceil(90000*pct/D.A_set),D[f'target_{pct}'])
    stats=[]
    for level,df in [('type',B),('copy',F),('set',D),('vertex',pd.DataFrame({k:A[k] for k in ['angle','edge']}))]:
        z=df.select_dtypes('number').drop(columns=['twice_area_grid'],errors='ignore')
        if level=='set':
            z=z.assign(best_util=G.max(axis=1),pairs_util=G.pairs)
        z.corr(method='spearman').to_csv('spearman_'+level+'.csv')
        z.corr().to_csv('pearson_'+level+'.csv')
        stats.append(z.describe(percentiles=[.25,.5,.75,.9,.95,.99]).T.assign(level=level))
    pd.concat(stats).rename_axis('metric').to_csv('summary.csv')
    pd.concat([x.groupby('quantity').size() for x in [B,F]],axis=1,keys=['types','copies']).to_csv('quantity.csv')
    K=H[['cluster','file']].assign(**{c:B[c] for c in ['area','aspect','vertices','solidity','rectangularity']}).groupby('cluster')
    clusters=K.median(numeric_only=True).assign(types=K.size(),files=K.file.nunique())
    clusters.to_csv('cluster_summary.csv')
    lookup=D.assign(n_best=W.max(axis=1),method=G.idxmax(axis=1),best_util=G.max(axis=1),pair_delta=W.pairs-W.fill_OBB)
    lookup.sort_values('best_util').to_csv('stress_tests.csv',index=False)
    print(lookup.groupby('stress').best_util.agg(['size','mean','min']))
    print(M.groupby('method').agg({'utilization':'mean','n':'mean','runtime_s':['mean','max'],'near_pairs':'sum'}))
    print('PASS',len(M),M.placements.sum())

if __name__=='__main__':stats()
