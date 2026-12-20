"""So các CSV do `nesting bench` ghi theo từng cặp đề: sử dụng vải, khoảng tin cậy 95% (bootstrap), số đề tăng/bằng/giảm.

Dùng: python tools/compare.py MỐC.csv MỚI.csv [MỚI_2.csv ...]
"""

import csv
import random
import statistics as st
import sys

L = [{r["file"]: r for r in csv.DictReader(open(p))} for p in sys.argv[1:]]
b = L[0]
for p, x in zip(sys.argv[1:], L):
    fs = sorted(set(b) & set(x))
    d = [float(x[f]["utilization"]) - float(b[f]["utilization"]) for f in fs]
    dn = [int(x[f]["n"]) - int(b[f]["n"]) for f in fs]
    R = random.Random(0)
    bs = sorted(st.mean(R.choices(d, k=len(d))) for _ in range(10000))
    t = [float(x[f]["runtime_s"]) for f in fs]
    print(
        f"{p[-45:]:45} N={len(fs)} n={st.mean(int(x[f]['n']) for f in fs):.2f} util={100 * st.mean(float(x[f]['utilization']) for f in fs):.2f}% d={100 * st.mean(d):+.2f} CI[{100 * bs[250]:+.2f},{100 * bs[9750]:+.2f}] W/T/L {sum(v > 0 for v in dn)}/{sum(v == 0 for v in dn)}/{sum(v < 0 for v in dn)} t={st.median(t):.0f}/{max(t):.0f} bad={sum(x[f]['valid'] != 'True' for f in fs)}"
    )
