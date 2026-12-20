"""Đối chiếu từng bit hai bản kernel C++, trên Packer thật và khi gọi extend trực tiếp. Chạy khi sửa contact.cpp.

Dùng: python tools/kernel_bitcheck.py CŨ.so MỚI.so FILE...
"""

import ctypes
import random
import sys
import time

import numpy as np

from nesting.geometry import build_orientations
from nesting.grouped import Packer
from nesting.io import load_problem
from nesting.model import DEFAULT_DELTA, DEFAULT_QUAD_SEGS, upper_bound
from nesting.scan import ScanPlacer


def load(path):
    lib = ctypes.CDLL(path)
    ptr, i32, f64 = ctypes.c_void_p, ctypes.c_int, ctypes.c_double
    lib.create.argtypes, lib.create.restype = [i32, ptr, ptr, ptr], ptr
    lib.release.argtypes, lib.release.restype = [ptr], None
    lib.extend.argtypes = [ptr, i32, ptr, i32, ptr, ptr, i32, f64, i32, i32, ptr, f64, i32, i32]
    lib.extend.restype = i32
    return lib


def packer_trace(problem, lib, genomes_seed):
    """Chạy một chuỗi lượt pack giống search (dùng lại phần đầu chung); ghi lại mọi pose kernel trả ra."""
    scan = ScanPlacer(problem, lib)
    out = []
    real = scan.fill
    scan.fill = lambda *a, **k: (r := real(*a, **k), out.append(tuple(p for p, _ in r)))[0]
    right, bbox = (build_orientations(problem, m, DEFAULT_DELTA, DEFAULT_QUAD_SEGS) for m in ("right", "bbox"))
    packer = Packer(problem, right, bbox, None, time.monotonic() + 3600, scan=scan)
    rnd = random.Random(genomes_seed)
    ub = upper_bound(problem)
    for n in sorted({max(1, int(0.8 * ub)), max(1, int(0.9 * ub)), ub}):
        g = packer.start_orders()[0]
        for _ in range(12):
            sets, score = packer.pack(n, g)
            out.append(("result", n, score, None if sets is None else len(sets)))
            g = packer.mutate(g, rnd)
    return out


def direct_lookahead(problem, lib):
    """Gọi extend trực tiếp với lookahead = 3 và kế hoạch xen kẽ nhiều loại (nhánh solver không dùng)."""
    scan = ScanPlacer(problem, lib)
    right = build_orientations(problem, "right", DEFAULT_DELTA, DEFAULT_QUAD_SEGS)
    rows, angles = [], []
    for k in range(3):
        for i, p in enumerate(problem.pieces):
            th = [o.theta for o in right[p.id]][:8]
            rows.append([i, len(th), scan._scale[p.id], 1.0 + k, -1, 0, 0, 0, 0])
            angles.append(th + [0.0] * (8 - len(th)))
    plan = np.ascontiguousarray(rows, dtype=np.float64)
    ang = np.ascontiguousarray(angles, dtype=np.float64)
    poses = np.empty((len(rows), 4))
    failed = np.zeros(len(problem.pieces), dtype=np.int32)
    n = lib.extend(
        scan._obj,
        0,
        poses.ctypes.data,
        len(rows),
        plan.ctypes.data,
        ang.ctypes.data,
        8,
        time.monotonic() + 3600,
        1,
        3,
        failed.ctypes.data,
        6000.0,
        -1,
        -1,
    )
    return poses[:n].tobytes(), failed.tobytes()


old, new = load(sys.argv[1]), load(sys.argv[2])
files = [f for f in sys.argv[3:] if f]
bad = 0
n_poses = 0
skipped = []
for f in files:
    prob = load_problem(f)
    if any(not v for v in build_orientations(prob, "right", DEFAULT_DELTA, DEFAULT_QUAD_SEGS).values()):
        skipped.append(f.rsplit("/", 1)[-1])
        continue  # solver cũng trả rỗng ngay cho đề này
    a, b = packer_trace(prob, old, 7), packer_trace(prob, new, 7)
    n_poses += sum(len(x) for x in a if x and x[0] != "result")
    da, db = direct_lookahead(prob, old), direct_lookahead(prob, new)
    if a != b or da != db:
        bad += 1
        print("MISMATCH", f, "packer" if a != b else "", "lookahead" if da != db else "")
print("skipped (piece fits no orientation):", skipped)
print(
    f"{len(files) - len(skipped)} files, {n_poses} poses compared: {'all identical' if not bad else str(bad) + ' mismatching files'}"
)
