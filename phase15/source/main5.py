"""Phase 15. Single-thread solver with a fixed search schedule."""
import os,time
START=time.monotonic()
for k in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS','NUMEXPR_NUM_THREADS','BLIS_NUM_THREADS','VECLIB_MAXIMUM_THREADS'):
    os.environ[k]='1'
import argparse,json,sys,resource,signal
from pathlib import Path
import shapely as sh
from rigid import Pieces
from islands import IslandSearch, PROFILES
from finish5 import finish

def timeout(*args):raise TimeoutError

def solve(data,budget=116,seed=2026,omit=(),begin=None,profile='15'):
    start=begin if begin is not None else time.monotonic()
    end=start+min(PROFILES[profile][-1][1],budget)
    p=Pieces(data);p.tighten()
    s=IslandSearch(p,start,end,seed,set(omit))
    stats=s.stats
    try:
        s.run(profile)
    except (TimeoutError,MemoryError,sh.GEOSException,ArithmeticError) as e:
        stats['interrupted']=repr(e)
    finally:s.contact.close()
    raw=s.raw
    try:
        result=finish(p,s.best,s.n,min(start+117.4,time.monotonic()+3))
        raw=result  # finish() already validates the serialized placements.
    except (TimeoutError,ValueError,ArithmeticError,sh.GEOSException,MemoryError) as e:
        stats['stabilization_fallback']=repr(e)
    stats.update(n=s.n,upper=int(p.bound),area_upper=int(p.area_upper),util=s.n*p.unit/9000000,
                 WA=9000000-s.n*p.unit,reason='upper' if s.n==p.bound else 'budget' if time.monotonic()>=end else 'no_parent',
                 contact_s=s.contact.seconds,checks=p.checks,collision_s=p.collision_s)
    return raw,stats

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--profile',type=str.upper,choices=tuple(PROFILES),default='15',
                    help='Phase 15 with compaction (default), or Phase 14 timing on the Phase 15 engine')
    ap.add_argument('input',nargs='?',default='-');ap.add_argument('output',nargs='?',default='-')
    ap.add_argument('--seed',type=int,default=2026);ap.add_argument('--seconds',type=float,default=116)
    ap.add_argument('--stats');ap.add_argument('--omit',default='')
    args=ap.parse_args()
    if hasattr(signal,'setitimer'):
        signal.signal(signal.SIGALRM,timeout)
        signal.setitimer(signal.ITIMER_REAL,max(.01,START+118-time.monotonic()))
    raw,stats=solve(json.loads(sys.stdin.buffer.read() if args.input=='-' else Path(args.input).read_bytes()),
                    args.seconds,args.seed,args.omit.split(','),START,args.profile)
    if hasattr(signal,'setitimer'):signal.setitimer(signal.ITIMER_REAL,0)
    if args.output=='-':sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
    else:Path(args.output).write_bytes(raw)
    stats['duration']=time.monotonic()-START
    stats['peak_mib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    if args.stats:Path(args.stats).write_text(json.dumps(stats,default=int))
