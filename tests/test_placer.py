import numpy as np
import pytest
import shapely

from helpers import index_with, orients_of, place_at, place_many, problem_of, rect, rect_pts
from nesting.collision import CollisionIndex
from nesting.placer import Region, place_bottom_left
from nesting.verify import verify

L_SHAPE_100 = [(0, 0), (100, 0), (100, 20), (20, 20), (20, 100), (0, 100)]
SQ_AT_0 = np.array(rect_pts(10, 10))
SQ_AT_50 = SQ_AT_0 + 50


def test_first_piece_at_origin():
    p = place_bottom_left(orients_of(rect("A", 60, 80)), Region(0, 0, 6000, 1500), CollisionIndex(), [])
    assert (p.x, p.y) == pytest.approx((0, 0))


def test_pieces_keep_gap_and_pass_verify():
    placed = place_many(rect("A", 60, 80), 20, Region(0, 0, 6000, 1500))
    assert verify(problem_of(rect("A", 60, 80), qty=20), [p.to_placement(1) for p in placed]).valid


def test_too_big_returns_none():
    assert place_bottom_left(orients_of(rect("A", 200, 200)), Region(0, 0, 100, 100), CollisionIndex(), []) is None


def test_small_piece_goes_into_L_hollow():
    l_placed = place_at(L_SHAPE_100, 0, 0)
    sq = place_bottom_left(orients_of(rect("S", 30, 30)), Region(0, 0, 100, 100), index_with(l_placed), [l_placed])
    assert sq is not None and sq.x >= 20 and sq.y >= 20


def test_collision_index_truncate():
    idx = CollisionIndex()
    idx.add(SQ_AT_0)
    idx.add(SQ_AT_50)
    idx.truncate(1)
    assert idx.size == 1 and not idx.collides(shapely.polygons([SQ_AT_50]))[0]


def test_translated_and_to_placement_circle():
    from nesting.geometry import make_orientation
    from nesting.model import PieceType
    from nesting.placer import Placed
    p = Placed(make_orientation(PieceType("C", 1, None, 5.0), 0.0, 0.005, 4), 10, 20).translated(1, 2)
    assert p.to_placement(3).center == pytest.approx((16, 27)) and p.to_placement(3).set_id == 3


def test_place_returns_none_after_deadline():
    import time
    p = place_bottom_left(orients_of(rect("A", 60, 80)), Region(0, 0, 6000, 1500), CollisionIndex(), [],
                          deadline=time.monotonic() - 1)
    assert p is None
