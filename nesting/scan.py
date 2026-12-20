"""Bộ đặt mảnh quét hàng: kernel C++ của Dang.

Tấm vải được chia 600 hàng (~2,5 mm); mỗi hàng giữ các khoảng x còn trống, mảnh được nới khe 1,025 mm theo hàng
nên vị trí luôn hợp lệ (2.510 lần kiểm tra chính xác của Dang không lần nào bị loại). Một lượt xếp trọn tấm nhanh
hơn NFP khoảng 17 lần (trung vị 20 file), đổi lại vị trí là xấp xỉ theo hàng. Kernel gắn cứng tấm 6000 × 1500 mm;
đề khác thì create() trả None.

File nguồn C++ ở nesting/native/contact.cpp: bản của Dang định dạng lại cho dễ đọc, bỏ các hàm không dùng; vị trí đặt
giống bản gốc từng bit (đã đối chiếu 560.813 vị trí trên 39 đề). Thư viện được dịch bằng g++ ở lần dùng đầu.
"""
import ctypes
import os
import subprocess
import tempfile
import zlib
from pathlib import Path

import numpy as np

from nesting.geometry import Orientation, rotate_points
from nesting.model import Problem
from nesting.placer import Placed

_NATIVE = Path(__file__).with_name("native")
_SHEET = (6000, 1500)        # kích thước kernel gắn cứng
_WEIGHT = 10.0               # trọng số vị trí x như toán tử grouped của Dang
_MAX_ANGLES = 8
_MAX_COPIES = 100_000         # trần mỗi lần gọi, vì bộ đệm cấp theo số này; 100 s chỉ đặt được khoảng 23.000 mảnh
_lib = None                  # None: chưa thử; False: không dựng được


def _cpu_tag() -> str:
    """Mã ngắn của loại CPU: thư viện dịch bằng -march=native có thể làm sập chương trình ở máy khác."""
    try:
        flags = next((x for x in Path("/proc/cpuinfo").read_text().splitlines() if x.startswith("flags")), "")
    except OSError:
        flags = ""
    return f"{zlib.crc32(flags.encode()):08x}"


def build_kernel(native: Path, cache: str) -> Path | None:
    """Dịch contact.cpp thành thư viện dùng chung nếu chưa có hoặc cũ hơn mã nguồn; None nếu không dịch được.

    Args:
        native: thư mục mã C++; cũng là nơi thử ghi thư viện trước.
        cache: tên thư mục con trong thư mục tạm của hệ thống, dùng khi native chỉ đọc.
    """
    src = native / "contact.cpp"
    newest = max(p.stat().st_mtime for p in native.glob("*.[ch]*"))
    for where in (native, Path(tempfile.gettempdir()) / cache):
        out = where / f"contact-{_cpu_tag()}.so"
        if out.exists() and out.stat().st_mtime >= newest:
            return out
        tmp = None
        try:
            where.mkdir(exist_ok=True)
            # Dịch ra file tạm rồi đổi tên: nhiều tiến trình bench có thể cùng dịch một lúc.
            fd, tmp = tempfile.mkstemp(suffix=".so", dir=where)
            os.close(fd)
            cmd = ["g++", "-O3", "-march=native", "-std=c++17", "-fPIC", "-shared", str(src), "-o", tmp]
            subprocess.run(cmd, check=True, capture_output=True, timeout=120)
            os.replace(tmp, out)
            return out
        except (OSError, subprocess.SubprocessError):
            if tmp:
                Path(tmp).unlink(missing_ok=True)
    return None


def _library():
    """Nạp kernel một lần cho mỗi tiến trình; trả None nếu không dựng được."""
    global _lib
    if _lib is None:
        path = build_kernel(_NATIVE, "nesting-native")
        try:
            _lib = False if path is None else ctypes.CDLL(str(path))
        except OSError:   # file .so hỏng hoặc khác kiến trúc: lùi về NFP
            _lib = False
        if _lib:
            ptr, i32, f64 = ctypes.c_void_p, ctypes.c_int, ctypes.c_double
            _lib.create.argtypes, _lib.create.restype = [i32, ptr, ptr, ptr], ptr
            _lib.release.argtypes, _lib.release.restype = [ptr], None
            _lib.extend.argtypes = [ptr, i32, ptr, i32, ptr, ptr, i32, f64, i32, i32, ptr, f64, i32, i32]
            _lib.extend.restype = i32
    return _lib or None


class ScanPlacer:
    """Kernel quét hàng cho MỘT đề bài; mã loại trong kernel là thứ tự mảnh trong problem.pieces."""

    def __init__(self, problem: Problem, lib) -> None:
        self._lib = lib
        self._index = {p.id: i for i, p in enumerate(problem.pieces)}
        local, radius = [], []
        for p in problem.pieces:
            if p.radius is not None:
                local.append(np.zeros((1, 2)))
                radius.append(float(p.radius))
            else:
                v = np.asarray(p.vertices, dtype=float)
                local.append(v - v.mean(axis=0))
                radius.append(0.0)
        self._local = local
        self._radius = np.asarray(radius, dtype=np.float64)
        self._scale = {p.id: float(np.sqrt(_area(v, r))) for p, v, r in zip(problem.pieces, local, radius)}
        counts = np.asarray([len(v) for v in local], dtype=np.int32)
        points = np.ascontiguousarray(np.vstack(local), dtype=np.float64)
        self._obj = lib.create(len(counts), counts.ctypes.data, self._radius.ctypes.data, points.ctypes.data)

    @classmethod
    def create(cls, problem: Problem) -> "ScanPlacer | None":
        """Dựng placer cho đề; None nếu tấm không phải 6000 × 1500 hoặc không dịch được kernel."""
        if (problem.L, problem.W) != _SHEET or not problem.pieces:
            return None
        lib = _library()
        return cls(problem, lib) if lib else None

    def __del__(self) -> None:
        if getattr(self, "_obj", None):
            self._lib.release(self._obj)
            self._obj = None

    def fill(self, poses: list[tuple], type_id: str, orients: list[Orientation], count: int, deadline: float,
             prev: int = -1, save: int = -1) -> list[tuple[tuple, Placed]]:
        """Đặt tối đa count bản sao của một loại lên tấm đã có poses.

        Args:
            poses: các mảnh đã đặt, mỗi mảnh (mã loại, x, y, góc) theo quy ước của kernel (gốc = trung bình đỉnh).
            orients: các hướng được phép; trả về đúng các đối tượng này trong Placed.
            deadline: theo time.monotonic(), cùng gốc CLOCK_MONOTONIC mà kernel dùng (Linux).
            prev: mã trạng thái đã lưu ứng với đúng poses (bỏ qua việc dựng lại); -1 nếu không có.
            save: mã để lưu trạng thái sau khi đặt; -1 nếu không lưu.

        Returns:
            Các cặp (pose, Placed) theo thứ tự đặt; ít hơn count nếu hết chỗ, hết giờ, hoặc count quá _MAX_COPIES.
        """
        i = self._index[type_id]
        count = min(count, _MAX_COPIES)
        by_theta = {float(o.theta): o for o in orients[:_MAX_ANGLES]}
        angles = np.zeros((count, _MAX_ANGLES))
        angles[:, :len(by_theta)] = list(by_theta)
        plan = np.tile([i, len(by_theta), self._scale[type_id], _WEIGHT, -1.0, 0, 0, 0, 0], (count, 1))
        out = np.empty((len(poses) + count, 4))
        if poses:
            out[:len(poses)] = poses
        failed = np.zeros(len(self._local), dtype=np.int32)
        placed = self._lib.extend(self._obj, len(poses), out.ctypes.data, count,
                                  np.ascontiguousarray(plan, dtype=np.float64).ctypes.data, angles.ctypes.data,
                                  _MAX_ANGLES, deadline, 1, 1, failed.ctypes.data, float(_SHEET[0]), prev, save)
        return [(tuple(map(float, row)), self._to_placed(row, by_theta)) for row in out[len(poses):placed]]

    def _to_placed(self, row: np.ndarray, by_theta: dict[float, Orientation]) -> Placed:
        """Đổi pose của kernel sang Placed (góc dưới-trái khung bao của hình chính xác)."""
        i, x, y, a = int(row[0]), float(row[1]), float(row[2]), float(row[3])
        o = by_theta[a]
        if self._radius[i]:
            return Placed(o, x - o.center[0], y - o.center[1])
        lo = (rotate_points(self._local[i], a) + (x, y)).min(axis=0)
        return Placed(o, float(lo[0]), float(lo[1]))


def _area(local: np.ndarray, radius: float) -> float:
    if radius:
        return float(np.pi * radius * radius)
    x, y = local[:, 0], local[:, 1]
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2)
