"""Đọc/ghi JSON đề bài và lời giải theo định dạng của đề thi."""
import json
from pathlib import Path

from nesting.model import PieceType, Placement, Problem


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _parse_piece(data: dict) -> PieceType:
    pid = data.get("id")
    qty = data.get("quantity")
    has_v, has_r = "vertices" in data, "radius" in data
    if not isinstance(pid, str):
        raise ValueError(f"mảnh thiếu id hợp lệ: {data!r}")
    if not _is_int(qty) or qty < 1:
        raise ValueError(f"mảnh {pid}: quantity phải là số nguyên >= 1")
    if has_v == has_r:
        raise ValueError(f"mảnh {pid}: phải có đúng một trong vertices hoặc radius")
    if has_r:
        if not isinstance(data["radius"], (int, float)) or data["radius"] <= 0:
            raise ValueError(f"mảnh {pid}: radius phải dương")
        return PieceType(pid, qty, None, float(data["radius"]))
    verts = tuple((float(x), float(y)) for x, y in data["vertices"])
    if len(verts) < 3:
        raise ValueError(f"mảnh {pid}: đa giác cần ít nhất 3 đỉnh")
    return PieceType(pid, qty, verts, None)


def parse_problem(data: dict) -> Problem:
    """Dựng Problem từ dict JSON đầu vào.

    Raises:
        ValueError: L/W không phải số nguyên dương, hoặc định nghĩa mảnh sai.
    """
    L, W = data.get("L"), data.get("W")
    if not (_is_int(L) and _is_int(W) and L > 0 and W > 0):
        raise ValueError(f"L, W phải là số nguyên dương (L={L!r}, W={W!r})")
    return Problem(L, W, tuple(_parse_piece(p) for p in data.get("pieces", [])))


def load_problem(path) -> Problem:
    """Đọc file JSON đầu vào."""
    return parse_problem(json.loads(Path(path).read_text()))


def load_placements(path) -> list[Placement]:
    """Đọc file JSON lời giải ({"placements": [...]})."""
    return loads_placements(Path(path).read_text())


def loads_placements(text: str | bytes) -> list[Placement]:
    """Đọc lời giải từ chuỗi JSON."""
    out = []
    for p in json.loads(text)["placements"]:
        verts = tuple((float(x), float(y)) for x, y in p["vertices"]) if "vertices" in p else None
        center = (float(p["center"][0]), float(p["center"][1])) if "center" in p else None
        out.append(Placement(p["set_id"], p["piece_id"], verts, center))
    return out


def dump_placements(placements, path) -> None:
    """Ghi lời giải ra file JSON."""
    Path(path).write_text(dumps_placements(placements))


def dumps_placements(placements) -> str:
    """Đổi lời giải sang chuỗi JSON; số thực ghi dạng repr nên giữ đủ độ chính xác double."""
    items = []
    for p in placements:
        item = {"set_id": p.set_id, "piece_id": p.piece_id}
        if p.vertices is not None:
            item["vertices"] = [list(v) for v in p.vertices]
        else:
            item["center"] = list(p.center)
        items.append(item)
    return json.dumps({"placements": items})
