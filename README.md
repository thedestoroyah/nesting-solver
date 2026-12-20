# Phase 15 · Giác sơ đồ cắt vải

[Source Python và C++](phase15/source/) · [1.000 file nghiệm](phase15/submission/) · [Kết quả từng input](phase15/results.csv) · [README của main](README.upstream.md)

## Kết quả trên bộ train của Ban tổ chức

Mỗi file có một nghiệm. **Dev44 là 44 dòng trong cùng lần chạy 1.000 file**. Lọc cột `dev44=true` trong CSV để xem riêng nhóm này. Không cộng hai dòng của bảng.

| Tập | Hợp lệ | Số bộ | Cận diện tích | Đạt cận | Sử dụng vải | WA (m²) | TB (s/file) | Max (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dev44 | 44/44 | 875 | 1.044 | 83,81% | 81,45% | 73,442 | 116,43 | 116,68 |
| Train đầy đủ | 1.000/1.000 | 18.810 | 22.508 | 83,57% | 81,06% | 1.704,695 | 116,41 | 116,86 |

Bảng tổng hợp 998 nghiệm của bản `492b8689987f8757` và hai nghiệm chạy lại bằng bản `eb50d7023412d85a`. Cả hai đều qua checker demo.js với seed 2026. [set_000600](phase15/submission/set_000600.json) tăng từ 30 lên 31 bộ và [set_000644](phase15/submission/set_000644.json) tăng từ 36 lên 37 bộ. Cả hai nằm ngoài dev44. Bản cập nhật chưa chạy lại 998 file còn lại.

Với diện tích một bộ là tổng diện tích các mảnh nhân số lượng, cận diện tích từng file là phần nguyên của 9.000.000 chia cho diện tích một bộ. Tỷ lệ đạt cận trong bảng bằng tổng số bộ chia cho tổng các cận. Cận diện tích có thể cao hơn số bộ thực sự xếp vừa. WA từng file bằng diện tích tấm trừ diện tích các bộ hoàn chỉnh. CSV lưu WA theo mm². Tỷ lệ sử dụng vải đo phần diện tích đã dùng.

So với Phase 12 trên cùng 1.000 input, bộ nghiệm hiện tại tăng **613 bộ** và giảm **241,572 m² WA**. Có 574 file tăng, 426 file hòa và 0 file giảm. Phase 12 dùng ngân sách tìm kiếm 100 giây, Phase 15 dùng 116 giây. Trên dev44, 14A đạt 860 bộ, 14B và 14C cùng đạt 858 bộ. Các lịch cũ dùng 114 giây.

## Chọn thời gian chạy

Trên hosted Colab CPU, biên dịch một lần trong thư mục gốc repo. Cần Python 3, NumPy, SciPy, Shapely 2 và g++ hỗ trợ C++17. Đặt đường dẫn input đến một JSON trong [bộ train](https://github.com/miqua2308/ITHackathon/tree/main/train).

```bash
g++ -O3 -march=native -std=c++17 -fPIC -shared phase15/source/contact.cpp -o phase15/source/contact.so
python phase15/source/main5.py input.json output.json --profile 15 --seed 2026 --stats stats.json
```

Thay giá trị sau `--profile` để chọn lịch. Mọi lịch đều dành tối đa 14 giây đầu cho khởi tạo, tính cả thời gian nạp chương trình. Thời gian khởi tạo dư chuyển vào lượt Grouped đầu tiên.

- **15** (mặc định) · Grouped 62 giây, Global Compaction 40 giây gồm cả các bước sửa, dự phòng 4 giây. Các mốc kết thúc lần lượt là 45, 55, 86 và 116 giây.
- **14A** · Grouped 80 giây, LNS 10 giây, Chain 5 giây, Repair 5 giây, dự phòng 6 giây.
- **14B** · Grouped 68 giây, LNS 14 giây, Chain 9 giây, Repair 9 giây, dự phòng 6 giây.
- **14C** · Grouped 100 giây sau khởi tạo, dự phòng 6 giây.

14A dành nhiều thời gian đổi thứ tự nhóm. 14B chuyển thêm 12 giây sang sửa cục bộ. 14C dùng để đo riêng tìm kiếm theo nhóm. Ba lựa chọn áp dụng lịch cũ trên engine Phase 15. Số liệu 14A/B/C ở trên thuộc lần chạy Phase 14 gốc. `--seconds` cắt lịch tại thời điểm chỉ định, không co giãn các cửa sổ. Ví dụ `--profile 14A --seconds 46` dừng sau giây đầu của lượt LNS đầu tiên.

## Kiến trúc

1. [Hình học](phase15/source/rigid.py) đọc đa giác và đường tròn, tính cận diện tích và các cận hình học áp dụng được. Mỗi mảnh có loại, tâm tham chiếu và góc quay. Khi xuất, solver biến đổi cứng các đỉnh theo thứ tự gốc.
2. [Khởi tạo](phase15/source/evolution.py) thử tiếp xúc, lưới hỗn hợp và xếp theo nhóm. Các bản sao của nhiều bộ dùng chung vùng xếp. Ba quần thể trao đổi cá thể và giữ riêng bố cục hoàn chỉnh lẫn bố cục đang thiếu mảnh.
3. [Grouped Packing](phase15/source/evolution.py) thay đổi thứ tự loại, chế độ góc và cách chia số bản sao thành các nhóm nhỏ. Cache lưu trạng thái sau từng tiền tố. [Phần C++](phase15/source/contact.cpp) quét các vị trí tiếp xúc. [Vùng khả thi](phase15/source/configuration.py) hỗ trợ tìm vị trí chèn.
4. [Global Compaction](phase15/source/continuous.py) đưa các phương án đủ số mảnh nhưng vượt chiều dài về 6.000 mm bằng cách điều chỉnh đồng thời tâm và góc. [IslandSearch](phase15/source/islands.py) dùng LNS để tái xếp vùng nghẽn, Chain để dời vật cản, Joint Repair để phối hợp đặt lại nhiều mảnh.
5. Khi không có phương án chờ nén, solver vẫn xét bố cục trong kho. Với tối đa ba mảnh thiếu, Chain thử dời vật cản. LNS có thể mở vùng từ cụm tiếp xúc tới biên đang xếp và đặt lại các mảnh. Sau ba lần sửa chưa đạt mục tiêu, Grouped được thử lại. Cách này đã giúp hoàn thành thêm một bộ trên cả hai file chạy lại.
6. [Hoàn thiện](phase15/source/finish5.py) kiểm tra lại JSON, số bộ, số lượng từng loại, biên tấm và khoảng cách tối thiểu 1 mm. Giữ nghiệm đã xác nhận nếu bước tinh chỉnh thất bại. Mỗi solver chạy một luồng CPU. Benchmark chạy nhiều input độc lập trên Colab và kiểm tra JSON bằng demo.js sau khi đo runtime của solver.

## Kiểm tra và tái lập

Mỗi dòng CSV ghi `version`, `input_sha`, `output_sha`, `checker_sha`, seed và runtime. Phiên bản `492b8689987f8757` là 16 ký tự đầu của SHA-256 khi nối nội dung các file .py, .cpp và .h theo thứ tự tên trong source. [Snapshot đã đo](https://github.com/thedestoroyah/nesting-solver/tree/c920a11c05963dd778d7d276e6bba9913219e845/phase15) lưu bản trước khi thêm bộ chọn lịch. Số lượt tìm kiếm có thể thay đổi theo CPU.

Chạy `python phase15/check_profiles.py` trên Colab CPU để kiểm tra các mốc thời gian bằng đồng hồ giả lập. [check_joint.py](phase15/check_joint.py) kiểm tra gradient và xử lý giao nhau sau khi biên dịch. [bench1000.py](phase15/bench1000.py) là runner lưu trữ của benchmark gốc, dùng các gói A/B/C và checker trên Drive của dự án. Solver một file chỉ cần source và input.
