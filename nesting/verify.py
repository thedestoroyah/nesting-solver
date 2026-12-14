"""Checker cục bộ, cài độc lập với solver, theo mục "Quy ước hình học" của đề thi.

Chạy: python -m nesting verify INPUT OUTPUT
"""
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Sequence

import numpy as np
import shapely
from shapely import STRtree

from nesting.model import EPS, GAP, Placement, Problem, set_area

# Lọc cặp rộng hơn khe để không sót cặp có hình tròn (buffer nằm lọt trong hình tròn thật).
_FILTER_MARGIN = 1.0


@dataclass(frozen=True)
class VerifyReport:
    """Kết quả kiểm tra: valid = không có lỗi nào; n = số bộ đủ mảnh và không vi phạm."""

    valid: bool
    n: int
    waste_area: float
    utilization: float
    errors: tuple[str, ...]
    bad_sets: frozenset[int]


def fit_rigid(src: np.ndarray, dst: np.ndarray) -> float:
    """Độ lệch lớn nhất (mm) giữa dst và bản xoay + dời khớp nhất của src (phép quay số phức)."""
    p = src[:, 0] + 1j * src[:, 1]
    q = dst[:, 0] + 1j * dst[:, 1]
    pc, qc = p - p.mean(), q - q.mean()
    r = np.sum(qc * np.conj(pc))
    rot = r / abs(r) if abs(r) > 0 else 1.0
    return float(np.max(np.abs(rot * pc + q.mean() - q)))


@dataclass(frozen=True)
class _Shape:
    idx: int
    set_id: int
    poly: shapely.Geometry | None   # hình chính xác của đa giác
    center: tuple[float, float] | None
    radius: float | None

    def filter_geom(self):
        if self.poly is not None:
            return self.poly
        # Đa giác bao ngoài (buffer mặc định 64 cạnh nội tiếp nên chia cho cos(pi/64)) để không sót cặp.
        return shapely.Point(self.center).buffer(self.radius / math.cos(math.pi / 64) + 1e-9)


def _distance(a: _Shape, b: _Shape) -> float:
    if a.poly is not None and b.poly is not None:
        return shapely.distance(a.poly, b.poly)
    if a.poly is None and b.poly is None:
        return math.dist(a.center, b.center) - a.radius - b.radius
    circle, poly = (a, b) if a.poly is None else (b, a)
    return shapely.Point(circle.center).distance(poly.poly) - circle.radius


def _check_piece(problem, idx, pl, pieces, errors, bad) -> _Shape | None:
    """Kiểm tra loại hình, phép xoay cứng, nằm trong vải; trả hình nếu hợp lệ."""
    piece = pieces.get(pl.piece_id)
    tag = f"#{idx} ({pl.piece_id}, bộ {pl.set_id})"
    if piece is None:
        errors.append(f"{tag}: loại mảnh không tồn tại")
        bad.add(pl.set_id)
        return None
    lo, hi_x, hi_y = -EPS, problem.L + EPS, problem.W + EPS
    if piece.radius is not None:
        if pl.center is None or pl.vertices is not None:
            errors.append(f"{tag}: hình tròn phải nộp center")
            bad.add(pl.set_id)
            return None
        (cx, cy), r = pl.center, piece.radius
        if not (math.isfinite(cx) and math.isfinite(cy)):
            errors.append(f"{tag}: tọa độ tâm không phải số hữu hạn")
            bad.add(pl.set_id)
            return None
        if cx - r < lo or cy - r < lo or cx + r > hi_x or cy + r > hi_y:
            errors.append(f"{tag}: ra ngoài tấm vải")
            bad.add(pl.set_id)
        return _Shape(idx, pl.set_id, None, (cx, cy), r)
    if pl.vertices is None or len(pl.vertices) != len(piece.vertices):
        errors.append(f"{tag}: sai số đỉnh hoặc thiếu vertices")
        bad.add(pl.set_id)
        return None
    dst = np.asarray(pl.vertices, dtype=float)
    if not np.isfinite(dst).all():
        errors.append(f"{tag}: tọa độ đỉnh không phải số hữu hạn")
        bad.add(pl.set_id)
        return None
    if fit_rigid(np.asarray(piece.vertices, dtype=float), dst) > EPS:
        errors.append(f"{tag}: không phải bản xoay + dời của đa giác gốc")
        bad.add(pl.set_id)
        return None
    if dst[:, 0].min() < lo or dst[:, 1].min() < lo or dst[:, 0].max() > hi_x or dst[:, 1].max() > hi_y:
        errors.append(f"{tag}: ra ngoài tấm vải")
        bad.add(pl.set_id)
    return _Shape(idx, pl.set_id, shapely.Polygon(dst), None, None)


def _check_gaps(shapes: list[_Shape], errors, bad) -> None:
    geoms = [s.filter_geom() for s in shapes]
    if not geoms:
        return
    left, right = STRtree(geoms).query(geoms, predicate="dwithin", distance=GAP + _FILTER_MARGIN)
    for i, j in zip(left, right):
        if i >= j:
            continue
        a, b = shapes[i], shapes[j]
        d = _distance(a, b)
        if d < GAP - EPS:
            errors.append(f"#{a.idx} và #{b.idx}: cách nhau {d:.6f} mm < {GAP} mm")
            bad.update((a.set_id, b.set_id))


def _check_sets(problem, placements, errors, bad) -> set[int]:
    need = {p.id: p.quantity for p in problem.pieces}
    counts: dict[int, Counter] = defaultdict(Counter)
    for pl in placements:
        counts[pl.set_id][pl.piece_id] += 1
    for sid, cnt in counts.items():
        if dict(cnt) != need:
            errors.append(f"bộ {sid}: không đủ hoặc thừa mảnh")
            bad.add(sid)
    return set(counts)


def verify(problem: Problem, placements: Sequence[Placement]) -> VerifyReport:
    """Kiểm tra mọi ràng buộc của đề cho một lời giải.

    Args:
        problem: đề bài.
        placements: các mảnh đã đặt (rỗng là hợp lệ, n = 0).

    Returns:
        VerifyReport; valid chỉ True khi không có lỗi nào.
    """
    errors: list[str] = []
    bad: set[int] = set()
    pieces = {p.id: p for p in problem.pieces}
    shapes = [s for i, pl in enumerate(placements)
              if (s := _check_piece(problem, i, pl, pieces, errors, bad)) is not None]
    _check_gaps(shapes, errors, bad)
    all_sets = _check_sets(problem, placements, errors, bad)
    n = len(all_sets - bad)
    a_set, total = set_area(problem), problem.L * problem.W
    return VerifyReport(not errors, n, total - n * a_set, n * a_set / total,
                        tuple(errors), frozenset(bad))
