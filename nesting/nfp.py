"""No-Fit Polygon (NFP) tính nhanh bằng "đường quỹ đạo" (reduced convolution).

NFP của b quanh a là tập các vectơ dời t làm b + t chồng lên a, tức tổng Minkowski a ⊕ (−b). Biên của nó chỉ có thể
nằm trên các đoạn mà một đỉnh lồi của mảnh này vạch ra khi trượt dọc một cạnh của mảnh kia. Vì vậy chỉ cần dựng các
đoạn đó, tìm những vùng chúng bao quanh, rồi hỏi từng vùng là "chồng" hay "trống".

Ý tưởng học từ readme của hw-sc-2026; repo đó không có giấy phép nên code ở đây viết mới hoàn toàn.
"""
import numpy as np
import shapely

_ANG_EPS = 1e-9    # dung sai góc (rad), để cạnh song song với mép nón vẫn được nhận
_MIN_HOLE = 1.0    # mm²: vùng trống nhỏ hơn mức này coi là đặc, tránh mảnh vụn do làm tròn
_MIN_EDGE = 1e-3   # mm: hai đỉnh gần nhau hơn mức này coi là một, vì hướng của cạnh quá ngắn là vô nghĩa
# Một lần tính không ngắt được, mà hai mảnh răng lược 252 đỉnh có tới 17.000 đoạn và mất cả phút nên phải chặn trước.
# Trên 1000 file train, cặp nhiều nhất chỉ có 380 đoạn.
_MAX_SEGS = 600
_MAX_VERTS = 96    # mức nhiều nhất của tập train; đề cho phép tới 256
_TOLERANCES = (0.0, 0.05, 0.2, 0.5)   # mm: độ lệch cho phép khi bớt điểm, thử từ nhỏ tới lớn (0 = giữ nguyên)


def _ccw(p: np.ndarray) -> np.ndarray:
    x, y = p[:, 0], p[:, 1]
    return p if (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() > 0 else p[::-1]


def _trajectories(p: np.ndarray, q: np.ndarray) -> np.ndarray:
    """Các đoạn (s, 2, 2): cạnh của p dời theo đỉnh lồi của q, khi hướng cạnh nằm giữa hai cạnh kề đỉnh đó.

    Cạnh có hướng ngoài khoảng này mà đi qua đỉnh thì sẽ cắt vào trong q, nên không thể thuộc biên NFP.
    """
    ep, eq = np.roll(p, -1, axis=0) - p, np.roll(q, -1, axis=0) - q
    ang_p, out = np.arctan2(ep[:, 1], ep[:, 0]), np.arctan2(eq[:, 1], eq[:, 0])
    into = np.roll(out, 1)
    turn = (out - into + np.pi) % (2 * np.pi) - np.pi   # > 0: đỉnh lồi
    rel = (ang_p[None] - into[:, None] + _ANG_EPS) % (2 * np.pi)
    vi, ei = np.nonzero((turn[:, None] > -_ANG_EPS) & (rel <= turn[:, None] + 2 * _ANG_EPS))
    return np.stack([p[ei], np.roll(p, -1, axis=0)[ei]], axis=1) + q[vi][:, None]


def _segments(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Mọi đoạn quỹ đạo của b quanh a; hai viền phải ngược chiều kim đồng hồ."""
    segs = np.concatenate([_trajectories(a, -b), _trajectories(-b, a)])
    return segs[np.abs(segs[:, 0] - segs[:, 1]).max(axis=1) > 1e-9]


def is_exact(a: np.ndarray, b: np.ndarray) -> bool:
    """True nếu cặp viền này đủ đơn giản để nfp tính chính xác thay vì dùng bao lồi."""
    return len(_segments(_ccw(a), _ccw(b))) <= _MAX_SEGS


def thinned(p: np.ndarray) -> tuple[np.ndarray, float]:
    """Viền gọn để tính NFP: bỏ đỉnh trùng nhau, và bớt đỉnh nếu viền quá dày điểm (rập số hóa).

    Returns:
        (viền mới, tol): viền cũ lệch khỏi viền mới không quá tol mm. Viền có không quá _MAX_VERTS đỉnh không bị bớt
        (tol = 0); viền quá lởm chởm có thể vẫn còn nhiều đỉnh hơn mức đó.
    """
    poly = shapely.remove_repeated_points(shapely.Polygon(p), _MIN_EDGE)
    for tol in _TOLERANCES:
        q = shapely.get_coordinates(shapely.simplify(poly, tol) if tol else poly)[:-1]
        if len(q) <= _MAX_VERTS:
            break
    return q, tol


def _hull_nfp(a: np.ndarray, b: np.ndarray) -> shapely.Geometry:
    """NFP của hai bao lồi: luôn chứa NFP thật nên an toàn, chỉ mất chỗ trong các hõm."""
    ha, hb = (shapely.get_coordinates(shapely.convex_hull(shapely.multipoints(p))) for p in (a, b))
    return shapely.convex_hull(shapely.multipoints((ha[:, None] - hb[None]).reshape(-1, 2)))


def nfp(a: np.ndarray, b: np.ndarray) -> shapely.Geometry:
    """Vùng các vectơ dời t sao cho b + t chồng lên a; lỗ trong vùng là chỗ b nằm lọt trong hõm kín của a.

    Args:
        a, b: đỉnh (n, 2) và (m, 2) của hai đa giác đơn, chiều nào cũng được.

    Returns:
        NFP chính xác. Riêng cặp quá lởm chởm (hơn _MAX_SEGS đoạn quỹ đạo), hoặc có các đoạn không khép kín được do
        sai số làm tròn, thì trả NFP của hai bao lồi.
    """
    a, b = _ccw(a), _ccw(b)
    segs = _segments(a, b)
    if len(segs) > _MAX_SEGS:
        return _hull_nfp(a, b)
    faces = shapely.get_parts(shapely.polygonize([shapely.union_all(shapely.linestrings(segs))]))
    merged = shapely.union_all(faces)
    box = [*(a.min(axis=0) - b.max(axis=0)), *(a.max(axis=0) - b.min(axis=0))]   # khung bao đúng của a ⊕ (−b)
    if not np.allclose(shapely.bounds(merged), box, rtol=0, atol=_MIN_EDGE):   # viền hở: thiếu vùng hoặc rỗng (nan)
        return _hull_nfp(a, b)
    outer = shapely.Polygon(shapely.get_exterior_ring(max(shapely.get_parts(merged), key=shapely.area)))
    # Mỗi vùng hoặc chồng hết hoặc trống hết, nên chỉ cần đặt thử b tại một điểm bên trong.
    faces = faces[shapely.area(faces) > _MIN_HOLE]
    at = shapely.get_coordinates(shapely.point_on_surface(faces))
    solid = shapely.Polygon(a)
    shapely.prepare(solid)
    free = faces[~shapely.intersects(solid, shapely.polygons(b[None] + at[:, None]))]
    return shapely.difference(outer, shapely.union_all(free)) if len(free) else outer
