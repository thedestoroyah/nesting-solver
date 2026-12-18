from engine import *
def improve(file,limit=64):
    t=clock()
    P=load(file)
    q=np.array([p['quantity'] for p in P])
    n,A,pl=solve(P,q,'pairs')
    m,A,single=solve(P,q,'fill_OBB')
    start=n
    if m>n:n,pl=m,single
    trial=Trial(P,'multi')
    rng=np.random.default_rng(2026)
    count=0
    checkpoints={}
    for i in range(limit):
        order,out=trial.run(n+1,rng)
        if len(order)==len(out):
            n+=1
            count=i+1
            pl=trial.finish(n,order,out)
        if i+1 in [1,4,12,32,64]:checkpoints['n_'+str(i+1)]=n
    mid=clock()
    placed,near=check(P,n,pl)
    end=clock()
    assert end-t<120
    rec=dict(file=file,method='refine64',n=n,WA=9e6-n*A,utilization=n*A/9e6,solve_s=mid-t,check_s=end-mid,
        runtime_s=end-t,placements=placed,near_pairs=near,RSS_MiB=proc_mem()[0],peak_MiB=proc_mem()[1],valid=True,sha=digest(pl),
        delta_pairs=n-start,delta_fill_OBB=n-m,wtl_pairs='W' if n>start else 'T',wtl_fill_OBB='W' if n>m else 'T',last_win=count,**checkpoints)
    return rec,pl
def run():
    rows=[];io=[]
    improve(paths[0].name)
    for i,f in enumerate(paths):
        row,pl=improve(f.name)
        rows.append(row)
        P=load(f.name)
        t=clock()
        payload=json.dumps(dict(placements=[dict(piece_id=p['id'],set_id=int(j)+1,vertices=xy(v).round(9).tolist()) for p,(ids,vs) in zip(P,pl) for j,v in zip(ids,vs)]),separators=(',',':'))
        write=clock()
        results=json.loads(payload)['placements']
        restored=[]
        cursor=0
        for p in P:
            size=row['n']*p['quantity']
            block=results[cursor:cursor+size]
            cursor+=size
            assert all(x['piece_id']==p['id'] for x in block)
            arr=np.array([x['vertices'] for x in block])
            restored.append((np.array([x['set_id']-1 for x in block]),arr[:,:,0]+1j*arr[:,:,1]))
        readtime=clock()
        check(P,row['n'],restored)
        err=max(abs(a-b).max() for (_,a),(_,b) in zip(pl,restored))
        io.append(dict(file=f.name,bytes=len(payload),encode_s=write-t,decode_s=readtime-write,recheck_s=clock()-readtime,
                 max_error=err,valid=True,sha256=hashlib.sha256(payload.encode()).hexdigest()))
        if i%100==0:print(i,flush=True)
    save(rows,'refine64');save(io,'json_io')
if __name__=='__main__':run()
