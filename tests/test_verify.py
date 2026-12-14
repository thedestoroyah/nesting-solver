import math

import pytest

from helpers import EXAMPLE_N1, EXAMPLE_N2
from nesting.model import PieceType, Placement, Problem, set_area
from nesting.verify import verify

SQ = ((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0))
TRI = ((0.0, 0.0), (10.0, 0.0), (0.0, 3.0))


def prob(*pieces):
    return Problem(6000, 1500, tuple(pieces))


def prob_sq(qty):
    return prob(PieceType("S", qty, SQ, None))


def prob_tri():
    return prob(PieceType("T", 1, TRI, None))


def prob_circle(r, qty):
    return prob(PieceType("C", qty, None, r))


def prob_sq_and_circle():
    return prob(PieceType("S", 1, SQ, None), PieceType("C", 1, None, 5))


def square_at(x, y, set_id=1):
    return Placement(set_id, "S", tuple((px + x, py + y) for px, py in SQ), None)


def two_squares(dx):
    return [square_at(0, 0), square_at(dx, 0)]


def _rot(pts, deg, tx, ty):
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return tuple((c * x - s * y + tx, s * x + c * y + ty) for x, y in pts)


def rotated_tri(deg):
    return [Placement(1, "T", _rot(TRI, deg, 100, 100), None)]


def mirrored_tri():
    return [Placement(1, "T", tuple((-x + 100, y + 100) for x, y in TRI), None)]


def cyclic_tri():
    moved = tuple((x + 100, y + 100) for x, y in TRI)
    return [Placement(1, "T", moved[1:] + moved[:1], None)]


def circles(dist):
    return [Placement(1, "C", None, (5, 5)), Placement(1, "C", None, (5 + dist, 5))]


def sq_and_circle(cx):
    return [square_at(0, 0), Placement(1, "C", None, (cx, 5))]


def test_example_n1_valid(example_problem):
    r = verify(example_problem, EXAMPLE_N1)
    assert r.valid and r.n == 1


def test_example_n2_valid(example_problem):
    r = verify(example_problem, EXAMPLE_N2)
    assert r.valid and r.n == 2
    assert r.waste_area == pytest.approx(6000 * 1500 - 2 * set_area(example_problem))


def test_empty_is_valid(example_problem):
    r = verify(example_problem, [])
    assert r.valid and r.n == 0 and r.waste_area == 9_000_000


def test_gap_exactly_1mm_ok():
    assert verify(prob_sq(qty=2), two_squares(dx=11.0)).valid


def test_gap_0_999_rejected():
    r = verify(prob_sq(qty=2), two_squares(dx=10.999))
    assert not r.valid and r.n == 0 and r.bad_sets == {1}


def test_rotated_37_degrees_accepted():
    assert verify(prob_tri(), rotated_tri(37.0)).valid


def test_mirrored_rejected():
    assert not verify(prob_tri(), mirrored_tri()).valid


def test_reject_cyclic_shift():
    assert not verify(prob_tri(), cyclic_tri()).valid


def test_out_of_sheet_rejected():
    assert not verify(prob_sq(qty=1), [square_at(-0.01, 0)]).valid


def test_missing_piece_set_not_counted():
    r = verify(prob_sq(qty=2), [square_at(0, 0)])
    assert r.n == 0 and not r.valid


def test_circle_gap_ok_and_bad():
    assert verify(prob_circle(5, qty=2), circles(11.0)).valid
    assert not verify(prob_circle(5, qty=2), circles(10.5)).valid


def test_circle_polygon_gap():
    assert verify(prob_sq_and_circle(), sq_and_circle(cx=16.0)).valid
    assert not verify(prob_sq_and_circle(), sq_and_circle(cx=15.9)).valid


def test_violation_only_drops_offending_set():
    sets = [square_at(0, 0, 1), square_at(100, 0, 1), square_at(200, 0, 2), square_at(210.5, 0, 2)]
    r = verify(prob_sq(qty=2), sets)
    assert not r.valid and r.n == 1 and r.bad_sets == {2}


def test_large_circles_gap_violation_caught():    # r = 700, khe thật 0.5 mm, hướng nối tâm lệch nửa đoạn cung
    p = prob_circle(700, qty=2)
    t = math.pi / 64
    pl = [Placement(1, "C", None, (700, 700)),
          Placement(1, "C", None, (700 + 1400.5 * math.cos(t), 700 + 1400.5 * math.sin(t)))]
    assert not verify(p, pl).valid


def test_nan_circle_center_rejected():
    assert not verify(prob_circle(5, qty=1), [Placement(1, "C", None, (float("nan"), 5.0))]).valid


def test_nan_polygon_vertex_rejected_without_crash():
    bad = Placement(1, "S", ((float("nan"), 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)), None)
    assert not verify(prob_sq(qty=1), [bad]).valid
