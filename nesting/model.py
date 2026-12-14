"""Kiểu dữ liệu đề bài/lời giải, hằng số và các phép tính diện tích."""
import math
from dataclasses import dataclass

GAP = 1.0             # khe dao cắt tối thiểu giữa hai mảnh (mm)
EPS = 1e-6            # sai số checker chấp nhận (mm)
DEFAULT_DELTA = 0.005  # biên an toàn cộng thêm vào nửa khe khi nới hình (mm)
DEFAULT_QUAD_SEGS = 4  # số đoạn cho mỗi góc phần tư khi buffer bo tròn

Point = tuple[float, float]


@dataclass(frozen=True)
class PieceType:
    """Một loại mảnh rập: đa giác (vertices) hoặc hình tròn (radius), đúng một trong hai."""

    id: str
    quantity: int
    vertices: tuple[Point, ...] | None
    radius: float | None


@dataclass(frozen=True)
class Problem:
    """Đề bài: tấm vải L × W (mm) và các loại mảnh của một bộ."""

    L: int
    W: int
    pieces: tuple[PieceType, ...]


@dataclass(frozen=True)
class Placement:
    """Một mảnh đã đặt: vertices (đa giác, cùng thứ tự đỉnh đầu vào) hoặc center (hình tròn)."""

    set_id: int
    piece_id: str
    vertices: tuple[Point, ...] | None
    center: Point | None


def polygon_area(vertices) -> float:
    """Diện tích có dấu theo công thức dây giày; đỉnh ngược chiều kim đồng hồ cho giá trị dương."""
    n = len(vertices)
    return sum(vertices[i - 1][0] * vertices[i][1] - vertices[i][0] * vertices[i - 1][1]
               for i in range(n)) / 2


def piece_area(piece: PieceType) -> float:
    """Diện tích một mảnh (mm²)."""
    if piece.radius is not None:
        return math.pi * piece.radius ** 2
    return abs(polygon_area(piece.vertices))


def set_area(problem: Problem) -> float:
    """Tổng diện tích các mảnh của một bộ (A_bộ, mm²)."""
    return sum(p.quantity * piece_area(p) for p in problem.pieces)


def upper_bound(problem: Problem) -> int:
    """Cận trên số bộ chỉ xét diện tích: floor(L*W / A_bộ)."""
    return math.floor(problem.L * problem.W / set_area(problem))
