"""Chỉ mục va chạm giữa các hình nới đã đặt."""
import numpy as np
import shapely
from shapely import STRtree


class CollisionIndex:
    """Giữ các hình nới đã đặt; trả lời hàng loạt "vị trí ứng viên có chạm hình nào không"."""

    def __init__(self) -> None:
        self._polys: list[shapely.Polygon] = []
        self._tree: STRtree | None = None

    @property
    def size(self) -> int:
        return len(self._polys)

    def add(self, exterior: np.ndarray) -> None:
        """Thêm một hình nới (đỉnh vỏ ngoài đã dời tới vị trí đặt)."""
        self._polys.append(shapely.Polygon(exterior))
        self._tree = None

    def truncate(self, size: int) -> None:
        """Bỏ các hình thêm sau mốc size (dùng để hoàn tác một bộ đặt dở)."""
        del self._polys[size:]
        self._tree = None

    def collides(self, candidates: np.ndarray) -> np.ndarray:
        """Mảng bool: True nếu ứng viên giao (kể cả chạm) với ít nhất một hình đã thêm."""
        hit = np.zeros(len(candidates), dtype=bool)
        if not self._polys or len(candidates) == 0:
            return hit
        if self._tree is None:
            # shortcut: dựng lại STRtree sau mỗi lần thêm, đổi sang lưới ô nếu profile (Task 9) cho thấy chậm
            self._tree = STRtree(self._polys)
        hit[self._tree.query(candidates, predicate="intersects")[0]] = True
        return hit
