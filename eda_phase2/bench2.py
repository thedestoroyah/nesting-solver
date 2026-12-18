from engine import *
import gc
modes=['pairs','fill_OBB','sequential','round','group','no_fill','self','wide','multi','reserve','hard']
def one(f,mode):
    start=clock()
    P=load(f)
    q=np.array([p['quantity'] for p in P])
    if mode in ['pairs','fill_OBB']:
        n,A,pl=solve(P,q,mode)
    else:
        trial=Trial(P,mode)
        n,A,pl=trial.best()
    mid=clock()
    count,near=check(P,n,pl)
    end=clock()
    rss,peak=proc_mem()
    assert end-start<120
    return dict(file=f,method=mode,n=n,WA=9e6-A*n,utilization=n*A/9e6,solve_s=mid-start,check_s=end-mid,
        runtime_s=end-start,placements=count,near_pairs=near,RSS_MiB=rss,peak_MiB=peak,valid=True,sha=digest(pl))
def run():
    oldb=old('benchmark_results')
    for m in modes:one(paths[0].name,m)
    for stage,files in [('pilot',old('dataset_statistics').groupby('stress').sample(6,random_state=2026).file.tolist()),('benchmark', [f.name for f in paths])]:
        rows=[]
        for k,f in enumerate(files):
            for m in np.random.default_rng(2026+k).permutation(modes):rows.append(one(f,m))
            if k%100==0:print(stage,k,flush=True)
        b=pd.DataFrame(rows)
        for mode in ['pairs','fill_OBB']:
            ref=oldb[oldb.method==mode].set_index('file')
            cur=b[b.method==mode].set_index('file')
            assert (ref.loc[cur.index].layout_sha256==cur.sha).all()
            d=b.n-cur.n.loc[b.file].to_numpy()
            b['delta_'+mode]=d
            b['wtl_'+mode]=np.sign(d).map({-1:'L',0:'T',1:'W'})
        save(b,stage)
        print(b.groupby('method').utilization.mean(),flush=True)
if __name__=='__main__':run()
