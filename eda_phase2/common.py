import os,sys,json,time,math,hashlib
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',NUMBA_CACHE_DIR=str(Path('.cache').resolve()))
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path('../eda').resolve()))
import numpy as np
import pandas as pd
import shapely as s
from benchmark import check,solve,skyline,G
from pairs import profile,search,rotate
from numba import njit
from time import perf_counter as clock
import psutil
root=Path('../ITHackathon/train')
paths=sorted(root.glob('*.json'))
assert len(paths)==1000 and __debug__
def old(k):return pd.read_csv('../eda/'+k+'.csv')
def read(k):return pd.read_csv(k+'.csv')
def load(f):return json.loads((root/f).read_bytes())['pieces']
def save(rows,k):pd.DataFrame(rows).to_csv(k+'.csv',index=False)
def tocomplex(v):
    a=np.asarray(v)
    return a[:,0]+1j*a[:,1]
def xy(v):return np.c_[v.real,v.imag]
def zero(v):return v-v.real.min()-1j*v.imag.min()
def digest(pl):return hashlib.sha256(b''.join(ids.tobytes()+v.tobytes() for ids,v in pl)).hexdigest()
def proc_mem():
    m=psutil.Process().memory_info()
    return m.rss/2**20,m.peak_wset/2**20
def screen():
    d=old('dataset_statistics')
    return d.groupby('stress').sample(1,random_state=2026).file.tolist()
