import time

import numpy as np
import pytest
import shapely

from helpers import index_with, orients_of, place_at, place_many, problem_of, rect, rect_pts, regular_polygon
from nesting.collision import CollisionIndex
from nesting.placer import Placed, Region, place_bottom_left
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
    p = place_bottom_left(orients_of(rect("A", 60, 80)), Region(0, 0, 6000, 1500), CollisionIndex(), [],
                          deadline=time.monotonic() - 1)
    assert p is None


def test_crowded_sheet_stops_soon_after_deadline():
    """Hết giờ là dừng ngay, không đợi tô xong lưới ô cho hàng nghìn mảnh viền gồ ghề đã nằm sẵn trên tấm."""
    jagged = [(x * (1 + 0.03 * (i % 2)), y * (1 + 0.03 * (i % 2))) for i, (x, y) in enumerate(regular_polygon(256, 14))]
    o = place_at(jagged, 0, 0).orient
    placed = [Placed(o, 30.0 * i, 30.0 * j) for i in range(100) for j in range(49)]
    index = index_with(*placed)
    start = time.monotonic()
    place_bottom_left([o], Region(0, 0, 6000, 1500), index, placed, deadline=start + 0.2)
    assert time.monotonic() - start < 1.0


def test_surely_hits_never_rejects_a_free_position():
    """Bộ lọc lưới ô chỉ được loại vị trí thật sự va chạm (so với kiểm tra chính xác), và phải loại được phần lớn."""
    l_placed, sq = place_at(L_SHAPE_100, 30.3, 40.7), orients_of(rect("S", 30, 30))[0]
    idx = index_with(l_placed)
    offsets = np.random.default_rng(0).uniform(-40, 160, size=(4000, 2))
    exact = idx.collides(shapely.polygons(sq.inflated[None] + offsets[:, None]))
    sure = idx.surely_hits(sq.probes, offsets)
    assert not (sure & ~exact).any()
    assert sure.sum() >= 0.6 * exact.sum()


def test_surely_hits_follows_truncate():
    idx, probe, at_50 = CollisionIndex(), np.array([[5.0, 5.0]]), np.array([[50.0, 50.0]])
    idx.add(SQ_AT_0)
    idx.add(SQ_AT_50)
    assert idx.surely_hits(probe, at_50)[0]
    idx.truncate(1)
    assert not idx.surely_hits(probe, at_50)[0]
    idx.add(SQ_AT_50)
    assert idx.surely_hits(probe, at_50)[0]


def test_probes_lie_inside_inflated_shape():
    o = place_at(L_SHAPE_100, 0, 0).orient
    poly = shapely.Polygon(o.inflated).buffer(1e-9)
    assert len(o.probes) >= 16 and shapely.covers(poly, shapely.points(o.probes)).all()


def test_placer_result_unchanged_by_grid_filter(monkeypatch):
    region = Region(0, 0, 600, 300)
    fast = [(p.x, p.y, p.orient.theta) for p in place_many(rect("A", 61, 83), 12, region)]
    monkeypatch.setattr(CollisionIndex, "surely_hits", lambda self, probes, offs: np.zeros(len(offs), dtype=bool))
    assert fast == [(p.x, p.y, p.orient.theta) for p in place_many(rect("A", 61, 83), 12, region)]
