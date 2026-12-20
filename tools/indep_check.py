"""Checker thứ hai, viết lại từ đầu, KHÔNG import nesting: chỉ json + numpy + shapely.

Kiểm tra: phép đẳng cự (khoảng cách mọi cặp đỉnh giữ nguyên) và không lật (dấu diện tích), nằm trong vải,
khe >= 1 mm mọi cặp, mỗi bộ đủ mảnh. Dùng: python tools/indep_check.py input.json output.json
"""

import json
import sys
from collections import Counter, defaultdict

import numpy as np
import shapely
from shapely import STRtree

TOL = 1e-6


def signed_area(v):
    return sum(v[i - 1][0] * v[i][1] - v[i][0] * v[i - 1][1] for i in range(len(v))) / 2


def check(inp, out):
    P = json.load(open(inp))
    L, W = P["L"], P["W"]
    need = {p["id"]: p["quantity"] for p in P["pieces"]}
    spec = {p["id"]: p for p in P["pieces"]}
    errs, geoms, info, sets = [], [], [], defaultdict(Counter)
    for i, q in enumerate(json.load(open(out))["placements"]):
        p = spec.get(q["piece_id"])
        if p is None:
            errs.append(f"#{i}: id lạ")
            continue
        sets[q["set_id"]][q["piece_id"]] += 1
        if "radius" in p:
            (cx, cy), r = q["center"], p["radius"]
            if min(cx - r, cy - r) < -TOL or cx + r > L + TOL or cy + r > W + TOL:
                errs.append(f"#{i}: tròn ra ngoài vải")
            geoms.append(shapely.box(cx - r, cy - r, cx + r, cy + r))
            info.append(("c", cx, cy, r))
            continue
        src, dst = np.array(p["vertices"], float), np.array(q["vertices"], float)
        if src.shape != dst.shape:
            errs.append(f"#{i}: sai số đỉnh")
            geoms.append(shapely.Point(0, 0))
            info.append(None)
            continue
        d1 = np.linalg.norm(src[:, None] - src[None], axis=2)
        d2 = np.linalg.norm(dst[:, None] - dst[None], axis=2)
        if np.abs(d1 - d2).max() > 3 * TOL:
            errs.append(f"#{i}: không đẳng cự")
        if signed_area(src.tolist()) * signed_area(dst.tolist()) <= 0:
            errs.append(f"#{i}: bị lật")
        if dst.min() < -TOL or dst[:, 0].max() > L + TOL or dst[:, 1].max() > W + TOL:
            errs.append(f"#{i}: ra ngoài vải")
        geoms.append(shapely.Polygon(dst))
        info.append(("p",))
    if geoms:
        a, b = STRtree(geoms).query(geoms, predicate="dwithin", distance=2.0)
        for i, j in zip(a, b):
            if i >= j or info[i] is None or info[j] is None:
                continue
            gi, gj = info[i], info[j]
            if gi[0] == "c" and gj[0] == "c":
                d = np.hypot(gi[1] - gj[1], gi[2] - gj[2]) - gi[3] - gj[3]
            elif gi[0] == "c" or gj[0] == "c":
                c, pg = (gi, geoms[j]) if gi[0] == "c" else (gj, geoms[i])
                d = shapely.Point(c[1], c[2]).distance(pg) - c[3]
            else:
                d = geoms[i].distance(geoms[j])
            if d < 1.0 - TOL:
                errs.append(f"#{i}/#{j}: khe {d:.6f}")
    complete = [s for s, c in sets.items() if dict(c) == need]
    if len(complete) != len(sets):
        errs.append("có bộ thiếu/thừa mảnh")
    return {"valid": not errs, "n": len(complete), "errors": errs[:3]}


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1], sys.argv[2]), ensure_ascii=False))
