"""Thời gian một lượt xếp trọn (không dùng lại phần đầu) bằng NFP và bằng kernel, cùng thứ tự, n = 80% cận trên.

Dùng: python tools/pass_speed.py FILE...
"""

import statistics as st
import sys
import time

from nesting.geometry import build_orientations
from nesting.grouped import Packer
from nesting.io import load_problem
from nesting.model import DEFAULT_DELTA, DEFAULT_QUAD_SEGS, upper_bound
from nesting.placer_nfp import NfpPlacer
from nesting.scan import ScanPlacer

ratios, nfp_t, scan_t = [], [], []
for path in sys.argv[1:]:
    prob = load_problem(path)
    right, bbox = (build_orientations(prob, m, DEFAULT_DELTA, DEFAULT_QUAD_SEGS) for m in ("right", "bbox"))
    n = max(1, int(0.8 * upper_bound(prob)))
    out = {}
    for name in ("nfp", "scan"):
        placer = NfpPlacer(DEFAULT_DELTA, DEFAULT_QUAD_SEGS)
        packer = Packer(
            prob,
            right,
            bbox,
            placer.place,
            time.monotonic() + 600,
            scan=ScanPlacer.create(prob) if name == "scan" else None,
        )
        order = packer.start_orders()[0]
        packer.pack(n, order)  # làm ấm bộ nhớ đệm (NFP, hình chiếu)
        packer.trail = []
        t = time.monotonic()
        packer.pack(n, order)
        out[name] = time.monotonic() - t
    nfp_t.append(out["nfp"])
    scan_t.append(out["scan"])
    ratios.append(out["nfp"] / out["scan"])
print(
    f"{len(ratios)} files: NFP full pass median {st.median(nfp_t):.2f} s, kernel {st.median(scan_t):.3f} s, "
    f"ratio median {st.median(ratios):.1f}x (min {min(ratios):.1f}x, max {max(ratios):.1f}x)"
)
