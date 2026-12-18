# EDA Phase 2

Đọc [báo cáo Word](EDA_DeepDive_Report.docx), [bản Markdown](EDA_DeepDive_Report.md), [đối chứng và giới hạn](Research_Insights.md) và [thiết kế đề xuất](Algorithm_Recommendations.md). Đây là nghiên cứu trên snapshot [74dc598 của ITHackathon](https://github.com/miqua2308/ITHackathon/tree/74dc598ba24ae50e4b483cc6d452a932927db66c/train). Không có API AI, không có chương trình nộp thi. Kết quả train và synthetic độc lập.

## Chạy lại

Giữ nguyên cấu trúc ba thư mục cùng cấp `ITHackathon/train`, `eda` và `eda_phase2`. Cần các script và CSV Phase 1 đã có. Đầu vào đọc một chiều. common.py chuyển cache Numba về .cache trong Phase 2 và tắt ghi bytecode khi nhập mã Phase 1. Chạy từ thư mục cha, trong Windows PowerShell với Python 3.12 x64.

```powershell
py -3.12 -m venv .venv-p2
$python = (Resolve-Path .venv-p2/Scripts/python.exe).Path
Set-Location eda_phase2
& $python -m pip install -r requirements.txt
$env:PYTHONDONTWRITEBYTECODE='1'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
foreach ($s in 'pockets.py','compat.py','comparisons.py','bench2.py','failures.py','refine.py','engine.py','synthetic.py','control.py','micro.py','summaries.py','charts.py','publish.py','audit.py') {
    & $python $s
    if ($LASTEXITCODE -ne 0) { throw $s }
}
# Tuỳ chọn, cần Office hỗ trợ Word.Application và xuất PDF
& $python render.py
git -C ../ITHackathon status --porcelain
```

Không dùng -O vì các assert là bước kiểm. Chạy lại sẽ thay các kết quả cùng tên ở Phase 2. Có thể lưu bản cũ nếu cần đối chiếu runtime. Không chạy lại Phase 1 nếu vẫn còn đủ tệp. Tái lập đầy đủ mất nhiều phút, riêng engine.py khoảng 440 giây. Thời gian, RAM, số lượt thử trong phiên theo đồng hồ và đôi khi kết quả khi hòa góc có thể phụ thuộc phiên bản, tải máy và thư viện hình học. Hash của baseline được kiểm với kết quả Phase 1 trong cùng môi trường.

Máy gốc chạy Windows 11 build 26200, AMD Ryzen 5 6600H, 6 nhân 12 luồng logic, RAM hệ điều hành nhận 16.310.259.712 byte. Python 3.12.0, Shapely 2.1.2 với GEOS 3.13.1. Dùng các gói của Phase 1, thêm python-docx. Trong môi trường gốc một số gói được nạp từ .eda_lib cạnh eda. Tạo Word bằng python-docx, rà trang qua WPS Office COM và PyMuPDF vì môi trường không có bộ render LibreOffice. Bản PDF và các trang thử chỉ dùng cho QA ở .cache. publish.py kết hợp các bảng động với diễn giải riêng cho lần đo này. Khi đổi đầu vào hoặc chạy trên máy khác cần đối chiếu lại nội dung diễn giải và thời gian trong các tài liệu.

## Dữ liệu và mã

- [pieces.csv](pieces.csv), [sizes.csv](sizes.csv), [size_family.csv](size_family.csv), [distributions.csv](distributions.csv) do pockets.py và summaries.py sinh. Đơn vị mm, mm², độ. Tỷ lệ lưu dạng 0–1, trừ các tỷ số không bị chặn. Khóa loại là file và piece_id. Type đếm mỗi dòng một lần, copy nhân quantity, file đếm mỗi bộ một lần. Phân vị tuyến tính, độ lệch chuẩn mẫu. min_width là Feret, obb_short là cạnh nhỏ của OBB diện tích tối thiểu. shape template lấy lại từ Phase 1. Ba bảng family_summary, size_summary, concavity_bin_summary ghi tỷ trọng vật liệu và phần diện tích dư của hộp theo nhóm.
- [pockets.csv](pockets.csv) thêm khóa pocket bắt đầu từ 0 trong từng chủ. fraction chia diện tích hõm cho diện tích mảnh, có thể lớn hơn 1. opening là pháp tuyến ra ngoài, trục x sang phải, y hướng lên. Hình chữ nhật đặt tại cx,cy hoặc sx,sy, cạnh w song song miệng. Đường tròn nội tiếp là xấp xỉ có dung sai 0,01 mm ngoài tam giác. Với hõm nhỏ hơn dung sai, không dùng bán kính để chứng minh bất khả thi. [pocket_placements.csv](pocket_placements.csv) chứa đỉnh đầu đã đặt. Dựng mỗi đỉnh bằng phép quay góc angle của hiệu đỉnh gốc với đỉnh đầu gốc rồi cộng x0,y0. [pocket_demand.csv](pocket_demand.csv) là số bộ tối thiểu cấp đủ bản cho đúng cấu hình tìm thấy, không phải số bộ xếp được trên vải.
- [poses.csv](poses.csv) có 6 bản ghi cho từng pair. pair là chỉ số từ 0 trong pairwise_compatibility.csv Phase 1. Mode 0,1,2,3 lần lượt thêm 0°, 180°, 90°, 270° sau căn OBB. Mode 4 và 5 căn cạnh dài nhất với 0° hoặc 180°. Xoay từng mảnh, dời đáy trái hộp về (0,0), rồi cộng dx,dy cho mảnh thứ hai. [compatibility.csv](compatibility.csv) giữ cột cũ cùng góc và độ dời mới, hậu tố _new cho cột trùng. saved có thể âm, benefit dùng saved > 0,000001 mm². Chọn theo hộp nhỏ nhất trong sáu cấu hình. Thời gian time_us chỉ là xử lý từng cấu hình tại vòng lặp, [pair_times.csv](pair_times.csv) đo cả file, không bao gồm bước dựng cụm lớn.
- [compatibility_matrix.csv](compatibility_matrix.csv), [pair_groups.csv](pair_groups.csv), [predictors.csv](predictors.csv), [predictions.csv](predictions.csv) do comparisons.py sinh. Nhãn VC bao gồm cả hai thứ tự. Mô hình dùng seed 2026, hoán vị ba lần, không dùng tên file hoặc vị trí nhãn làm đặc trưng. [transfer.csv](transfer.csv) và [scale_control.csv](scale_control.csv) chỉ chuyển tham số đề xuất. Hình được đặt luôn giữ nguyên kích thước. [contacts.csv](contacts.csv) dùng góc Phase 1, độ dời đã tinh chỉnh, không tái sử dụng các góc _new. [periodic.csv](periodic.csv) tính sức chứa hộp đơn và cặp trên lưới bằng floor((cạnh vải + G)/(bước hộp + G)). [clusters.csv](clusters.csv) lưu danh sách [ID, góc, x0, y0] như quy ước đỉnh đầu.
- [pilot.csv](pilot.csv) chứa cả danh sách 24 file, seed và cách lấy ở bench2.py. [benchmark.csv](benchmark.csv) có 11.000 lượt chính, [refine64.csv](refine64.csv) thêm 1.000 lượt. Xem [performance.csv](performance.csv) và [strata.csv](strata.csv). Delta tính n phương án trừ n đối chứng. Các nhãn W/T/L xét n. Xếp hạng thi còn có thời gian khi hòa. Kết quả theo họ và nhóm kích thước lấy loại có q × area lớn nhất từng file. area_band là tứ phân vị A_set. stress giữ nhãn Phase 1. [anytime.csv](anytime.csv) ghi riêng 4 file từ groupby stress, sample một mỗi nhóm với seed 2026. Không gộp 24 lượt sàng lọc, các checkpoint hay synthetic vào tổng 12.000 lượt chính.
- [bottlenecks.csv](bottlenecks.csv) và [missing.csv](missing.csv) mô tả lần dừng skyline tại n_pairs + 1. grid_free là số ô 10 × 10 hoàn toàn ngoài hộp đã nới khe, nhân 100. Đây là phép ước lượng bảo thủ theo hộp, không dùng để xác thực. first là loại thuộc cụm kẹt đầu. [repairs.csv](repairs.csv) ghi các thử nghiệm dựng lại từ đầu. Trường sha rỗng nếu không hoàn thành n+1. extra_s tính riêng can thiệp, trong đó reorder tận dụng mô hình đã dựng. Không so trực tiếp extra_s với thời gian từ đầu.
- [synthetic](synthetic) chứa 14 JSON input và kết quả dạng JSON đuôi .layout. [synthetic_results.csv](synthetic_results.csv) tách riêng 39 lượt. n = 0 với danh sách rỗng vẫn hợp lệ. [thresholds.csv](thresholds.csv) là 12 kiểm thử đơn vị bổ sung, không tính trong 39 lượt. control.py đọc lại các tệp .layout và tạo thêm nhân chứng đúng khe cho tight. Phần tròn không chuyển thành đa giác để kiểm tra.
- [micro.csv](micro.csv), [index_control.csv](index_control.csv), [json_io.csv](json_io.csv), micro_corr và runtime_corr lưu phép đo thời gian, sai số và tương quan Spearman. Phép đo AABB, OBB, bao lồi, giản lược và CDT ở micro.csv dùng µs, mỗi loại lấy trung bình ba lần. Cột obb_x trong micro_corr là thời gian OBB. Cột build24_us gồm 24 phép xoay, lookup240_us gồm 240 lần tra. Không so tổng của hai cột như cùng số thao tác.

## Đọc đúng benchmark

Cùng máy, cùng hàm check của Phase 1 cho nghiệm train, không phải checker chính thức. Đọc JSON, tạo nghiệm, khớp phép cứng và kiểm vector nằm trong perf_counter. runtime_s tính bằng giây, bảng performance đổi sang ms. Không tính import, làm nóng JIT, băm và ghi CSV. Kết quả chính được kiểm sau khi chạy xong mỗi lượt phải dưới 120 giây. Không có watchdog dừng cưỡng bức. refine64 đo thêm chi phí chuyển đổi chuỗi JSON, đọc lại và xác thực, không tính ghi đĩa. Chưa đo khởi động lạnh. peak_MiB là đỉnh tích lũy đến hết lượt, RSS_MiB là mức cuối lượt, không quy đỉnh RAM cho riêng thuật toán. Dùng Windows để có peak_wset.

Chạy một lần mỗi file và cấu hình, xáo thứ tự trong bench2.py bằng seed 2026 + chỉ số thứ tự file. Seed của tìm kiếm đặt lại 2026 cho mỗi file. Trong phiên gốc một số tác vụ chạy đồng thời. Thời gian tuyệt đối và chênh lệch nhỏ không đủ để kết luận tốc độ trên máy chấm. Trial chuẩn bị cả các ứng viên ghép trước khi tắt một số lựa chọn cho ablation. Vì vậy runtime của group hoặc self gồm cả chuẩn bị đó. Kiểm chứng hash của hai baseline, kiểm lại đỉnh và số lượng qua JSON chín số lẻ cho refine64. audit.py rà dữ liệu, dựng lại khách trong hõm, kiểm bảng, hình và liên kết. Không thay đổi train hoặc mã Phase 1.
