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
