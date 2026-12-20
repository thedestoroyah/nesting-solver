# nesting-solver

Solver giác sơ đồ cắt vải cho IT Hackathon 2026: nhận một bộ rập, xếp nhiều **bộ hoàn chỉnh** nhất lên tấm vải 6000 × 1500 mm trong 2 phút, mọi mảnh cách nhau ít nhất 1 mm, chỉ xoay chứ không lật.

## Kết quả

Đo trên đủ 1000 bộ rập train của Ban Tổ chức, mỗi bộ dùng một nhân CPU:

| Chỉ số | Phiên bản 6 | Phiên bản 7 |
|---|---|---|
| Lời giải hợp lệ | 1000 / 1000 | 1000 / 1000 |
| Sử dụng vải trung bình | 78,83% | **81,06%** |
| Tổng số bộ xếp được | 18.303 | **18.810** |
| Hạn tìm kiếm | 100 giây | 116 giây |
| Lần chạy lâu nhất | 101,1 giây | 116,9 giây |
| Máy đo | Intel i5-12500H | CPU Google Colab |

Số của phiên bản 7 là của bộ tìm kiếm Phase 15 ở commit `9242849`, trước khi thêm phần dự phòng và xử lý đề lạ; phần thêm vào không đổi cách tìm kiếm trên các đề này. Cùng máy i5-12500H, cùng 100 giây, trên 100 bộ rập ngẫu nhiên: phiên bản 6 đạt 78,72%, phiên bản 7 đạt 80,59%; tắt bước nén toàn cục thì còn 78,94%.

Số liệu từng đề: [`results/final_train1000_t100.csv`](results/final_train1000_t100.csv) (phiên bản 6), [`results/v7/`](results/v7/) (phiên bản 7).

## Cài đặt

Cần Python 3.11 trở lên.

```bash
python3 -m venv .venv
.venv/bin/pip install -e '.[dev]'
```

Nên chạy trên Linux có `g++` (C++17): lần chạy đầu, solver tự dịch phần C++ trong khoảng 3 giây, tính vào hạn giờ. Muốn tránh thì chạy thử một đề bất kỳ trước. Thiếu `g++`, thiếu scipy hoặc chạy trên Windows thì solver tự lùi về phiên bản 6, kết quả kém hơn.

## Sử dụng

```bash
.venv/bin/python -m nesting solve  de.json -o loi_giai.json       # giải một đề, tìm trong 116 giây
.venv/bin/python -m nesting verify de.json loi_giai.json          # kiểm tra lời giải theo luật của đề
.venv/bin/python -m nesting render de.json loi_giai.json -o hinh.svg
.venv/bin/python -m nesting bench  THU_MUC_DE --workers 8 --out ket_qua.csv
.venv/bin/python -m nesting solve  de.json -o loi_giai.json --engine v6   # phiên bản 6, hạn 100 giây
```

Hạn tìm kiếm tính từ lúc chương trình khởi động. Quá hạn 2 giây thì phần tìm kiếm bị ngắt cứng và lời giải tốt nhất đã lưu được ghi ra.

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

1. **Khởi tạo (tối đa 14 giây):** xếp sát mép, xếp lưới và gom theo loại mảnh để có ba nhóm bố cục ban đầu.
2. **Gom theo loại mảnh:** nhắm n + 1 bộ, đặt nhiều bản sao của một loại rồi mới sang loại khác, đổi thứ tự, góc và cách chia số bản sao. Mỗi lượt dùng bộ đặt mảnh C++ chia tấm vải thành 600 dải ngang.
3. **Nén toàn cục:** lượt nào chỉ thiếu ít mảnh thì cho xếp tràn quá 6000 mm, rồi kéo cả bố cục về đúng khổ bằng L-BFGS-B trên vị trí và góc của mọi mảnh. Chỗ còn vướng thì gỡ ra và đặt lại.
4. **Đề khác hẳn rập quần:** tối đa 5 loại mảnh thì chia giờ cho cả phiên bản 7 và phiên bản 6, lấy lời giải nhiều bộ hơn; nhiều loại và có thể chứa hơn 2000 mảnh thì dùng phiên bản 6.
5. **Kiểm tra và dự phòng:** mỗi bộ giải chạy trong một tiến trình con và lưu lời giải mỗi khi tốt hơn, nên treo, sập hay thiếu thư viện vẫn còn lời giải hợp lệ. Lời giải cuối được đo lại bằng một checker viết tách biệt.

Thiết kế chi tiết của phiên bản 6: [`docs/superpowers/specs/`](docs/superpowers/specs/2026-12-14-nesting-solver-design.md).

## Cấu trúc

| Thư mục | Nội dung |
|---|---|
| `nesting/` | Mã nguồn solver, checker và dòng lệnh; `v7.py` điều phối phiên bản 7, `solver.py` là phiên bản 6 |
| `nesting/phase15/` | Bộ tìm kiếm của phiên bản 7: gom theo loại, nén toàn cục, sửa bố cục |
| `tests/` | 156 kiểm thử: `.venv/bin/pytest -q` (khoảng 5 phút) |
| `tools/` | Công cụ đo, so sánh và thử độ bền, xem [`tools/README.md`](tools/README.md) |
| `results/` | Số liệu đo của các phiên bản |
| `docs/` | Tài liệu thiết kế và kế hoạch |

Dữ liệu train của Ban Tổ chức không nằm trong repo. Một số test và công cụ tìm nó ở `../ITHackathon/train`.

## Khai báo

- **Công cụ AI:** Claude Code hỗ trợ viết mã (gồm cả bộ đặt mảnh C++), kiểm thử và tài liệu. Codex được dùng để tạo bộ 100 đề kiểm chứng và lời giải mẫu; solver không dùng lại lời giải mẫu nào.
- **Thư viện:** numpy, scipy và shapely (giấy phép BSD), GEOS đi kèm shapely (LGPL).
- **Kỹ thuật tham khảo:** cách dựng NFP theo *reduced convolution* của E. Behar và J.-M. Lien (IROS 2011), biết qua phần giới thiệu của kho [hw-sc-2026](https://github.com/MonsterFan-Cyber/hw-sc-2026). Mã trong repo này do nhóm tự viết.
