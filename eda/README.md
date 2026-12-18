# EDA cho IT Hackathon 2026

Đọc [báo cáo tiếng Việt](EDA_Report.md) và [đề xuất nghiên cứu](research_insights.md). Mọi đường dẫn trong mã tương đối với thư mục `eda`. Dữ liệu gốc nằm cạnh thư mục này và được mở chỉ đọc. Không cần tải dữ liệu nếu đã có checkout đúng commit.

## Tái lập trên Windows PowerShell

Máy đo dùng Windows 11 build 26200, Ryzen 5 6600H, 6 nhân và 12 luồng logic, RAM hệ điều hành nhận 16.310.259.712 byte. Python 3.12.0 x64, GEOS 3.13.1. Các gói trực tiếp nằm trong [requirements.txt](requirements.txt). Lần chạy gốc dùng Python hiện có, bổ sung Shapely, tabulate, Numba và llvmlite trong `.eda_lib` ngoài thư mục báo cáo. Một môi trường mới có thể chạy như sau từ thư mục cha.

```powershell
# Bỏ qua hai lệnh git khi đã có đúng dữ liệu
git clone https://github.com/miqua2308/ITHackathon.git
git -C ITHackathon checkout 74dc598ba24ae50e4b483cc6d452a932927db66c

py -3.12 -m venv .venv-eda
$python = (Resolve-Path .venv-eda/Scripts/python.exe).Path
Set-Location eda
& $python -m pip install -r requirements.txt
foreach ($script in 'geometry.py','similarity.py','pairs.py','benchmark.py','statistics_eda.py','verify.py','figures.py','report.py') {
    & $python $script
    if ($LASTEXITCODE -ne 0) { throw $script }
}
git -C ../ITHackathon status --porcelain
```

Chạy không bật `-O` vì mã dùng assert để kiểm tra. Các script ghi lại CSV và ảnh cùng tên. Lưu bản cũ trước khi đo lại để đối chiếu thời gian. Thứ tự file và checksum ở [dataset_statistics.csv](dataset_statistics.csv). Không có bước tải mạng trong solver. Dùng Windows để có trường peak_wset. Môi trường số học khác có thể làm đổi cách chọn khi nhiều góc đồng hạng hoặc đổi byte của số thực. Khi đó chạy lại benchmark và verify trong cùng môi trường. Các đoạn diễn giải trong báo cáo và ghi chú nghiên cứu viết cho commit và lần chạy này, không tự diễn giải lại khi đổi dữ liệu.

## Cách đọc và kiểm tra

- `geometry.py` kiểm tra cấu trúc, độ chính xác và giới hạn bằng assert. Đây là kiểm toán cho snapshot đã xác nhận toàn đa giác và tối đa 3 số lẻ. Dữ liệu mới có circle hoặc nhiều chữ số hơn sẽ dừng để tránh tính sai. Mốc 3 số lẻ là thuộc tính dữ liệu, không phải giới hạn cuộc thi. File [data_quality_report.csv](data_quality_report.csv) ghi mỗi cặp file và ID một dòng cho từng dấu hiệu, count là số lần. Các kiểm tra bắt buộc đều qua nên chỉ có info.
- `piece_statistics.csv` dùng khóa (file, piece_id), area tính cho một bản, share đã nhân quantity. twice_area_grid là hai lần diện tích theo đơn vị 0,001 mm bình phương. Trong `vertex_distributions.npz`, mỗi đoạn dài vertices theo thứ tự bảng mảnh chứa góc trong, độ dài cạnh đi vào và trọng số quantity. Khoảng cách tính bằng mm, diện tích mm², góc bằng độ, tỷ lệ lưu trong [0,1] trừ các chỉ số tương đối có thể lớn hơn 1.
- `shape_clusters.csv` có chữ ký SHA-256 của chuỗi bất biến hình học, cluster là nhãn mô tả, family là họ đồng dạng chính xác kể cả gương. `similarity.py` ghi ứng viên tốt nhất cho mỗi i theo pool và mirror trong `shape_neighbors.csv`. i, j là chỉ số hàng từ 0 của bảng mảnh. Trong cùng file chỉ xét j > i rồi giữ ứng viên tốt nhất cho từng i. NN_dist trong bảng cluster là khoảng cách đặc trưng chuẩn hóa, khác với sai số đỉnh trong bảng láng giềng.
- `rotations.csv` lưu chiều theo trục tại góc đã chọn. `simplification.csv` lưu sai số có dấu theo diện tích và tỷ lệ sai số tuyệt đối. `pairs.py` lưu mọi cặp không thứ tự, kể cả tự ghép. Dựng lại bằng rotate(vertices,angle_a) và rotate(vertices,angle_b) + [dx,dy]. Cả hai được đưa về góc dưới trái của hộp trước khi dời. Không áp dụng phản xạ. Xem ví dụ ở `figures.py`.
- `benchmark.py` làm nóng JIT đủ từng phương án, sau đó xáo thứ tự 13 phương án theo default_rng(2026 + chỉ số file), đo một lần mỗi phương án mỗi file, một tiến trình, cùng phần cứng. Solver tất định. perf_counter đo từ đọc JSON qua tạo tọa độ và kiểm tra, không tính nhập thư viện, JIT, ghi CSV hay băm. runtime_s = solve_s + check_s. Vượt 120 s sẽ làm kiểm thử dừng sau lượt, không có lượt nào vượt. Đây không phải watchdog của ban tổ chức. peak_RSS_MiB là đỉnh working set tích lũy của tiến trình tại cuối lượt (gồm môi trường và JIT), không thể dùng để xếp hạng bộ nhớ riêng từng thuật toán.
- `verify.py` tính lại toàn bộ nghiệm từ đầu, kiểm SHA-256 các mảng set ID và tọa độ complex128 theo thứ tự loại gốc. Tránh lưu hàng triệu đa giác. Mã kiểm thứ hai đối chiếu cạnh neo xa nhất, biên, số lượng và STRtree.dwithin trên tọa độ thật. Ngưỡng replay loại cả trường hợp đúng 1−ε, chặt hơn tại đúng điểm biên đó. Các kết quả này có biên an toàn. Checker chính dùng phép khớp số phức như đề, truy vấn AABB nới 1 mm rồi đo khoảng cách vector.
- `statistics_eda.py` kiểm công thức, xuất summary, quantity, cluster_summary, stress_tests và ma trận Pearson, Spearman. level type = mỗi loại một lần, copy = lặp theo quantity, set = một dòng mỗi file, vertex = đỉnh gốc chưa nhân. Độ lệch chuẩn mẫu ddof=1, phân vị nội suy tuyến tính. Ô tương quan rỗng biểu thị phương sai bằng 0. Stress_tests có toàn bộ 1.000 file, chọn một tên đại diện khi đồng hạng.
- `figures.py` tạo PNG 280 dpi. `report.py` kết hợp các bảng đo và diễn giải thành Markdown. [Đề chính thức](../02%20-%20Đề%20thi%20IT%20Hackathon%202026.docx) là tài liệu đối chiếu, không phải đầu vào của mã. Không có tệp Word đầu ra.
