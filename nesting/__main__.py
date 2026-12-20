"""Điểm vào: python -m nesting ..."""
import os
import sys
import time

START = time.monotonic()   # tính cả thời gian nạp thư viện vào hạn giờ
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")   # phải đặt trước khi nạp numpy; mỗi đề chỉ dùng một nhân

from nesting.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(start=START))
