"""Hàm phụ và dữ liệu mẫu dùng chung giữa các file test."""
import math

from nesting.model import PieceType, Placement

# Hai ví dụ đầu ra trong đề thi (bộ R1×2 + C1).
EXAMPLE_N1 = [
    Placement(1, "R1", ((0, 0), (60, 0), (60, 80), (0, 80)), None),
    Placement(1, "R1", ((180, 0), (180, 60), (100, 60), (100, 0)), None),
    Placement(1, "C1", None, (260, 50)),
]
EXAMPLE_N2 = EXAMPLE_N1 + [
    Placement(2, "R1", ((400, 0), (460, 0), (460, 80), (400, 80)), None),
    Placement(2, "R1", ((580, 0), (580, 60), (500, 60), (500, 0)), None),
    Placement(2, "C1", None, (660, 50)),
]


def rect_pts(w, h):
    return ((0.0, 0.0), (float(w), 0.0), (float(w), float(h)), (0.0, float(h)))


def rect(id_, w, h, qty=1):
    return PieceType(id_, qty, rect_pts(w, h), None)


def rect_rotated(id_, w, h, theta, qty=1):
    c, s = math.cos(theta), math.sin(theta)
    return PieceType(id_, qty, tuple((c * x - s * y, s * x + c * y) for x, y in rect_pts(w, h)), None)
