"""Đo solver đúng như người chấm: gọi lệnh `solve` cho từng đề, tính giờ từ lúc gọi tới lúc tiến trình thoát.

Chạy: python tools/bench_cli.py THƯ_MỤC_ĐỀ RA.csv [--workers 8] [đối số thêm cho `solve`, vd. --time-limit 100]
"""
import argparse
import csv
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nesting.io import load_placements, load_problem
from nesting.model import upper_bound
from nesting.verify import verify


def run(path: Path, out: Path, extra: list[str]) -> list:
    """Giải một đề rồi kiểm lời giải; trả một dòng CSV."""
    begin = time.monotonic()
    res = subprocess.run([sys.executable, "-m", "nesting", "solve", str(path), "-o", str(out), *extra],
                         capture_output=True, text=True)
    seconds = time.monotonic() - begin
    problem = load_problem(path)
    report, bound = verify(problem, load_placements(out)), upper_bound(problem)
    note = (res.stderr.strip().splitlines() or [""])[-1][:160]
    return [path.name, report.n, bound, f"{report.n / bound:.4f}" if bound else "0", f"{report.utilization:.4f}",
            f"{seconds:.2f}", report.valid and res.returncode == 0, note]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cases", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--workers", type=int, default=8)
    args, extra = ap.parse_known_args()
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(args.workers) as pool, \
            open(args.out, "w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow("file n n_max ratio utilization runtime_s valid note".split())
        files = sorted(args.cases.glob("*.json"))
        for row in pool.map(lambda f: run(f, Path(tmp) / f.name, extra), files):
            writer.writerow(row)
            fh.flush()


if __name__ == "__main__":
    main()
