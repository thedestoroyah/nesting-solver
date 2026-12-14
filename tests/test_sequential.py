import time

from helpers import run_pack, to_placements
from nesting.collision import CollisionIndex
from nesting.geometry import build_orientations
from nesting.placer import Region
from nesting.sequential import piece_sequence
from nesting.verify import verify


def test_sequence_respects_quantity(example_problem):
    seq = piece_sequence(example_problem, build_orientations(example_problem, "right", 0.005, 4), "area_desc")
    assert sorted(seq) == ["C1", "R1", "R1"] and seq[0] == "C1"   # C1 ≈ 7854 mm² > R1 = 4800 mm²


def test_sequence_length_desc(example_problem):
    seq = piece_sequence(example_problem, build_orientations(example_problem, "right", 0.005, 4), "length_desc")
    assert seq[0] == "C1"   # đường kính 100 > cạnh dài 80


def test_pack_sets_example_all_valid(example_problem):
    sets = run_pack(example_problem, Region(0, 0, 6000, 1500), max_sets=50)
    assert len(sets) == 50
    assert verify(example_problem, to_placements(sets)).valid


def test_pack_sets_rolls_back_partial_set(example_problem):
    idx = CollisionIndex()
    sets = run_pack(example_problem, Region(0, 0, 400, 110), max_sets=5, index=idx)
    assert len(sets) >= 1 and idx.size == sum(len(s) for s in sets)


def test_pack_sets_stops_at_deadline(example_problem):
    assert run_pack(example_problem, Region(0, 0, 6000, 1500), max_sets=1000, deadline=time.monotonic()) == []


def test_pack_sets_example_fast(example_problem):
    t = time.monotonic()
    sets = run_pack(example_problem, Region(0, 0, 6000, 1500), max_sets=50)
    assert len(sets) == 50 and time.monotonic() - t < 8
