import time

import pytest

from helpers import rect, regular_polygon
from nesting.io import load_problem
from nesting.model import PieceType, Problem
from nesting.solver import SolverConfig, config_from_dict, config_id, solve
from nesting.verify import verify


def test_solve_example_valid(example_problem):
    out = solve(example_problem, time_limit=10)
    r = verify(example_problem, out)
    assert r.valid and r.n >= 40 and sorted({p.set_id for p in out}) == list(range(1, r.n + 1))


def test_solve_respects_time_limit(train_file):
    p = load_problem(train_file)
    t = time.monotonic()
    out = solve(p, time_limit=5)
    assert time.monotonic() - t <= 7 and verify(p, out).valid


def test_solve_with_circles_is_valid():
    p = Problem(6000, 1500, (PieceType("C", 3, None, 40.0), rect("R", 120, 50)))
    assert verify(p, solve(p, time_limit=10)).valid


def test_256_vertex_polygon_valid_in_time():
    p = Problem(6000, 1500, (PieceType("P256", 2, regular_polygon(256, 100), None),))
    t = time.monotonic()
    out = solve(p, time_limit=20)
    r = verify(p, out)
    assert time.monotonic() - t <= 22 and r.valid and r.n >= 1


def test_piece_too_big_gives_empty():
    assert solve(Problem(6000, 1500, (rect("HUGE", 7000, 1600),)), time_limit=5) == []


def test_early_stop_at_upper_bound():
    p = Problem(6000, 1500, (rect("FULL", 6000, 1500),))
    t = time.monotonic()
    out = solve(p, time_limit=60)
    assert time.monotonic() - t < 5 and verify(p, out).n == 1


def test_sequential_strategy_valid(train_file):
    p = load_problem(train_file)
    assert verify(p, solve(p, SolverConfig(strategy="sequential", angle_mode="right"), time_limit=10)).valid


def test_config_from_dict_and_id():
    cfg = config_from_dict({"strategy": "sequential", "k_values": [1, 2]})
    assert cfg.strategy == "sequential" and cfg.k_values == (1, 2)
    assert config_id(cfg) != config_id(SolverConfig())
    with pytest.raises(ValueError):
        config_from_dict({"bogus": 1})


def test_tiling_tries_every_config_before_gap_fill(train_file, monkeypatch):
    import nesting.solver as solver_mod
    calls = []
    real = solver_mod.pack_module
    monkeypatch.setattr(solver_mod, "pack_module", lambda *a, **kw: calls.append(1) or real(*a, **kw))
    p = load_problem(train_file)
    solve(p, SolverConfig(angle_mode="right"), time_limit=20)
    assert len(calls) == 2 * 3 * 3   # orders × strip_fracs × k_values


def test_gap_fill_runs_even_without_patience(train_file, monkeypatch):
    import nesting.solver as solver_mod
    calls = []
    real = solver_mod.pack_sets
    monkeypatch.setattr(solver_mod, "pack_sets", lambda *a, **kw: calls.append(1) or real(*a, **kw))
    solve(load_problem(train_file), SolverConfig(angle_mode="right", patience_s=0.0), time_limit=10)
    assert calls   # lấp chỗ trống chỉ bị chặn bởi deadline / cận trên, không bởi patience


def test_dodecagons_keep_most_sets():             # reviewer: 482 bộ dựng ra, 480 bị bỏ vì khe < 1 mm
    p = Problem(6000, 1500, (PieceType("D", 10, regular_polygon(12, 20), None),))
    placements = solve(p, SolverConfig(angle_mode="right"), time_limit=20)
    assert verify(p, placements).n >= 300


def test_alternate_is_default_and_valid(train_file):
    assert SolverConfig().alternate is True
    p = load_problem(train_file)
    assert verify(p, solve(p, SolverConfig(angle_mode="right"), time_limit=15)).valid
