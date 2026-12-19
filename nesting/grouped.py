"""Cách xếp chính: đặt n bộ một lúc, gom mọi bản sao của một loại mảnh, và tìm thứ tự các loại cho tới hết giờ.

Các mảnh giống nhau cài vào nhau khít hơn các mảnh khác loại, nên loại lớn xếp thành mảng lớn còn mảnh nhỏ chui vào kẽ.
"""
import math
import random
import time
from typing import Callable

import numpy as np

from nesting.collision import CollisionIndex
from nesting.geometry import Orientation
from nesting.model import Problem, piece_area, set_area
from nesting.placer import Placed, Region
from nesting.scan import ScanPlacer

Genome = tuple[tuple[str, str], ...]   # thứ tự đặt: (tên loại, kiểu hướng) của từng loại

_START_FILL = 0.8     # bắt đầu thử ở n = 80% cận trên
_TRIAL_SHARE = 0.4    # phần giờ tối đa để có lượt đầu; chậm hơn thì đề quá đông mảnh cho cách xếp này
_NEAR_FRONT = 0.35    # hay đổi ở các loại lớn (đầu danh sách): chúng chiếm phần lớn diện tích
_MAX_REPEATS = 200    # số lần liên tiếp sinh ra thứ tự đã thử trước khi coi là hết cái mới


def unique_orients(orients: list[Orientation]) -> list[Orientation]:
    """Bỏ các hướng cho ra cùng một hình (vd. chữ nhật 0° và 180°) để không tính vùng trống hai lần."""
    kept: list[tuple[np.ndarray, Orientation]] = []
    for o in orients:
        if o.exact is None:
            return [o]
        key = o.exact[np.lexsort(np.round(o.exact, 5).T)]
        if not any(np.abs(key - other).max() < 1e-4 for other, _ in kept):
            kept.append((key, o))
    return [o for _, o in kept]


def _orient_kinds(right: list[Orientation], bbox: list[Orientation]) -> dict[str, list[Orientation]]:
    """Các kiểu hướng được chọn cho một loại: "all", "a" (0/180°), "b" (90/270°), "bbox" (thêm góc khung bao nhỏ nhất)."""
    kinds = {"all": unique_orients(right or bbox)}
    if len(right) == 4:
        kinds.update(a=unique_orients(right[::2]), b=unique_orients(right[1::2]))
    # Dùng lại đúng các đối tượng của right để bộ nhớ đệm vùng trống (khóa theo đối tượng) dùng chung được.
    tilted = [o for o in bbox if all(abs(o.theta - r.theta) > 1e-9 for r in right)]
    if right and tilted:
        kinds["bbox"] = unique_orients(right + tilted)
    return kinds


class Packer:
    """Đặt n bộ theo một thứ tự loại; nhớ trạng thái sau từng loại để lượt sau chỉ làm lại từ chỗ khác nhau."""

    def __init__(self, problem: Problem, right: dict, bbox: dict, place: Callable, deadline: float,
                 scan: ScanPlacer | None = None) -> None:
        """scan: nếu có, đặt cả loạt bản sao bằng kernel quét hàng thay cho place (nhanh hơn ~17 lần)."""
        self.place, self.deadline, self.scan = place, deadline, scan
        self.region = Region(0, 0, problem.L, problem.W)
        self.quantity = {p.id: p.quantity for p in problem.pieces}
        self.area = {p.id: piece_area(p) for p in problem.pieces}
        self.set_area = set_area(problem)
        self.kinds = {t: _orient_kinds(right[t], bbox[t]) for t in self.quantity}
        self.trail: list[tuple] = []   # (gen, chỉ mục, mảnh đã đặt, mảnh theo loại, diện tích thiếu) sau từng loại
        self._n = 0

    def start_orders(self) -> list[Genome]:
        """Hai thứ tự xuất phát: diện tích giảm dần và cạnh dài nhất giảm dần."""
        size = {t: max(max(o.width, o.height) for o in k["all"]) for t, k in self.kinds.items()}
        return [tuple((t, "all") for t in sorted(size, key=lambda t: (-key[t], t))) for key in (self.area, size)]

    def pack(self, n: int, genome: Genome, at_least: float = 0.0,
             deadline: float = math.inf) -> tuple[list[list[Placed]] | None, float | None]:
        """Đặt n bộ theo genome; loại nào hết chỗ thì bỏ phần thiếu và đặt tiếp loại sau.

        Args:
            at_least: bỏ dở khi chắc chắn diện tích đặt được không tới mức này.
            deadline: hạn riêng của lượt, ngoài hạn chung.

        Returns:
            (các bộ, hoặc None nếu chưa đủ n bộ; tổng diện tích đặt được, hoặc None nếu hết giờ).
        """
        deadline = min(deadline, self.deadline)
        if n != self._n:
            self.trail, self._n = [], n
        keep = 0
        while keep < len(self.trail) and self.trail[keep][0] == genome[keep]:
            keep += 1
        del self.trail[keep:]
        empty = [] if self.scan else CollisionIndex()
        _, index, pool, by_type, lost = self.trail[-1] if keep else (None, empty, [], {}, 0.0)
        for pos, (t, kind) in enumerate(genome[keep:], start=keep):
            want = n * self.quantity[t]
            index, mine = self._place_type(t, kind, want, index, pool, pos, deadline)
            if mine is None:
                return None, None
            pool, by_type = pool + mine, {**by_type, t: mine}
            lost += (want - len(mine)) * self.area[t]
            if n * self.set_area - lost < at_least:
                return None, n * self.set_area - lost
            self.trail.append(((t, kind), index, pool, by_type, lost))
        if len(pool) < n * sum(self.quantity.values()):
            return None, n * self.set_area - lost
        return [[p for t, q in self.quantity.items() for p in by_type[t][i * q:(i + 1) * q]] for i in range(n)], \
            n * self.set_area

    def _place_type(self, t: str, kind: str, want: int, index, pool: list[Placed], pos: int, deadline: float):
        """Đặt tối đa want bản sao của loại t; trả (trạng thái mới, các mảnh đặt được), hoặc (None, None) khi hết giờ.

        Trạng thái là CollisionIndex với placer NFP, hoặc danh sách pose với kernel quét hàng. Kernel lưu trạng thái
        sau vị trí pos với mã pos + 1, nên lượt sau có chung phần đầu chỉ việc nạp lại (khớp với self.trail).
        """
        if self.scan:
            got = self.scan.fill(index, t, self.kinds[t][kind], want, deadline, prev=pos if pos else -1, save=pos + 1)
            if time.monotonic() > deadline:
                return None, None
            return index + [pose for pose, _ in got], [p for _, p in got]
        index, obstacles, mine = index.copy(), list(pool), []
        while len(mine) < want:
            p = self.place(self.kinds[t][kind], self.region, index, obstacles, deadline)
            if time.monotonic() > deadline:
                return None, None
            if p is None:
                break
            index.add(p.exterior())
            obstacles.append(p)
            mine.append(p)
        return index, mine

    def mutate(self, genome: Genome, rnd: random.Random) -> Genome:
        """Đổi một hoặc hai chỗ: hoán vị hai loại gần nhau, hoặc đổi kiểu hướng của một loại."""
        new = list(genome)
        for _ in range(rnd.choice((1, 1, 2))):
            i = min(int(rnd.expovariate(1 / (_NEAR_FRONT * len(new)))), len(new) - 1)
            if rnd.random() < 0.5:
                j = min(len(new) - 1, max(0, i + rnd.choice((-3, -2, -1, 1, 2, 3))))
                new[i], new[j] = new[j], new[i]
            else:
                t, _ = new[i]
                new[i] = (t, rnd.choice(list(self.kinds[t])))
        return tuple(new)


def _first_layout(packer: Packer, n_best: int, n_max: int, offer: Callable, deadline: float) -> int | None:
    """Hạ n từ _START_FILL tới khi đặt đủ; trả số bộ tốt nhất đã biết, hoặc None nếu một lượt quá chậm."""
    n, order = max(1, math.floor(_START_FILL * n_max)), packer.start_orders()[0]
    while n > n_best:
        sets, score = packer.pack(n, order, deadline=deadline)
        if score is None:
            return None
        if sets:
            offer(sets)
            return n
        n = min(n - 1, int(score / packer.set_area))
    return n_best


def search_grouped(packer: Packer, n_best: int, n_max: int, offer: Callable[[list[list[Placed]]], None],
                   seed: int = 0) -> bool:
    """Tìm cách xếp được nhiều hơn n_best bộ, báo từng lời giải tốt hơn qua offer; chạy tới hạn của packer.

    Leo đồi trên thứ tự loại: nhắm n + 1 bộ, giữ thay đổi nào không làm giảm diện tích đặt được, đủ bộ thì tăng n.
    Dừng sớm khi đạt n_max, khi một lượt quá chậm, hoặc khi không còn thứ tự nào mới để thử.

    Returns:
        True nếu dừng vì đã thử hết thứ tự (còn giờ mà packer này không tìm thêm được gì); ngược lại False.
    """
    now = time.monotonic()
    n_best = _first_layout(packer, n_best, n_max, offer, now + _TRIAL_SHARE * (packer.deadline - now))
    if n_best is None:
        return False
    rnd, queue = random.Random(seed), packer.start_orders()
    best_score, current, seen = -1.0, queue[0], set()
    while n_best < n_max:
        if queue:
            genome = queue.pop(0)
        else:
            genome = next((g for _ in range(_MAX_REPEATS) if (g := packer.mutate(current, rnd)) not in seen), None)
            if genome is None:
                return True
        seen.add(genome)
        sets, score = packer.pack(n_best + 1, genome, best_score)
        if score is None:
            return False
        if sets:
            offer(sets)
            n_best += 1
            # Đích mới: chấm lại từ thứ tự vừa thành công và hai thứ tự xuất phát.
            best_score, seen, queue = -1.0, set(), [genome, *packer.start_orders()]
        elif score >= best_score:
            best_score, current = score, genome
    return False
