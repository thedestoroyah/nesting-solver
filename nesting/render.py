"""Vẽ lời giải ra SVG (lật trục y để gốc tọa độ ở góc dưới-trái như đề)."""
from typing import Sequence

from nesting.model import Placement, Problem

_GOLDEN = 137.508  # bước màu (độ) để các bộ liền nhau có màu khác hẳn nhau


def render_svg(problem: Problem, placements: Sequence[Placement]) -> str:
    """Chuỗi SVG: tấm vải là <rect>, đa giác là <polygon>, hình tròn là <circle>; mỗi bộ một màu."""
    radius = {p.id: p.radius for p in problem.pieces}
    L, W = problem.L, problem.W
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {L} {W}" width="{L / 4}" height="{W / 4}">',
             f'<g transform="translate(0,{W}) scale(1,-1)">',
             f'<rect x="0" y="0" width="{L}" height="{W}" fill="#f4f1ea" stroke="#333" stroke-width="2"/>']
    for pl in placements:
        color = f"hsl({(pl.set_id * _GOLDEN) % 360:.0f},60%,60%)"
        style = f'fill="{color}" stroke="#222" stroke-width="0.5"'
        if pl.vertices is not None:
            pts = " ".join(f"{x:.3f},{y:.3f}" for x, y in pl.vertices)
            parts.append(f'<polygon points="{pts}" {style}/>')
        else:
            r = radius.get(pl.piece_id, 0)
            parts.append(f'<circle cx="{pl.center[0]:.3f}" cy="{pl.center[1]:.3f}" r="{r}" {style}/>')
    parts.append("</g></svg>")
    return "\n".join(parts)
