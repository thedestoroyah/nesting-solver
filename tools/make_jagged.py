"""Sinh đề có mảnh lởm chởm hoặc nhiều đỉnh (tới 256) để thử độ bền của solver.

Dùng: python tools/make_jagged.py THƯ_MỤC_JAGGED [THƯ_MỤC_DENSE [THƯ_MỤC_NOISY]]
Cần dữ liệu train của Ban Tổ chức ở ../ITHackathon/train. Tập `jagged14` gồm cả JAGGED và NOISY.
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely

TRAIN = Path(__file__).resolve().parents[2] / "ITHackathon" / "train"
rng = np.random.default_rng(2026)


def blob(n, noise, r):
    a = np.arange(n) * 2 * math.pi / n
    q = r * (1 + rng.uniform(-noise, noise, n))
    return np.c_[q * np.cos(a), q * np.sin(a)]


def comb(teeth, w, h, base=10.0):
    p, pts = w / teeth, [(0.0, 0.0), (w, 0.0)]
    for i in range(teeth):
        x = w - i * p
        pts += [(x, h), (x - p / 2, h), (x - p / 2, base), (x - p, base)]
    pts[-1] = (0.0, base)
    return np.array(pts)


def hook(n, r, width, turn):
    """Móc câu cong: rất lõm, nhiều đỉnh."""
    t = np.linspace(0, turn, n // 2)
    return np.vstack(
        [np.c_[(r + width) * np.cos(t), (r + width) * np.sin(t)], np.c_[r * np.cos(t), r * np.sin(t)][::-1]]
    )


def resampled(vertices, n, jitter):
    """Lấy lại mẫu đường viền thành n điểm có rung tay, giống rập số hóa bằng máy quét (rung tối đa 15% khoảng cách điểm)."""
    ring = shapely.Polygon(vertices).exterior
    base = shapely.get_coordinates(shapely.line_interpolate_point(ring, np.arange(n) / n, normalized=True))
    jitter = min(jitter, 0.15 * ring.length / n)
    for attempt in range(60):
        pts = base + rng.normal(0, jitter * 0.9**attempt, base.shape)  # mỗi lần hỏng thì rung nhẹ bớt
        if shapely.Polygon(pts).is_valid:
            return pts
    raise RuntimeError("không lấy lại mẫu được viền hợp lệ")


def piece(i, pts, qty=1):
    poly = shapely.Polygon(pts)
    assert poly.is_valid and len(pts) <= 256, (i, shapely.is_valid_reason(poly))
    pts = pts if poly.exterior.is_ccw else pts[::-1]
    return {"id": f"P{i}", "quantity": qty, "vertices": [[round(float(x), 6), round(float(y), 6)] for x, y in pts]}


def scanned(name, jitter):
    ps = json.loads((TRAIN / name).read_text())["pieces"]
    return [piece(i, resampled(p["vertices"], 256, jitter), p["quantity"]) for i, p in enumerate(ps)]


CASES = {
    "rang_luoc_252": [
        piece(0, comb(63, 500.0, 200.0), 2),
        piece(1, comb(63, 300.0, 150.0), 2),
        piece(2, comb(40, 200.0, 100.0), 4),
    ],
    "blob256_8loai": [piece(i, blob(256, 0.3, r), 2) for i, r in enumerate(np.linspace(40, 140, 8))],
    "blob64_10loai": [piece(i, blob(64, 0.3, r), 2) for i, r in enumerate(np.linspace(40, 140, 10))],
    "blob40_30loai": [piece(i, blob(40, 0.3, r)) for i, r in enumerate(np.linspace(30, 130, 30))],
    "blob20_30loai": [piece(i, blob(20, 0.5, r)) for i, r in enumerate(np.linspace(30, 130, 30))],
    "quet256_321_rung0.3": scanned("set_000321.json", 0.3),
    "quet256_119_rung0.5": scanned("set_000119.json", 0.5),
    "tron_lan_30loai": [
        piece(i, blob(int(rng.integers(5, 257)), float(rng.uniform(0, 0.5)), float(rng.uniform(30, 130))))
        for i in range(27)
    ]
    + [{"id": f"C{i}", "quantity": 1, "radius": r} for i, r in enumerate((20, 45, 90))],
    "moc_cau_120": [
        piece(0, hook(120, 120, 40, 4.5), 2),
        piece(1, hook(120, 60, 30, 5.0), 3),
        piece(2, blob(64, 0.02, 50), 2),
    ],
}
# Rập train thật nhưng số hóa dày hơn: 256 điểm mỗi mảnh, không rung hoặc rung nhẹ. Ghi vào THƯ_MỤC_RA_2 nếu có.
DENSE = {
    f"day256_{f}_rung{j}": scanned(f"set_{f}.json", j)
    for f, j in (
        ("000119", 0),
        ("000321", 0),
        ("000403", 0),
        ("000074", 0),
        ("000119", 0.05),
        ("000403", 0.05),
        ("000465", 0.05),
        ("000604", 0.1),
        ("000355", 0.1),
    )
}
# Viền rất nhiễu (rung tới ~1,2 mm): không giống rập thật, chỉ để thử trường hợp xấu. Ghi vào THƯ_MỤC_RA_3 nếu có.
L300 = [(0, 0), (300, 0), (300, 60), (60, 60), (60, 300), (0, 300)]
NOISY = {f"nhieu256_{f}": scanned(f"set_{f}.json", 1.2) for f in ("000119", "000403", "000321", "000604")}
NOISY["nhieu256_chuL"] = [
    piece(0, resampled(L300, 256, 1.0), 2),
    piece(1, np.array([(0, 0), (90, 0), (90, 90), (0, 90)], float), 2),
]
for folder, cases in zip(sys.argv[1:], (CASES, DENSE, NOISY)):
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    for name, pieces in cases.items():
        (out / f"{name}.json").write_text(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}))
        print(name, "loại", len(pieces), "mảnh", sum(p["quantity"] for p in pieces))
