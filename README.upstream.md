# nesting-solver

Solver giác sơ đồ cắt vải cho IT Hackathon 2026: nhận một bộ rập, xếp nhiều **bộ hoàn chỉnh** nhất lên tấm vải 6000 × 1500 mm trong 2 phút, mọi mảnh cách nhau ít nhất 1 mm, chỉ xoay chứ không lật.

## Kết quả

Đo trên đủ 1000 bộ rập train của Ban Tổ chức, hạn 100 giây mỗi bộ, mỗi bộ dùng một nhân CPU (Intel i5-12500H):

| Chỉ số | Kết quả |
|---|---|
| Lời giải hợp lệ | 1000 / 1000 |
| Sử dụng vải trung bình | 78,83% |
| Tổng số bộ xếp được | 18.303 |
| Lần chạy lâu nhất | 101,1 giây |

Số liệu từng đề: [`results/final_train1000_t100.csv`](results/final_train1000_t100.csv).

## Cài đặt

Cần Python 3.11 trở lên.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

Nên có thêm `g++` (C++17) trên Linux: lần chạy đầu, solver tự dịch bộ đặt mảnh C++ trong khoảng 3 giây. Không có `g++` thì solver vẫn chạy bằng cách đặt mảnh viết bằng Python, kết quả kém khoảng 1 điểm phần trăm.

## Sử dụng

```bash
.venv/bin/python -m nesting solve  de.json -o loi_giai.json       # giải một đề, hạn mặc định 100 giây
.venv/bin/python -m nesting verify de.json loi_giai.json          # kiểm tra lời giải theo luật của đề
.venv/bin/python -m nesting render de.json loi_giai.json -o hinh.svg
.venv/bin/python -m nesting bench  THU_MUC_DE --workers 8 --out ket_qua.csv
```

Đầu vào, mỗi mảnh là đa giác (`vertices`) hoặc hình tròn (`radius`), đơn vị mm:

```json
{"L": 6000, "W": 1500, "pieces": [
  {"id": "P1", "quantity": 1, "vertices": [[0, 0], [400, 0], [400, 300], [0, 300]]},
  {"id": "P2", "quantity": 1, "radius": 50}
]}
```

Đầu ra là vị trí cuối cùng của từng mảnh, theo đúng thứ tự đỉnh của đầu vào:

```json
{"placements": [
  {"set_id": 0, "piece_id": "P1", "vertices": [[0, 0], [400, 0], [400, 300], [0, 300]]},
  {"set_id": 0, "piece_id": "P2", "center": [460, 50]}
]}
```

## Cách hoạt động

1. **Lời giải an toàn (5% thời gian đầu):** xếp một bộ thành khối rồi nhân bản, để luôn có một lời giải hợp lệ.
2. **Gom theo loại mảnh (tới 80%):** nhắm n + 1 bộ, đặt hết mọi bản sao của một loại mảnh rồi mới sang loại khác, và thay đổi thứ tự các loại để tìm cách xếp được nhiều hơn. Mỗi lượt dùng bộ đặt mảnh C++ chia tấm vải thành 600 dải ngang. Thử hết thứ tự mà còn giờ thì tìm tiếp bằng No-Fit Polygon (NFP).
3. **Phương án khối (phần còn lại):** xếp khối với nhiều cấu hình rồi lấp chỗ trống bằng bộ trọn vẹn.
4. **Kiểm tra:** lấy lời giải nhiều bộ nhất, đo lại mọi ràng buộc bằng một checker viết tách biệt, bỏ bộ nào vi phạm.

Thiết kế chi tiết: [`docs/superpowers/specs/`](docs/superpowers/specs/2026-12-14-nesting-solver-design.md).

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `nesting/` | Mã nguồn solver, checker và dòng lệnh |
| `tests/` | 143 kiểm thử: `.venv/bin/pytest -q` (khoảng 4 phút) |
| `tools/` | Công cụ đo, so sánh và thử độ bền, xem [`tools/README.md`](tools/README.md) |
| `results/` | Số liệu đo của các phiên bản |
| `docs/` | Tài liệu thiết kế và kế hoạch |

Dữ liệu train của Ban Tổ chức không nằm trong repo. Một số test và công cụ tìm nó ở `../ITHackathon/train`.

## Khai báo

- **Công cụ AI:** Claude Code hỗ trợ viết mã (gồm cả bộ đặt mảnh C++), kiểm thử và tài liệu. Codex được dùng để tạo bộ 100 đề kiểm chứng và lời giải mẫu; solver không dùng lại lời giải mẫu nào.
- **Thư viện:** numpy và shapely (giấy phép BSD), GEOS đi kèm shapely (LGPL).
- **Kỹ thuật tham khảo:** cách dựng NFP theo *reduced convolution* của E. Behar và J.-M. Lien (IROS 2011), biết qua phần giới thiệu của kho [hw-sc-2026](https://github.com/MonsterFan-Cyber/hw-sc-2026). Mã trong repo này do nhóm tự viết.
