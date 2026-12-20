"""Sinh 13 đề hình học khó (hình tròn, đa giác 256 cạnh, dải mỏng, mảnh dài hơn khổ vải...) để thử độ bền.

Dùng: python tools/make_hard.py THƯ_MỤC_RA
"""

import json
import math
import random
import sys
from pathlib import Path

from indep_check import signed_area


def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def reg(n, r):
    return [[r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)] for i in range(n)]


def star(n, R, r):
    return [
        [(R if i % 2 == 0 else r) * math.cos(math.pi * i / n), (R if i % 2 == 0 else r) * math.sin(math.pi * i / n)]
        for i in range(2 * n)
    ]


def lshape(a, b, t):
    return [[0, 0], [a, 0], [a, t], [t, t], [t, b], [0, b]]


def cshape(w, h, t):
    return [[0, 0], [w, 0], [w, t], [t, t], [t, h - t], [w, h - t], [w, h], [0, h]]


def ccw(v):
    return v if signed_area(v) > 0 else v[::-1]


def pieces_many_types():
    rnd, out = random.Random(7), []
    for i in range(30):
        kind = rnd.choice(["rect", "reg", "star", "L"])
        v = {
            "rect": rect(rnd.randint(30, 300), rnd.randint(20, 200)),
            "reg": reg(rnd.randint(5, 40), rnd.randint(15, 120)),
            "star": star(rnd.randint(4, 10), rnd.randint(40, 120), rnd.randint(15, 35)),
            "L": lshape(rnd.randint(80, 250), rnd.randint(80, 250), rnd.randint(15, 40)),
        }[kind]
        out.append({"id": f"t{i}", "quantity": 2 if i < 10 else 1, "vertices": ccw(v)})
    return out


CASES = {
    "circles_small": [{"id": "C", "quantity": 3, "radius": 40}, {"id": "R", "quantity": 1, "vertices": rect(120, 50)}],
    "circles_large": [
        {"id": "C", "quantity": 2, "radius": 300},
        {"id": "R", "quantity": 1, "vertices": rect(400, 200)},
    ],
    "gon256_r100": [{"id": "P", "quantity": 2, "vertices": reg(256, 100)}],
    "gon256_r250_plus": [
        {"id": "P", "quantity": 1, "vertices": reg(256, 250)},
        {"id": "R", "quantity": 2, "vertices": rect(60, 40)},
    ],
    "long_diagonal": [
        {"id": "LONG", "quantity": 1, "vertices": rect(6100, 10)},
        {"id": "R", "quantity": 2, "vertices": rect(100, 100)},
    ],
    "thin_strips": [
        {"id": "S", "quantity": 6, "vertices": rect(2000, 5)},
        {"id": "R", "quantity": 4, "vertices": rect(50, 50)},
    ],
    "dodecagons": [{"id": "D", "quantity": 10, "vertices": reg(12, 20)}],
    "many_types_30": pieces_many_types(),
    "L_shapes_nest": [
        {"id": "L", "quantity": 4, "vertices": lshape(300, 300, 60)},
        {"id": "S", "quantity": 4, "vertices": rect(80, 80)},
    ],
    "C_shapes": [
        {"id": "C", "quantity": 4, "vertices": cshape(200, 160, 30)},
        {"id": "S", "quantity": 6, "vertices": rect(60, 60)},
    ],
    "stars": [
        {"id": "S", "quantity": 6, "vertices": star(8, 120, 40)},
        {"id": "R", "quantity": 3, "vertices": rect(90, 60)},
    ],
    "oversized_empty": [{"id": "H", "quantity": 1, "vertices": rect(7000, 1600)}],
    "many_small_40": [{"id": f"s{i}", "quantity": 1, "vertices": rect(30, 30)} for i in range(40)],
}

if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name, pieces in CASES.items():
        (out / f"{name}.json").write_text(json.dumps({"L": 6000, "W": 1500, "pieces": pieces}))
        print(name, "loại", len(pieces), "mảnh", sum(p["quantity"] for p in pieces))
