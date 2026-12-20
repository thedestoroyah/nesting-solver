"""Tốc độ và độ đúng: NFP quỹ đạo so với Clipper Minkowski, trên các cặp mảnh train (hình chính xác).

Dùng: python tools/nfp_speed.py (cần thêm pyclipper, và dữ liệu train ở ../ITHackathon/train).
"""

import random
import time
from pathlib import Path

import numpy as np
import pyclipper as pc
import shapely

from nesting.geometry import rotate_points
from nesting.io import load_problem
from nesting.nfp import _ccw, nfp

ROOT = Path(__file__).resolve().parents[1]

SC = 1000.0


def clipper_nfp(a, b):
    A, N = [[(round(x * SC), round(y * SC)) for x, y in q] for q in (_ccw(a), -_ccw(b))]
    c = pc.Pyclipper()
    c.AddPaths(pc.MinkowskiSum(N, A, True), pc.PT_SUBJECT, True)
    c.AddPath([(x + N[0][0], y + N[0][1]) for x, y in A], pc.PT_SUBJECT, True)
    # Clipper chỉ quét biên × biên, nên thiếu cả trường hợp a nằm lọt trong b: phải thêm b soi gương đặt tại a0.
    c.AddPath([(x + A[0][0], y + A[0][1]) for x, y in N], pc.PT_SUBJECT, True)
    return c.Execute(pc.CT_UNION, pc.PFT_NONZERO, pc.PFT_NONZERO)


def to_shape(paths):
    polys = [(pc.Area(p), shapely.make_valid(shapely.Polygon(np.array(p) / SC))) for p in paths]
    g = shapely.union_all([s for a, s in polys if a > 0])
    holes = [s for a, s in polys if a < -1e6]  # lỗ > 1 mm², như MIN_HOLE
    return shapely.difference(g, shapely.union_all(holes)) if holes else g


R = random.Random(1)
files = sorted((ROOT.parent / "ITHackathon" / "train").glob("set_*.json"))
rows = []
for _ in range(400):
    ps = load_problem(R.choice(files)).pieces
    p, q = R.choice(ps), R.choice(ps)
    a, b = np.array(p.vertices), rotate_points(np.array(q.vertices), R.choice([0, np.pi / 2, R.uniform(0, 6.28)]))
    t0 = time.perf_counter()
    g = nfp(a, b)
    t1 = time.perf_counter()
    paths = clipper_nfp(a, b)
    t2 = time.perf_counter()
    h = to_shape(paths)
    rows.append(
        (
            len(a) * len(b),
            1e3 * (t1 - t0),
            1e3 * (t2 - t1),
            shapely.symmetric_difference(g, h).area / h.area,
            shapely.hausdorff_distance(g.boundary, h.boundary),
        )
    )
r = np.array(rows)
for lo, hi in ((0, 200), (200, 1000), (1000, 3000), (3000, 99999)):
    s = r[(r[:, 0] >= lo) & (r[:, 0] < hi)]
    if len(s):
        print(
            f"n·m {lo}-{hi}: {len(s)} cặp, trung vị quỹ đạo {np.median(s[:, 1]):.2f} ms / Clipper "
            f"{np.median(s[:, 2]):.2f} ms, lâu nhất {s[:, 1].max():.1f} / {s[:, 2].max():.1f} ms"
        )
print(f"tổng {r[:, 1].sum():.0f} / {r[:, 2].sum():.0f} ms")
print(
    "sai khác diện tích lớn nhất",
    r[:, 3].max(),
    "| Hausdorff lớn nhất (mm)",
    r[:, 4].max(),
    "| cặp Hausdorff > 0,01 mm:",
    int((r[:, 4] > 0.01).sum()),
)
