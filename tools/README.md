# Công cụ đo và kiểm tra

Chạy từ gốc repo, sau khi cài bằng `pip install -e '.[dev]'`. Dữ liệu train của Ban Tổ chức không nằm trong repo; các công cụ cần tới nó tìm ở `../ITHackathon/train`.

| Công cụ | Việc |
|---|---|
| `compare.py` | So các CSV của `nesting bench` theo từng đề, có khoảng tin cậy 95% |
| `bench_cli.py` | Đo như máy chấm: gọi lệnh `solve` từng đề, tính giờ từ lúc gọi tới lúc thoát |
| `indep_check.py` | Checker thứ hai, không dùng chung mã với `nesting/verify.py` |
| `diff_fuzz.py` | 300 đề ngẫu nhiên: so hai bản solver |
| `fuzz_degenerate.py` | Đầu vào suy biến: mảnh tí hon, viền tự cắt, đỉnh trùng nhau |
| `extreme.py` | Đề hàng nghìn mảnh nhỏ: solver vượt hạn bao lâu |
| `make_hard.py`, `make_jagged.py` | Sinh các tập đề khó `hard13`, `jagged14`, `dense` |
| `pass_speed.py` | Thời gian một lượt xếp trọn tấm: NFP so với kernel C++ |
| `nfp_speed.py` | NFP đường quỹ đạo so với Clipper (cần thêm `pyclipper`) |
| `kernel_bitcheck.py` | Đối chiếu từng bit hai bản kernel khi sửa `contact.cpp` |
| `ablation.sh`, `ablation.patch` | Tắt từng phần của solver rồi đo lại |

## Dựng lại các tập đề

```bash
# 100 file train dùng để so các phiên bản
python - <<'PY'
import pathlib, random, shutil
files = sorted(pathlib.Path("../ITHackathon/train").glob("*.json"))
out = pathlib.Path("data/sample100"); out.mkdir(parents=True, exist_ok=True)
for f in random.Random(2026).sample(files, 100):
    shutil.copy(f, out)
PY
python tools/make_hard.py data/hard13
python tools/make_jagged.py data/jagged14 data/dense data/jagged14
```

## Đo và so

```bash
python tools/bench_cli.py data/sample100 moi.csv                      # phiên bản 7, 116 giây
python -W ignore -m nesting bench data/sample100 --workers 8 --engine v6 --out moi.csv
python tools/compare.py results/final_s100_t100.csv moi.csv
tools/ablation.sh data/sample100 ket_qua_ablation
```

- Chênh dưới khoảng 0,3 điểm phần trăm giữa hai lần chạy trên 100 đề là dao động: đổi số khởi tạo cũng làm trung bình lệch chừng đó.
- Đổi phần hình học hoặc phần đặt mảnh thì chạy cả `hard13`, `jagged14`, `dense`, `diff_fuzz.py` và `fuzz_degenerate.py`, vì rập train không làm lộ các lỗi này.
- `fuzz_degenerate.py` nên chạy sau `ulimit -v 5000000`.

Kết quả đã đo: `results/ablation_*.csv` và `results/robustness/` (v4, v5, v6 là phiên bản solver).
