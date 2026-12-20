"""Exercise time allocation with a synthetic clock, without solving a case."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

if (not os.getenv('COLAB_RELEASE_TAG') or os.getenv('COLAB_TPU_ADDR')
        or list(Path('/dev').glob('nvidia*')) or Path('/dev/accel0').exists()):
    raise SystemExit('Hosted Colab CPU required')
sys.path.insert(0, str(Path(__file__).resolve().parent / 'source'))
from islands import IslandSearch, PROFILES

def schedule(profile, cutoff=116, pending=True, complete=True):
    now = [0.]
    s = IslandSearch.__new__(IslandSearch)
    s.p = SimpleNamespace(bound=2)
    s.start, s.end, s.n = 0., cutoff, 0
    s.omit = set()
    s.tails = {1: [1]} if pending else {}
    s.stats = dict(operators={}, proposals=0, migrations=0)
    s.groups = [dict(anchor=True)]
    s.islands = [{}]
    s.complete = {1: object()} if complete else {}
    s.partial = {2: object()}
    def initialize(stop):
        now[0] = stop
    def propose(op, k, pool, record, anchors, deadline):
        assert now[0] < deadline <= cutoff
        now[0] = deadline
    s.initialize, s.propose = initialize, propose
    with patch('islands.monotonic', lambda: now[0]), patch('islands.Target', return_value=SimpleNamespace(stall=0)):
        s.run(profile)
    assert s.stats['init_elapsed'] == 14
    assert s.queue_compaction == (profile == '15')
    return {key: v['seconds'] for key,v in s.stats['operators'].items()}

assert set(PROFILES) == {'15','14A','14B','14C'}
assert schedule('15') == dict(grouped=62,compact=40)
assert schedule('15',pending=False) == dict(grouped=62,compact=40)
assert schedule('15',pending=False,complete=False) == dict(grouped=102)
assert schedule('14A') == dict(grouped=80,lns=10,chain=5,repair=5)
assert schedule('14B') == dict(grouped=68,lns=14,chain=9,repair=9)
assert schedule('14C') == dict(grouped=100)
assert schedule('14A',46) == dict(grouped=31,lns=1)
print('OK: 15, 14A, 14B, 14C, empty queue, early cutoff')
