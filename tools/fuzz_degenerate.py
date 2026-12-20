"""Đầu vào suy biến (mảnh tí hon, viền tự cắt, đỉnh trùng nhau...): solver có sập không, lời giải có hợp lệ không.

Dùng: python tools/fuzz_degenerate.py, hoặc thêm NESTING_ENGINE=v7 để thử phiên bản 7. Nên đặt `ulimit -v 5000000` trước: lỗi cấp bộ nhớ ở đây từng làm hết RAM.
"""

import math
import os
import time
import warnings

import numpy as np

import nesting
from nesting.model import PieceType, Problem
from nesting.solver import solve
from nesting.v7 import solve_v7
from nesting.verify import verify

V7 = os.environ.get("NESTING_ENGINE") == "v7"

warnings.simplefilter("ignore")
R = ((0.0, 0.0), (60.0, 0.0), (60.0, 80.0), (0.0, 80.0))
ok = PieceType("OK", 2, R, None)
rng = np.random.default_rng(0)


def P(pts, q=1, i="X"):
    return PieceType(i, q, tuple((float(x), float(y)) for x, y in pts), None)


walk = np.cumsum(rng.normal(0, 3, (200, 2)), axis=0)
C = {
    "tam giác siêu nhỏ 1e-4": P([(0, 0), (1e-4, 0), (0, 1e-4)]),
    "tam giác nhỏ 1e-3": P([(0, 0), (1.2e-3, 0), (0, 1.2e-3)]),
    "vuông 0,01 mm": P([(0, 0), (0.01, 0), (0.01, 0.01), (0, 0.01)]),
    "dải mỏng 0,001 × 300": P([(0, 0), (300, 0), (300, 0.001), (0, 0.001)]),
    "dải mỏng 0,0005 × 300": P([(0, 0), (300, 0), (300, 0.0005), (0, 0.0005)]),
    "diện tích 0 (thẳng hàng)": P([(0, 0), (50, 0), (100, 0)]),
    "mọi đỉnh trùng nhau": P([(5, 5)] * 4),
    "nơ bướm tự cắt": P([(0, 0), (100, 100), (100, 0), (0, 100)]),
    "gai độ dày 0": P([(0, 0), (100, 0), (100, 50), (150, 50), (100, 50), (100, 100), (0, 100)]),
    "viền tự cắt ngẫu nhiên": P(walk),
    "thuận chiều kim đồng hồ": P(list(R)[::-1]),
    "lặp đỉnh liên tiếp 5 lần": P([(0, 0)] * 5 + [(90, 0), (90, 90), (0, 90)]),
    "hai phần nối ở một đỉnh": P([(0, 0), (50, 0), (50, 50), (100, 50), (100, 100), (50, 100), (50, 50), (0, 50)]),
    "hình tròn r = 1": PieceType("C", 1, None, 1.0),
    "hình tròn r = 749": PieceType("C", 1, None, 749.0),
    "tọa độ rất lớn": P([(1e7 + x, 1e7 + y) for x, y in R]),
    "96 điểm thẳng hàng trên cạnh": P([(i, 0) for i in range(97)] + [(96, 50), (0, 50)]),
    "256 điểm, cạnh 0,002 mm": P(
        [(50 + 0.08 * math.cos(2 * math.pi * i / 256), 50 + 0.08 * math.sin(2 * math.pi * i / 256)) for i in range(256)]
    ),
}
print(nesting.__path__[0][-70:])
for name, piece in C.items():
    for tag, pieces in (("một mình", (piece,)), ("+ chữ nhật", (piece, ok))):
        p = Problem(6000, 1500, pieces)
        t = time.time()
        try:
            out = solve_v7(p, time_limit=8) if V7 else solve(p, time_limit=1.5)
            r = verify(p, out)
            res = f"n={r.n} {'hợp lệ' if r.valid else 'SAI'}"
        except Exception as e:
            res = f"SẬP {type(e).__name__}: {str(e)[:60]}"
        print(f"{name:32} {tag:11} {res}  ({time.time() - t:.1f} s)", flush=True)
