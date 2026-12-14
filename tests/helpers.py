"""Hàm phụ và dữ liệu mẫu dùng chung giữa các file test."""
from nesting.model import Placement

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
