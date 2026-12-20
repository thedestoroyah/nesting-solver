"""Hosted Colab CPU, Phase 15 integrated. One Drive output directory per range."""
import csv, json, os, sys, subprocess, time, fcntl, io, hashlib, zipfile, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

if (not __debug__ or not os.getenv('COLAB_RELEASE_TAG') or not os.path.ismount('/content/drive')
        or os.getenv('COLAB_TPU_ADDR') or list(Path('/dev').glob('nvidia*')) or Path('/dev/accel0').exists()):
    raise SystemExit('Hosted CPU Colab and mounted Drive required')
shared=Path(sys.argv[1])
part=sys.argv[2]
mode=sys.argv[3] if len(sys.argv)>3 else 'run'
bounds={'A':(0,334),'B':(334,667),'C':(667,1000)}
packs={
    'A':'a706309cb32f67d9cc4a9a0e7152ac224583a0ab3e831ccd4d7b0eae92506b40',
    'B':'3f0e4c5b6e49ed437689aefd5153c85331d14ef6e2649c38e142f5a72c298038',
    'C':'49394faf7722a63223f64084e26c5025117e6154011256bb9ef7a162cb59b750'}
ver='492b8689987f8757'
checker='db342bf2d90610ffe57d47591fff0f12cb1dba50479ca769f1dbf14a537bb338'
assert part in (*bounds,'merge') and mode in ('check','run')
lock=Path('/content/phase15.lock').open('a')
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
root=shared/part
ev=root/'evaluation'
ev.mkdir(exist_ok=True,parents=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
read=lambda path:json.loads(path.read_bytes())
def put(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.part')
    tmp.write_bytes(data)
    os.replace(tmp,path)
    assert path.read_bytes()==data

def dump(path,obj):
    put(path,json.dumps(obj,allow_nan=False).encode())

def log(msg):
    with (ev/'run.log').open('a') as f:print(time.strftime('%FT%TZ',time.gmtime()),msg,file=f)
    print(msg,flush=True)

def load_part(key):
    data=(shared/(key+'.zip')).read_bytes()
    assert sha(data)==packs[key],key
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        rows=json.loads(z.read('ref.json'))
        assert list(rows)==[f'set_{i:06d}.json' for i in range(*bounds[key])]
        assert sha(z.read('demo.js'))==checker
        assert sha(b''.join(z.read(p) for p in sorted(z.namelist()) if p.startswith('source/')))[:16]==ver
        for name,r in rows.items():
            assert r['seed']=='2026' and r['checker_sha256']==checker and sha(z.read(name))==r['input_sha256']
        if part==key:z.extractall(work)
    return rows

def verified(base,name,b):
    records=base/'evaluation'
    r=read(records/'records'/name)
    c=read(records/'checker_results'/name)
    assert r['file']==name and r['valid'] and c['valid'] and r['version']==ver
    assert r['input_sha']==b['input_sha256'] and r['checker_sha']==checker==c['sha']
    assert r['n']==c['n']==read(records/'solver_stats'/name)['n'] and r['runtime_s']<120
    assert r['seed']==2026 and r['budget']==116 and r['upper']==int(b['area_upper'])
    assert abs(r['WA_mm2']-c['WA'])<.001 and abs(c['WA']+r['n']*float(b['set_area_mm2'])-9e6)<.001
    raw=(base/'submission'/name).read_bytes()
    assert sha(raw)==r['output_sha']
    return r,raw

def measure(name):
    rec=ev/'records'/name
    out=root/'submission'/name
    stats=ev/'solver_stats'/name
    check=ev/'checker_results'/name
    b=ref[name]
    wd=work/name[:-5]
    wd.mkdir(exist_ok=True)
    start=time.monotonic()
    z=subprocess.run([sys.executable,str(src/'main5.py'),str(work/name),'out.json',
        '--seed','2026','--seconds','116','--stats','stats.json'],cwd=wd,timeout=119,capture_output=True)
    elapsed=time.monotonic()-start
    if z.returncode:raise RuntimeError(z.stderr[-800:].decode(errors='replace'))
    st=read(wd/'stats.json')
    raw=(wd/'out.json').read_bytes()
    pl=json.loads(raw)['placements']
    problem=read(work/name)
    verdict=json.loads(subprocess.run(['node','demo.cjs'],cwd=work,
        input=json.dumps(dict(problem=problem,placements=pl)).encode(),capture_output=True,check=True,timeout=120).stdout)
    dump(check,verdict)
    put(stats,(wd/'stats.json').read_bytes())
    n=st['n']
    assert elapsed<120 and verdict['valid'] and verdict['sha']==checker and verdict['n']==n,(elapsed,verdict.get('errors',[])[:2])
    assert len(pl)==n*int(b['pieces_per_set']) and abs(verdict['WA']+n*float(b['set_area_mm2'])-9e6)<.001
    put(out,raw)
    r=dict(file=name,version=ver,n=n,prefix=st['prefix'],upper=int(b['area_upper']),WA_mm2=verdict['WA'],
        utilization_pct=100*verdict['util'],runtime_s=elapsed,peak_mib=st['peak_mib'],valid=True,seed=2026,
        budget=116,init_s=st['init_elapsed'],input_sha=b['input_sha256'],output_sha=sha(raw),checker_sha=checker)
    for op in ('grouped','compact'):
        v=st['operators'].get(op,{})
        for k in ('seconds','sets','calls'):r[op+'_'+k]=v.get(k,0)
    for op,v in st['inner'].items():
        for k,x in v.items():r['compact_'+op+'_'+k]=x
    assert n==st['prefix']+r['grouped_sets']+r['compact_sets']
    assert sum(v['sets'] for v in st['inner'].values())<=r['compact_sets']
    r.update(P12=int(b['n']),delta_P12=n-int(b['n']),geometry_upper=st['upper'],
             attainment_pct=100*n/r['upper'] if r['upper'] else None,
             optimal_proven=n==st['upper'],time_to_best_s=st['history'][-1][0] if st['history'] else None)
    dump(rec,r)
    return r

def snapshot():
    if not done:return
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=next(iter(done.values())))
    writer.writeheader()
    writer.writerows(done[f] for f in sorted(done))
    put(ev/'results.csv',buf.getvalue().encode())
    dump(ev/'checkpoint.json',{k:v['output_sha'] for k,v in done.items()})
    total={k:sum(x[k] for x in done.values()) for k in ('n','prefix','upper','P12','delta_P12','WA_mm2')}
    total.update(files=len(done),max_s=max(x['runtime_s'] for x in done.values()),
        version=ver,mean_s=sum(x['runtime_s'] for x in done.values())/len(done),
        utilization_pct=100-total['WA_mm2']/len(done)/90000,attainment_pct=100*total['n']/total['upper'])
    dump(ev/'summary.json',total)

done={}
if part=='merge':
    for key in bounds:
        names=load_part(key)
        assert set(read(shared/key/'evaluation/checkpoint.json'))==set(names),key+' incomplete'
        assert not set(done).intersection(names)
        for name,b in names.items():
            r,raw=verified(shared/key,name,b)
            put(root/'submission'/name,raw)
            done[name]=r
    assert len(done)==1000 and {f.name for f in (root/'submission').iterdir()}==set(done)
    snapshot()
    log('Merged '+str(read(ev/'summary.json')))
    sys.exit()

scratch=tempfile.TemporaryDirectory(dir='/content')
work=Path(scratch.name)
src=work/'source'
ref=load_part(part)
workers=min(8,len(os.sched_getaffinity(0)))
assert not {f.name for f in (root/'submission').glob('*')}.difference(ref)
assert not {f.name for f in (ev/'records').glob('*.json')}.difference(ref)
for name,b in ref.items():
    if (ev/'records'/name).exists():done[name]=verified(root,name,b)[0]
print(part,len(ref),min(ref),max(ref),'verified',len(done),'CPU workers',workers,flush=True)
if mode=='check':sys.exit()
snapshot()
if len(done)==len(ref):sys.exit()
subprocess.run(['g++','-O3','-march=native','-std=c++17','-fPIC','-shared','contact.cpp','-o','contact.so'],cwd=src,check=True)
log(f'BEGIN {part} {ver} files={len(ref)} budget=116 seed=2026 workers={workers}')
with ThreadPoolExecutor(workers) as pool:
    tasks={pool.submit(measure,name):name for name in ref if name not in done}
    for f in as_completed(tasks):
        name=tasks[f]
        try:r=f.result()
        except Exception as e:
            log(f'FAIL {name} {e!r}')
            continue
        done[name]=r
        snapshot()
        log(f"{part} {len(done)}/{len(ref)} {name} n={r['n']} WA={r['WA_mm2']} seconds={r['runtime_s']:.3f}")
log(f'END files={len(done)} errors={len(ref)-len(done)}')
assert set(done)==set(ref)
