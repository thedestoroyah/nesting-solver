#!/bin/bash
# Ablation: tắt từng phần của solver rồi đo với seed 1, 2, 3 (100 đề, hạn 100 giây: khoảng 5,4 giờ). CSV đã có thì bỏ qua.
# Dùng: tools/ablation.sh THƯ_MỤC_ĐỀ THƯ_MỤC_RA [HẠN_GIÂY=100] [SỐ_TIẾN_TRÌNH=8]
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
data="$(realpath "$1")"; mkdir -p "$2"; out="$(realpath "$2")"; limit="${3:-100}"; workers="${4:-8}"
python="${PYTHON:-$repo/.venv/bin/python}"

# Đo trên bản chép mã đã vá (ablation.patch thêm ba biến môi trường ABL_*), không đụng tới mã gốc.
code="$(mktemp -d)"; trap 'rm -r "$code"' EXIT
git -C "$repo" archive HEAD nesting | tar -x -C "$code"
(cd "$code" && patch -sp1 < "$repo/tools/ablation.patch")
echo '{}' > "$code/day_du.json"
echo '{"grouped_placer": "nfp"}' > "$code/khong_kernel.json"
echo '{"strategy": "tiling"}' > "$code/khong_gom.json"
export PYTHONPATH="$code"; cd "$code"

run() {   # run TÊN CẤU_HÌNH SEED [BIẾN=1]
  local csv="$out/$1_seed$3.csv"
  [ -s "$csv" ] && return
  echo "== $1 seed $3 $(date +%T)"
  env ABL_SEED="$3" ${4:+"$4"} "$python" -W ignore -m nesting bench "$data" --engine v6 --workers "$workers" --time-limit "$limit" \
    --config "$code/$2.json" --out "$csv" < /dev/null | tail -1
}
for seed in 1 2 3; do
  run day_du day_du "$seed"
  run khong_nfp_gio_thua day_du "$seed" ABL_NO_SPARE=1
  run khong_kernel khong_kernel "$seed"
  run khong_tim_thu_tu day_du "$seed" ABL_NO_SEARCH=1
  run khong_gom khong_gom "$seed"
done
