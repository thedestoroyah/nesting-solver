"""Đề cực đoan (hàng nghìn mảnh nhỏ, có loại viền gồ ghề): solve vượt hạn bao lâu?

Dùng: python tools/extreme.py HẠN_GIÂY [TÊN_ĐỀ ...]
"""

import math
import sys
import time
import warnings

import numpy as np

import nesting
from nesting import solver
from nesting.model import PieceType, Problem, upper_bound


def poly(n, r, noise=0.0, seed=0):
    g, t = np.random.default_rng(seed), np.arange(n) * 2 * math.pi / n
    q = r * (1 + noise * g.uniform(-1, 1, n))
    return tuple(map(tuple, np.round(np.c_[q * np.cos(t), q * np.sin(t)], 6).tolist()))


CASES = {
    "tròn_r3": [PieceType("C", 1, None, 3.0)],
    "tròn_r10": [PieceType("C", 1, None, 10.0)],
    "tròn_r20": [PieceType("C", 1, None, 20.0)],
    "cn_20x10": [PieceType("R", 1, ((0.0, 0.0), (20.0, 0.0), (20.0, 10.0), (0.0, 10.0)), None)],
    "đa_giác_256_r15": [PieceType("P", 1, poly(256, 15, 0.03), None)],
    "đa_giác_256_r40": [PieceType("P", 1, poly(256, 40, 0.03), None)],
    "30_loại_nhỏ": [PieceType(f"P{i}", 1, poly(40, 8 + i / 3, 0.1, i), None) for i in range(30)],
    "8_loại_vừa": [PieceType(f"P{i}", 2, poly(96, 20 + i, 0.05, i), None) for i in range(8)],
}

if __name__ == "__main__":
    warnings.simplefilter("ignore")
    print(nesting.__path__)
    limit, finalize, found = float(sys.argv[1]), solver._finalize, []
    solver._finalize = lambda *a: found.append(time.monotonic()) or finalize(*a)
    for name in sys.argv[2:] or CASES:
        p, start = Problem(6000, 1500, tuple(CASES[name])), time.monotonic()
        out = solver.solve(p, time_limit=limit)
        total = time.monotonic() - start
        print(
            f"{name:18} cận trên {upper_bound(p):>7}  {len({q.set_id for q in out}):>6} bộ {len(out):>7} mảnh  "
            f"tìm xong {found[-1] - start:6.1f} s  tổng {total:6.1f} s  vượt {total - limit:+5.1f} s",
            flush=True,
        )
