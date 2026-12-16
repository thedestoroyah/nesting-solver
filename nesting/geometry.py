"""Hình học của mảnh: xoay, hình nới an toàn, tập góc thử và các hướng đặt (Orientation)."""
import math
from dataclasses import dataclass
from functools import cached_property

import numpy as np
import shapely

from nesting.model import GAP, PieceType, Problem, piece_area

_ANGLE_TOL = 1e-9
_FIT_TOL = 1e-9       # dung sai khi so kích thước mảnh với tấm vải
_CIRCLE_SEGS = 32     # số cạnh của đa giác bao ngoài hình tròn
_INFLATE_RETRIES = 5  # số lần nới thêm nếu đo lại vẫn thiếu khoảng d
_SWEEP_STEP_DEG = 0.25  # bước quét góc cho mảnh chỉ vừa khi xoay chéo
_PROBES = 32            # số điểm dò trên viền, và số điểm dò (xấp xỉ) trong lòng hình nới
_SWEEP_KEEP = 2         # số góc quét giữ lại (mỗi góc kèm bản xoay thêm π)


@dataclass(frozen=True, eq=False)
class Orientation:
    """Một hướng đặt của một loại mảnh, chuẩn hóa để khung bao hình chính xác bắt đầu tại (0, 0).

    Đặt hướng này tại (x, y) nghĩa là đỉnh chính xác = exact + (x, y) (hoặc tâm = center + (x, y)).
    inflated là vỏ ngoài của hình nới g/2 + delta trong cùng hệ tọa độ, dùng để kiểm tra va chạm.
    """

    type_id: str
    theta: float
    exact: np.ndarray | None
    center: tuple[float, float] | None
    radius: float | None
    width: float
    height: float
    inflated: np.ndarray
    area: float

    @cached_property
    def probes(self) -> np.ndarray:
        """Các điểm (p, 2) thuộc hình nới (đều trên viền + lưới bên trong), cho CollisionIndex.surely_hits."""
        poly = shapely.Polygon(self.inflated)
        ring = shapely.get_coordinates(shapely.line_interpolate_point(
            poly.exterior, np.arange(_PROBES) / _PROBES, normalized=True))
        step = math.sqrt(poly.area / _PROBES)
        lo, hi = self.inflated.min(axis=0), self.inflated.max(axis=0)
        grid = np.stack(np.meshgrid(np.arange(lo[0] + step / 2, hi[0], step),
                                    np.arange(lo[1] + step / 2, hi[1], step)), axis=-1).reshape(-1, 2)
        return np.vstack([ring, grid[shapely.contains_xy(poly, grid)]])


def _cos_sin(theta: float) -> tuple[float, float]:
    # Làm tròn về 0/±1 khi góc là bội của 90° để kích thước không lệch vài ulp so với tấm vải.
    c, s = math.cos(theta), math.sin(theta)
    return (round(c) if abs(c - round(c)) < 1e-15 else c,
            round(s) if abs(s - round(s)) < 1e-15 else s)


def rotate_points(pts: np.ndarray, theta: float) -> np.ndarray:
    """Xoay các điểm (n, 2) quanh gốc tọa độ một góc theta (rad, ngược chiều kim đồng hồ)."""
    c, s = _cos_sin(theta)
    return pts @ np.array([[c, s], [-s, c]])


def inflate_distance(d: float, quad_segs: int) -> float:
    """Khoảng buffer bo tròn cần dùng để đa giác thu được vẫn chứa trọn offset thật khoảng d.

    Buffer bo tròn của Shapely đặt đỉnh cung trên đường tròn nên dây cung lọt vào trong offset thật.
    GEOS làm tròn số đoạn cung nên một đoạn có thể dài tới 1,5 lần pi/(2*quad_segs).
    """
    return d / math.cos(3 * math.pi / (8 * quad_segs))


def inflate_exterior(pts: np.ndarray, d: float, quad_segs: int) -> np.ndarray:
    """Vỏ ngoài của hình nới chứa trọn offset thật khoảng d của đa giác pts.

    Nới theo inflate_distance, rồi đo lại khoảng cách thật và nới thêm nếu vẫn thiếu.
    Bỏ lỗ (nếu có) vì coi lỗ là đặc thì vẫn an toàn.

    Raises:
        RuntimeError: không đạt được khoảng nới d sau vài lần thử (không nên xảy ra).
    """
    poly = shapely.Polygon(pts)
    dist = inflate_distance(d, quad_segs)
    for _ in range(_INFLATE_RETRIES):
        ring = poly.buffer(dist, quad_segs=quad_segs).exterior
        got = shapely.distance(poly, shapely.LinearRing(ring))
        if got >= d:
            return np.asarray(ring.coords)[:-1]
        dist += (d - got) * 1.01 + 1e-9
    raise RuntimeError(f"không nới được hình đủ {d} mm")


def circle_exterior(cx: float, cy: float, r: float, n: int = _CIRCLE_SEGS) -> np.ndarray:
    """n-giác đều bao ngoài hình tròn tâm (cx, cy) bán kính r."""
    big = r / math.cos(math.pi / n)
    t = np.arange(n) * 2 * math.pi / n
    return np.column_stack([cx + big * np.cos(t), cy + big * np.sin(t)])


def _dedupe_angles(angles) -> list[float]:
    out: list[float] = []
    for a in angles:
        a = a % (2 * math.pi)
        if all(min(abs(a - b), 2 * math.pi - abs(a - b)) > _ANGLE_TOL for b in out):
            out.append(a)
    return out


def candidate_angles(piece: PieceType, mode: str) -> list[float]:
    """Tập góc thử của một loại mảnh.

    Args:
        mode: "right" (bội của 90°) hoặc "bbox" (thêm 4 góc đưa khung bao nhỏ nhất về song song trục).
    """
    if piece.radius is not None:
        return [0.0]
    right = [k * math.pi / 2 for k in range(4)]
    if mode == "right":
        return right
    if mode != "bbox":
        raise ValueError(f"angle mode không hợp lệ: {mode!r}")
    mrr = np.asarray(shapely.minimum_rotated_rectangle(shapely.Polygon(piece.vertices)).exterior.coords)
    dx, dy = mrr[1] - mrr[0]
    base = -math.atan2(dy, dx)
    return _dedupe_angles(right + [base + k * math.pi / 2 for k in range(4)])


def make_orientation(piece: PieceType, theta: float, delta: float, quad_segs: int) -> Orientation:
    """Tính hướng đặt của mảnh khi xoay theta; d = GAP/2 + delta là khoảng nới."""
    d = GAP / 2 + delta
    if piece.radius is not None:
        r = piece.radius
        return Orientation(piece.id, 0.0, None, (r, r), r, 2 * r, 2 * r,
                           circle_exterior(r, r, r + d), piece_area(piece))
    rotated = rotate_points(np.asarray(piece.vertices, dtype=float), theta)
    exact = rotated - rotated.min(axis=0)
    width, height = exact.max(axis=0)
    return Orientation(piece.id, theta, exact, None, None, float(width), float(height),
                       inflate_exterior(exact, d, quad_segs), piece_area(piece))


def _swept_angles(piece: PieceType, problem: Problem) -> list[float]:
    """Quét góc trên [0, π) để tìm góc mà khung bao của mảnh vừa tấm vải (dùng khi các góc thường đều không vừa).

    Trả tối đa _SWEEP_KEEP góc có khung bao nhỏ nhất, mỗi góc kèm bản xoay thêm π.
    """
    hull = np.asarray(shapely.Polygon(piece.vertices).convex_hull.exterior.coords)[:-1]
    found = []
    for t in np.radians(np.arange(0.0, 180.0, _SWEEP_STEP_DEG)):
        w, h = np.ptp(rotate_points(hull, float(t)), axis=0)
        if w <= problem.L and h <= problem.W:
            found.append((w * h, float(t)))
    best = [t for _, t in sorted(found)[:_SWEEP_KEEP]]
    return best + [t + math.pi for t in best]


def build_orientations(problem: Problem, mode: str, delta: float,
                       quad_segs: int) -> dict[str, list[Orientation]]:
    """Các hướng đặt vừa tấm vải của từng loại mảnh; loại không vừa ở góc nào ứng với danh sách rỗng."""
    def fits(o: Orientation) -> bool:
        return o.width <= problem.L + _FIT_TOL and o.height <= problem.W + _FIT_TOL

    result: dict[str, list[Orientation]] = {}
    for piece in problem.pieces:
        orients = [o for t in candidate_angles(piece, mode)
                   if fits(o := make_orientation(piece, t, delta, quad_segs))]
        if not orients and piece.vertices is not None:
            orients = [o for t in _swept_angles(piece, problem)
                       if fits(o := make_orientation(piece, t, delta, quad_segs))]
        result[piece.id] = orients
    return result
