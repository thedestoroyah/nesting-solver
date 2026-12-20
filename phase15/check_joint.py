"""Check native forces and torque using central differences on hosted Colab CPU."""
import os,sys,ctypes as ct,json
from pathlib import Path
if (not os.getenv('COLAB_RELEASE_TAG') or not os.path.ismount('/content/drive')
        or os.getenv('COLAB_TPU_ADDR') or list(Path('/dev').glob('nvidia*')) or Path('/dev/accel0').exists()):
    raise SystemExit('Hosted Colab CPU required')
sys.path.insert(0,str(Path(__file__).resolve().parent/'source'))
from rigid import Pieces
from configuration import Contact
from configuration import Board
from islands import IslandSearch,WINDOWS
from target import Target
from time import monotonic
import numpy as np
p=Pieces(dict(L=6000,W=1500,pieces=[
    dict(id='p',quantity=1,vertices=[[0,0],[25,0],[18,12],[2,16]]),
    dict(id='q',quantity=1,vertices=[[0,0],[21,0],[20,14],[0,17]]),
    dict(id='c',quantity=1,radius=7),
    dict(id='many',quantity=1,vertices=[[12*np.cos(a),11*np.sin(a)] for a in np.arange(35)*(2*np.pi/35)])]))
contact=Contact(p)
native=contact.dll.contact_energy
native.argtypes=[ct.c_void_p,ct.c_int,*([ct.c_void_p]*4),ct.c_double,ct.c_double]
native.restype=ct.c_double
errors=[]
try:
    for pair,x in [([0,1],21.),([0,2],18.1),([2,2],14.2),([3,3],24.),([3,2],19.)]:
        ids=np.array(pair,dtype=np.int32)
        inv=1./p.reach[ids]
        z=np.array([211.,100.,1.5,211.+x,98.9,-1.86])
        def fg(z):
            g=np.empty_like(z)
            val=native(contact.obj,2,ids.ctypes.data,inv.ctypes.data,z.ctypes.data,g.ctypes.data,6000,1.006)
            return val,g
        val,g=fg(z)
        assert val>0
        fd=np.array([(fg(z+v)[0]-fg(z-v)[0])/2e-5 for v in np.eye(6)*1e-5])
        np.testing.assert_allclose(fd,g,atol=1e-5,rtol=1e-5)
        errors.append(float(np.max(abs(fd-g))))
finally:contact.close()
assert [op for op,_ in WINDOWS]==['grouped','compact','grouped','compact']
s=IslandSearch(p,monotonic(),monotonic()+10,2026,set())
try:
    s.focus=Target(s)
    poses=[(2,x,100.,0.) for x in (100.,112.,124.,180.)]
    log={}
    partial=s.salvage(poses,log,s.end)
    assert log==dict(conflicts=2,removed=[1])
    assert partial.poses==[poses[0],poses[2],poses[3]]
    assert not Board(p,partial.poses,use_hash=False).pairs()
    assert s.n==0 and not s.best
finally:s.contact.close()
print(json.dumps({'max_error':max(errors),'components':len(errors)*6}))
