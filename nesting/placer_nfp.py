"""Đặt một mảnh kiểu Bottom-Left bằng NFP: vị trí tốt nhất là đỉnh trái-dưới nhất của (vùng cho phép − hợp các NFP)."""
import math
import time
import warnings
from itertools import combinations_with_replacement
from typing import Sequence

import numpy as np
import shapely

from nesting.collision import CollisionIndex
from nesting.geometry import Orientation, circle_exterior, inflate_distance, rotate_points
from nesting.model import GAP
from nesting.nfp import is_exact, nfp, thinned
from nesting.placer import Placed, Region, _free, place_bottom_left

_SLACK = 0.005    # mm: khe dư để sai số làm tròn của NFP không làm hai hình nới chạm nhau
_TOL = 1e-9
_PAD = 1e-7       # nới vùng suy biến (mảnh vừa khít) để phép trừ vẫn có diện tích; tọa độ được kẹp lại sau
_CHUNK = 16       # số đỉnh ứng viên kiểm tra chính xác mỗi lô
_TEST_ANGLE = 1.0  # rad: góc lẻ để các cạnh không song song, vì cạnh song song làm số đoạn tăng gấp đôi giả tạo
_BATCH = 200      # số mảnh trừ NFP mỗi lô: tổng thời gian như trừ một lần, nhưng dừng được giữa chừng khi hết giờ


def _outline(o: Orientation) -> np.ndarray:
    """Đỉnh hình thật, chưa nới khe; hình tròn dùng đa giác bao ngoài."""
    return circle_exterior(*o.center, o.radius) if o.exact is None else o.exact


class NfpPlacer:
    """Placer NFP cho MỘT đề bài: bộ nhớ đệm NFP theo tên loại mảnh, nên đề khác phải dùng đối tượng khác."""

    def __init__(self, delta: float, quad_segs: int) -> None:
        # Hai hình nới (dùng cho lần kiểm tra chính xác) không chạm nhau khi hai hình thật cách nhau ít nhất chừng này.
        self._gap = 2 * inflate_distance(GAP / 2 + delta, quad_segs) + _SLACK
        self._shapes: dict[str, tuple[np.ndarray, float]] = {}
        # (loại a, loại b, góc tương đối) → NFP đã cộng khe, trong hệ tọa độ của a chưa xoay.
        self._cache: dict[tuple, shapely.Geometry] = {}

    def _shape(self, o: Orientation) -> tuple[np.ndarray, float]:
        """Viền của loại mảnh khi chưa xoay (đỉnh đầu làm gốc) sau khi bớt điểm thừa, kèm độ lệch tối đa (mm)."""
        if o.type_id not in self._shapes:
            pts = _outline(o)
            self._shapes[o.type_id] = thinned(rotate_points(pts - pts[0], -o.theta))
        return self._shapes[o.type_id]

    def handles(self, orients: dict[str, list[Orientation]]) -> bool:
        """False nếu đề có cặp mảnh quá lởm chởm để tính NFP chính xác; khi đó chỉ nên dùng BLF."""
        try:
            shapes = [self._shape(options[0])[0] for options in orients.values()]
        except shapely.errors.GEOSException:   # mảnh suy biến, vd. nhỏ hơn cả mức gộp đỉnh trùng
            return False
        return all(is_exact(a, rotate_points(b, _TEST_ANGLE)) for a, b in combinations_with_replacement(shapes, 2))

    def _nfp_around(self, p: Placed, o: Orientation) -> shapely.Geometry:
        """Vùng cấm cho góc dưới-trái của o do mảnh p gây ra; NFP chỉ tính một lần cho mỗi góc tương đối."""
        a = p.orient
        key = (a.type_id, o.type_id, round((o.theta - a.theta) % (2 * math.pi), 6) % round(2 * math.pi, 6))
        local = self._cache.get(key)
        if local is None:
            (sa, tol_a), (so, tol_o) = self._shape(a), self._shape(o)
            local = shapely.buffer(nfp(sa, rotate_points(so, o.theta - a.theta)), self._gap + tol_a + tol_o,
                                   join_style="mitre", mitre_limit=2.0)
            self._cache[key] = local
        shift = _outline(a)[0] - _outline(o)[0] + (p.x, p.y)
        return shapely.transform(local, lambda c: rotate_points(c, a.theta) + shift)

    def _free_region(self, o: Orientation, region: Region, index: CollisionIndex, obstacles: Sequence[Placed],
                     deadline: float) -> shapely.Geometry | None:
        """Vùng còn đặt được o; None nếu hết giờ. Nhớ trong index, lần sau chỉ trừ thêm NFP của những mảnh mới."""
        key = (id(o), region)
        done, free = index.free_cache.get(key, (0, None))
        if free is None:
            free = shapely.box(region.x0 - _PAD, region.y0 - _PAD,
                               region.x1 - o.width + _PAD, region.y1 - o.height + _PAD)
        for start in range(done, len(obstacles), _BATCH):
            if free.is_empty:
                break
            banned = []
            for p in obstacles[start:start + _BATCH]:
                if time.monotonic() > deadline:
                    return None
                banned.append(self._nfp_around(p, o))
            free = shapely.difference(free, banned[0] if len(banned) == 1 else shapely.union_all(banned))
        index.free_cache[key] = (len(obstacles), free)
        return free

    def _best_vertex(self, o: Orientation, region: Region, index: CollisionIndex, obstacles: Sequence[Placed],
                     x_limit: float, deadline: float) -> np.ndarray | None:
        """Đỉnh trái nhất rồi thấp nhất của vùng còn đặt được o, không vượt x_limit."""
        c = shapely.get_coordinates(self._free_region(o, region, index, obstacles, deadline))
        c = c[c[:, 0] <= x_limit + _TOL]
        c = np.clip(c, (region.x0, region.y0), (region.x1 - o.width, region.y1 - o.height))
        # x lệch nhau dưới 1e-6 mm coi như bằng: sai số làm tròn không được quyết định chọn chỗ nào.
        c = c[np.lexsort((c[:, 1], np.round(c[:, 0], 6)))]
        for s in range(0, len(c), _CHUNK):   # kiểm tra lại bằng hình nới: sai số NFP không bao giờ thành va chạm
            ok = _free(o, index, c[s:s + _CHUNK, 0], c[s:s + _CHUNK, 1])
            if ok.any():
                return c[s + int(np.argmax(ok))]
        return None

    def place(self, orients: Sequence[Orientation], region: Region, index: CollisionIndex,
              obstacles: Sequence[Placed], deadline: float = math.inf) -> Placed | None:
        """Cùng đầu vào, đầu ra với placer.place_bottom_left; obstacles phải chứa đúng các mảnh đang có trong index."""
        try:
            return self._place(orients, region, index, obstacles, deadline)
        except shapely.errors.GEOSException as err:
            # Đa giác gần suy biến có thể làm GEOS báo lỗi; đổi sang BLF cho mảnh này để không mất cả lời giải.
            warnings.warn(f"NFP lỗi, đặt mảnh này bằng BLF: {err}")
            return place_bottom_left(orients, region, index, obstacles, deadline)

    def _place(self, orients, region, index, obstacles, deadline) -> Placed | None:
        best: Placed | None = None
        best_key = (math.inf, math.inf)
        for o in orients:
            if time.monotonic() > deadline:
                return None
            if o.width > region.x1 - region.x0 + _TOL or o.height > region.y1 - region.y0 + _TOL:
                continue
            pos = self._best_vertex(o, region, index, obstacles, best_key[0] - o.width, deadline)
            if pos is None:
                continue
            x, y = float(pos[0]), float(pos[1])
            key = (round(x + o.width, 6), round(y, 6))
            if key < best_key:
                best, best_key = Placed(o, x, y), key
        return best
