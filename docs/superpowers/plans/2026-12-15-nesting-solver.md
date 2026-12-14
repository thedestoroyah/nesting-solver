# Nesting Solver Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Solver Python xếp tối đa số bộ rập hoàn chỉnh lên tấm vải 6000 × 1500 mm (khe ≥ 1 mm, chỉ xoay + dời), kèm checker cục bộ, bộ đo hàng loạt và công cụ vẽ SVG, cho vòng loại IT Hackathon 2026.

**Architecture:** Mỗi loại mảnh được tính sẵn các "hướng đặt" (góc xoay + hình chính xác + hình nới g/2 + δ). Va chạm được kiểm tra bằng cách đặt các vị trí ứng viên vào `shapely.STRtree` của các hình nới đã đặt. Hướng nền là xếp k bộ vào một dải rồi nhân bản dọc tấm; phần còn trống được lấp bằng cách xếp tuần tự từng bộ trọn vẹn. Checker cài độc lập (không import code solver) và là chốt chặn cuối trước khi xuất.

**Tech Stack:** Python ≥ 3.11 (máy nhóm: 3.14), shapely ≥ 2.0 (đã thử với 2.2.0 / GEOS 3.14), numpy, pytest.

**Spec:** `docs/superpowers/specs/2026-12-14-nesting-solver-design.md`. Đọc spec trước khi làm; kế hoạch này không lặp lại lý do.

## Global Constraints

- Repo code mới tại `Hackthon_IU/nesting-solver/` (git riêng, sẽ công khai trước 26/12). Dataset ở `Hackthon_IU/ITHackathon/train` (không sửa, không commit vào repo).
- Hằng số trong `nesting/model.py`: `GAP = 1.0`, `EPS = 1e-6`, `DEFAULT_DELTA = 0.005`, `DEFAULT_QUAD_SEGS = 4`.
- Hình nới = buffer bo tròn với khoảng `d / cos(3 * pi / (8 * quad_segs))` (sửa sau review; bản đầu dùng `pi / (4 * quad_segs)`, sai với góc không vuông), đo lại và nới thêm nếu thiếu, `d = GAP / 2 + delta`, chỉ lấy **vỏ ngoài** (bỏ lỗ: an toàn hơn). Hình tròn: đa giác bao ngoài, bán kính đỉnh `(r + d) / cos(pi / n)`.
- Trục x là chiều dài L = 6000, trục y là chiều rộng W = 1500, gốc ở góc dưới-trái.
- Tọa độ xuất = đỉnh gốc xoay θ rồi dời, tính bằng double; vertices giữ **đúng thứ tự đỉnh đầu vào**. Ghi JSON bằng `json.dump` mặc định (repr double, đủ chính xác hơn 9 chữ số thập phân).
- Đầu ra của `solve` phải có `verify(...).valid is True` (không lỗi nào). Đề vừa nói "trừ các bộ vi phạm" vừa nói "một vi phạm khe là n = 0", nên solver luôn bỏ bộ vi phạm trước khi xuất.
- `set_id` đánh liên tục từ 1. Danh sách rỗng là hợp lệ.
- Không truy cập mạng khi chạy; không nhận diện file test.
- Docstring và comment viết tiếng Việt (quy tắc của người dùng); tên hàm/biến tiếng Anh.

## Review Focus

1. **Mảnh lõm có khe hẹp < 1 mm** (buffer tạo lỗ bên trong): phải dùng vỏ ngoài, coi khe là đặc. Test: `test_inflate_fills_narrow_slot` (Task 3).
2. **Hình tròn** (không có trong tập train, có thể có trong test thật): solver và checker phải xử lý đúng. Test: `test_solve_with_circles_is_valid` (Task 7), `test_circle_gap_*` (Task 2).
3. **Mảnh chỉ vừa vải khi xoay chéo** (dài hơn 6000 mm theo trục): phải thử góc đường chéo. Test: `test_long_piece_gets_diagonal_orientation` (Task 3).
4. **Hết giờ giữa chừng trên máy chậm**: solver phải trả kết quả hợp lệ trong hạn. Test: `test_solve_respects_time_limit` (Task 7).
5. **Đỉnh thẳng hàng / thứ tự đỉnh**: đầu ra giữ nguyên số đỉnh và thứ tự, kể cả đỉnh thẳng hàng. Test: `test_collinear_vertices_roundtrip` (Task 3), `test_reject_cyclic_shift` (Task 2).

---

## Cấu trúc file

```
nesting-solver/
  pyproject.toml            # deps: shapely>=2.0, numpy; dev: pytest
  nesting/
    __init__.py
    __main__.py             # gọi cli.main()
    model.py                # dataclass PieceType/Problem/Placement, hằng số, diện tích, cận trên
    io.py                   # đọc/ghi JSON đề bài và lời giải
    verify.py               # checker độc lập (chỉ import model, io)
    geometry.py             # xoay, hình nới, góc thử, Orientation
    collision.py            # CollisionIndex (STRtree trên hình nới)
    placer.py               # Region, Placed, place_bottom_left
    sequential.py           # piece_sequence, pack_sets (xếp tuần tự từng bộ)
    tiling.py               # Module, pack_module, min_shift, tile
    solver.py               # SolverConfig, solve (điều phối, dừng sớm, verify cuối)
    render.py               # vẽ SVG
    cli.py                  # solve / verify / bench / render
  tests/
    conftest.py             # fixture example_problem, example_json, train_file, train_dir (skip nếu thiếu dataset)
    helpers.py              # hàm phụ dùng chung giữa các file test (xem quy ước bên dưới)
    test_io.py  test_verify.py  test_geometry.py  test_placer.py
    test_sequential.py  test_tiling.py  test_solver.py  test_cli.py
  results/                  # CSV của bench (Task 9)
```

**Quy ước hàm phụ trong test.** Các tên dùng trong test mà không phải interface của task nào đều là hàm phụ, đặt trong `tests/helpers.py`, và task đầu tiên dùng tên đó sẽ thêm nó:
- Task 2: `EXAMPLE_N1`, `EXAMPLE_N2` (chép nguyên văn từ đề).
- Task 3: `rect(id, w, h, qty=1) -> PieceType`, `rect_pts(w, h)`, `rect_rotated(id, w, h, theta)`.
- Task 4: `orients_of(piece) -> list[Orientation]` (mode `"right"`), `place_at(points, x, y) -> Placed` (θ = 0), `index_with(*placed) -> CollisionIndex`, `place_many(piece, count, region) -> list[Placed]`, `problem_of(piece, qty) -> Problem`.
- Task 5: `to_placements(sets) -> list[Placement]` (`set_id` từ 1), `run_pack(problem, region, max_sets, index=None, deadline=None)`.
- Task 6: `far_future()`, `tile_problem(problem, k, h)`.
- Task 7: `regular_polygon(n, r) -> tuple[tuple[float, float], ...]` (đỉnh ngược chiều kim đồng hồ).

---

### Task 1: Khởi tạo repo, model, io

**Files:**
- Create: `nesting-solver/pyproject.toml`, `.gitignore` (`.venv/`, `__pycache__/`, `*.svg`), `nesting/__init__.py`, `nesting/model.py`, `nesting/io.py`, `tests/conftest.py`, `tests/test_io.py`
- (spec và plan đã nằm sẵn trong `docs/superpowers/` của repo)

**Interfaces:**
- Produces:
  - `PieceType(id: str, quantity: int, vertices: tuple[tuple[float, float], ...] | None, radius: float | None)` (frozen dataclass; đúng một trong `vertices`/`radius` khác None)
  - `Problem(L: int, W: int, pieces: tuple[PieceType, ...])` (frozen)
  - `Placement(set_id: int, piece_id: str, vertices: tuple[tuple[float, float], ...] | None, center: tuple[float, float] | None)` (frozen)
  - `polygon_area(vertices) -> float` (công thức dây giày, có dấu; CCW > 0)
  - `set_area(problem) -> float`, `upper_bound(problem) -> int` (= `floor(L*W / set_area)`)
  - `parse_problem(data: dict) -> Problem` (ném `ValueError` nếu L/W không phải số nguyên dương, quantity < 1, đa giác < 3 đỉnh, thiếu hoặc thừa vertices/radius)
  - `load_problem(path) -> Problem`, `load_placements(path) -> list[Placement]`, `dump_placements(placements, path) -> None`

- [ ] **Step 1: Tạo repo và môi trường**

```bash
cd "/home/thedestoroyah/0. Ton_Duc_Thang_University/Hackthon_IU" && mkdir nesting-solver && cd nesting-solver && git init
python3 -m venv .venv && .venv/bin/pip install shapely numpy pytest
```

- [ ] **Step 2: Viết test thất bại**

`tests/conftest.py`:
- `example_problem` = `parse_problem` của ví dụ trong đề (L 6000, W 1500, R1 60×80 quantity 2, C1 radius 50).
- `example_json`: ghi ví dụ đó ra file tạm, trả đường dẫn.
- `train_dir` = `Path("../ITHackathon/train")`, `pytest.skip` nếu không tồn tại.
- `train_file` = `train_dir / "set_000000.json"`.

```python
def test_parse_example(example_problem):
    assert example_problem.L == 6000 and example_problem.W == 1500
    r1, c1 = example_problem.pieces
    assert r1.quantity == 2 and len(r1.vertices) == 4 and r1.radius is None
    assert c1.radius == 50 and c1.vertices is None

def test_set_area_and_upper_bound(example_problem):
    assert set_area(example_problem) == pytest.approx(2 * 4800 + math.pi * 2500)
    assert upper_bound(example_problem) == math.floor(9_000_000 / (9600 + math.pi * 2500))

@pytest.mark.parametrize("bad", [
    {"L": 6000.5, "W": 1500, "pieces": []},
    {"L": 6000, "W": 1500, "pieces": [{"id": "A", "quantity": 0, "radius": 5}]},
    {"L": 6000, "W": 1500, "pieces": [{"id": "A", "quantity": 1, "vertices": [[0, 0], [1, 0]]}]},
    {"L": 6000, "W": 1500, "pieces": [{"id": "A", "quantity": 1}]},
])
def test_parse_rejects_invalid(bad):
    with pytest.raises(ValueError):
        parse_problem(bad)

def test_placements_roundtrip(tmp_path):
    ps = [Placement(1, "R1", ((0.1234567891, 0.0), (60.0, 0.0), (60.0, 80.0), (0.0, 80.0)), None),
          Placement(1, "C1", None, (260.0, 50.0))]
    dump_placements(ps, tmp_path / "o.json")
    assert load_placements(tmp_path / "o.json") == ps

def test_load_train_file(train_file):
    p = load_problem(train_file)
    assert (p.L, p.W) == (6000, 1500) and 6 <= len(p.pieces) <= 16
```

- [ ] **Step 3: Chạy, xác nhận FAIL** — `.venv/bin/pytest tests/test_io.py -v` → ImportError.
- [ ] **Step 4: Cài đặt `model.py` và `io.py`** theo Interfaces. JSON đầu ra: `{"placements": [{"set_id", "piece_id", "vertices"|"center"}]}`.
- [ ] **Step 5: Chạy, xác nhận PASS** — `.venv/bin/pytest tests/test_io.py -v`.
- [ ] **Step 6: Commit** — `git add -A && git commit -m "feat: data model and JSON io"`

---

### Task 2: Checker độc lập (`verify`)

Task này không phụ thuộc Task 3–8, TV4 làm song song được ngay sau Task 1.

**Files:**
- Create: `nesting/verify.py`, `tests/test_verify.py`

**Interfaces:**
- Consumes: `Problem`, `Placement`, `set_area`, `GAP`, `EPS` (Task 1). **Không** import `geometry`, `placer` hay bất kỳ module solver nào.
- Produces:
  - `fit_rigid(src: np.ndarray, dst: np.ndarray) -> float`: độ lệch lớn nhất (mm) giữa `dst` và bản xoay + dời khớp nhất của `src`
  - `VerifyReport(valid: bool, n: int, waste_area: float, utilization: float, errors: tuple[str, ...], bad_sets: frozenset[int])` (frozen)
  - `verify(problem: Problem, placements: Sequence[Placement]) -> VerifyReport`

- [ ] **Step 1: Viết test thất bại**

Dữ liệu dùng chung trong file test: `SQ` = đa giác vuông 10×10 `[[0,0],[10,0],[10,10],[0,10]]`; `TRI` = tam giác không đối xứng `[[0,0],[10,0],[0,3]]`; hàm phụ `prob(*pieces)` dựng `Problem(6000, 1500, ...)`.

```python
def test_example_n1_valid(example_problem):      # placement n = 1 đúng như đề
    r = verify(example_problem, EXAMPLE_N1)
    assert r.valid and r.n == 1

def test_example_n2_valid(example_problem):      # placement n = 2 đúng như đề
    r = verify(example_problem, EXAMPLE_N2)
    assert r.valid and r.n == 2
    assert r.waste_area == pytest.approx(6000 * 1500 - 2 * set_area(example_problem))

def test_empty_is_valid(example_problem):
    r = verify(example_problem, [])
    assert r.valid and r.n == 0 and r.waste_area == 9_000_000

def test_gap_exactly_1mm_ok():                   # hai SQ, mảnh thứ hai dời x = 11
    assert verify(prob_sq(qty=2), two_squares(dx=11.0)).valid

def test_gap_0_999_rejected():
    r = verify(prob_sq(qty=2), two_squares(dx=10.999))
    assert not r.valid and r.n == 0 and r.bad_sets == {1}

def test_rotated_37_degrees_accepted():          # TRI xoay 37° quanh gốc rồi dời (100, 100)
    assert verify(prob_tri(), rotated_tri(37.0)).valid

def test_mirrored_rejected():                    # TRI lật qua trục y rồi dời
    assert not verify(prob_tri(), mirrored_tri()).valid

def test_reject_cyclic_shift():                  # đúng các đỉnh của TRI nhưng xoay vòng thứ tự
    assert not verify(prob_tri(), cyclic_tri()).valid

def test_out_of_sheet_rejected():                # SQ đặt tại x = -0.01
    assert not verify(prob_sq(qty=1), [square_at(-0.01, 0)]).valid

def test_missing_piece_set_not_counted():        # quantity 2 nhưng chỉ nộp 1 mảnh
    r = verify(prob_sq(qty=2), [square_at(0, 0)])
    assert r.n == 0 and not r.valid

def test_circle_gap_ok_and_bad():                # hai hình tròn r = 5: tâm cách 11 hợp lệ, 10.5 không
    assert verify(prob_circle(5, qty=2), circles(11.0)).valid
    assert not verify(prob_circle(5, qty=2), circles(10.5)).valid

def test_circle_polygon_gap():                   # hình tròn r = 5 tâm (16, 5), SQ tại gốc: khoảng cách 1 → hợp lệ
    assert verify(prob_sq_and_circle(), sq_and_circle(cx=16.0)).valid
    assert not verify(prob_sq_and_circle(), sq_and_circle(cx=15.9)).valid
```

`EXAMPLE_N1`/`EXAMPLE_N2` nằm trong `tests/helpers.py`. Các hàm phụ chỉ dùng ở đây (`prob_sq`, `two_squares`, `rotated_tri`, `circles`, …) viết trong file test.

- [ ] **Step 2: Chạy, xác nhận FAIL** — `.venv/bin/pytest tests/test_verify.py -v`.
- [ ] **Step 3: Cài đặt `fit_rigid`** đúng như đề mô tả (trung bình đỉnh + phép quay số phức):

```python
p = src[:, 0] + 1j * src[:, 1]; q = dst[:, 0] + 1j * dst[:, 1]
pc, qc = p - p.mean(), q - q.mean()
r = np.sum(qc * np.conj(pc)); rot = r / abs(r) if abs(r) > 0 else 1.0
return float(np.max(np.abs(rot * pc + q.mean() - q)))
```

- [ ] **Step 4: Cài đặt `verify`**, kiểm tra theo thứ tự:
  1. `piece_id` lạ, sai loại hình (đa giác mà nộp `center`), sai số đỉnh → lỗi.
  2. `fit_rigid > EPS` → lỗi.
  3. Ra ngoài `[-EPS, L+EPS] × [-EPS, W+EPS]` (hình tròn: tâm ± r) → lỗi.
  4. Khe: lọc cặp bằng `STRtree(geoms).query(geoms, predicate="dwithin", distance=GAP + 1.0)`, trong đó hình tròn dùng `Point(center).buffer(r)` chỉ để lọc. Biên thêm 1.0 là để không bỏ sót cặp, vì buffer nằm lọt trong hình tròn thật. Khoảng cách chính xác: đa giác–đa giác dùng `shapely.distance`; tròn–đa giác dùng `Point(c).distance(poly) - r`; tròn–tròn dùng `|c1 - c2| - r1 - r2`. Nhỏ hơn `GAP - EPS` → lỗi cho cả hai bộ.
  5. Mỗi `set_id` đủ từng loại đúng `quantity`.

  Mỗi lỗi ghi một chuỗi tiếng Việt và đánh dấu bộ liên quan vào `bad_sets`. `n` = số bộ đủ mảnh và không nằm trong `bad_sets`. `valid` = không có lỗi nào. `waste_area = L*W - n*set_area`, `utilization = n*set_area / (L*W)`.
- [ ] **Step 5: Chạy, xác nhận PASS** — `.venv/bin/pytest tests/test_verify.py -v`.
- [ ] **Step 6: Commit** — `git commit -am "feat: independent checker"` (nhớ `git add` file mới).

---

### Task 3: Hình học và các hướng đặt

**Files:**
- Create: `nesting/geometry.py`, `tests/test_geometry.py`

**Interfaces:**
- Consumes: `PieceType`, `Problem`, `GAP`, `DEFAULT_DELTA`, `DEFAULT_QUAD_SEGS` (Task 1).
- Produces:
  - `rotate_points(pts: np.ndarray, theta: float) -> np.ndarray`
  - `inflate_exterior(pts: np.ndarray, d: float, quad_segs: int) -> np.ndarray`: đỉnh vỏ ngoài (không lặp đỉnh đầu) của hình nới đảm bảo chứa trọn offset d
  - `circle_exterior(cx: float, cy: float, r: float, n: int = 32) -> np.ndarray`: n-giác bao ngoài hình tròn bán kính r
  - `candidate_angles(piece: PieceType, mode: str) -> list[float]`: `mode` là `"right"` (0, π/2, π, 3π/2) hoặc `"bbox"` (thêm 4 góc đưa `minimum_rotated_rectangle` về song song trục); hình tròn luôn `[0.0]`; bỏ góc trùng (lệch < 1e-9, mod 2π)
  - `Orientation` (dataclass `frozen=True, eq=False`): `type_id: str`, `theta: float`, `exact: np.ndarray | None` (đỉnh đã xoay, dời để khung bao bắt đầu tại (0, 0)), `center: tuple[float, float] | None` (= (r, r) với hình tròn), `radius: float | None`, `width: float`, `height: float` (khung bao hình chính xác), `inflated: np.ndarray` (vỏ ngoài hình nới, cùng hệ tọa độ), `area: float`
  - `make_orientation(piece: PieceType, theta: float, delta: float, quad_segs: int) -> Orientation`
  - `build_orientations(problem: Problem, mode: str, delta: float, quad_segs: int) -> dict[str, list[Orientation]]`: chỉ giữ hướng có `width ≤ L` và `height ≤ W`. Nếu một loại không còn hướng nào thì thêm hai góc đưa đường kính dài nhất của mảnh (cặp đỉnh xa nhau nhất) về hướng đường chéo `atan2(W, L)` (và + π). Vẫn không vừa thì loại đó ứng với danh sách rỗng.

- [ ] **Step 1: Viết test thất bại**

```python
def test_rotate_90():
    assert np.allclose(rotate_points(np.array([[1.0, 0.0]]), math.pi / 2), [[0.0, 1.0]])

def test_orientation_normalized_and_sized():
    o = make_orientation(rect("R", 60, 80), math.pi / 2, 0.005, 4)
    assert np.allclose(o.exact.min(axis=0), 0) and (o.width, o.height) == pytest.approx((80, 60))

@pytest.mark.parametrize("shape", [SQUARE_10, L_SHAPE])
def test_inflate_covers_true_offset(shape):
    d = 0.505; poly = shapely.Polygon(inflate_exterior(np.array(shape), d, 4))
    for x, y in sample_offset_points(shape, d, n=2000):   # điểm cách biên đúng d
        assert poly.covers(shapely.Point(x, y))

def test_circle_exterior_covers_circle():
    poly = shapely.Polygon(circle_exterior(0, 0, 5.505))
    assert all(poly.covers(shapely.Point(5.505 * math.cos(t), 5.505 * math.sin(t)))
               for t in np.linspace(0, 2 * math.pi, 1000))

def test_inflate_fills_narrow_slot():        # hình chữ C có khe rộng 0.5 mm
    poly = shapely.Polygon(inflate_exterior(np.array(C_SHAPE_SLOT_05), 0.505, 4))
    assert poly.covers(shapely.Point(SLOT_MIDPOINT))

def test_bbox_angle_aligns_rotated_rect():   # hình chữ nhật 100×20 đã xoay 30°
    p = rect_rotated("R", 100, 20, math.radians(30))
    best = min((make_orientation(p, t, 0.005, 4) for t in candidate_angles(p, "bbox")),
               key=lambda o: o.width * o.height)
    assert best.width * best.height == pytest.approx(2000, rel=1e-6)

def test_right_mode_has_four_angles():
    assert len(candidate_angles(rect("R", 60, 80), "right")) == 4

def test_long_piece_gets_diagonal_orientation():
    os_ = build_orientations(Problem(6000, 1500, (rect("LONG", 6100, 10),)), "right", 0.005, 4)
    assert os_["LONG"] and all(o.width <= 6000 and o.height <= 1500 for o in os_["LONG"])

def test_collinear_vertices_roundtrip():     # hình vuông có thêm đỉnh giữa cạnh
    o = make_orientation(PieceType("Q", 1, ((0, 0), (5, 0), (10, 0), (10, 10), (0, 10)), None), 0.3, 0.005, 4)
    assert o.exact.shape == (5, 2)
```

- [ ] **Step 2: Chạy, xác nhận FAIL** — `.venv/bin/pytest tests/test_geometry.py -v`.
- [ ] **Step 3: Cài đặt** theo Interfaces. Hình nới của đa giác: `shapely.Polygon(exact).buffer(d / math.cos(math.pi / (4 * quad_segs)), quad_segs=quad_segs)`, chỉ lấy `.exterior`. Hình tròn: `inflated = circle_exterior(r, r, r + d)`, `d = GAP / 2 + delta`.
- [ ] **Step 4: Chạy, xác nhận PASS.**
- [ ] **Step 5: Commit** — `"feat: orientations and safe inflation"`.

---

### Task 4: Va chạm và Bottom-Left Fill

**Files:**
- Create: `nesting/collision.py`, `nesting/placer.py`, `tests/test_placer.py`

**Interfaces:**
- Consumes: `Orientation` (Task 3), `Placement` (Task 1).
- Produces:
  - `CollisionIndex()` với `add(exterior: np.ndarray) -> None`, `size: int` (property), `truncate(size: int) -> None` (bỏ các hình thêm sau mốc `size`), `collides(candidates: np.ndarray) -> np.ndarray[bool]` (`candidates` là mảng polygon Shapely; True nếu giao, kể cả chạm, với hình nào đã thêm)
  - `Region(x0: float, y0: float, x1: float, y1: float)` (frozen)
  - `Placed(orient: Orientation, x: float, y: float)` (frozen, eq=False) với `exterior() -> np.ndarray` (hình nới đã dời), `bounds() -> tuple[float, float, float, float]` (khung bao hình nới), `translated(dx: float, dy: float) -> Placed`, `to_placement(set_id: int) -> Placement` (đa giác: `exact + (x, y)`; hình tròn: `center + (x, y)`)
  - `place_bottom_left(orients: Sequence[Orientation], region: Region, index: CollisionIndex, obstacles: Sequence[Placed]) -> Placed | None`

- [ ] **Step 1: Viết test thất bại**

```python
def test_first_piece_at_origin():
    p = place_bottom_left(orients_of(rect("A", 60, 80)), Region(0, 0, 6000, 1500), CollisionIndex(), [])
    assert (p.x, p.y) == pytest.approx((0, 0))

def test_pieces_keep_gap_and_pass_verify():      # đặt 20 hình 60×80 liên tiếp
    placed = place_many(rect("A", 60, 80), 20, Region(0, 0, 6000, 1500))
    assert verify(problem_of(rect("A", 60, 80), qty=20), [p.to_placement(1) for p in placed]).valid

def test_too_big_returns_none():
    assert place_bottom_left(orients_of(rect("A", 200, 200)), Region(0, 0, 100, 100), CollisionIndex(), []) is None

def test_small_piece_goes_into_L_hollow():       # chữ L 100×100 cánh rộng 20 ở gốc; vùng 100×100 chỉ còn chỗ trong hõm
    L_placed = place_at(L_SHAPE_100, 0, 0)
    sq = place_bottom_left(orients_of(rect("S", 30, 30)), Region(0, 0, 100, 100), index_with(L_placed), [L_placed])
    assert sq is not None and sq.x >= 20 and sq.y >= 20

def test_collision_index_truncate():
    idx = CollisionIndex(); idx.add(SQ_AT_0); idx.add(SQ_AT_50); idx.truncate(1)
    assert idx.size == 1 and not idx.collides(shapely.polygons([SQ_AT_50]))[0]
```

- [ ] **Step 2: Chạy, xác nhận FAIL.**
- [ ] **Step 3: Cài đặt `CollisionIndex`**: giữ danh sách polygon, dựng lại `STRtree` lười khi có thay đổi; `collides` dùng `tree.query(candidates, predicate="intersects")` và trả mảng bool theo chỉ số ứng viên. Ghi comment `shortcut: dựng lại STRtree sau mỗi lần thêm, đổi sang lưới ô nếu profile (Task 9) cho thấy chậm`.
- [ ] **Step 4: Cài đặt `place_bottom_left`.** Thuật toán (người làm không tự suy ra được nên ghi rõ):
  1. Với mỗi hướng `o` vừa vùng: tập x ứng viên = `{region.x0}` ∪ {`b.maxx - o.inflated[:,0].min()` cho mỗi obstacle b}; tập y tương tự với maxy. Lọc giữ x trong `[x0, x1 - o.width]`, y trong `[y0, y1 - o.height]`.
  2. Lấy tích Descartes, sắp theo `(x + o.width, y)`, kiểm tra theo lô 256 vị trí: dựng hình bằng `shapely.polygons(o.inflated[None] + offsets[:, None])`, gọi `index.collides`. Vị trí đầu tiên không va chạm là ứng viên của hướng này.
  3. Đẩy sát: luân phiên tìm kiếm nhị phân (20 vòng) dịch trái về `x0` rồi dịch xuống về `y0`, chỉ nhận vị trí không va chạm; tối đa 3 lượt.
  4. Trả hướng có `(x + width, y)` nhỏ nhất; không hướng nào đặt được thì trả `None`. Hàm **không** tự thêm vào `index`.
- [ ] **Step 5: Chạy, xác nhận PASS** — `.venv/bin/pytest tests/test_placer.py -v`.
- [ ] **Step 6: Commit** — `"feat: collision index and bottom-left placer"`.

---

### Task 5: Xếp tuần tự từng bộ

**Files:**
- Create: `nesting/sequential.py`, `tests/test_sequential.py`

**Interfaces:**
- Consumes: `Problem` (Task 1), `Orientation` (Task 3), `CollisionIndex`, `Region`, `Placed`, `place_bottom_left` (Task 4).
- Produces:
  - `piece_sequence(problem: Problem, orients: dict[str, list[Orientation]], order: str) -> list[str]`: danh sách `type_id` cho một bộ (lặp theo quantity). `order` là `"area_desc"` (diện tích giảm dần) hoặc `"length_desc"` (cạnh dài nhất của khung bao giảm dần)
  - `pack_sets(orients: dict[str, list[Orientation]], seq: list[str], region: Region, index: CollisionIndex, obstacles: Sequence[Placed], max_sets: int, deadline: float) -> list[list[Placed]]`: đặt lần lượt từng bộ trọn vẹn. Có mảnh không đặt được thì `index.truncate` về mốc trước bộ đó và dừng. Thêm các mảnh đã đặt vào `index` (hàm sở hữu thay đổi của `index`; `obstacles` chỉ đọc). Dừng khi `time.monotonic() > deadline` hoặc đủ `max_sets`.

- [ ] **Step 1: Viết test thất bại**

```python
def test_sequence_respects_quantity(example_problem):
    seq = piece_sequence(example_problem, build_orientations(example_problem, "right", 0.005, 4), "area_desc")
    assert sorted(seq) == ["C1", "R1", "R1"] and seq[0] == "C1"   # C1 ≈ 7854 mm² > R1 = 4800 mm²

def test_pack_sets_example_all_valid(example_problem):
    sets = run_pack(example_problem, Region(0, 0, 6000, 1500), max_sets=50)
    assert len(sets) == 50
    assert verify(example_problem, to_placements(sets)).valid

def test_pack_sets_rolls_back_partial_set(example_problem):   # vùng 400×110: đủ 1 bộ, bộ 2 thiếu chỗ cho C1
    idx = CollisionIndex(); sets = run_pack(example_problem, Region(0, 0, 400, 110), max_sets=5, index=idx)
    assert idx.size == sum(len(s) for s in sets)

def test_pack_sets_stops_at_deadline(example_problem):
    assert run_pack(example_problem, Region(0, 0, 6000, 1500), max_sets=1000, deadline=time.monotonic()) == []
```

`run_pack` và `to_placements` (đánh `set_id` từ 1) là hàm phụ trong file test.

- [ ] **Step 2: Chạy, xác nhận FAIL.**
- [ ] **Step 3: Cài đặt** theo Interfaces.
- [ ] **Step 4: Chạy, xác nhận PASS.**
- [ ] **Step 5: Commit** — `"feat: sequential set packing"`.

---

### Task 6: Xếp khối rồi nhân bản

**Files:**
- Create: `nesting/tiling.py`, `tests/test_tiling.py`

**Interfaces:**
- Consumes: `pack_sets`, `piece_sequence` (Task 5); `Region`, `Placed`, `CollisionIndex` (Task 4).
- Produces:
  - `Module(sets: tuple[tuple[Placed, ...], ...], length: float, height: float)` (frozen, eq=False). `length`/`height` = khung bao hình chính xác của cả khối.
  - `pack_module(orients, seq: list[str], k: int, h: float, L: int, deadline: float) -> Module | None`: gọi `pack_sets` trong `Region(0, 0, L, h)` với `max_sets=k`; trả `None` nếu không đủ k bộ.
  - `min_shift(module: Module, axis: str, deadline: float) -> float`: `axis` là `"x"` hoặc `"y"`; khoảng dời nhỏ nhất (tìm kiếm nhị phân 30 vòng trên `[0, kích thước khung bao hình nới]`) để khối và bản dời của nó không va chạm.
  - `tile(module: Module, L: int, W: int, deadline: float) -> tuple[list[list[Placed]], CollisionIndex]`: đặt bản sao tại `(i*dx, j*dy)` trong khi hình chính xác còn nằm trong vải; mỗi bản sao được kiểm tra với `index` trước khi thêm, va chạm thì bỏ bản sao đó. Trả các bộ và `index` (để Task 7 lấp chỗ trống).

- [ ] **Step 1: Viết test thất bại**

```python
def test_min_shift_rectangles():                 # khối là một hình 60×80; cạnh thẳng nới đúng d / cos(π/16)
    m = Module(((place_at(rect_pts(60, 80), 0, 0),),), 60, 80)
    assert min_shift(m, "x", far_future()) == pytest.approx(60 + 2 * 0.505 / math.cos(math.pi / 16), abs=1e-4)

def test_tile_example_valid_and_many(example_problem):
    sets = tile_problem(example_problem, k=1, h=1500)
    assert verify(example_problem, to_placements(sets)).valid and len(sets) >= 40

def test_tile_train_file_valid(train_file):
    p = load_problem(train_file); sets = tile_problem(p, k=1, h=750)
    assert verify(p, to_placements(sets)).valid and len(sets) >= 1
```

- [ ] **Step 2: Chạy, xác nhận FAIL.**
- [ ] **Step 3: Cài đặt** theo Interfaces.
- [ ] **Step 4: Chạy, xác nhận PASS.**
- [ ] **Step 5: Commit** — `"feat: module tiling"`.

---

### Task 7: Điều phối solver

**Files:**
- Create: `nesting/solver.py`, `tests/test_solver.py`

**Interfaces:**
- Consumes: Task 1–6; `verify` (Task 2) làm chốt cuối.
- Produces:
  - `SolverConfig` (frozen): `strategy: str = "tiling"` (`"tiling"` | `"sequential"`), `angle_mode: str = "bbox"`, `strip_fracs: tuple[int, ...] = (1, 2, 3)` (h = W / f), `k_values: tuple[int, ...] = (1, 2, 3)`, `orders: tuple[str, ...] = ("area_desc", "length_desc")`, `patience_s: float = 20.0`, `delta: float = 0.005`, `quad_segs: int = 4`
  - `config_from_dict(d: dict) -> SolverConfig` (khóa lạ → `ValueError`), `config_id(cfg: SolverConfig) -> str` (chuỗi ngắn, ổn định, dùng trong CSV)
  - `solve(problem: Problem, config: SolverConfig = SolverConfig(), time_limit: float = 100.0) -> list[Placement]`

- [ ] **Step 1: Viết test thất bại**

```python
def test_solve_example_valid(example_problem):
    out = solve(example_problem, time_limit=10)
    r = verify(example_problem, out)
    assert r.valid and r.n >= 40 and sorted({p.set_id for p in out}) == list(range(1, r.n + 1))

def test_solve_respects_time_limit(train_file):
    p = load_problem(train_file); t = time.monotonic()
    out = solve(p, time_limit=5)
    assert time.monotonic() - t <= 7 and verify(p, out).valid

def test_solve_with_circles_is_valid():
    p = Problem(6000, 1500, (PieceType("C", 3, None, 40), rect("R", 120, 50)))
    assert verify(p, solve(p, time_limit=10)).valid

def test_256_vertex_polygon_valid_in_time():     # 256-giác đều bán kính 100 (giới hạn đỉnh của đề)
    p = Problem(6000, 1500, (PieceType("P256", 2, regular_polygon(256, 100), None),)); t = time.monotonic()
    out = solve(p, time_limit=20)
    assert time.monotonic() - t <= 22 and verify(p, out).valid and verify(p, out).n >= 1

def test_piece_too_big_gives_empty():
    assert solve(Problem(6000, 1500, (rect("HUGE", 7000, 1600),)), time_limit=5) == []

def test_early_stop_at_upper_bound():            # 1 mảnh 1500×6000 → n_max = 1, phải dừng ngay
    p = Problem(6000, 1500, (rect("FULL", 6000, 1500),)); t = time.monotonic()
    out = solve(p, time_limit=60)
    assert time.monotonic() - t < 5 and verify(p, out).n == 1

def test_sequential_strategy_valid(train_file):
    p = load_problem(train_file)
    assert verify(p, solve(p, SolverConfig(strategy="sequential", angle_mode="right"), time_limit=10)).valid
```

- [ ] **Step 2: Chạy, xác nhận FAIL.**
- [ ] **Step 3: Cài đặt `solve`** theo spec mục 5.4:
  1. `deadline = time.monotonic() + time_limit`; `n_max = upper_bound`; `build_orientations`; loại nào không có hướng nào thì trả `[]`.
  2. `strategy == "sequential"`: `pack_sets` trên cả tấm.
  3. `strategy == "tiling"`: duyệt tổ hợp (f, k, order) theo thứ tự cho trước. Mỗi tổ hợp: `pack_module` → `tile` → lấp chỗ trống bằng `pack_sets(Region(0, 0, L, W), index=index_của_tile, obstacles=các mảnh đã đặt)`.
  4. Giữ bố cục có nhiều bộ nhất. Dừng khi `n == n_max`, khi quá `patience_s` không cải thiện, hoặc khi hết `deadline`.
  5. Đổi sang `Placement` (`set_id` từ 1), chạy `verify`; nếu `bad_sets` khác rỗng thì bỏ các bộ đó, đánh số lại, verify lại cho đến khi `valid`.
- [ ] **Step 4: Chạy, xác nhận PASS** — `.venv/bin/pytest tests/test_solver.py -v`.
- [ ] **Step 5: Commit** — `"feat: solver orchestration with early stop"`.

---

### Task 8: CLI, bộ đo, vẽ SVG

**Files:**
- Create: `nesting/cli.py`, `nesting/__main__.py`, `nesting/render.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `load_problem`, `load_placements`, `dump_placements` (Task 1), `verify` (Task 2), `solve`, `SolverConfig`, `config_from_dict`, `config_id` (Task 7).
- Produces:
  - `python -m nesting solve INPUT -o OUTPUT [--time-limit 100] [--config cfg.json]`
  - `python -m nesting verify INPUT OUTPUT`: in `VerifyReport` dạng JSON; exit code 0 nếu valid, 1 nếu không
  - `python -m nesting bench DIR --out results.csv [--limit N] [--workers N] [--time-limit 100] [--strategy S] [--angle-mode M]`: CSV đúng cột `file,n,n_max,ratio,utilization,runtime_s,valid,config_id`; chạy song song bằng `multiprocessing.Pool`
  - `python -m nesting render INPUT OUTPUT -o out.svg`: SVG lật trục y (`transform="translate(0,W) scale(1,-1)"`), mỗi bộ một màu
  - `render_svg(problem: Problem, placements: Sequence[Placement]) -> str`

- [ ] **Step 1: Viết test thất bại**

```python
def test_cli_solve_then_verify(tmp_path, example_json):
    run(["solve", example_json, "-o", tmp_path / "o.json", "--time-limit", "5"])
    assert run(["verify", example_json, tmp_path / "o.json"]).returncode == 0

def test_cli_bench_csv_columns(tmp_path, train_dir):
    run(["bench", train_dir, "--out", tmp_path / "r.csv", "--limit", "2", "--time-limit", "5", "--workers", "2"])
    rows = list(csv.DictReader(open(tmp_path / "r.csv")))
    assert len(rows) == 2 and list(rows[0]) == ["file", "n", "n_max", "ratio", "utilization", "runtime_s", "valid", "config_id"]
    assert all(r["valid"] == "True" for r in rows)

def test_render_svg_has_all_pieces(example_problem):
    svg = render_svg(example_problem, EXAMPLE_N2)
    assert svg.startswith("<svg") and svg.count("<polygon") == 4 and svg.count("<circle") == 2
```

`run` gọi `subprocess.run([sys.executable, "-m", "nesting", *map(str, args)])`.

- [ ] **Step 2: Chạy, xác nhận FAIL.**
- [ ] **Step 3: Cài đặt** theo Interfaces.
- [ ] **Step 4: Chạy toàn bộ test** — `.venv/bin/pytest -v` → tất cả PASS.
- [ ] **Step 5: Commit** — `"feat: CLI, bench and SVG render"`.

---

### Task 9: Mốc kiểm chứng (spec mục 5.9)

**Files:**
- Create: `results/checkpoint_*.csv`
- Modify: `docs/superpowers/specs/2026-12-14-nesting-solver-design.md` (mục 5.9: thêm phần "Kết quả")

- [ ] **Step 1: Chạy bốn cấu hình trên 30 file đầu**

```bash
for s in tiling sequential; do for a in right bbox; do
  .venv/bin/python -m nesting bench ../ITHackathon/train --limit 30 --workers 4 --time-limit 100 \
    --strategy $s --angle-mode $a --out results/checkpoint_${s}_${a}.csv
done; done
```

Kỳ vọng: mọi dòng `valid == True`. Nếu không thì dừng lại và sửa (dùng superpowers:systematic-debugging) trước khi so sánh.

- [ ] **Step 2: Tổng hợp.** Với mỗi CSV: trung bình `ratio`, trung vị `runtime_s`. So `tiling` với `sequential` theo từng file (số file thắng/hòa/thua), và `bbox` với `right` (thêm bao nhiêu bộ).
- [ ] **Step 3: Đo nút cổ chai** trên một file:

```bash
.venv/bin/python -m cProfile -s cumtime -m nesting solve ../ITHackathon/train/set_000000.json -o /dev/null --time-limit 30 | head -40
```

Ghi lại tỉ lệ thời gian của việc tạo hình ứng viên (`shapely.polygons`) so với `collides`.
- [ ] **Step 4: Đối chiếu với trang web BTC (thủ công).** Chạy `solve --config` với `{"angle_mode": "right"}` trên file có cận trên nhỏ (tổng số mảnh < 400), nạp `output.json` vào https://it-hackathon-2026.vercel.app/ ("Nạp bố trí"). Kỳ vọng: "Vi phạm 0" và số bộ trùng `verify`. Sửa tay một tọa độ cho hai mảnh cách < 1 mm, kỳ vọng cả web lẫn `verify` đều báo lỗi khe.
- [ ] **Step 5: Ghi kết quả và quyết định vào spec mục 5.9** theo luật đã chốt: nếu `tiling` không hơn `sequential` trên phần lớn file thì đổi mặc định `SolverConfig.strategy` thành `"sequential"` và ghi lý do.
- [ ] **Step 6: Commit** — `git add results docs && git commit -m "docs: checkpoint results and strategy decision"`.

---

## Ngoài phạm vi kế hoạch này

- Thuyết minh Mẫu S1 (spec mục 5.11): tài liệu, không phải phần mềm; TV5 viết song song, lấy số liệu từ Task 9 và bench cuối.
- Lớp AI chọn cấu hình (spec mục 5.8): kế hoạch cho chung kết.
- Email hỏi BTC (Điều 9, máy chấm) và công khai repo trước 26/12: việc của nhóm.
