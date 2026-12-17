"""Chỉ mục va chạm giữa các hình nới đã đặt."""
import copy

import numpy as np
import shapely
from shapely import STRtree

_CELL = 2.0                     # cạnh ô lưới (mm)
_CELL_SAFE = _CELL * 0.72       # > nửa đường chéo ô: tâm ô nằm trong hình co chừng này thì cả ô nằm trong hình
_GRID_PAD = 256                 # số ô nới thêm mỗi lần lưới phải lớn lên
_FIRST_PROBES = 8               # lượt đầu chỉ dùng 1/8 số điểm dò
# Số hình tô tối đa mỗi lần hỏi. Lưới tô dở vẫn lọc đúng, còn tô một lèo cả tấm (hàng nghìn mảnh viền gồ ghề) thì
# mất cả phút mà không dừng được khi hết giờ.
_PAINT_BATCH = 4


class CollisionIndex:
    """Giữ các hình nới đã đặt; trả lời hàng loạt "vị trí ứng viên có chạm hình nào không"."""

    def __init__(self) -> None:
        self._polys: list[shapely.Polygon] = []
        self._tree: STRtree | None = None
        # Điểm bắt đầu quét x cho từng (hướng đặt, vùng): chỉ thêm hình thì vị trí trống đầu tiên
        # không thể lùi về trái, nên lần quét sau bắt đầu từ đó. Xóa khi bỏ hình (truncate).
        self.scan_start: dict[tuple, float] = {}
        # Vùng còn đặt được của từng (hướng đặt, vùng) và số mảnh đã trừ, do placer_nfp dùng. Cũng xóa khi truncate.
        self.free_cache: dict[tuple, tuple] = {}
        # Lưới ô: True = ô nằm trọn trong một hình đã thêm. surely_hits tô dần; _painted là số hình đầu đã tô.
        self._grid = np.zeros((0, 0), dtype=bool)
        self._painted = 0

    @property
    def size(self) -> int:
        return len(self._polys)

    def add(self, exterior: np.ndarray) -> None:
        """Thêm một hình nới (đỉnh vỏ ngoài đã dời tới vị trí đặt)."""
        self._polys.append(shapely.Polygon(exterior))
        self._tree = None

    def copy(self) -> "CollisionIndex":
        """Bản sao độc lập: thêm hoặc bỏ hình ở bản này không ảnh hưởng bản kia."""
        new = copy.copy(self)
        new._polys, new._grid = list(self._polys), self._grid.copy()
        new.scan_start, new.free_cache = dict(self.scan_start), dict(self.free_cache)
        return new

    def truncate(self, size: int) -> None:
        """Bỏ các hình thêm sau mốc size (dùng để hoàn tác một bộ đặt dở)."""
        del self._polys[size:]
        self._tree = None
        self.scan_start.clear()
        self.free_cache.clear()
        if self._painted > size:
            self._grid[:] = False
            self._painted = 0

    def _paint(self, poly: shapely.Polygon) -> None:
        """Đánh dấu các ô (tọa độ không âm) nằm trọn trong poly, nới lưới nếu cần."""
        core = poly.buffer(-_CELL_SAFE)
        if core.is_empty:
            return
        lo = np.maximum(np.floor(np.array(core.bounds[:2]) / _CELL).astype(int), 0)
        hi = np.floor(np.array(core.bounds[2:]) / _CELL).astype(int) + 1
        if (hi <= lo).any():
            return
        if (hi >= self._grid.shape).any():   # hàng/cột cuối luôn để trống, làm chỗ cho điểm dò ra ngoài lưới
            grown = np.zeros(np.maximum(self._grid.shape, hi + _GRID_PAD), dtype=bool)
            grown[:self._grid.shape[0], :self._grid.shape[1]] = self._grid
            self._grid = grown
        xs, ys = ((np.arange(a, b) + 0.5) * _CELL for a, b in zip(lo, hi))
        shapely.prepare(core)
        self._grid[lo[0]:hi[0], lo[1]:hi[1]] |= shapely.contains_xy(core, xs[:, None], ys[None, :])

    def surely_hits(self, probes: np.ndarray, offsets: np.ndarray) -> np.ndarray:
        """Bộ lọc nhanh: True nếu chắc chắn va chạm; False nghĩa là chưa biết, phải hỏi collides.

        Args:
            probes: mảng (p, 2) các điểm nằm trong hình nới của mảnh, ở hệ tọa độ của mảnh.
            offsets: mảng (n, 2) các vị trí đặt ứng viên.
        """
        batch = self._polys[self._painted:self._painted + _PAINT_BATCH]
        for poly in batch:
            self._paint(poly)
        self._painted += len(batch)
        if self._grid.size == 0:
            return np.zeros(len(offsets), dtype=bool)
        hit = np.zeros(len(offsets), dtype=bool)
        last = np.array(self._grid.shape) - 1
        # Vài điểm dò đầu đã đủ loại phần lớn ứng viên; chỉ dò tiếp những ứng viên còn chưa rõ.
        for part in (probes[::_FIRST_PROBES], probes):
            todo = np.flatnonzero(~hit)
            cells = np.floor((offsets[todo, None] + part[None]) / _CELL)
            cells = np.clip(cells, -1, last).astype(np.intp)   # ngoài lưới: -1 hoặc last, đều là hàng/cột trống
            hit[todo] = self._grid[cells[..., 0], cells[..., 1]].any(axis=1)
        return hit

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
