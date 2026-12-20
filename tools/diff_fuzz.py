"""Đề ngẫu nhiên: so hai bản solver về sập, hợp lệ, vượt giờ, số bộ.

Dùng: python tools/diff_fuzz.py chạy SỐ_ĐỀ RA.json [HẠN_GIÂY=6] [SEED,SEED,...]
      python tools/diff_fuzz.py so CŨ.json MỚI.json
Đo bản khác thì đặt PYTHONPATH tới thư mục chứa gói nesting của bản đó.
Mặc định đo phiên bản 6; đặt NESTING_ENGINE=v7 để đo phiên bản 7 (nên cho hạn từ 20 giây trở lên).
"""

import json
import math
import multiprocessing as mp
import os
import sys
import time
import warnings

import numpy as np


def problem(seed):
    import shapely

    from nesting.model import PieceType, Problem

    r = np.random.default_rng(seed)
    k = int(r.integers(1, 13))
    out = []
    for i in range(k):
        kind = r.choice(
            ["rect", "reg", "blob", "L", "C", "strip", "circle", "curve"],
            p=[0.15, 0.1, 0.2, 0.15, 0.1, 0.08, 0.07, 0.15],
        )
        s = float(np.exp(r.uniform(math.log(15), math.log(500))))
        rot = r.uniform(0, 2 * math.pi) * (r.random() < 0.5)
        if kind == "circle":
            out.append(PieceType(f"P{i}", int(r.integers(1, 4)), None, float(round(s / 2 + 1))))
            continue
        if kind == "rect":
            p = [(0, 0), (s, 0), (s, s * r.uniform(0.2, 1)), (0, 0)]
            p = [(0, 0), (s, 0), (s, p[2][1]), (0, p[2][1])]
        elif kind == "strip":
            w = r.uniform(1.5, 12)
            p = [(0, 0), (s, 0), (s, w), (0, w)]
        elif kind == "reg":
            n = int(r.integers(3, 60))
            p = [(s / 2 * math.cos(2 * math.pi * j / n), s / 2 * math.sin(2 * math.pi * j / n)) for j in range(n)]
        elif kind == "L":
            a, b = s * r.uniform(0.15, 0.5), s * r.uniform(0.15, 0.5)
            p = [(0, 0), (s, 0), (s, a), (b, a), (b, s), (0, s)]
        elif kind == "C":
            a, b = s * r.uniform(0.15, 0.3), s * r.uniform(0.15, 0.4)
            p = [(0, 0), (s, 0), (s, a), (b, a), (b, s - a), (s, s - a), (s, s), (0, s)]
        elif kind == "blob":
            n = int(r.integers(5, 257))
            q = s / 2 * (1 + r.uniform(-1, 1, n) * r.choice([0.03, 0.1, 0.3, 0.6]))
            t = np.arange(n) * 2 * math.pi / n
            p = np.c_[q * np.cos(t), q * np.sin(t)]
        else:
            n = int(r.integers(20, 257))
            t = np.arange(n) * 2 * math.pi / n
            q = s / 2 * (1 + 0.35 * np.cos(int(r.integers(2, 6)) * t + r.uniform(0, 6)))
            p = np.c_[q * np.cos(t), q * np.sin(t)]
        p = np.asarray(p, float)
        c, d = math.cos(rot), math.sin(rot)
        p = np.round(p @ np.array([[c, d], [-d, c]]), 6)
        if not shapely.Polygon(p).is_valid:
            p = np.array([(0, 0), (s, 0), (s, s), (0, s)], float)
        out.append(PieceType(f"P{i}", int(r.integers(1, 4)), tuple(map(tuple, p.tolist())), None))
    return Problem(6000, 1500, tuple(out))


def run(job):
    seed, limit = job
    warnings.simplefilter("ignore")
    if os.environ.get("NESTING_ENGINE") == "v7":
        from nesting.v7 import solve_v7 as solve
    else:
        from nesting.solver import solve
    from nesting.verify import verify

    p = problem(seed)
    t = time.time()
    try:
        out = solve(p, time_limit=limit)
        dt = time.time() - t
        v = verify(p, out)
        return seed, v.n, bool(v.valid), round(dt, 2), ""
    except Exception as e:
        return seed, -1, False, round(time.time() - t, 2), f"{type(e).__name__}: {str(e)[:80]}"


if __name__ == "__main__":
    if sys.argv[1] == "chạy":
        import nesting

        print(nesting.__path__[0][-60:])
        limit = float(sys.argv[4]) if len(sys.argv) > 4 else 6
        seeds = map(int, sys.argv[5].split(",")) if len(sys.argv) > 5 else range(int(sys.argv[2]))
        with mp.Pool(11) as pool:
            R = pool.map(run, [(s, limit) for s in seeds], chunksize=1)
        json.dump(R, open(sys.argv[3], "w"))
    else:
        A, B = ({r[0]: r for r in json.load(open(x))} for x in sys.argv[2:4])
        ok = [s for s in A if A[s][1] >= 0 and B[s][1] >= 0]
        print(
            len(A),
            "đề | sập:",
            sum(r[1] < 0 for r in A.values()),
            "→",
            sum(r[1] < 0 for r in B.values()),
            "| không hợp lệ:",
            sum(not r[2] for r in A.values()),
            "→",
            sum(not r[2] for r in B.values()),
            "| lâu nhất (s):",
            max(r[3] for r in A.values()),
            "→",
            max(r[3] for r in B.values()),
        )
        print(
            "tăng/bằng/giảm",
            sum(B[s][1] > A[s][1] for s in ok),
            sum(B[s][1] == A[s][1] for s in ok),
            sum(B[s][1] < A[s][1] for s in ok),
            "| tổng số bộ",
            sum(A[s][1] for s in ok),
            "→",
            sum(B[s][1] for s in ok),
            "| tỉ lệ n TB",
            round(float(np.mean([B[s][1] / max(1, A[s][1]) for s in ok])), 4),
        )
        worst = sorted(ok, key=lambda s: B[s][1] / max(1, A[s][1]))[:8]
        print("giảm nhiều nhất (seed, trước, sau):", [(s, A[s][1], B[s][1]) for s in worst])
        print("lỗi mới:", [B[s][4] for s in B if B[s][1] < 0][:5])
