"""Dòng lệnh của solver.

Chạy:
    python -m nesting solve  INPUT -o OUTPUT [--engine v7|v6] [--time-limit 116] [--config cfg.json]
    python -m nesting verify INPUT OUTPUT
    python -m nesting bench  DIR --out results.csv [--engine v7|v6] [--limit N] [--workers N] [--time-limit 116]
                             [--strategy S] [--angle-mode M] [--config cfg.json]
    python -m nesting render INPUT OUTPUT -o out.svg

Mặc định dùng phiên bản 7 (116 giây). --config, --strategy, --angle-mode là cấu hình của phiên bản 6 (100 giây).
"""
import argparse
import csv
import dataclasses
import json
import sys
import time
from multiprocessing import Pool
from pathlib import Path

from nesting.io import dump_placements, load_placements, load_problem
from nesting.model import upper_bound
from nesting.render import render_svg
from nesting.solver import SolverConfig, config_from_dict, config_id, solve
from nesting.v7 import TIME_LIMIT, solve_raw, solve_v7
from nesting.verify import verify

BENCH_COLUMNS = ["file", "n", "n_max", "ratio", "utilization", "runtime_s", "valid", "config_id"]


def _load_config(path, overrides: dict) -> SolverConfig:
    base = json.loads(Path(path).read_text()) if path else {}
    base.update({k: v for k, v in overrides.items() if v is not None})
    return config_from_dict(base)


def _settings(args, overrides: dict) -> tuple[SolverConfig | None, float]:
    """Cấu hình và hạn giờ từ dòng lệnh; cấu hình None nghĩa là chạy phiên bản 7."""
    v6_only = args.config or any(v is not None for v in overrides.values())
    if args.engine == "v7" and v6_only:
        raise ValueError("--config, --strategy, --angle-mode chỉ dùng với --engine v6")
    if args.engine == "v6" or v6_only:
        return _load_config(args.config, overrides), args.time_limit or 100.0
    return None, args.time_limit or TIME_LIMIT


def _cmd_solve(args) -> int:
    # Ghi sẵn lời giải rỗng (hợp lệ, n = 0) để solver có lỗi bất ngờ thì vẫn còn file đầu ra.
    dump_placements([], args.output)
    problem = load_problem(args.input)
    config, limit = _settings(args, {})
    try:
        if config is None:   # ghi thẳng JSON: đọc rồi ghi lại hàng chục nghìn mảnh mất vài giây sát hạn
            Path(args.output).write_bytes(solve_raw(problem, limit, args.start))
            return 0
        placements = solve(problem, config, limit)
    except Exception as exc:  # lỗi bất kỳ trong lúc giải: giữ lời giải rỗng thay vì không có gì
        print(f"lỗi khi giải, giữ lời giải rỗng: {exc!r}", file=sys.stderr)
        return 1
    dump_placements(placements, args.output)
    return 0


def _cmd_verify(args) -> int:
    report = verify(load_problem(args.input), load_placements(args.output))
    data = dataclasses.asdict(report)
    data["errors"], data["bad_sets"] = list(report.errors), sorted(report.bad_sets)
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0 if report.valid else 1


def _bench_one(job) -> dict:
    path, cfg, time_limit = job
    problem = load_problem(path)
    start = time.monotonic()
    placements = solve_v7(problem, time_limit) if cfg is None else solve(problem, cfg, time_limit)
    runtime = time.monotonic() - start
    report = verify(problem, placements)
    n_max = upper_bound(problem)
    return {"file": Path(path).name, "n": report.n, "n_max": n_max,
            "ratio": f"{report.n / n_max:.4f}" if n_max else "0",
            "utilization": f"{report.utilization:.4f}", "runtime_s": f"{runtime:.2f}",
            "valid": report.valid, "config_id": config_id(cfg) if cfg else f"v7-{time_limit:g}"}


def _cmd_bench(args) -> int:
    cfg, limit = _settings(args, {"strategy": args.strategy, "angle_mode": args.angle_mode})
    files = sorted(Path(args.dir).glob("*.json"))[: args.limit]
    jobs = [(str(f), cfg, limit) for f in files]
    with Pool(args.workers) as pool:
        rows = pool.map(_bench_one, jobs, chunksize=1)
    with open(args.out, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=BENCH_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return 0


def _cmd_render(args) -> int:
    svg = render_svg(load_problem(args.input), load_placements(args.output))
    Path(args.svg).write_text(svg)
    return 0


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="nesting", description="Solver xếp sơ đồ cắt vải")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("solve", help="giải một file đầu vào")
    s.add_argument("input")
    s.add_argument("-o", "--output", required=True)
    s.add_argument("--time-limit", type=float)
    s.add_argument("--engine", choices=("v7", "v6"))
    s.add_argument("--config")
    s.set_defaults(func=_cmd_solve)
    v = sub.add_parser("verify", help="kiểm tra một lời giải")
    v.add_argument("input")
    v.add_argument("output")
    v.set_defaults(func=_cmd_verify)
    b = sub.add_parser("bench", help="chạy hàng loạt và ghi CSV")
    b.add_argument("dir")
    b.add_argument("--out", required=True)
    b.add_argument("--limit", type=int)
    b.add_argument("--workers", type=int, default=1)
    b.add_argument("--time-limit", type=float)
    b.add_argument("--engine", choices=("v7", "v6"))
    b.add_argument("--strategy")
    b.add_argument("--angle-mode")
    b.add_argument("--config")
    b.set_defaults(func=_cmd_bench)
    r = sub.add_parser("render", help="vẽ lời giải ra SVG")
    r.add_argument("input")
    r.add_argument("output")
    r.add_argument("-o", "--svg", required=True)
    r.set_defaults(func=_cmd_render)
    return ap


def main(argv=None, start: float | None = None) -> int:
    """Điểm vào dòng lệnh; trả exit code. start là mốc tính giờ (time.monotonic()), None là lúc bắt đầu giải."""
    args = _parser().parse_args(argv)
    args.start = start
    try:
        return args.func(args)
    except (ValueError, OSError, KeyError) as exc:
        print(f"lỗi: {exc}", file=sys.stderr)
        return 2
