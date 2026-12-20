"""Phiên bản 7: bộ tìm kiếm Phase 15 chạy chính, phiên bản 6 bổ trợ và dự phòng, trong một hạn giờ cứng.

Mỗi bộ giải chạy trong một tiến trình con và ghi nghiệm ra file mỗi khi tốt hơn. Tiến trình cha chỉ canh giờ, nên bộ
giải bị treo, hết bộ nhớ hay sập trong C++ thì vẫn còn nghiệm tốt nhất để nộp.
"""
import json
import os
import signal
import sys
import tempfile
import time
import traceback
from pathlib import Path

from nesting.io import dumps_placements, loads_placements
from nesting.model import Placement, Problem, upper_bound
from nesting.solver import solve
from nesting.verify import verify

TIME_LIMIT = 116.0      # giây tìm kiếm mặc định
HARD_MARGIN = 2.0       # quá hạn tìm kiếm chừng này thì ngắt, dùng nghiệm đã lưu
_EMPTY = b'{"placements": []}'
_FEW_TYPES = 5          # đề train có 6–16 loại mảnh
_MANY_PIECES = 2000     # đề train có tối đa 1.428 mảnh ở cận trên
_FEW_SHARE = 0.45       # đề ít loại: phần giờ của Phase 15, còn lại cho phiên bản 6
_MIN_V6 = 5.0           # còn ít hơn chừng này giây thì không chạy thêm phiên bản 6
_MAX_RECHECK = 3_000_000  # byte; nghiệm lớn hơn chỉ dựa vào bộ kiểm tra nội bộ để kịp giờ


def engine_share(problem: Problem) -> float:
    """Phần hạn giờ dành cho Phase 15; dưới 1 khi đề khác hẳn tập train (không file nào trong 1000 file train).

    Vừa nhiều loại vừa rất nhiều mảnh thì giao hẳn cho phiên bản 6: lượt gom đầu tiên của nó cần gần hết thời gian.
    """
    if len(problem.pieces) <= _FEW_TYPES:
        return _FEW_SHARE
    return 0.0 if _pieces_at_bound(problem) > _MANY_PIECES else 1.0


def _pieces_at_bound(problem: Problem) -> int:
    return upper_bound(problem) * sum(p.quantity for p in problem.pieces)


def _to_dict(problem: Problem) -> dict:
    return {"L": problem.L, "W": problem.W, "pieces": [
        {"id": p.id, "quantity": p.quantity,
         **({"radius": p.radius} if p.radius is not None else {"vertices": [list(v) for v in p.vertices]})}
        for p in problem.pieces]}


def _save(folder: Path, n: int, rank: int, raw: bytes) -> None:
    """Ghi nguyên tử một nghiệm; tên file xếp theo số bộ rồi tới rank nên file cuối cùng là nghiệm nên dùng."""
    tmp = folder / "dang-ghi"
    tmp.write_bytes(raw)
    os.replace(tmp, folder / f"{n:08d}_{rank}.json")


def _best_n(folder: Path) -> int:
    return max((int(p.name.split("_")[0]) for p in folder.glob("*.json")), default=0)


def _isolated(work, kill_at: float) -> None:
    """Chạy work() trong tiến trình con tới khi xong hoặc tới kill_at (time.monotonic()); lỗi trong con chỉ in ra stderr."""
    pid = os.fork()
    if pid == 0:
        try:
            work()
        except BaseException:
            traceback.print_exc()
        finally:
            sys.stderr.flush()
            os._exit(0)
    done = 0
    try:
        while not done and time.monotonic() < kill_at:
            done, _ = os.waitpid(pid, os.WNOHANG)
            if not done:
                time.sleep(0.02)
    finally:
        if not done:
            os.kill(pid, signal.SIGKILL)
            os.waitpid(pid, 0)


def solve_raw(problem: Problem, time_limit: float = TIME_LIMIT, start: float | None = None) -> bytes:
    """Xếp nhiều bộ nhất có thể, trả về lời giải dạng JSON.

    Args:
        problem: đề bài.
        time_limit: số giây tìm kiếm; cả hàm kết thúc chậm nhất khoảng time_limit + HARD_MARGIN giây kể từ start.
        start: gốc tính giờ theo time.monotonic(); None là lúc gọi hàm.

    Returns:
        JSON của lời giải hợp lệ tốt nhất; danh sách rỗng nếu không xếp được bộ nào.
    """
    start = time.monotonic() if start is None else start
    end, hard, bound = start + time_limit, start + time_limit + HARD_MARGIN, upper_bound(problem)
    if not bound:
        return _EMPTY
    if not hasattr(os, "fork"):   # Windows: không tách được tiến trình con, kernel C++ cũng cần Linux
        return dumps_placements(solve(problem, time_limit=min(time_limit, 100.0))).encode()
    with tempfile.TemporaryDirectory(prefix="nesting-v7-") as tmp:
        folder = Path(tmp)
        share = engine_share(problem) * time_limit

        def engine(limit: float) -> None:
            from nesting.phase15 import search   # nạp trong con: thiếu scipy thì vẫn còn phiên bản 6
            search(_to_dict(problem), start, limit, lambda n, raw, final: _save(folder, n, 1 + final, raw))

        def version6() -> None:
            # Bước kiểm tra cuối của phiên bản 6 chạy sau hạn, lâu tới ~14 s khi có hơn chục nghìn mảnh 256 đỉnh.
            spare = 1.0 + min(16.0, _pieces_at_bound(problem) / 800)
            found = solve(problem, time_limit=end - time.monotonic() - spare, floor=_best_n(folder))
            if found:
                _save(folder, len({p.set_id for p in found}), 0, dumps_placements(found).encode())

        if share:
            _isolated(lambda: engine(share), start + share + HARD_MARGIN)
        # Đề lạ, hoặc Phase 15 dừng sớm / sập: phiên bản 6 dùng phần giờ còn lại để tìm thêm.
        if _best_n(folder) < bound and end - time.monotonic() > _MIN_V6:
            _isolated(version6, hard)
        if not _best_n(folder) and end - time.monotonic() > _MIN_V6:
            _isolated(lambda: engine(time_limit), hard)   # phiên bản 6 sập sớm ở đề giao hẳn cho nó
        for path in sorted(folder.glob("*.json"), reverse=True):
            raw = path.read_bytes()
            late = len(raw) > _MAX_RECHECK or time.monotonic() > hard - 0.5
            if late or verify(problem, loads_placements(raw)).valid:
                return raw
    return _EMPTY


def solve_v7(problem: Problem, time_limit: float = TIME_LIMIT) -> list[Placement]:
    """Như solve_raw nhưng trả danh sách Placement (dùng cho bench và gọi từ mã Python)."""
    return loads_placements(solve_raw(problem, time_limit))
