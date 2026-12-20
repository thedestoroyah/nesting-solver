import csv
import subprocess
import sys

from helpers import EXAMPLE_N2
from nesting.render import render_svg


def run(args):
    return subprocess.run([sys.executable, "-m", "nesting", *map(str, args)], capture_output=True, text=True)


def test_cli_solve_then_verify(tmp_path, example_json):
    assert run(["solve", example_json, "-o", tmp_path / "o.json", "--time-limit", "5"]).returncode == 0
    assert run(["verify", example_json, tmp_path / "o.json"]).returncode == 0


def test_cli_verify_fails_on_bad_layout(tmp_path, example_json):
    (tmp_path / "bad.json").write_text('{"placements": [{"set_id": 1, "piece_id": "C1", "center": [10, 10]}]}')
    assert run(["verify", example_json, tmp_path / "bad.json"]).returncode == 1


def test_cli_bench_csv_columns(tmp_path, train_dir):
    out = tmp_path / "r.csv"
    res = run(["bench", train_dir, "--out", out, "--limit", "2", "--time-limit", "5", "--workers", "2"])
    assert res.returncode == 0, res.stderr
    with open(out) as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2
    assert list(rows[0]) == ["file", "n", "n_max", "ratio", "utilization", "runtime_s", "valid", "config_id"]
    assert all(r["valid"] == "True" for r in rows)


def test_render_svg_has_all_pieces(example_problem):
    svg = render_svg(example_problem, EXAMPLE_N2)
    assert svg.startswith("<svg") and svg.count("<polygon") == 4 and svg.count("<circle") == 2


def test_cli_solve_writes_empty_output_when_solver_crashes(tmp_path, example_json, monkeypatch):
    import json

    import nesting.cli as cli

    def boom(*a, **kw):
        raise RuntimeError("giả lập lỗi hình học")
    monkeypatch.setattr(cli, "solve_raw", boom)
    out = tmp_path / "o.json"
    assert cli.main(["solve", str(example_json), "-o", str(out)]) == 1
    assert json.loads(out.read_text()) == {"placements": []}


def test_cli_v6_options_still_work(tmp_path, example_json):
    out = tmp_path / "o.json"
    assert run(["solve", example_json, "-o", out, "--engine", "v6", "--time-limit", "3"]).returncode == 0
    assert run(["verify", example_json, out]).returncode == 0
    (tmp_path / "c.json").write_text('{"grouped_placer": "nfp"}')
    assert run(["solve", example_json, "-o", out, "--engine", "v7", "--config", tmp_path / "c.json"]).returncode == 2
