"""Xếp tuần tự từng bộ trọn vẹn bằng Bottom-Left; bộ nào đặt dở thì hoàn tác."""
import time
from typing import Sequence

from nesting.collision import CollisionIndex
from nesting.geometry import Orientation
from nesting.model import Problem, piece_area
from nesting.placer import Placed, Region, place_bottom_left

ORDERS = ("area_desc", "length_desc")


def piece_sequence(problem: Problem, orients: dict[str, list[Orientation]], order: str) -> list[str]:
    """Thứ tự đặt các mảnh của một bộ (mỗi loại lặp theo quantity).

    Args:
        order: "area_desc" (diện tích giảm dần) hoặc "length_desc" (cạnh dài nhất của khung bao giảm dần).

    Raises:
        ValueError: order không hợp lệ.
    """
    if order == "area_desc":
        key = {p.id: piece_area(p) for p in problem.pieces}
    elif order == "length_desc":
        key = {p.id: max((max(o.width, o.height) for o in orients[p.id]), default=0.0)
               for p in problem.pieces}
    else:
        raise ValueError(f"order không hợp lệ: {order!r}")
    ranked = sorted(problem.pieces, key=lambda p: (-key[p.id], p.id))
    return [p.id for p in ranked for _ in range(p.quantity)]


def _pack_one_set(orients, seq, region, index, pool, deadline, place) -> list[Placed] | None:
    placed: list[Placed] = []
    for type_id in seq:
        if time.monotonic() > deadline:
            return None
        p = place(orients[type_id], region, index, pool, deadline)
        if p is None:
            return None
        index.add(p.exterior())
        pool.append(p)
        placed.append(p)
    return placed


def pack_sets(orients: dict[str, list[Orientation]], seq: list[str], region: Region,
              index: CollisionIndex, obstacles: Sequence[Placed], max_sets: int,
              deadline: float, place=place_bottom_left) -> list[list[Placed]]:
    """Đặt lần lượt tối đa max_sets bộ trọn vẹn vào region.

    Hàm thêm các mảnh đã đặt vào index (index thuộc quyền hàm này trong lúc chạy); obstacles chỉ đọc.
    Bộ đặt dở (thiếu chỗ hoặc hết giờ) được hoàn tác khỏi index rồi dừng.
    place là hàm đặt một mảnh: placer.place_bottom_left (BLF) hoặc NfpPlacer.place.

    Returns:
        Danh sách các bộ, mỗi bộ là danh sách Placed theo thứ tự seq.
    """
    pool = list(obstacles)
    sets: list[list[Placed]] = []
    while len(sets) < max_sets and time.monotonic() <= deadline:
        mark, pool_mark = index.size, len(pool)
        placed = _pack_one_set(orients, seq, region, index, pool, deadline, place)
        if placed is None:
            index.truncate(mark)
            del pool[pool_mark:]
            break
        sets.append(placed)
    return sets
