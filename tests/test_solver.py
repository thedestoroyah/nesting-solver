import math
import time

import pytest

from helpers import rect, regular_polygon
from nesting.io import load_problem
from nesting.model import PieceType, Problem
from nesting.placer import place_bottom_left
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


def _count_calls(monkeypatch, name):
    """Đếm số lần solver gọi hàm `name`; hàm thật vẫn chạy."""
    import nesting.solver as solver_mod
    calls = []
    real = getattr(solver_mod, name)
    monkeypatch.setattr(solver_mod, name, lambda *a, **kw: calls.append(1) or real(*a, **kw))
    return calls


def test_default_tries_every_combination_with_blf_first(train_file, monkeypatch):
    """Thay pack_module bằng bản giả trả None ngay, để số cấu hình không phụ thuộc máy nhanh hay chậm."""
    import nesting.solver as solver_mod
    places = []
    monkeypatch.setattr(solver_mod, "pack_module", lambda *args: places.append(args[-1]))
    assert solve(load_problem(train_file), SolverConfig(strategy="tiling"), time_limit=40) == []
    assert len(places) == 2 * 2 * 2 * 2 * 3   # placer × tập góc × k_values × orders × strip_fracs
    assert places[0] is place_bottom_left and places[1] is not place_bottom_left


def test_jagged_problem_uses_only_blf_and_tries_each_combination_once(monkeypatch):
    """Viền quá lởm chởm thì NFP không chính xác: bỏ hẳn NFP, không chạy BLF hai lần cho cùng một cấu hình.

    Ghim placer "nfp" cho pha gom: với kernel quét hàng, pha gom vẫn chạy nên pha xếp khối có hai lượt.
    """
    import nesting.solver as solver_mod
    spikes = tuple((r * math.cos(i * math.pi / 64), r * math.sin(i * math.pi / 64))
                   for i, r in enumerate([100.0, 50.0] * 64))
    places = []
    monkeypatch.setattr(solver_mod, "pack_module", lambda *args: places.append(args[-1]))
    solve(Problem(6000, 1500, (PieceType("GAI", 1, spikes, None), rect("R", 60, 80))), SolverConfig(grouped_placer="nfp"),
          time_limit=40)
    assert len(places) == 2 * 2 * 2 * 3 and set(places) == {place_bottom_left}


def test_sequential_uses_first_configured_placer(example_problem, monkeypatch):
    import nesting.placer_nfp as placer_nfp
    calls = []
    real = placer_nfp.NfpPlacer.place
    monkeypatch.setattr(placer_nfp.NfpPlacer, "place", lambda self, *a: calls.append(1) or real(self, *a))
    out = solve(example_problem, SolverConfig(strategy="sequential", angle_mode="right", placers=("nfp",)), time_limit=3)
    assert calls and verify(example_problem, out).valid


def test_blf_gives_first_layout_even_if_nfp_never_finishes(example_problem, monkeypatch):
    """NFP kẹt tới hết giờ thì vẫn phải có lời giải của BLF: BLF luôn chạy trước."""
    import nesting.placer_nfp as placer_nfp

    def stuck(self, orients, region, index, obstacles, deadline=math.inf):
        while time.monotonic() <= deadline:
            time.sleep(0.01)

    monkeypatch.setattr(placer_nfp.NfpPlacer, "place", stuck)
    t = time.monotonic()
    out = solve(example_problem, time_limit=3)
    assert time.monotonic() - t <= 5 and verify(example_problem, out).n >= 40


def test_unknown_placer_rejected(example_problem):
    for bad in ({"placers": ("blf", "bogus")}, {"fill_placer": "bogus"}, {"placers": ()}):
        with pytest.raises(ValueError):
            solve(example_problem, SolverConfig(**bad), time_limit=1)


def test_gap_fill_tries_several_layouts(train_file, monkeypatch):
    calls = _count_calls(monkeypatch, "pack_sets")
    p = load_problem(train_file)
    assert verify(p, solve(p, SolverConfig(strategy="tiling", angle_mode="right"), time_limit=15)).valid
    assert len(calls) >= 3


def test_gap_fill_keeps_its_time_share(train_dir, monkeypatch):
    """Vòng xếp khối không được ăn hết giờ: file nặng với hạn ngắn vẫn phải tới bước lấp chỗ trống."""
    calls = _count_calls(monkeypatch, "pack_sets")
    p = load_problem(train_dir / "set_000321.json")
    t = time.monotonic()
    out = solve(p, SolverConfig(strategy="tiling"), time_limit=8)
    assert time.monotonic() - t <= 10 and verify(p, out).n >= 1 and calls


def test_dodecagons_keep_most_sets():             # reviewer: 482 bộ dựng ra, 480 bị bỏ vì khe < 1 mm
    p = Problem(6000, 1500, (PieceType("D", 10, regular_polygon(12, 20), None),))
    placements = solve(p, SolverConfig(angle_mode="right"), time_limit=20)
    assert verify(p, placements).n >= 300


def test_alternate_is_default_and_valid(train_file):
    assert SolverConfig().alternate is True
    p = load_problem(train_file)
    assert verify(p, solve(p, SolverConfig(angle_mode="right"), time_limit=15)).valid


def test_default_groups_by_type_and_beats_tiling(train_dir):
    """Cùng hạn giờ: mặc định (gom theo loại) xếp được nhiều bộ hơn cách xếp khối trên một rập train."""
    p = load_problem(train_dir / "set_000062.json")
    n = {s: verify(p, solve(p, SolverConfig(strategy=s), time_limit=20)).n for s in ("grouped", "tiling")}
    assert SolverConfig().strategy == "grouped" and n["grouped"] > n["tiling"]


def test_grouped_falls_back_to_tiling_when_search_gives_up(example_problem, monkeypatch):
    """Gom theo loại bỏ cuộc thì vẫn chạy đủ cách xếp khối như cũ."""
    import nesting.solver as solver_mod
    monkeypatch.setattr(solver_mod, "search_grouped", lambda *a: None)
    calls = _count_calls(monkeypatch, "pack_module")
    assert verify(example_problem, solve(example_problem, time_limit=5)).n >= 40 and len(calls) > 1


JAGGED = Problem(6000, 1500, (PieceType("GAI", 1, tuple((r * math.cos(i * math.pi / 64), r * math.sin(i * math.pi / 64))
                                                        for i, r in enumerate([300.0, 150.0] * 64)), None),))


def test_jagged_problem_skips_grouped_without_scan_kernel(monkeypatch):
    """Không có kernel quét hàng thì đề lởm chởm chỉ xếp khối: BLF quá chậm để đặt cả tấm nhiều lượt."""
    calls = _count_calls(monkeypatch, "search_grouped")
    solve(JAGGED, SolverConfig(grouped_placer="nfp"), time_limit=2)
    assert not calls


def test_jagged_problem_groups_with_scan_kernel(monkeypatch):
    """Kernel quét hàng không cần NFP, nên đề lởm chởm vẫn được gom theo loại."""
    from nesting.scan import ScanPlacer
    if ScanPlacer.create(JAGGED) is None:
        pytest.skip("không dựng được kernel C++ (thiếu g++?)")
    calls = _count_calls(monkeypatch, "search_grouped")
    out = solve(JAGGED, SolverConfig(grouped_placer="scan"), time_limit=4)
    assert len(calls) == 1 and verify(JAGGED, out).valid   # thử hết thứ tự cũng không chuyển sang NFP
