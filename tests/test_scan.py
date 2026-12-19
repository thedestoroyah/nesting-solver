"""Bộ đặt mảnh quét hàng (kernel C++ của Dang): hợp lệ, đổi tọa độ đúng, lùi về NFP khi không dùng được."""
import time

import numpy as np
import pytest

from helpers import far_future, rect, regular_polygon, to_placements
from nesting.geometry import build_orientations, rotate_points
from nesting.grouped import Packer
from nesting.model import PieceType, Problem
from nesting.placer_nfp import NfpPlacer
from nesting.scan import ScanPlacer
from nesting.solver import SolverConfig, solve
from nesting.verify import verify

L_SHAPE = PieceType("L", 2, ((0.0, 0.0), (400.0, 0.0), (400.0, 120.0), (130.0, 120.0), (130.0, 300.0), (0.0, 300.0)),
                    None)
MIXED = Problem(6000, 1500, (L_SHAPE, rect("R", 250, 90, qty=3), PieceType("C", 1, None, 45.0),
                             PieceType("H", 1, regular_polygon(6, 80), None)))
ORDER = (("L", "all"), ("R", "all"), ("C", "all"), ("H", "all"))


def scan_or_skip(problem):
    scan = ScanPlacer.create(problem)
    if scan is None:
        pytest.skip("không dựng được kernel C++ (thiếu g++?)")
    return scan


def packer_of(problem, scan):
    right, bbox = (build_orientations(problem, m, 0.005, 4) for m in ("right", "bbox"))
    return Packer(problem, right, bbox, NfpPlacer(0.005, 4).place, far_future(), scan=scan)


def test_fill_places_valid_copies():
    scan = scan_or_skip(MIXED)
    orients = build_orientations(MIXED, "right", 0.005, 4)
    got = scan.fill([], "L", orients["L"], 30, far_future())
    assert len(got) == 30
    placements = to_placements([[p] for _, p in got])
    report = verify(Problem(6000, 1500, (PieceType("L", 1, L_SHAPE.vertices, None),)), placements)
    assert report.valid and report.n == 30


def test_pose_and_placed_describe_the_same_polygon():
    scan = scan_or_skip(MIXED)
    orients = build_orientations(MIXED, "bbox", 0.005, 4)
    (pose, placed), = scan.fill([], "L", orients["L"], 1, far_future())
    local = np.asarray(L_SHAPE.vertices) - np.asarray(L_SHAPE.vertices).mean(axis=0)
    expected = rotate_points(local, pose[3]) + pose[1:3]
    assert np.allclose(placed.orient.exact + (placed.x, placed.y), expected, atol=1e-9)


def test_circle_center_is_kept():
    scan = scan_or_skip(MIXED)
    orients = build_orientations(MIXED, "right", 0.005, 4)
    (pose, placed), = scan.fill([], "C", orients["C"], 1, far_future())
    cx, cy = placed.orient.center[0] + placed.x, placed.orient.center[1] + placed.y
    assert (cx, cy) == pytest.approx(pose[1:3])


def test_unavailable_for_other_sheet_sizes():
    assert ScanPlacer.create(Problem(3000, 1500, (rect("A", 100, 100),))) is None


def test_fill_survives_an_absurd_copy_count():
    """Mảnh tí hon có cận trên hàng trăm triệu bộ: không được xin bộ nhớ theo con số đó (từng làm hết RAM máy)."""
    tiny = Problem(6000, 1500, (PieceType("T", 1, regular_polygon(8, 0.08), None),))
    scan = scan_or_skip(tiny)
    got = scan.fill([], "T", build_orientations(tiny, "right", 0.005, 4)["T"], 10**12, time.monotonic() + 0.5)
    assert len(got) > 100


def test_packer_with_scan_returns_complete_valid_sets():
    packer = packer_of(MIXED, scan_or_skip(MIXED))
    sets, score = packer.pack(20, ORDER)
    assert len(sets) == 20 and verify(MIXED, to_placements(sets)).valid


def test_packer_with_scan_resumes_from_shared_prefix_with_same_result():
    packer = packer_of(MIXED, scan_or_skip(MIXED))
    packer.pack(20, ORDER)
    other = (("L", "all"), ("R", "all"), ("H", "all"), ("C", "all"))
    resumed, _ = packer.pack(20, other)
    fresh, _ = packer_of(MIXED, scan_or_skip(MIXED)).pack(20, other)
    spot = [[(p.orient.type_id, p.orient.theta, round(p.x, 9), round(p.y, 9)) for s in x for p in s]
            for x in (resumed, fresh)]
    assert spot[0] == spot[1]


def test_solve_with_scan_gives_valid_layout():
    scan_or_skip(MIXED)
    placements = solve(MIXED, SolverConfig(grouped_placer="scan"), time_limit=6)
    report = verify(MIXED, placements)
    assert report.valid and report.n > 0


# Thanh dài hơn tấm vải nên phải nằm xiên: kernel quét hàng xếp kém, và chỉ hai loại nên nó thử hết thứ tự rất nhanh.
LONG = Problem(6000, 1500, (rect("LONG", 6100, 30), rect("R", 100, 100, qty=2)))


def _spy_search(monkeypatch, result=None):
    """Ghi lại kernel của từng lần gọi search_grouped; result khác None thì trả luôn giá trị đó thay vì tìm thật."""
    import nesting.solver as solver_mod
    kernels, real = [], solver_mod.search_grouped

    def spy(packer, *args):
        kernels.append(packer.scan)
        return real(packer, *args) if result is None else result
    monkeypatch.setattr(solver_mod, "search_grouped", spy)
    return kernels


def test_nfp_takes_the_time_left_after_the_kernel_tried_every_order(monkeypatch):
    scan_or_skip(LONG)
    kernels = _spy_search(monkeypatch)
    report = verify(LONG, solve(LONG, time_limit=30))
    assert len(kernels) == 2 and kernels[0] is not None and kernels[1] is None
    assert report.valid and report.n > 10   # kernel một mình chỉ được 10 bộ


def test_nfp_is_not_tried_when_the_kernel_ran_out_of_time(monkeypatch):
    scan_or_skip(MIXED)
    kernels = _spy_search(monkeypatch, result=False)
    solve(MIXED, time_limit=2)
    assert len(kernels) == 1


def test_solve_rejects_unknown_grouped_placer():
    with pytest.raises(ValueError):
        solve(MIXED, SolverConfig(grouped_placer="gpu"), time_limit=1)


def _isolated_native(monkeypatch, tmp_path):
    """Chép mã C++ sang thư mục riêng (chưa có .so) và buộc dựng lại kernel trong tiến trình này."""
    import shutil
    import nesting.scan as scan_mod
    native = tmp_path / "native"
    native.mkdir()
    for f in scan_mod._NATIVE.glob("*.[ch]*"):
        if f.suffix != ".so":
            shutil.copy(f, native / f.name)
    monkeypatch.setattr(scan_mod, "_NATIVE", native)
    monkeypatch.setattr(scan_mod, "_lib", None)
    monkeypatch.setattr(scan_mod.tempfile, "gettempdir", lambda: str(tmp_path / "tmp"))
    (tmp_path / "tmp").mkdir()
    return scan_mod, native


def test_falls_back_to_nfp_without_compiler(monkeypatch, tmp_path):
    scan_mod, _ = _isolated_native(monkeypatch, tmp_path)

    def no_compiler(*args, **kwargs):
        raise FileNotFoundError("g++")
    monkeypatch.setattr(scan_mod.subprocess, "run", no_compiler)
    assert ScanPlacer.create(MIXED) is None
    report = verify(MIXED, solve(MIXED, SolverConfig(grouped_placer="scan"), time_limit=4))
    assert report.valid and report.n > 0


def test_builds_in_temp_dir_when_package_dir_is_read_only(monkeypatch, tmp_path):
    scan_mod, native = _isolated_native(monkeypatch, tmp_path)
    native.chmod(0o555)
    try:
        scan = ScanPlacer.create(MIXED)
    finally:
        native.chmod(0o755)
    if scan is None:
        pytest.skip("không dịch được kernel C++ (thiếu g++?)")
    assert (tmp_path / "tmp" / "nesting-native" / "contact.so").exists()
    assert not (native / "contact.so").exists()
