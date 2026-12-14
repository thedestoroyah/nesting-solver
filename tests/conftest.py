"""Fixture dùng chung cho test."""
import json
from pathlib import Path

import pytest

from nesting.io import parse_problem

EXAMPLE_INPUT = {
    "L": 6000,
    "W": 1500,
    "pieces": [
        {"id": "R1", "quantity": 2, "vertices": [[0, 0], [60, 0], [60, 80], [0, 80]]},
        {"id": "C1", "quantity": 1, "radius": 50},
    ],
}

TRAIN_DIR = Path(__file__).resolve().parents[2] / "ITHackathon" / "train"


@pytest.fixture
def example_problem():
    return parse_problem(EXAMPLE_INPUT)


@pytest.fixture
def example_json(tmp_path):
    path = tmp_path / "example.json"
    path.write_text(json.dumps(EXAMPLE_INPUT))
    return path


@pytest.fixture
def train_dir():
    if not TRAIN_DIR.is_dir():
        pytest.skip("thiếu dataset ITHackathon/train")
    return TRAIN_DIR


@pytest.fixture
def train_file(train_dir):
    return train_dir / "set_000000.json"
