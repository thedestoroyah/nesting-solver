from common import *
from sklearn.metrics import roc_auc_score,average_precision_score
def summarize():
    B=read('pieces');D=old('dataset_statistics');H=read('pockets');M=read('benchmark')
    R=read('refine64')
    X=pd.concat([M,R],ignore_index=True)
    assert len(X)==12000 and X.valid.all() and X.runtime_s.max()<120
    assert X.groupby('method').file.nunique().eq(1000).all()
    assert np.allclose(9e6-X.n*D.set_index('file').loc[X.file].A_set.to_numpy(),X.WA,atol=1e-6,rtol=0)
    assert (X.n<=D.set_index('file').loc[X.file].UB.to_numpy()).all()
    assert len(B)==11593 and H.groupby(['file','piece_id']).size().sum()==B.pockets.sum()
    assert np.allclose(H.used.sum(),read('pocket_placements').area.sum())
    assert H.used.le(H.safe_area+.001).all()
    assert read('synthetic_results').valid.all() and len(read('json_io'))==1000
    assert len(read('anytime'))==24
    b=B.merge(read('missing'),how='left',on=['file','piece_id'],suffixes=('','_missing'))
    b['first']=b['first'].eq(True)
    b['missing']=b['missing'].fillna(0)
    b['lost_box']=b.quantity*(b.obb-b.area)
    b['not_done']=b.missing>0
    b['concavity_bin']=pd.cut(b.concavity,[-1,.001,.01,.1,.3,1])
    c=read('compatibility')
    paired=c[c.self].set_index(['file','piece_a'])
    b['self_win']=paired.loc[list(zip(b.file,b.piece_id))].benefit.to_numpy()
    for key in ['family','size','concavity_bin']:
        g=b.groupby(key,observed=True)
        z=g.agg(types=('file','size'),copies=('quantity','sum'),material=('material','sum'),pockets=('pockets','sum'),guests=('pocket_fit','sum'),
            first=('first','sum'),first_rate=('first','mean'),unfinished=('not_done','mean'),missing=('missing','sum'),self_win=('self_win','mean'),
            loss=('lost_box','sum'),thin=('thin','sum'),mirror=('mirror','sum'),symmetric=('symmetry',lambda v:(v>1).sum()))
        z['material']/=b.material.sum()
        z['loss']/=b.lost_box.sum()
        z.to_csv(key+'_summary.csv')
    dist=[]
    for level,df in [('type',b),('copy',b.loc[b.index.repeat(b.quantity)]),('file',read('sizes'))]:
        for group,part in ([('all',df)]+list(df.groupby('family')) if level!='file' else [('all',df)]):
            dist.append(part.select_dtypes('number').describe(percentiles=[.1,.25,.5,.75,.9,.95,.99]).T.assign(level=level,family=group))
    pd.concat(dist).rename_axis('metric').to_csv('distributions.csv')
    perf=X.assign(ms=X.runtime_s*1000).groupby('method').agg(n=('n','mean'),util=('utilization','mean'),WA=('WA','mean'),
        wins=('delta_pairs',lambda d:(d>0).sum()),ties=('delta_pairs',lambda d:(d==0).sum()),losses=('delta_pairs',lambda d:(d<0).sum()),
        mean=('ms','mean'),median=('ms','median'),p95=('ms',lambda v:v.quantile(.95)),p99=('ms',lambda v:v.quantile(.99)),maximum=('ms','max'),
        rss=('RSS_MiB','mean'),peak=('peak_MiB','max'),valid=('valid','mean')).sort_values('util',ascending=False)
    perf.to_csv('performance.csv')
    oldb=old('benchmark_results').query('method in ["pairs","fill_OBB"]')
    U=M.merge(oldb,on=['file','method'],suffixes=('','_old'))
    assert (U.sha==U.layout_sha256).all() and np.allclose(U.solve_s_old+U.check_s_old,U.runtime_s_old)
    d=b[b.rank_share==1][['file','family','size']].merge(D[['file','stress']])
    d['area_band']=pd.qcut(D.A_set,4,labels=False)+1
    sets=X.merge(d)
    save(pd.concat([sets.groupby([key,'method']).agg(cases=('file','size'),util=('utilization','mean'),gain=('delta_pairs','mean'),win=('delta_pairs',lambda x:(x>0).mean()),seconds=('runtime_s','mean')).reset_index().rename(columns={key:'group'}).assign(axis=key) for key in ['stress','family','size','area_band']]),'strata')
    u=read('micro').merge(b,on=['file','piece_id'],validate='one_to_one')
    assert len(u)==len(b)
    u[['CDT','simplify','hull','obb_x','short_edges','vertices','concavity','quantity']].corr('spearman').to_csv('micro_corr.csv')
    X.merge(D).merge(b.groupby('file').agg(short=('short_edges','sum'),concavity=('concavity','mean')) .reset_index()).groupby('method')[['solve_s','check_s','placements','vertices','pieces','types','short','concavity']].corr('spearman').to_csv('runtime_corr.csv')
    T=read('predictions')
    print('AUC',roc_auc_score(T.benefit,T.pred),average_precision_score(T.benefit,T.pred))
    print(perf.round(3).to_string())
    print(read('family_summary').round(3).to_string())
if __name__=='__main__':summarize()
