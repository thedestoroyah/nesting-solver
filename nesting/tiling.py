"""Hướng 1 của spec: xếp k bộ thành một khối trong dải bề rộng h, rồi nhân bản khối dọc tấm vải."""
import time
from dataclasses import dataclass

import numpy as np
import shapely

from nesting.collision import CollisionIndex
from nesting.geometry import Orientation
from nesting.placer import Placed, Region
from nesting.sequential import pack_sets

_SHIFT_STEPS = 30   # số vòng tìm kiếm nhị phân cho khoảng dời
_TOUCH = 1e-6       # cộng vào cận trên để hai khung bao không chạm nhau
_TOL = 1e-9


@dataclass(frozen=True, eq=False)
class Module:
    """Một khối gồm nhiều bộ; length/height là khung bao hình chính xác của cả khối."""

    sets: tuple[tuple[Placed, ...], ...]
    length: float
    height: float

    def pieces(self) -> list[Placed]:
        return [p for s in self.sets for p in s]


def pack_module(orients: dict[str, list[Orientation]], seq: list[str], k: int, h: float,
                L: int, deadline: float) -> Module | None:
    """Xếp k bộ vào dải Region(0, 0, L, h); trả None nếu không đủ k bộ."""
    sets = pack_sets(orients, seq, Region(0, 0, L, h), CollisionIndex(), [], k, deadline)
    if len(sets) < k:
        return None
    pieces = [p for s in sets for p in s]
    length = max(p.x + p.orient.width for p in pieces)
    height = max(p.y + p.orient.height for p in pieces)
    return Module(tuple(tuple(s) for s in sets), length, height)


def _module_collides(index: CollisionIndex, pieces: list[Placed], dx: float, dy: float) -> bool:
    # Các mảnh có số đỉnh khác nhau nên không dùng được shapely.polygons dạng mảng 3 chiều.
    polys = np.array([shapely.Polygon(p.exterior() + (dx, dy)) for p in pieces], dtype=object)
    return bool(index.collides(polys).any())


def min_shift(module: Module, axis: str, deadline: float) -> float:
    """Khoảng dời nhỏ nhất theo trục "x" hoặc "y" để khối và bản dời của nó không chạm nhau."""
    if axis not in ("x", "y"):
        raise ValueError(f"axis không hợp lệ: {axis!r}")
    pieces = module.pieces()
    index = CollisionIndex()
    for p in pieces:
        index.add(p.exterior())
    coords = np.vstack([p.exterior() for p in pieces])
    col = 0 if axis == "x" else 1
    lo, hi = 0.0, float(coords[:, col].max() - coords[:, col].min()) + _TOUCH
    for _ in range(_SHIFT_STEPS):
        if time.monotonic() > deadline:
            break
        mid = (lo + hi) / 2
        hit = _module_collides(index, pieces, mid, 0.0) if axis == "x" else _module_collides(index, pieces, 0.0, mid)
        lo, hi = (mid, hi) if hit else (lo, mid)
    return hi


def tile(module: Module, L: int, W: int, deadline: float) -> tuple[list[list[Placed]], CollisionIndex]:
    """Đặt các bản sao của khối tại (i*dx, j*dy) khi khối còn nằm trong vải.

    Bản sao va chạm với hình đã đặt thì bị bỏ qua. Trả các bộ đã đặt và chỉ mục va chạm
    (để lấp chỗ trống tiếp).
    """
    index = CollisionIndex()
    sets: list[list[Placed]] = []
    dx, dy = min_shift(module, "x", deadline), min_shift(module, "y", deadline)
    pieces = module.pieces()
    j = 0
    while j * dy + module.height <= W + _TOL:
        i = 0
        while i * dx + module.length <= L + _TOL:
            if time.monotonic() > deadline:
                return sets, index
            ox, oy = i * dx, j * dy
            if not _module_collides(index, pieces, ox, oy):
                for p in pieces:
                    index.add(p.exterior() + (ox, oy))
                sets.extend([p.translated(ox, oy) for p in s] for s in module.sets)
            i += 1
        j += 1
    return sets, index
