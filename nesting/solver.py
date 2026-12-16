"""Điều phối solver: thử các cấu hình, giữ lời giải tốt nhất, dừng sớm, kiểm tra trước khi xuất."""
import dataclasses
import hashlib
import json
import time
from dataclasses import dataclass

from nesting.collision import CollisionIndex
from nesting.geometry import build_orientations
from nesting.model import DEFAULT_DELTA, DEFAULT_QUAD_SEGS, Placement, Problem, upper_bound
from nesting.placer import Placed, Region
from nesting.sequential import pack_sets, piece_sequence
from nesting.tiling import pack_module, pair_modules, rotate_module, tile
from nesting.verify import verify

STRATEGIES = ("tiling", "sequential")


@dataclass(frozen=True)
class SolverConfig:
    """Các "núm vặn" của solver; lớp AI ở chung kết sẽ chọn các giá trị này."""

    strategy: str = "tiling"
    angle_mode: str = "bbox"
    strip_fracs: tuple[int, ...] = (1, 2, 3)   # bề rộng dải h = W / f
    k_values: tuple[int, ...] = (1, 2, 3)      # số bộ trong một khối
    orders: tuple[str, ...] = ("area_desc", "length_desc")
    patience_s: float = 20.0                   # dừng nếu quá thời gian này không tăng được n
    delta: float = DEFAULT_DELTA
    quad_segs: int = DEFAULT_QUAD_SEGS
    alternate: bool = True                     # thử thêm khối đôi: khối + khối xoay 180° (xếp đầu đuôi)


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
    """Giữ lời giải tốt nhất và điều kiện dừng (hết giờ, đạt cận trên, hết kiên nhẫn)."""

    def __init__(self, n_max: int, deadline: float, patience_s: float) -> None:
        self.best: list[list[Placed]] = []
        self.n_max, self.deadline, self.patience_s = n_max, deadline, patience_s
        self.last_improve = time.monotonic()

    def offer(self, sets: list[list[Placed]]) -> None:
        if len(sets) > len(self.best):
            self.best, self.last_improve = sets, time.monotonic()

    def done(self) -> bool:
        now = time.monotonic()
        # Patience chỉ tính khi đã có lời giải, để luôn thử ít nhất một cấu hình.
        return (len(self.best) >= self.n_max or now > self.deadline
                or (bool(self.best) and now - self.last_improve > self.patience_s))


def _search_tiling(problem, orients, config: SolverConfig, search: _Search) -> None:
    """Thử mọi tổ hợp (order, f, k) chỉ bằng nhân bản khối (nhanh), rồi lấp chỗ trống cho bố cục tốt nhất.

    Lấp chỗ trống trên cả tấm chậm hơn nhân bản hàng trăm lần (đo ở Task 9), nên chỉ làm một lần ở cuối.
    """
    best: tuple[list[list[Placed]], CollisionIndex, list[str]] | None = None
    for order in config.orders:
        seq = piece_sequence(problem, orients, order)
        for f in config.strip_fracs:
            for k in config.k_values:
                if search.done():
                    break
                module = pack_module(orients, seq, k, problem.W / f, problem.L, search.deadline)
                if module is None:
                    continue
                tries = [module]
                if config.alternate and (rot := rotate_module(module, orients)) is not None:
                    tries += pair_modules(module, rot, problem.L, problem.W, search.deadline)
                for m in tries:
                    sets, index = tile(m, problem.L, problem.W, search.deadline)
                    if best is None or len(sets) > len(best[0]):
                        best = (sets, index, seq)
                    search.offer(sets)
    # Chỉ deadline và cận trên chặn bước lấp chỗ trống; patience chỉ cắt việc thử thêm cấu hình.
    if best is None or len(search.best) >= search.n_max or time.monotonic() > search.deadline:
        return
    sets, index, seq = best
    obstacles = [p for s in sets for p in s]
    extra = pack_sets(orients, seq, Region(0, 0, problem.L, problem.W), index, obstacles,
                      search.n_max - len(sets), search.deadline)
    search.offer(sets + extra)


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


def solve(problem: Problem, config: SolverConfig = SolverConfig(), time_limit: float = 100.0) -> list[Placement]:
    """Tìm cách xếp nhiều bộ trọn vẹn nhất lên tấm vải.

    Args:
        problem: đề bài.
        config: cấu hình solver.
        time_limit: hạn thời gian (giây) cho phần tìm kiếm; bước kiểm tra cuối chạy thêm sau đó.

    Returns:
        Danh sách Placement đã qua verify (valid), set_id liên tục từ 1; rỗng nếu không xếp được bộ nào.

    Raises:
        ValueError: config.strategy không hợp lệ.
    """
    if config.strategy not in STRATEGIES:
        raise ValueError(f"strategy không hợp lệ: {config.strategy!r}")
    deadline = time.monotonic() + time_limit
    if not problem.pieces:
        return []
    orients = build_orientations(problem, config.angle_mode, config.delta, config.quad_segs)
    if any(not v for v in orients.values()):
        return []
    search = _Search(upper_bound(problem), deadline, config.patience_s)
    if config.strategy == "sequential":
        seq = piece_sequence(problem, orients, config.orders[0])
        search.offer(pack_sets(orients, seq, Region(0, 0, problem.L, problem.W), CollisionIndex(), [],
                               search.n_max, deadline))
    else:
        _search_tiling(problem, orients, config, search)
    return _finalize(problem, search.best)
