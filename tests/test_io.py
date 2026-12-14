import math

import pytest

from nesting.io import dump_placements, load_placements, load_problem, parse_problem
from nesting.model import Placement, set_area, upper_bound


def test_parse_example(example_problem):
    assert example_problem.L == 6000 and example_problem.W == 1500
    r1, c1 = example_problem.pieces
    assert r1.quantity == 2 and len(r1.vertices) == 4 and r1.radius is None
    assert c1.radius == 50 and c1.vertices is None


def test_set_area_and_upper_bound(example_problem):
    assert set_area(example_problem) == pytest.approx(2 * 4800 + math.pi * 2500)
    assert upper_bound(example_problem) == math.floor(9_000_000 / (9600 + math.pi * 2500))


@pytest.mark.parametrize("bad", [
    {"L": 6000.5, "W": 1500, "pieces": []},
    {"L": 6000, "W": 1500, "pieces": [{"id": "A", "quantity": 0, "radius": 5}]},
    {"L": 6000, "W": 1500, "pieces": [{"id": "A", "quantity": 1, "vertices": [[0, 0], [1, 0]]}]},
    {"L": 6000, "W": 1500, "pieces": [{"id": "A", "quantity": 1}]},
    {"L": 6000, "W": 1500, "pieces": [{"id": "A", "quantity": 1, "radius": 5, "vertices": [[0, 0], [1, 0], [0, 1]]}]},
])
def test_parse_rejects_invalid(bad):
    with pytest.raises(ValueError):
        parse_problem(bad)


def test_placements_roundtrip(tmp_path):
    ps = [Placement(1, "R1", ((0.1234567891, 0.0), (60.0, 0.0), (60.0, 80.0), (0.0, 80.0)), None),
          Placement(1, "C1", None, (260.0, 50.0))]
    dump_placements(ps, tmp_path / "o.json")
    assert load_placements(tmp_path / "o.json") == ps


def test_load_train_file(train_file):
    p = load_problem(train_file)
    assert (p.L, p.W) == (6000, 1500) and 6 <= len(p.pieces) <= 16
