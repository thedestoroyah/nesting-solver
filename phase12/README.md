# Phase 12 · IT Hackathon 2026

Phiên bản `a2d9791eb75d6964` chạy trên 1.000 tệp từ `set_000000.json` đến `set_000999.json` của [ITHackathon](https://github.com/miqua2308/ITHackathon). Phase 12 dùng lại mã solver Phase 11. Tên phiên bản trong một số docstring vẫn là Phase 11.

| Chỉ số | Kết quả |
| --- | ---: |
| JSON hợp lệ theo log checker | 1.000 / 1.000 |
| Tổng số bộ hoàn chỉnh | 18.197 |
| **Tỷ lệ đạt cận diện tích** | **18.197 / 22.508 = 80,8468%** |
| Tỷ lệ diện tích vải sử dụng trung bình | 78,3748% |
| Tổng WA (mm²) | 1.946.266.326,81 |
| Runtime trung bình / lớn nhất | 101,10 / 102,37 giây |
| Timeout | 0 |

Xem [summary.json](evaluation/summary.json) để lấy số liệu gốc. Với từng input, WA = 9.000.000 − n × diện tích một bộ, tính bằng mm². Tỷ lệ đạt cận bằng tổng số bộ hoàn chỉnh chia cho tổng cận diện tích của 1.000 input. Mỗi cận được tính bằng cách lấy phần nguyên của 9.000.000 chia cho diện tích một bộ. Chưa có bằng chứng có thể xếp đủ 22.508 bộ.

## Nội dung

- [source/](source/) chứa mã solver Python và C++ đúng phiên bản chạy. SHA-256 của mã nguồn nằm trong trường `phase12_source_sha256` của summary.
- [submission/](submission/) chỉ chứa các JSON nghiệm. Tên mỗi tệp trùng với tên input.
- [evaluation/results.csv](evaluation/results.csv) lưu một dòng cho mỗi input, gồm cả SHA-256 của input, output và checker.
- [evaluation/](evaluation/) chứa nhật ký, checkpoint, [kết quả checker](evaluation/checker_results/) và [thống kê solver](evaluation/solver_stats/) theo từng tệp.

## Chạy một input trên Google Colab CPU

Lần chạy này dùng seed 2026, ngân sách tìm kiếm 100 giây, 8 worker xử lý các input độc lập. Mỗi tiến trình solver chạy đơn luồng. Cần Python 3, NumPy, SciPy, Shapely 2.1 trở lên và g++ hỗ trợ C++17.

Từ thư mục `phase12/source/` trên Colab, thay các đường dẫn bên dưới bằng đường dẫn thực. Ghi output vào thư mục thử nghiệm riêng để giữ nguyên kết quả đã lưu.

```bash
g++ -O3 -march=native -std=c++17 -fPIC -shared contact.cpp -o contact.so
python main5.py /content/input.json /content/output.json --seed 2026 --seconds 100 --stats /content/stats.json
```

Lệnh trên chạy solver cho một input. Checker bên ngoài được chạy riêng. Số bước tìm kiếm có thể khác theo tốc độ CPU vì solver dừng theo thời gian.
