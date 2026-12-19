"""Xếp gom theo loại mảnh: đặt n bộ một lúc, tìm thứ tự loại, bỏ cuộc đúng lúc."""
import time

import pytest

from helpers import far_future, rect, regular_polygon, to_placements
from nesting.geometry import build_orientations
from nesting.grouped import Packer, search_grouped, unique_orients
from nesting.io import load_problem
from nesting.model import PieceType, Problem, piece_area, upper_bound
from nesting.placer import Placed
from nesting.placer_nfp import NfpPlacer
from nesting.verify import verify

TWO_RECTS = Problem(6000, 1500, (rect("A", 700, 300, qty=2), rect("B", 200, 150)))
ORDER = (("A", "all"), ("B", "all"))


def packer_of(problem, deadline=None):
    right, bbox = (build_orientations(problem, m, 0.005, 4) for m in ("right", "bbox"))
    return Packer(problem, right, bbox, NfpPlacer(0.005, 4).place, deadline or far_future())


def run_search(problem, seconds, n_best=0, place=None):
    """Chạy search_grouped, trả danh sách các lời giải nó báo (mỗi cái là danh sách bộ)."""
    found, end = [], time.monotonic() + seconds
    packer = packer_of(problem, end)
    if place:
        packer.place = place
    search_grouped(packer, n_best, upper_bound(problem), found.append)
    return found


def test_pack_returns_complete_valid_sets():
    sets, score = packer_of(TWO_RECTS).pack(12, ORDER)
    assert len(sets) == 12 and verify(TWO_RECTS, to_placements(sets)).valid
    assert score == pytest.approx(12 * (2 * 700 * 300 + 200 * 150))


def test_pack_places_all_copies_of_a_type_before_the_next():
    """24 bản sao của A phải nằm đúng chỗ như khi tấm chỉ có A."""
    sets, _ = packer_of(TWO_RECTS).pack(12, ORDER)
    alone, _ = packer_of(Problem(6000, 1500, (rect("A", 700, 300, qty=2),))).pack(12, (("A", "all"),))
    spots = [sorted((p.x, p.y) for s in x for p in s if p.orient.type_id == "A") for x in (sets, alone)]
    assert spots[0] == spots[1]


def test_pack_scores_what_fits_when_the_sheet_is_too_small():
    sets, score = packer_of(TWO_RECTS).pack(20, ORDER)   # cần 9,0 m² mảnh trên tấm 9 m²: không thể đủ khe
    assert sets is None and 0 < score < 20 * (2 * 700 * 300 + 200 * 150)


def test_pack_gives_up_early_when_it_cannot_reach_the_score():
    packer = packer_of(TWO_RECTS)
    full = 20 * (2 * 700 * 300 + 200 * 150)
    sets, score = packer.pack(20, ORDER, at_least=full)
    assert sets is None and score < full and len(packer.trail) == 0   # dừng ngay ở loại đầu, không đặt B


def test_pack_resumes_from_shared_prefix_with_same_result():
    packer = packer_of(TWO_RECTS)
    packer.pack(12, ORDER)
    resumed, _ = packer.pack(12, (("A", "all"), ("B", "a")))
    fresh, _ = packer_of(TWO_RECTS).pack(12, (("A", "all"), ("B", "a")))
    spot = [[(p.orient.type_id, p.orient.theta, p.x, p.y) for s in x for p in s] for x in (resumed, fresh)]
    assert spot[0] == spot[1]


def test_pack_reports_timeout():
    assert packer_of(TWO_RECTS, time.monotonic() - 1).pack(12, ORDER) == (None, None)


def test_unique_orients_drops_same_shapes():
    right = build_orientations(TWO_RECTS, "right", 0.005, 4)
    assert len(unique_orients(right["A"])) == 2
    tri = PieceType("T", 1, ((0.0, 0.0), (90.0, 0.0), (0.0, 40.0)), None)
    assert len(unique_orients(build_orientations(Problem(6000, 1500, (tri,)), "right", 0.005, 4)["T"])) == 4


def test_search_finds_good_layout_for_real_pattern(train_dir):
    problem = load_problem(train_dir / "set_000062.json")
    found = run_search(problem, 15)
    assert len(found[-1]) >= 25   # cách xếp khối cần 100 s để được 26 bộ
    assert all(verify(problem, to_placements(s)).valid for s in found)
    assert [len(s) for s in found] == sorted({len(s) for s in found})


def test_search_only_reports_better_than_known():
    assert all(len(s) > 15 for s in run_search(TWO_RECTS, 4, n_best=15))


def test_search_gives_up_when_a_pass_is_too_slow():
    """Một lượt quá lâu so với hạn thì trả quyền sớm, để cách xếp khối còn giờ."""
    start = time.monotonic()
    found = run_search(TWO_RECTS, 4, place=lambda orients, *a: time.sleep(0.1) or Placed(orients[0], 0, 0))
    assert not found and time.monotonic() - start < 2.5


def test_search_stops_and_says_so_when_every_order_was_tried():
    start = time.monotonic()
    problem = Problem(6000, 1500, (PieceType("H", 1, regular_polygon(6, 340), None),))
    assert search_grouped(packer_of(problem, start + 30), 0, upper_bound(problem), lambda sets: None) is True
    assert time.monotonic() - start < 10


def test_search_says_no_when_time_ran_out():
    assert search_grouped(packer_of(TWO_RECTS, time.monotonic() + 1), 0, 19, lambda sets: None) is False
