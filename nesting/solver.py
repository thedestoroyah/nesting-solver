"""Điều phối solver: gom theo loại, xếp khối, lấp chỗ trống; giữ lời giải tốt nhất và kiểm tra trước khi xuất."""
import dataclasses
import hashlib
import itertools
import json
import time
from dataclasses import dataclass
from functools import partial

from nesting.collision import CollisionIndex
from nesting.geometry import Orientation, build_orientations
from nesting.grouped import Packer, search_grouped
from nesting.model import DEFAULT_DELTA, DEFAULT_QUAD_SEGS, Placement, Problem, upper_bound
from nesting.placer import Placed, Region, place_bottom_left
from nesting.placer_nfp import NfpPlacer
from nesting.scan import ScanPlacer
from nesting.sequential import pack_sets, piece_sequence
from nesting.tiling import pack_module, pair_modules, rotate_module, tile
from nesting.verify import verify

STRATEGIES = ("grouped", "tiling", "sequential")
PLACERS = ("blf", "nfp")
GROUPED_PLACERS = ("nfp", "scan")
_ANGLE_SETS = {"both": ("right", "bbox")}   # "bbox" chứa "right", nhưng BLF tham lam nên mỗi tập góc thắng ở file khác nhau
_TILE_FRAC = 0.6    # phần hạn giờ tối đa cho việc xếp và nhân bản khối; còn lại để lấp chỗ trống
_SAFE_SHARE = 0.05  # phần hạn giờ để xếp khối lấy lời giải an toàn trước khi gom theo loại
_GROUP_SHARE = 0.8  # gom theo loại chạy tới mốc này; phần còn lại dành cho xếp khối và lấp chỗ trống
_FILL_SHARE = 3     # mỗi bố cục được lấp tối đa 1/3 thời gian còn lại, để bố cục sau vẫn có lượt


@dataclass(frozen=True)
class SolverConfig:
    """Các "núm vặn" của solver; lớp AI ở chung kết sẽ chọn các giá trị này."""

    strategy: str = "grouped"                  # "grouped" (gom theo loại, rồi xếp khối) | "tiling" | "sequential"
    angle_mode: str = "both"                   # "right" | "bbox" | "both" (thử lần lượt cả hai tập góc)
    strip_fracs: tuple[int, ...] = (1, 2, 3)   # bề rộng dải h = W / f
    k_values: tuple[int, ...] = (1, 2)         # số bộ trong một khối; k = 3 tốn nửa thời gian mà không thêm bộ
    orders: tuple[str, ...] = ("area_desc", "length_desc")
    # BLF đứng trước để luôn có lời giải an toàn, kể cả khi NFP quá chậm với một đề lạ.
    placers: tuple[str, ...] = ("blf", "nfp")  # cách đặt mảnh khi xếp khối, thử lần lượt (sequential: chỉ dùng cái đầu)
    fill_placer: str = "nfp"                   # cách đặt mảnh khi lấp chỗ trống
    delta: float = DEFAULT_DELTA
    quad_segs: int = DEFAULT_QUAD_SEGS
    alternate: bool = True                     # thử thêm khối đôi: khối + khối xoay 180° (xếp đầu đuôi)
    grouped_placer: str = "scan"               # "scan" (kernel C++ quét hàng, nhanh ~17 lần; thiếu thì dùng nfp) | "nfp"


def config_from_dict(d: dict) -> SolverConfig:
    """Dựng SolverConfig từ dict (vd. đọc từ JSON); danh sách được đổi thành tuple.

    Raises:
        ValueError: có khóa không thuộc SolverConfig.
    """
    names = {f.name for f in dataclasses.fields(SolverConfig)}
    unknown = set(d) - names
    if unknown:
        raise ValueError(f"khóa cấu hình không hợp lệ: {sorted(unknown)}")
    return SolverConfig(**{k: tuple(v) if isinstance(v, list) else v for k, v in d.items()})


def config_id(cfg: SolverConfig) -> str:
    """Mã ngắn, ổn định cho một cấu hình (dùng trong CSV của bench)."""
    digest = hashlib.sha1(json.dumps(dataclasses.asdict(cfg), sort_keys=True).encode()).hexdigest()
    return f"{cfg.strategy}-{cfg.angle_mode}-{digest[:6]}"


class _Search:
    """Giữ lời giải tốt nhất và điều kiện dừng (hết giờ hoặc đạt cận trên).

    Không dừng sớm khi lâu không cải thiện: đề xếp hạng theo tổng WA, thời gian chỉ tính khi hai tổng bằng nhau.
    """

    def __init__(self, n_max: int, deadline: float) -> None:
        self.best: list[list[Placed]] = []
        self.n_max, self.deadline = n_max, deadline

    def offer(self, sets: list[list[Placed]]) -> None:
        if len(sets) > len(self.best):
            self.best = sets

    def done(self) -> bool:
        return len(self.best) >= self.n_max or time.monotonic() > self.deadline


@dataclass(frozen=True, eq=False)
class _Layout:
    """Một tấm vải đã nhân bản khối, kèm những gì cần để lấp chỗ trống tiếp."""

    sets: list[list[Placed]]
    index: CollisionIndex
    orients: dict[str, list[Orientation]]
    seq: list[str]


def _tile_layouts(problem: Problem, orient_sets, config: SolverConfig, places, search: _Search,
                  tile_deadline: float) -> list[_Layout]:
    """Thử mọi cấu hình (k, order, f, tập góc, hàm đặt mảnh), khối nhỏ trước vì rẻ; trả mọi bố cục dựng được."""
    layouts: list[_Layout] = []
    for k, order, f, orients, place in itertools.product(config.k_values, config.orders, config.strip_fracs,
                                                         orient_sets, places):
        # Chưa có bố cục nào thì được dùng tới hạn cuối, để luôn cố có ít nhất một lời giải.
        limit = tile_deadline if layouts else search.deadline
        if search.done() or time.monotonic() > limit:
            break
        seq = piece_sequence(problem, orients, order)
        module = pack_module(orients, seq, k, problem.W / f, problem.L, limit, place)
        if module is None:
            continue
        tries = [module]
        if config.alternate and (rot := rotate_module(module, orients)) is not None:
            tries += pair_modules(module, rot, problem.L, problem.W, search.deadline)
        for m in tries:
            sets, index = tile(m, problem.L, problem.W, search.deadline)
            search.offer(sets)
            layouts.append(_Layout(sets, index, orients, seq))
    return layouts


def _fill_layouts(problem: Problem, layouts: list[_Layout], search: _Search, place) -> None:
    """Lấp chỗ trống (đặt mảnh bằng place) lần lượt các bố cục, nhiều bộ trước, đến khi hết giờ hoặc đạt cận trên."""
    for lay in sorted(layouts, key=lambda lay: -len(lay.sets)):
        if search.done():
            return
        now = time.monotonic()
        extra = pack_sets(lay.orients, lay.seq, Region(0, 0, problem.L, problem.W), lay.index,
                          [p for s in lay.sets for p in s], search.n_max - len(lay.sets),
                          now + (search.deadline - now) / _FILL_SHARE, place)
        search.offer(lay.sets + extra)


def _finalize(problem: Problem, sets: list[list[Placed]]) -> list[Placement]:
    """Đổi sang Placement, bỏ các bộ checker báo vi phạm cho đến khi hợp lệ hoàn toàn."""
    while sets:
        placements = [p.to_placement(i) for i, s in enumerate(sets, start=1) for p in s]
        report = verify(problem, placements)
        if report.valid:
            return placements
        if not report.bad_sets:
            return []   # lỗi không gắn được với bộ nào: trả lời giải rỗng cho an toàn
        sets = [s for i, s in enumerate(sets, start=1) if i not in report.bad_sets]
    return []


def solve(problem: Problem, config: SolverConfig = SolverConfig(), time_limit: float = 100.0,
          floor: int = 0) -> list[Placement]:
    """Tìm cách xếp nhiều bộ trọn vẹn nhất lên tấm vải.

    Args:
        problem: đề bài.
        config: cấu hình solver.
        time_limit: hạn thời gian (giây) cho phần tìm kiếm; bước kiểm tra cuối chạy thêm sau đó.
        floor: số bộ nơi khác đã xếp được; pha gom theo loại nhắm thẳng floor + 1.

    Returns:
        Danh sách Placement đã qua verify (valid), set_id liên tục từ 1; rỗng nếu không xếp được bộ nào.

    Raises:
        ValueError: config.strategy, config.placers, config.fill_placer hoặc config.grouped_placer không hợp lệ.
    """
    if config.strategy not in STRATEGIES:
        raise ValueError(f"strategy không hợp lệ: {config.strategy!r}")
    if not config.placers or not {*config.placers, config.fill_placer} <= set(PLACERS):
        raise ValueError(f"placer không hợp lệ: {config.placers!r}, {config.fill_placer!r}")
    if config.grouped_placer not in GROUPED_PLACERS:
        raise ValueError(f"grouped_placer không hợp lệ: {config.grouped_placer!r}")
    deadline = time.monotonic() + time_limit
    if not problem.pieces:
        return []
    orient_sets = [build_orientations(problem, mode, config.delta, config.quad_segs)
                   for mode in _ANGLE_SETS.get(config.angle_mode, (config.angle_mode,))]
    if any(not v for orients in orient_sets for v in orients.values()):
        return []
    search = _Search(upper_bound(problem), deadline)
    nfp_placer = NfpPlacer(config.delta, config.quad_segs)
    # Đề quá lởm chởm thì NFP vừa chậm vừa không chính xác: dùng BLF thay chỗ, và không thử BLF hai lần.
    nfp_usable = nfp_placer.handles(orient_sets[0])
    nfp_place = nfp_placer.place if nfp_usable else place_bottom_left
    place_by = {"blf": place_bottom_left, "nfp": nfp_place}
    places = list(dict.fromkeys(place_by[name] for name in config.placers))
    if config.strategy == "sequential":
        orients = orient_sets[0]
        seq = piece_sequence(problem, orients, config.orders[0])
        search.offer(pack_sets(orients, seq, Region(0, 0, problem.L, problem.W), CollisionIndex(), [],
                               search.n_max, deadline, places[0]))
    else:
        # BLF quá chậm để đặt cả tấm nhiều lượt, nên đề lởm chởm chỉ xếp khối (trừ khi có kernel quét hàng).
        scan = ScanPlacer.create(problem) if config.strategy == "grouped" and config.grouped_placer == "scan" else None
        if config.strategy == "grouped" and (nfp_usable or scan):
            start = deadline - time_limit
            _tile_layouts(problem, orient_sets, config, places, search, start + _SAFE_SHARE * time_limit)
            group = partial(Packer, problem, orient_sets[0], orient_sets[-1], nfp_place,
                            start + _GROUP_SHARE * time_limit)
            tried_all = search_grouped(group(scan=scan), max(len(search.best), floor), search.n_max, search.offer)
            # Đề ít loại: kernel thử hết thứ tự sau vài giây. NFP chậm hơn nhưng đặt chính xác hơn, nên dùng giờ thừa.
            if tried_all and scan and nfp_usable:
                search_grouped(group(), max(len(search.best), floor), search.n_max, search.offer)
        left = deadline - time.monotonic()
        layouts = _tile_layouts(problem, orient_sets, config, places, search, deadline - (1 - _TILE_FRAC) * left)
        _fill_layouts(problem, layouts, search, place_by[config.fill_placer])
    return _finalize(problem, search.best)
