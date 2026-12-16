import math
import time
import warnings

import numpy as np
import pytest
import shapely

import nesting.placer_nfp as placer_nfp
from helpers import (far_future, index_with, orients_of, place_at, problem_of, rect, rect_pts, regular_polygon,
                     to_placements)
from nesting.collision import CollisionIndex
from nesting.geometry import build_orientations, rotate_points
from nesting.io import load_problem
from nesting.model import DEFAULT_DELTA, DEFAULT_QUAD_SEGS, PieceType, Problem
from nesting.nfp import nfp, thinned
from nesting.placer import Placed, Region, place_bottom_left
from nesting.placer_nfp import NfpPlacer
from nesting.sequential import pack_sets, piece_sequence
from nesting.solver import SolverConfig, solve
from nesting.verify import verify

L_SHAPE = [(0, 0), (100, 0), (100, 20), (20, 20), (20, 100), (0, 100)]
# Hộp 100 × 100 rỗng ruột 60 × 60, chỉ hở một khe 10 mm ở cạnh trên.
BOX_WITH_SLIT = [(0, 0), (100, 0), (100, 100), (55, 100), (55, 80), (80, 80), (80, 20), (20, 20), (20, 80), (45, 80),
                 (45, 100), (0, 100)]


def new_placer(delta=DEFAULT_DELTA, quad_segs=DEFAULT_QUAD_SEGS):
    return NfpPlacer(delta, quad_segs)


def comb(teeth, width, height, base=10.0):
    """Răng lược có 4·teeth + 2 đỉnh: ca xấu nhất về số cặp cạnh chạm nhau."""
    pitch = width / teeth
    pts = [(0.0, 0.0), (float(width), 0.0)]
    for i in range(teeth):
        x = width - i * pitch
        pts += [(x, height), (x - pitch / 2, height), (x - pitch / 2, base), (x - pitch, base)]
    pts[-1] = (0.0, base)
    return np.array(pts)


def dense(points, n=256):
    """Lấy lại mẫu đường viền thành n điểm cách đều."""
    ring = shapely.LinearRing(points)
    return shapely.get_coordinates(shapely.line_interpolate_point(ring, np.arange(n) / n, normalized=True))


def assert_matches_direct_overlap(a, b, samples=300, seed=0):
    """NFP phải trả lời giống hệt việc đặt thử b tại t rồi hỏi có chồng lên a không (bỏ qua các điểm sát biên)."""
    t = np.random.default_rng(seed).uniform(a.min(0) - b.max(0), a.max(0) - b.min(0), size=(samples, 2))
    region, points = nfp(a, b), shapely.points(t)
    overlap = shapely.intersects(shapely.Polygon(a), shapely.polygons(b[None] + t[:, None]))
    clear = shapely.distance(shapely.boundary(region), points) > 1e-3
    assert (shapely.contains(region, points) == overlap)[clear].all()


def test_nfp_matches_direct_overlap_on_train_pieces(train_dir):
    rng = np.random.default_rng(0)
    for name in ("set_000321.json", "set_000119.json"):
        pieces = [np.array(p.vertices) for p in load_problem(train_dir / name).pieces]
        for a in pieces[:5]:
            for b in pieces:
                assert_matches_direct_overlap(a, rotate_points(b, rng.uniform(0, 2 * math.pi)))


@pytest.mark.parametrize("small_first", [True, False])
def test_nfp_covers_piece_fully_inside_other(small_first):
    small, big = np.array(rect_pts(10, 10)) + 45, np.array(rect_pts(100, 100))
    a, b = (small, big) if small_first else (big, small)
    assert shapely.contains_xy(nfp(a, b), 0, 0)   # tại t = 0 mảnh nhỏ nằm lọt trong mảnh lớn


def test_nfp_keeps_closed_cavity_as_hole():
    a, b = np.array(BOX_WITH_SLIT, float), np.array(rect_pts(30, 30))   # b lọt trong ruột nhưng không chui qua khe được
    region = nfp(a, b)
    assert len(region.interiors) == 1 and not shapely.contains_xy(region, 35, 35)
    assert_matches_direct_overlap(a, b)


def test_comb_pair_is_fast_and_conservative():
    """Cặp răng lược 252 đỉnh từng mất hơn 30 giây; giờ phải nhanh và không bao giờ nói "trống" khi có va chạm."""
    a, b = comb(63, 500, 200), rotate_points(comb(63, 500, 200), 0.6435)
    start = time.perf_counter()
    region = nfp(a, b)
    assert time.perf_counter() - start < 1.0
    t = np.random.default_rng(0).uniform(a.min(0) - b.max(0), a.max(0) - b.min(0), size=(300, 2))
    overlap = shapely.intersects(shapely.Polygon(a), shapely.polygons(b[None] + t[:, None]))
    assert shapely.contains(shapely.buffer(region, 1e-6), shapely.points(t))[overlap].all()


@pytest.mark.parametrize("offset", [0.0, 1e-10, 1e-6])
def test_repeated_vertices_never_break_nfp(offset):
    """Đỉnh trùng hoặc gần trùng có cạnh với hướng vô nghĩa, từng làm hàm ném ValueError và solver sập."""
    a, b = np.array(L_SHAPE, float), np.array(rect_pts(30, 30))
    exact = nfp(a, b)
    for i in range(len(a)):
        for shift in ((offset, 0), (0, offset), (-offset, offset)):
            region = nfp(np.insert(a, i, a[i] + shift, axis=0), np.vstack([b, b[:1] + offset]))
            assert shapely.covers(shapely.buffer(region, 1e-3), exact)


def test_solve_accepts_outline_with_repeated_closing_vertex():
    """Viền lặp lại đỉnh đầu ở cuối là cách ghi đa giác hay gặp; kết quả phải như khi không lặp."""
    closed = tuple((float(x), float(y)) for x, y in [*L_SHAPE[2:], *L_SHAPE[:3]])   # bắt đầu và kết thúc ở góc (100, 20)
    p = Problem(6000, 1500, (PieceType("L", 2, closed, None), rect("R", 60, 80)))
    with warnings.catch_warnings():
        warnings.simplefilter("error")   # không được lùi về BLF
        out = solve(p, SolverConfig(placers=("nfp",)), time_limit=5)
    assert verify(p, out).valid and verify(p, out).n >= 200


@pytest.mark.parametrize("jitter", [0.0, 0.05, 0.2])
def test_thinned_outline_still_covers_dense_original(jitter):
    p = dense(BOX_WITH_SLIT) + np.random.default_rng(0).normal(0, jitter, (256, 2))
    q, tol = thinned(p)
    assert len(q) <= 96 and 0 < tol <= 0.5
    assert shapely.covers(shapely.buffer(shapely.Polygon(q), tol + 1e-6), shapely.Polygon(p))


def test_thinned_leaves_ordinary_outline_alone():
    p = dense(BOX_WITH_SLIT, 96)   # 96 đỉnh: mức nhiều nhất của tập train
    q, tol = thinned(p)
    assert np.array_equal(q, p) and tol == 0


@pytest.mark.parametrize("jitter", [0.0, 0.05, 0.2])
def test_placer_uses_cavity_of_densely_sampled_piece(jitter):
    """Rập số hóa dày 256 điểm vẫn phải đặt được mảnh nhỏ vào ruột hộp, không bị coi như hộp đặc."""
    rng = np.random.default_rng(0)
    box, small = (p + rng.normal(0, jitter, p.shape) for p in (dense(BOX_WITH_SLIT), dense(rect_pts(30, 30), 80)))
    assert shapely.Polygon(box).is_valid and shapely.Polygon(small).is_valid
    placed = place_at(box, 0, 0, id_="BOX")
    got = new_placer().place(orients_of(PieceType("S", 1, tuple(map(tuple, small)), None)), Region(0, 0, 101, 101),
                             index_with(placed), [placed])
    assert got is not None and 20 < got.x < 52 and 20 < got.y < 52


def polygon_piece(points, id_="P"):
    return PieceType(id_, 1, tuple((float(x), float(y)) for x, y in points), None)


def test_handles_tells_jagged_outlines_from_ordinary_ones(train_dir):
    """Chỉ đề có viền quá lởm chởm mới bị từ chối; rập train, viền trơn 256 điểm và hình tròn thì không."""
    def handles(*pieces):
        return new_placer().handles(build_orientations(Problem(6000, 1500, pieces), "right", DEFAULT_DELTA,
                                                       DEFAULT_QUAD_SEGS))
    smooth = [polygon_piece(dense(L_SHAPE), "L"), polygon_piece(regular_polygon(256, 100), "G"),
              PieceType("C", 1, None, 40.0)]
    assert handles(*smooth)
    assert not handles(*smooth, polygon_piece(comb(63, 500, 200), "RANG_LUOC"))
    assert all(handles(*load_problem(train_dir / f"set_{i:06d}.json").pieces) for i in range(0, 1000, 50))


def test_piece_too_tiny_for_nfp_is_left_to_blf():
    """Mảnh nhỏ hơn 0,001 mm: bỏ đỉnh trùng là hết đa giác, GEOS báo lỗi. Phải dùng BLF, không được làm sập solver."""
    p = Problem(6000, 1500, (polygon_piece([(0, 0), (1e-4, 0), (0, 1e-4)], "BUI"), rect("R", 60, 80)))
    out = solve(p, time_limit=1)
    assert verify(p, out).valid and verify(p, out).n >= 100


def test_placer_puts_small_piece_into_hollow():
    l_placed = place_at(L_SHAPE, 0, 0)
    sq = new_placer().place(orients_of(rect("S", 30, 30)), Region(0, 0, 100, 100), index_with(l_placed), [l_placed])
    assert sq is not None and 20 < sq.x < 21.2 and 20 < sq.y < 21.2


def test_rounding_noise_does_not_decide_position():
    """Hai chỗ có x chỉ lệch nhau vì sai số làm tròn thì phải lấy chỗ thấp hơn."""
    low, high = place_at(rect_pts(60, 80), 1e-10, 0), place_at(rect_pts(60, 80), 0, 81.1)
    got = new_placer().place(orients_of(rect("S", 30, 30)), Region(0, 0, 6000, 161.2), index_with(low, high), [low, high])
    assert got.x > 60 and got.y < 1


def test_placer_result_is_never_right_of_blf(train_dir):
    """Cùng một tình huống, NFP xét mọi vị trí sát mép nên mép phải không thể xa hơn BLF (trừ phần khe dư ~0,01 mm)."""
    p = load_problem(train_dir / "set_000119.json")
    orients = build_orientations(p, "right", DEFAULT_DELTA, DEFAULT_QUAD_SEGS)
    region, index, placed, placer = Region(0, 0, p.L, 750), CollisionIndex(), [], new_placer()
    for type_id in piece_sequence(p, orients, "area_desc"):
        by_nfp = placer.place(orients[type_id], region, index, placed)
        by_blf = place_bottom_left(orients[type_id], region, index, placed)
        assert by_nfp.x + by_nfp.orient.width <= by_blf.x + by_blf.orient.width + 0.1
        index.add(by_nfp.exterior())
        placed.append(by_nfp)


@pytest.mark.parametrize("pieces", [
    (PieceType("C", 3, None, 40.0), rect("R", 120, 50)),
    (PieceType("L", 4, tuple((float(x), float(y)) for x, y in L_SHAPE), None),)])
def test_packed_sets_are_valid_and_none_is_dropped(pieces):
    p = Problem(6000, 1500, pieces)
    orients = build_orientations(p, "right", DEFAULT_DELTA, DEFAULT_QUAD_SEGS)
    sets = pack_sets(orients, piece_sequence(p, orients, "area_desc"), Region(0, 0, 6000, 300), CollisionIndex(), [], 5,
                     far_future(), new_placer().place)
    assert len(sets) == 5 and verify(p, to_placements(sets)).valid


def test_undone_set_does_not_leave_stale_free_region():
    """Bộ thứ hai không đủ chỗ nên bị hoàn tác; vùng trống phải trở lại như trước khi đặt thử."""
    p, placer, index = problem_of(rect("A", 60, 80), 2), new_placer(), CollisionIndex()
    orients = build_orientations(p, "right", DEFAULT_DELTA, DEFAULT_QUAD_SEGS)
    region = Region(0, 0, 200, 82)   # nằm ngang 80 hoặc đứng 60: chỉ chứa được 3 mảnh
    sets = pack_sets(orients, ["A", "A"], region, index, [], 5, far_future(), placer.place)
    assert len(sets) == 1 and index.size == 2
    again = placer.place(orients["A"], region, index, sets[0])
    assert again is not None and again.x < 130


def test_place_past_deadline_returns_none():
    assert new_placer().place(orients_of(rect("A", 60, 80)), Region(0, 0, 6000, 1500), CollisionIndex(), [],
                              time.monotonic() - 1) is None


def test_deadline_is_checked_between_nfp_computations(monkeypatch):
    real = placer_nfp.nfp
    monkeypatch.setattr(placer_nfp, "nfp", lambda a, b: time.sleep(0.05) or real(a, b))
    placed = [place_at(rect_pts(10 + i, 20), 100 * i, 0, id_=f"T{i}") for i in range(20)]   # 20 loại: 20 NFP khác nhau
    start = time.monotonic()
    new_placer().place(orients_of(rect("A", 60, 80)), Region(0, 0, 6000, 1500), index_with(*placed), placed, start + 0.1)
    assert time.monotonic() - start < 0.5


def test_crowded_sheet_stops_soon_after_deadline():
    """Tấm đã có 4000 mảnh: phép trừ NFP phải chia lô để dừng được, không chạy thêm cả giây sau khi hết giờ."""
    circle_like = place_at(regular_polygon(60, 17), 0, 0).orient
    placed = [Placed(circle_like, 36.0 * i, 36.0 * j) for i in range(100) for j in range(40)]
    index, orients = index_with(*placed), orients_of(PieceType("Y", 1, regular_polygon(60, 17), None))
    placer = new_placer()
    placer.place(orients, Region(0, 0, 100, 100), CollisionIndex(), placed[:1])   # tính sẵn NFP, chỉ đo phần trừ
    start = time.monotonic()
    assert placer.place(orients, Region(0, 0, 6000, 1500), index, placed, start + 0.1) is None
    assert time.monotonic() - start < 0.25


def test_geos_error_falls_back_to_blf(monkeypatch):
    def broken(a, b):
        raise shapely.errors.GEOSException("TopologyException: giả lập")
    monkeypatch.setattr(placer_nfp, "nfp", broken)
    l_placed, orients, region = place_at(L_SHAPE, 0, 0), orients_of(rect("S", 30, 30)), Region(0, 0, 300, 300)
    with pytest.warns(UserWarning, match="BLF"):
        got = new_placer().place(orients, region, index_with(l_placed), [l_placed])
    want = place_bottom_left(orients, region, index_with(l_placed), [l_placed])
    assert (got.x, got.y) == (want.x, want.y)


def test_gap_follows_inflation_settings():
    """Nới hình thô hơn (quad_segs = 1) thì khe của NFP cũng phải rộng theo, nếu không mọi vị trí sát mép đều bị loại."""
    p = problem_of(rect("A", 60, 80), 1)
    orients = build_orientations(p, "right", 0.05, 1)["A"]
    placer, region, index = new_placer(0.05, 1), Region(0, 0, 6000, 82), CollisionIndex()
    first = placer.place(orients, region, index, [])
    index.add(first.exterior())
    second = placer.place(orients, region, index, [first])
    assert second is not None and second.x + second.orient.width < 130
