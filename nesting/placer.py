"""Đặt một mảnh theo kiểu Bottom-Left: vị trí hợp lệ có mép phải nhỏ nhất, rồi thấp nhất."""
import math
import time
from dataclasses import dataclass
from typing import Sequence

import numpy as np
import shapely

from nesting.collision import CollisionIndex
from nesting.geometry import Orientation
from nesting.model import Placement

_CHUNK = 256          # số vị trí ứng viên kiểm tra mỗi lô
_SLIDE_ROUNDS = 3     # số lượt đẩy sát trái/xuống
_SLIDE_STEPS = 20     # số bước chia đôi mỗi lần đẩy
_SLIDE_BATCH = 4      # số bước chia đôi gộp trong một lô (phải là ước của _SLIDE_STEPS)
_GRID_DIVISOR = 3.0   # bước lưới = cạnh ngắn của mảnh / hệ số này
_MIN_GRID = 1.0       # bước lưới nhỏ nhất (mm)
_TOL = 1e-9


@dataclass(frozen=True)
class Region:
    """Vùng chữ nhật mà hình chính xác của mảnh phải nằm trọn bên trong."""

    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True, eq=False)
class Placed:
    """Một hướng đặt tại vị trí (x, y) (góc dưới-trái khung bao hình chính xác)."""

    orient: Orientation
    x: float
    y: float

    def exterior(self) -> np.ndarray:
        return self.orient.inflated + (self.x, self.y)

    def bounds(self) -> tuple[float, float, float, float]:
        """Khung bao hình nới (minx, miny, maxx, maxy)."""
        lo, hi = self.orient.inflated.min(axis=0), self.orient.inflated.max(axis=0)
        return lo[0] + self.x, lo[1] + self.y, hi[0] + self.x, hi[1] + self.y

    def translated(self, dx: float, dy: float) -> "Placed":
        return Placed(self.orient, self.x + dx, self.y + dy)

    def to_placement(self, set_id: int) -> Placement:
        o = self.orient
        if o.exact is None:
            return Placement(set_id, o.type_id, None, (o.center[0] + self.x, o.center[1] + self.y))
        pts = o.exact + (self.x, self.y)
        return Placement(set_id, o.type_id, tuple((float(a), float(b)) for a, b in pts), None)


def _axis_candidates(start: float, stop: float, edges, offset: float, step: float) -> np.ndarray:
    """Tọa độ ứng viên trên một trục: mép vùng, sát mép các mảnh đã đặt, và lưới đều."""
    if stop < start - _TOL:
        return np.empty(0)
    stop = max(stop, start)
    vals = np.concatenate([[start], np.asarray(edges, dtype=float) - offset,
                           np.arange(start, stop, step), [stop]])
    vals = vals[(vals >= start - _TOL) & (vals <= stop + _TOL)]
    return np.unique(np.clip(vals, start, stop))


def _free(o: Orientation, index: CollisionIndex, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Mảng bool: vị trí nào không va chạm. Lọc bằng lưới ô trước (~99% ứng viên va chạm), còn lại kiểm tra chính xác."""
    offsets = np.column_stack([xs, ys])
    free = ~index.surely_hits(o.probes, offsets)
    if free.any():
        free[free] = ~index.collides(shapely.polygons(o.inflated[None] + offsets[free][:, None]))
    return free


def _bisect_tree(lo: float, hi: float, levels: int) -> list[float]:
    """Mọi điểm giữa có thể gặp trong `levels` bước chia đôi, xếp kiểu heap (con của i là 2i+1, 2i+2)."""
    spans, mids = [(lo, hi)], []
    for i in range(2 ** levels - 1):
        a, b = spans[i]
        m = (a + b) / 2
        mids.append(m)
        spans += [(a, m), (m, b)]
    return mids


def _slide_axis(o: Orientation, index: CollisionIndex, x: float, y: float, axis: int, edge: float) -> float:
    """Tọa độ nhỏ nhất (theo trục axis) còn hợp lệ, tìm nhị phân giữa mép vùng và vị trí hiện tại."""
    def at(vals: list[float]) -> np.ndarray:
        v = np.array(vals)
        return _free(o, index, v, np.full(len(v), y)) if axis == 0 else _free(o, index, np.full(len(v), x), v)

    if at([edge])[0]:
        return edge
    lo, hi = edge, (x if axis == 0 else y)
    # Hỏi gộp mọi điểm giữa của vài bước liền nhau trong một lô: cùng kết quả với chia đôi từng bước, ít lần gọi hơn.
    for _ in range(_SLIDE_STEPS // _SLIDE_BATCH):
        mids = _bisect_tree(lo, hi, _SLIDE_BATCH)
        free, i = at(mids), 0
        while i < len(mids):
            lo, hi, i = (lo, mids[i], 2 * i + 1) if free[i] else (mids[i], hi, 2 * i + 2)
    return hi


def _slide(o: Orientation, index: CollisionIndex, region: Region, x: float, y: float) -> tuple[float, float]:
    """Đẩy vị trí hợp lệ (x, y) sát trái rồi sát xuống, lặp vài lượt; chỉ nhận vị trí không va chạm."""
    for _ in range(_SLIDE_ROUNDS):
        nx = _slide_axis(o, index, x, y, 0, region.x0)
        ny = _slide_axis(o, index, nx, y, 1, region.y0)
        if abs(nx - x) < _TOL and abs(ny - y) < _TOL:
            break
        x, y = nx, ny
    return x, y


def _first_free(o: Orientation, region: Region, index: CollisionIndex,
                obstacles: Sequence[Placed], x_limit: float, deadline: float) -> tuple[float, float] | None:
    """Vị trí hợp lệ đầu tiên theo thứ tự x tăng rồi y tăng, không vượt x_limit."""
    bounds = np.array([b.bounds() for b in obstacles]).reshape(-1, 4)
    imin = o.inflated.min(axis=0)
    step = max(_MIN_GRID, min(o.width, o.height) / _GRID_DIVISOR)
    xs = _axis_candidates(region.x0, min(region.x1 - o.width, x_limit), bounds[:, 2], imin[0], step)
    key = (id(o), region)
    xs = xs[xs >= index.scan_start.get(key, region.x0) - _TOL]
    ys = _axis_candidates(region.y0, region.y1 - o.height, bounds[:, 3], imin[1], step)
    if len(xs) == 0 or len(ys) == 0:
        return None
    for x in xs:
        for start in range(0, len(ys), _CHUNK):
            if time.monotonic() > deadline:
                return None
            chunk = ys[start:start + _CHUNK]
            free = _free(o, index, np.full(len(chunk), x), chunk)
            if free.any():
                index.scan_start[key] = float(x)
                return float(x), float(chunk[np.argmax(free)])
    if x_limit >= region.x1 - o.width:
        index.scan_start[key] = float("inf")  # không còn chỗ nào cho hướng này
    return None


def place_bottom_left(orients: Sequence[Orientation], region: Region, index: CollisionIndex,
                      obstacles: Sequence[Placed], deadline: float = math.inf) -> Placed | None:
    """Tìm vị trí đặt tốt nhất cho một mảnh trong region, tránh mọi hình nới trong index.

    Args:
        orients: các hướng đặt được phép của loại mảnh.
        region: vùng chứa (hình chính xác phải nằm trọn bên trong).
        index: chỉ mục va chạm; hàm không thêm gì vào index.
        obstacles: các mảnh đã đặt (dùng để sinh vị trí ứng viên sát mép chúng).
        deadline: mốc time.monotonic(); quá mốc thì dừng quét và trả None.

    Returns:
        Placed có (x + width, y) nhỏ nhất, hoặc None nếu không đặt được hoặc đã quá deadline.
    """
    if time.monotonic() > deadline:
        return None
    best: Placed | None = None
    best_key = (float("inf"), float("inf"))
    for o in orients:
        if o.width > region.x1 - region.x0 + _TOL or o.height > region.y1 - region.y0 + _TOL:
            continue
        pos = _first_free(o, region, index, obstacles, best_key[0] - o.width, deadline)
        if pos is None:
            continue
        x, y = _slide(o, index, region, *pos)
        key = (round(x + o.width, 6), round(y, 6))
        if key < best_key:
            best, best_key = Placed(o, x, y), key
    return best
