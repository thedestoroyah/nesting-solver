import math

import numpy as np
import pytest
import shapely

from helpers import rect, rect_rotated
from nesting.geometry import (build_orientations, candidate_angles, circle_exterior,
                              inflate_exterior, make_orientation, rotate_points)
from nesting.model import PieceType, Problem

SQUARE_10 = [(0, 0), (10, 0), (10, 10), (0, 10)]
L_SHAPE = [(0, 0), (100, 0), (100, 20), (20, 20), (20, 100), (0, 100)]
# Hình vuông 20×20 có lối vào rộng 0.5 mm dẫn tới một hốc 5×5: buffer sẽ bịt lối vào, tạo lỗ.
BOTTLE = [(0, 0), (9.75, 0), (9.75, 5), (7.5, 5), (7.5, 10), (12.5, 10), (12.5, 5),
          (10.25, 5), (10.25, 0), (20, 0), (20, 20), (0, 20)]
POCKET_MIDPOINT = (10.0, 7.5)


def sample_offset_points(shape, d, n):
    """Điểm nằm đúng trên đường offset thật (cách biên đúng d, phía ngoài)."""
    poly = shapely.Polygon(shape)
    pts = []
    for vx, vy in shape:
        for t in np.linspace(0, 2 * math.pi, n, endpoint=False):
            p = (vx + d * math.cos(t), vy + d * math.sin(t))
            if poly.distance(shapely.Point(p)) >= d - 1e-9:
                pts.append(p)
    return pts


def test_rotate_90():
    assert np.allclose(rotate_points(np.array([[1.0, 0.0]]), math.pi / 2), [[0.0, 1.0]])


def test_orientation_normalized_and_sized():
    o = make_orientation(rect("R", 60, 80), math.pi / 2, 0.005, 4)
    assert np.allclose(o.exact.min(axis=0), 0) and (o.width, o.height) == pytest.approx((80, 60))


@pytest.mark.parametrize("shape", [SQUARE_10, L_SHAPE])
def test_inflate_covers_true_offset(shape):
    d = 0.505
    poly = shapely.Polygon(inflate_exterior(np.array(shape, dtype=float), d, 4))
    pts = sample_offset_points(shape, d, n=2000)
    assert pts and all(poly.covers(shapely.Point(p)) for p in pts)


def test_circle_exterior_covers_circle():
    poly = shapely.Polygon(circle_exterior(0, 0, 5.505))
    assert all(poly.covers(shapely.Point(5.505 * math.cos(t), 5.505 * math.sin(t)))
               for t in np.linspace(0, 2 * math.pi, 1000))


def test_inflate_fills_narrow_slot():
    poly = shapely.Polygon(inflate_exterior(np.array(BOTTLE, dtype=float), 0.505, 4))
    assert poly.covers(shapely.Point(POCKET_MIDPOINT))


def test_bbox_angle_aligns_rotated_rect():
    p = rect_rotated("R", 100, 20, math.radians(30))
    best = min((make_orientation(p, t, 0.005, 4) for t in candidate_angles(p, "bbox")),
               key=lambda o: o.width * o.height)
    assert best.width * best.height == pytest.approx(2000, rel=1e-6)


def test_right_mode_has_four_angles():
    assert len(candidate_angles(rect("R", 60, 80), "right")) == 4


def test_circle_has_single_angle():
    assert candidate_angles(PieceType("C", 1, None, 5.0), "bbox") == [0.0]


def test_long_piece_gets_diagonal_orientation():
    os_ = build_orientations(Problem(6000, 1500, (rect("LONG", 6100, 10),)), "right", 0.005, 4)
    assert os_["LONG"] and all(o.width <= 6000 and o.height <= 1500 for o in os_["LONG"])


def test_piece_that_never_fits_has_no_orientation():
    os_ = build_orientations(Problem(6000, 1500, (rect("HUGE", 7000, 1600),)), "right", 0.005, 4)
    assert os_["HUGE"] == []


def test_full_sheet_piece_fits_exactly():
    os_ = build_orientations(Problem(6000, 1500, (rect("FULL", 6000, 1500),)), "right", 0.005, 4)
    assert os_["FULL"]


def test_collinear_vertices_roundtrip():
    piece = PieceType("Q", 1, ((0, 0), (5, 0), (10, 0), (10, 10), (0, 10)), None)
    o = make_orientation(piece, 0.3, 0.005, 4)
    assert o.exact.shape == (5, 2)


DODECAGON = [(20 * math.cos(2 * math.pi * i / 12), 20 * math.sin(2 * math.pi * i / 12)) for i in range(12)]


@pytest.mark.parametrize("quad_segs", [4, 8])
def test_inflate_covers_offset_at_non_right_angles(quad_segs):   # góc quay 30°: GEOS làm tròn số đoạn cung
    ring = shapely.LinearRing(inflate_exterior(np.array(DODECAGON), 0.505, quad_segs))
    assert shapely.distance(shapely.Polygon(DODECAGON), ring) >= 0.505


def test_bent_long_piece_fits_at_swept_angle():   # thanh 6100 mm có mấu 40 mm: không vừa ở 2 góc chéo theo đường kính
    pts = ((0, 0), (6100, 0), (6100, 10), (10, 10), (10, 40), (0, 40))
    os_ = build_orientations(Problem(6000, 1500, (PieceType("BENT", 1, pts, None),)), "right", 0.005, 4)
    assert os_["BENT"] and all(o.width <= 6000 and o.height <= 1500 for o in os_["BENT"])
