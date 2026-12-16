import math

import pytest

from helpers import far_future, place_at, rect_pts, tile_problem, to_placements
from nesting.io import load_problem
from nesting.tiling import Module, min_shift
from nesting.verify import verify


def test_min_shift_rectangles():
    m = Module(((place_at(rect_pts(60, 80), 0, 0),),), 60, 80)
    assert min_shift(m, "x", far_future()) == pytest.approx(60 + 2 * 0.505 / math.cos(3 * math.pi / 32), abs=1e-4)


def test_tile_example_valid_and_many(example_problem):
    sets = tile_problem(example_problem, k=1, h=1500)
    assert verify(example_problem, to_placements(sets)).valid and len(sets) >= 40


def test_tile_train_file_valid(train_file):
    p = load_problem(train_file)
    sets = tile_problem(p, k=1, h=750)
    assert verify(p, to_placements(sets)).valid and len(sets) >= 1


def test_rotated_and_paired_modules_valid(train_file):
    from nesting.geometry import build_orientations
    from nesting.sequential import piece_sequence
    from nesting.tiling import pack_module, pair_modules, rotate_module
    p = load_problem(train_file)
    orients = build_orientations(p, "bbox", 0.005, 4)
    module = pack_module(orients, piece_sequence(p, orients, "area_desc"), 1, 750, p.L, far_future())
    rot = rotate_module(module, orients)
    assert rot is not None and verify(p, to_placements([list(s) for s in rot.sets])).valid
    pairs = pair_modules(module, rot, p.L, p.W, far_future())
    assert pairs
    for m in pairs:
        assert len(m.sets) == 2 and verify(p, to_placements([list(s) for s in m.sets])).valid
