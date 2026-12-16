"""Hướng 1 của spec: xếp k bộ thành một khối trong dải bề rộng h, rồi nhân bản khối dọc tấm vải."""
import time
from dataclasses import dataclass

import numpy as np
import shapely

from nesting.collision import CollisionIndex
from nesting.geometry import Orientation
from nesting.placer import Placed, Region, place_bottom_left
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
                L: int, deadline: float, place=place_bottom_left) -> Module | None:
    """Xếp k bộ vào dải Region(0, 0, L, h) bằng hàm đặt mảnh place; trả None nếu không đủ k bộ."""
    sets = pack_sets(orients, seq, Region(0, 0, L, h), CollisionIndex(), [], k, deadline, place)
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


def _rotated_orient(o: Orientation, orients: dict[str, list[Orientation]]) -> Orientation | None:
    """Hướng đặt xoay thêm 180° của o (hình tròn: chính nó); None nếu không có trong danh sách."""
    if o.exact is None:
        return o
    target = (o.theta + np.pi) % (2 * np.pi)
    for c in orients[o.type_id]:
        if abs((c.theta - target + np.pi) % (2 * np.pi) - np.pi) < 1e-9:
            return c
    return None


def rotate_module(module: Module, orients: dict[str, list[Orientation]]) -> Module | None:
    """Khối xoay 180° quanh tâm khung bao: mảnh (o, x, y) thành (o + 180°, length − x − w, height − y − h)."""
    sets = []
    for s in module.sets:
        out = []
        for p in s:
            r = _rotated_orient(p.orient, orients)
            if r is None:
                return None
            out.append(Placed(r, module.length - p.x - p.orient.width, module.height - p.y - p.orient.height))
        sets.append(tuple(out))
    return Module(tuple(sets), module.length, module.height)


def _min_offset(a: Module, b: Module, axis: int, other: float, deadline: float) -> float:
    """Khoảng dời nhỏ nhất theo trục axis (0 = x, 1 = y) để b (lệch `other` theo trục kia) không chạm a."""
    index = CollisionIndex()
    for p in a.pieces():
        index.add(p.exterior())
    bp = b.pieces()
    lo, hi = 0.0, (a.length if axis == 0 else a.height) + 2.0   # cách hẳn khung bao a: chắc chắn không chạm
    shift = (lambda t: (t, other)) if axis == 0 else (lambda t: (other, t))
    for _ in range(_SHIFT_STEPS):
        if time.monotonic() > deadline:
            break
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _module_collides(index, bp, *shift(mid)) else (lo, mid)
    return hi


def pair_modules(a: Module, b: Module, L: int, W: int, deadline: float) -> list[Module]:
    """Ghép a với b (thường là a xoay 180°) thành khối đôi: b cạnh a theo x, hoặc b trên a theo y (vài độ lệch ngang)."""
    out = []
    candidates = [(0, 0.0)] + [(1, f * a.length) for f in (0.0, 0.25, 0.5)]
    for axis, other in candidates:
        if time.monotonic() > deadline:
            break
        t = _min_offset(a, b, axis, other, deadline)
        dx, dy = (t, other) if axis == 0 else (other, t)
        moved = tuple(tuple(p.translated(dx, dy) for p in s) for s in b.sets)
        pieces = a.pieces() + [p for s in moved for p in s]
        length = max(p.x + p.orient.width for p in pieces)
        height = max(p.y + p.orient.height for p in pieces)
        if length <= L + _TOL and height <= W + _TOL:
            out.append(Module(a.sets + moved, length, height))
    return out
