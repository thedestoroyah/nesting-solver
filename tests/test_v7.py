"""Phiên bản 7: lời giải hợp lệ, không bao giờ quá hạn cứng, và còn nghiệm khi bộ giải con treo, sập hoặc thiếu."""
import json
import os
import signal
import time

import pytest

import nesting.v7 as v7
from helpers import rect
from nesting.io import load_problem, loads_placements
from nesting.model import PieceType, Problem
from nesting.phase15.patterns import Patterns
from nesting.phase15.rigid import Pieces
from nesting.verify import verify

KIT = Problem(6000, 1500, (PieceType("L", 2, ((0.0, 0.0), (400.0, 0.0), (400.0, 120.0), (130.0, 120.0),
                                             (130.0, 300.0), (0.0, 300.0)), None),
                           rect("A", 250, 90, qty=3), rect("B", 700, 300), rect("C", 500, 420),
                           rect("D", 310, 260, qty=2), PieceType("O", 1, None, 45.0)))
LONG = Problem(6000, 1500, (rect("LONG", 6100, 10), rect("R", 100, 100, qty=2)))

TINY = Problem(6000, 1500, tuple(rect(f"P{i}", 40 + i, 25) for i in range(8)))


def one_set(problem) -> bytes:
    """Một bộ xếp thẳng hàng, dùng làm nghiệm giả đã lưu."""
    out, x = [], 0.0
    for p in problem.pieces:
        for _ in range(p.quantity):
            if p.radius is not None:
                out.append({"set_id": 1, "piece_id": p.id, "center": [x + p.radius, p.radius]})
                x += 2 * p.radius + 2
            else:
                out.append({"set_id": 1, "piece_id": p.id, "vertices": [[a + x, b] for a, b in p.vertices]})
                x += max(a for a, _ in p.vertices) + 2
    return json.dumps({"placements": out}).encode()


def sets_in(problem, raw: bytes) -> int:
    report = verify(problem, loads_placements(raw))
    assert report.valid, report.errors[:2]
    return report.n


def test_solves_ordinary_problem():
    assert v7.engine_share(KIT) == 1.0
    assert sets_in(KIT, v7.solve_raw(KIT, time_limit=18)) >= 5


def test_long_diagonal_piece_gets_angles_that_fit():
    p = Pieces(v7._to_dict(LONG))
    angles = Patterns(p).contact_angles[0]
    assert angles and all(p.project((0, 0.0, 0.0, a)) is not None for a in angles)


def test_ordinary_piece_keeps_its_original_angles(monkeypatch):
    p = Pieces(v7._to_dict(KIT))
    monkeypatch.setattr("nesting.phase15.patterns.fitting", lambda *a: pytest.fail("không được đổi góc"))
    Patterns(p)


def test_hanging_engine_is_killed_and_saved_solution_survives(monkeypatch):
    def hang(data, start, limit, save):
        save(1, one_set(KIT), False)
        while True:
            pass
    monkeypatch.setattr("nesting.phase15.search", hang)
    begin = time.monotonic()
    raw = v7.solve_raw(KIT, time_limit=2)
    assert time.monotonic() - begin < 2 + v7.HARD_MARGIN + 1
    assert sets_in(KIT, raw) == 1


def test_crashing_engine_falls_back_to_version6(monkeypatch):
    monkeypatch.setattr("nesting.phase15.search", lambda *a: os.kill(os.getpid(), signal.SIGKILL))
    assert sets_in(KIT, v7.solve_raw(KIT, time_limit=9)) > 0


def test_unsupported_sheet_falls_back_to_version6():
    small = Problem(3000, 1000, KIT.pieces)
    assert sets_in(small, v7.solve_raw(small, time_limit=9)) > 0


def test_invalid_solution_is_skipped(monkeypatch):
    bad = json.loads(one_set(KIT))
    bad["placements"] = bad["placements"] + [{**q, "set_id": 2} for q in bad["placements"]]   # hai bộ chồng khít nhau

    def engine(data, start, limit, save):
        save(1, one_set(KIT), False)
        save(2, json.dumps(bad).encode(), True)
    monkeypatch.setattr("nesting.phase15.search", engine)
    assert sets_in(KIT, v7.solve_raw(KIT, time_limit=2)) == 1


def test_piece_that_cannot_fit_gives_empty_solution():
    huge = Problem(6000, 1500, (rect("X", 1600, 1600),))
    assert json.loads(v7.solve_raw(huge, time_limit=6)) == {"placements": []}


def test_unusual_problems_leave_time_for_version6():
    assert 0 < v7.engine_share(LONG) < 1
    assert v7.engine_share(TINY) == 0


def test_engine_takes_over_when_version6_crashes(monkeypatch):
    monkeypatch.setattr(v7, "solve", lambda *a, **kw: os.kill(os.getpid(), signal.SIGKILL))
    assert sets_in(TINY, v7.solve_raw(TINY, time_limit=16)) > 0


def test_every_train_problem_runs_the_full_engine(train_dir):
    assert all(v7.engine_share(load_problem(f)) == 1.0 for f in sorted(train_dir.glob("*.json"))[::20])


def test_platform_without_fork_uses_version6(monkeypatch):
    monkeypatch.delattr(os, "fork")
    assert sets_in(KIT, v7.solve_raw(KIT, time_limit=4)) > 0
