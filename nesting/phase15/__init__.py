"""Bộ tìm kiếm Phase 15 của Đăng: gom theo loại trên ba quần thể, rồi nén toàn cục bằng L-BFGS-B và sửa chỗ nghẽn.

Mã lấy từ nhánh dang/phase15-integrated-results (9242849), giữ nguyên thuật toán và lịch chạy. Chỉ thêm: báo nghiệm ra
ngoài mỗi khi tốt hơn (on_best), tự dịch kernel, và góc chéo cho mảnh dài hơn khổ vải.
"""
from time import monotonic

import shapely as sh

from nesting.phase15.finish5 import finish
from nesting.phase15.islands import PROFILES, IslandSearch
from nesting.phase15.rigid import Pieces

_FINISH = 1.4   # giây dành cho bước tinh chỉnh tọa độ sau khi hết giờ tìm kiếm


def search(data: dict, start: float, limit: float, save, seed: int = 2026, profile: str = "15") -> None:
    """Tìm kiếm rồi tinh chỉnh; mọi kết quả đi ra qua save nên bị ngắt giữa chừng vẫn còn nghiệm tốt nhất.

    Args:
        data: đề bài dạng dict JSON, tấm phải là 6000 × 1500.
        start: gốc thời gian theo time.monotonic(); các mốc của lịch chạy tính từ đây.
        limit: số giây tìm kiếm tối đa.
        save: hàm (n, raw: bytes, final: bool) nhận nghiệm JSON đã qua bộ kiểm tra nội bộ.

    Raises:
        ValueError, OSError: đề ngoài phạm vi (khổ vải khác) hoặc không dịch được kernel C++.
    """
    end = start + min(PROFILES[profile][-1][1], limit)
    pieces = Pieces(data)
    pieces.tighten()
    island = IslandSearch(pieces, start, end, seed, set())
    island.on_best = lambda n, raw: save(n, raw, False)
    try:
        island.run(profile)
    except (TimeoutError, MemoryError, ArithmeticError, sh.GEOSException):
        pass   # nghiệm tốt nhất đã được save
    finally:
        island.contact.close()
    if island.n:
        save(island.n, finish(pieces, island.best, island.n, min(end + _FINISH, monotonic() + 3)), True)
