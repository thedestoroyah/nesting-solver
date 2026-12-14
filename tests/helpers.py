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


def orients_of(piece, mode="right"):
    from nesting.geometry import build_orientations
    from nesting.model import Problem
    return build_orientations(Problem(6000, 1500, (piece,)), mode, 0.005, 4)[piece.id]


def place_at(points, x, y, id_="P"):
    from nesting.geometry import make_orientation
    from nesting.placer import Placed
    return Placed(make_orientation(PieceType(id_, 1, tuple(points), None), 0.0, 0.005, 4), x, y)


def index_with(*placed):
    from nesting.collision import CollisionIndex
    idx = CollisionIndex()
    for p in placed:
        idx.add(p.exterior())
    return idx


def place_many(piece, count, region):
    from nesting.collision import CollisionIndex
    from nesting.placer import place_bottom_left
    idx, placed, orients = CollisionIndex(), [], orients_of(piece)
    for _ in range(count):
        p = place_bottom_left(orients, region, idx, placed)
        assert p is not None
        idx.add(p.exterior())
        placed.append(p)
    return placed


def problem_of(piece, qty):
    from nesting.model import Problem
    return Problem(6000, 1500, (PieceType(piece.id, qty, piece.vertices, piece.radius),))


def to_placements(sets):
    return [p.to_placement(i) for i, s in enumerate(sets, start=1) for p in s]


def run_pack(problem, region, max_sets, index=None, deadline=None):
    import time

    from nesting.collision import CollisionIndex
    from nesting.geometry import build_orientations
    from nesting.sequential import pack_sets, piece_sequence
    orients = build_orientations(problem, "right", 0.005, 4)
    seq = piece_sequence(problem, orients, "area_desc")
    idx = CollisionIndex() if index is None else index
    end = time.monotonic() + 60 if deadline is None else deadline
    return pack_sets(orients, seq, region, idx, [], max_sets, end)


def far_future():
    import time
    return time.monotonic() + 1e6


def tile_problem(problem, k, h):
    from nesting.geometry import build_orientations
    from nesting.sequential import piece_sequence
    from nesting.tiling import pack_module, tile
    orients = build_orientations(problem, "right", 0.005, 4)
    module = pack_module(orients, piece_sequence(problem, orients, "area_desc"), k, h, problem.L, far_future())
    assert module is not None
    return tile(module, problem.L, problem.W, far_future())[0]


def regular_polygon(n, r):
    return tuple((r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n))
