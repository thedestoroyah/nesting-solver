# Thiết kế: Solver xếp sơ đồ cắt vải — IT Hackathon 2026 (vòng loại)

Ngày: 14/12/2026 · Hạn nộp vòng loại: 20/12/2026 23:59

## 1. Mục đích

Nhóm (5 người) nộp **thuyết minh Mẫu S1 kèm một solver Python chạy được**, để mục B3 "Kết quả nghiên cứu sơ khởi" có số liệu thật trên 1000 file train, được checker cục bộ xác nhận hợp lệ. Solver này cũng là nền để kế thừa ở vòng chung kết (đề bắt buộc sản phẩm chung kết kế thừa từ vòng loại).

Bài toán: xếp nhiều bộ rập hoàn chỉnh nhất lên tấm vải 6000 × 1500 mm, khe giữa hai mảnh ≥ 1 mm, chỉ xoay và dời (không lật), ≤ 2 phút mỗi bộ. Vì WA = L×W − n×A_bộ nên **mục tiêu duy nhất là tăng n** (số bộ).

## 2. Mục tiêu / Không làm / Thất bại dù chạy được

**Mục tiêu**
- Solver cho lời giải **hợp lệ 100%** trên cả 1000 file train, mỗi file < 2 phút.
- n càng gần cận trên diện tích càng tốt; báo cáo tỉ lệ n / cận trên. Cận trên = floor(L×W / A_bộ); trên đủ 1000 file train nó từ 6,7 đến 44,7 bộ, trung vị 21,4.
- Có checker cục bộ đúng luật đề, có bộ đo chạy hàng loạt xuất CSV, có công cụ vẽ SVG.
- Thiết kế solver có "núm vặn" (tham số, chiến lược) để lớp AI ở chung kết chọn cấu hình.

**Không làm ở vòng loại**
- Lớp AI chọn cấu hình: chỉ trình bày như kế hoạch, kèm thí nghiệm nhỏ nếu kịp.
- Xếp toàn tấm kiểu Deepnest (giải thuật di truyền trên ~800 mảnh): không kịp trong 2 phút với Python.
- Giao diện web, C++.

**Thất bại dù chạy được**
- Có lời giải vi phạm khe 1 mm hoặc ra ngoài vải: theo đề, một vi phạm làm hỏng cả bộ test.
- Vượt 2 phút: bộ test tính WA = L×W.
- Chỉ chạy được trên rập quần trong tập train, hỏng khi gặp hình tròn, đa giác 256 đỉnh hoặc mảnh dài hơn 1500 mm (đề nói bộ test thật "khác đường viền hoặc khác khoảng giá trị").
- Nhận diện file test để trả bố cục dựng sẵn: bị cấm.

## 3. Ràng buộc

- L = 6000, W = 1500, g = 1 mm, ε = 1e-6 mm. Tọa độ in ≥ 9 chữ số thập phân.
- Đầu vào tối đa 30 loại mảnh / 40 mảnh mỗi bộ, đa giác 3–256 đỉnh, có thể có hình tròn (`radius`).
- Tập train (đã đo đủ 1000 file): 6–16 loại mảnh, 9–40 mảnh mỗi bộ, 4–96 đỉnh (trung vị 36), **không có hình tròn**, mảnh dài nhất 577 mm. Hình tròn, đa giác nhiều đỉnh và mảnh dài > 1500 mm chỉ có ở dữ liệu tự tạo để kiểm thử.
- Đầu ra: `placements` gồm `set_id`, `piece_id`, `vertices` (cùng thứ tự đỉnh đầu vào) hoặc `center` (hình tròn). Danh sách rỗng là hợp lệ (n = 0).
- Không truy cập mạng khi chạy.
- Ngôn ngữ: Python. Nhóm có 3 người mạnh thuật toán/hình học, 2 người làm phần còn lại.
- Thể lệ Điều 9: code viết trước chung kết chỉ được dùng nếu **repo đã công khai trước 26/12 và được khai báo**. Repo code phải public trước ngày này, đồng thời email hỏi BTC về mâu thuẫn với yêu cầu "kế thừa".
- Thể lệ Điều 10: khai báo công cụ AI đã dùng khi phát triển.
- **Chưa biết máy chấm:** đề nói "cách đo thời gian chạy sẽ được công bố sau". Chưa rõ máy chấm nhanh hay chậm, có cho dùng nhiều nhân không, phiên bản Python và có cài sẵn thư viện (shapely) không. Vì vậy hạn thời gian là tham số `--time-limit`, không cố định trong code. Đưa các câu này vào email hỏi BTC cùng với Điều 9.

## 4. Các hướng đã cân nhắc

| Hướng | Cách làm | Được | Mất | Kết luận |
|---|---|---|---|---|
| Xếp toàn tấm kiểu Deepnest | NFP + giải thuật di truyền trên mọi mảnh của mọi bộ | Chặt nhất về lý thuyết | ~800 mảnh, Python, 2 phút: không kịp | Loại |
| **1. Xếp khối rồi nhân bản** | Xếp chặt k bộ vào dải bề rộng h, nhân bản khối dọc tấm | Nhanh, dễ đúng, kiểm tra khe gọn | Hao vải ở ranh giới khối | **Làm nền** |
| 2. Xếp tuần tự từng bộ | Bottom-Left Fill trên cả tấm | Các bộ cài vào nhau, chặt hơn | Phức tạp, dễ vượt giờ trong Python | **Dùng để lấp chỗ trống sau khi nhân bản** |

Nhóm chọn: **hướng 1 làm nền + lấp chỗ trống bằng hướng 2**. Ở vòng loại AI là kế hoạch; ở chung kết AI là lớp chọn cấu hình.

**Cách kiểm tra va chạm** (đã đo, 14/12, Python 3.14, Shapely 2.2.0, pyclipper 1.4.0):

| Cách | Đo được | Kết luận |
|---|---|---|
| NFP tính sẵn bằng `pyclipper.MinkowskiSum` | Đúng với mảnh lõm (0/20.000 điểm thử sai) nhưng ~37 ms/NFP với mảnh 36 đỉnh, ~1 s/NFP với mảnh 96 đỉnh. ~2000 NFP mỗi file (16² cặp × 8 góc) là từ hơn 1 phút đến hơn 30 phút. *16/12: công thức này còn thiếu trường hợp mảnh đã đặt nằm lọt trong mảnh mới (sai 70/400 cặp)* | Không dùng |
| **NFP đường quỹ đạo** (thêm 16/12, xem 5.9) | ~1 ms/NFP; khớp Clipper đã sửa tới 0,001 mm trên 400 cặp, khớp đặt thử trực tiếp trên 600.000 vị trí | **Dùng cùng với cách dưới** |
| **Dò vị trí ứng viên + kiểm tra va chạm bằng `shapely.STRtree.query(..., predicate="intersects")`** | ~5 µs mỗi vị trí ứng viên với 100 mảnh đã đặt (mảnh 156 đỉnh sau khi nới); chưa đo thời gian tạo hình ứng viên | **Cách chính** |

## 5. Thiết kế đã chốt

### 5.1 Đảm bảo khe 1 mm (quan trọng nhất)

- Mỗi mảnh có hai dạng hình: **hình chính xác** (để xuất và kiểm tra nằm trong vải) và **hình nới** (để kiểm tra va chạm).
- Hình nới phải **chứa trọn** vùng offset đúng g/2 + δ của hình chính xác. Hai hình nới không chồng nhau ⇒ khoảng cách hai mảnh ≥ g + 2δ. δ là biên an toàn (đề xuất 0,005–0,01 mm, lớn hơn nhiều so với ε).
- **Bẫy đã xác nhận:** buffer bo tròn của Shapely nằm lọt **bên trong** đường offset thật (dây cung cắt vào cung tròn): đo được 0,0024 mm với `quad_segs=8`, 0,0006 mm với `quad_segs=16`, khớp công thức d·(1 − cos(π/(4·quad_segs))) và lớn gấp hàng nghìn lần ε. Cách sửa: buffer với khoảng `d / cos(3π / (8 * quad_segs))`, trong đó d = g/2 + δ (GEOS làm tròn số đoạn cung nên một đoạn có thể dài tới 1,5 lần π/(2·quad_segs); công thức cũ `d / cos(π / (4 * quad_segs))` chỉ đúng với góc vuông, reviewer đo được khe 0,985 mm với góc 30°). Sau khi buffer, đo lại khoảng cách thật và nới thêm nếu vẫn thiếu. Hình tròn cũng được thay bằng đa giác **bao ngoài** theo cùng công thức.
- Nằm trong vải: kiểm tra trên **hình chính xác** (được chạm mép), có chừa δ.
- Mọi lời giải đều qua checker (5.6) trước khi xuất. Bộ nào vi phạm thì **bỏ cả bộ** thay vì xuất lời giải sai.

### 5.2 Góc xoay

Chỉ thử một tập góc rời rạc cho mỗi loại mảnh: 0/90/180/270°, cộng các góc đưa khung bao nhỏ nhất của mảnh về song song trục (cũng xoay theo 4 hướng). Tọa độ xuất = Rot(θ)·P + T tính trực tiếp từ đỉnh gốc bằng double, nên checker luôn khớp phép xoay cứng.

### 5.3 Module (gói Python `nesting/`)

| Module | Việc | Phụ thuộc |
|---|---|---|
| `io` | Đọc JSON đầu vào thành các loại mảnh; ghi JSON đầu ra | — |
| `geometry` | Xoay/dời chính xác; tạo hình nới; đa giác bao ngoài cho hình tròn; khung bao | shapely |
| `collision` | Giữ các hình nới đã đặt trong `STRtree`; kiểm tra hàng loạt vị trí ứng viên có va chạm không (vectorized) | shapely |
| `placer` | Bottom-Left Fill: cho vùng chứa, các mảnh đã đặt và một mảnh mới, sinh vị trí ứng viên (đỉnh/khung bao của mảnh đã đặt, mép vùng chứa, lưới), loại vị trí va chạm, chọn vị trí trái-dưới nhất hợp lệ (trục x là chiều dài 6000), rồi đẩy sát trái/xuống bằng tìm kiếm nhị phân | collision |
| `nfp` | (16/12) NFP của hai đa giác bằng đường quỹ đạo; bớt điểm viền dày; lùi về bao lồi khi cặp quá phức tạp | shapely |
| `placer_nfp` | (16/12) `NfpPlacer`: cùng đầu vào/đầu ra với `placer`, chọn đỉnh trái-dưới nhất của vùng còn trống; kiểm tra lại bằng `collision`; nhận biết đề quá lởm chởm để nhường cho BLF | nfp, placer, collision |
| `grouped` | (17/12) `Packer` đặt n bộ một lúc theo thứ tự loại, nhớ trạng thái sau từng loại; `search_grouped` leo đồi trên thứ tự loại | placer_nfp hoặc scan |
| `scan` | (19/12) `ScanPlacer`: bọc kernel C++ quét hàng `native/contact.cpp` (của Dang), dịch bằng g++ ở lần dùng đầu; không dịch được thì trả None để dùng NFP | native |
| `module_tiling` | Hướng 1: xếp k bộ vào dải bề rộng h, tối thiểu chiều dài dải, rồi nhân bản | placer |
| `gap_fill` | Hướng 2: nhét thêm **trọn bộ** vào đuôi tấm và các khe; không đặt đủ thì hoàn tác | placer |
| `verify` | Checker độc lập theo luật đề | shapely |
| `render` | Vẽ SVG (lật trục y) | — |
| `cli` | `solve`, `verify`, `bench` | tất cả |

Lệnh:
```
python -m nesting solve  input.json -o output.json [--time-limit 100] [--config cfg.json]
python -m nesting verify input.json output.json
python -m nesting bench  ITHackathon/train --out results.csv [--workers N]
```

### 5.4 Luồng của `solve`

1. Đọc đầu vào, tính A_bộ và cận trên n_max = floor(L×W / A_bộ). Mảnh nào không vừa vải ở mọi góc trong tập góc thử thì quét góc trên [0, π) bước 0,25° và giữ 2 góc có khung bao nhỏ nhất (kèm bản xoay thêm π); vẫn không vừa thì trả danh sách rỗng.
2. **Nhân bản khối**: thử các tổ hợp (bề rộng dải h ∈ {1500, 750, 500, …}, số bộ mỗi khối k ∈ {1, 2, 3}, thứ tự xếp, tập góc). Mỗi tổ hợp chạy Bottom-Left Fill rồi tìm kiếm cục bộ (đổi thứ tự, đổi góc) để thu ngắn khối. Bước nhân bản dời khối theo x một khoảng nhỏ nhất để hai bản sao không chồng hình nới. Khoảng này tìm bằng tìm kiếm nhị phân trên phép kiểm tra va chạm, nên các bản sao tự cài răng lược vào nhau nếu hình dạng cho phép. Xếp chồng các hàng theo y tương tự.
3. **Lấp chỗ trống**: với bố cục tốt nhất, thử thêm từng bộ trọn vẹn vào phần đuôi và các khe, dùng mọi mảnh đã đặt làm chướng ngại.
4. **Thuật toán anytime**: luôn giữ lời giải hợp lệ tốt nhất. Hạn nội bộ ~100 s (để dư so với 120 s), hết giờ thì trả kết quả tốt nhất.
   **Dừng sớm:** đề xếp hạng theo WA, bằng nhau thì so thời gian chạy, mà WA chỉ phụ thuộc n nên nhiều đội sẽ cùng n. Vì vậy solver dừng ngay khi n = cận trên (không thể tốt hơn). *16/12: bỏ việc dừng khi lâu không cải thiện, vì xếp hạng theo tổng WA (xem 5.9).*
5. Chạy `verify`, bỏ bộ vi phạm (nếu có), đánh số lại `set_id`, ghi JSON.

Mọi tham số ở bước 2–3 nằm trong một `config` (dict/JSON). Đây là các "núm vặn" cho lớp AI.

### 5.5 Bộ đo (`bench`)

Chạy song song trên thư mục, mỗi file một dòng CSV: `file, n, n_max, ratio, utilization, runtime_s, valid, config_id`. Đây là nguồn số liệu cho B3 (trung bình/phân bố n/n_max, thời gian, 100% hợp lệ) và cũng là dữ liệu huấn luyện cho lớp AI sau này.

### 5.6 Checker cục bộ (`verify`): cài độc lập với solver

Theo đúng mục "Quy ước hình học" của đề:
- Mỗi mảnh nộp khớp với đa giác gốc qua phép xoay + dời (khớp bình phương tối thiểu bằng số phức như đề mô tả), lệch mọi đỉnh ≤ ε. Từ chối lật và sai thứ tự đỉnh.
- Nằm trong [−ε, L+ε] × [−ε, W+ε].
- Khoảng cách mọi cặp mảnh ≥ g − ε, tính trên hình **chính xác** (đa giác–đa giác bằng Shapely; hình tròn: khoảng cách tâm tới đa giác trừ r; tròn–tròn). Dùng STRtree để lọc cặp.
- Mỗi `set_id` đủ mọi loại mảnh với đúng số lượng.
- Trả về: hợp lệ không, n, WA, tỉ lệ sử dụng, danh sách lỗi.

**Trang web BTC (https://it-hackathon-2026.vercel.app/) không thay được checker cục bộ** (đã đọc mã nguồn trang, 14/12):
- Đây là công cụ xếp tay. Nút "Nộp" chỉ hiện kết quả trên máy, không gửi đi đâu.
- Phần kiểm tra khe/mép đúng như đề: số học chính xác, sai số 1e-6.
- Khi nạp file kết quả, trang chỉ nhận mảnh xoay 0/90/180/270° (so đỉnh với sai số 1e-5). Mảnh xoay góc khác bị báo "Tệp bố trí không hợp lệ".
- Tối đa 400 mảnh mỗi bố trí. Nếu xếp đến cận trên, 701/1000 file train vượt mức này.
- Muốn đối chiếu thì chạy solver với tập góc chỉ gồm bội của 90°, trên file có ít mảnh, kèm vài lời giải cố tình sai.

### 5.7 Kiểm thử

- Hai ví dụ trong đề (n = 1, n = 2) phải qua `verify`.
- Ca sai cố ý: khe 0,999 mm bị bắt, khe 1,000 mm qua; mảnh bị lật bị bắt; thiếu một mảnh thì bộ đó không tính.
- Đầu vào tổng hợp: hình tròn, tam giác, đa giác 256 đỉnh, mảnh dài > 1500 mm, mảnh không vừa vải (phải ra danh sách rỗng).
- Thuộc tính: mọi đầu ra của `solve` trên một mẫu file train đều qua `verify`.

### 5.8 Lớp AI (chung kết, chỉ là kế hoạch ở vòng loại)

Từ CSV của `bench` chạy với nhiều `config`: trích đặc trưng của bộ rập (số loại, số mảnh, phân bố diện tích, độ lõm, tỉ lệ khung bao, …), rồi học mô hình chọn `config` tốt nhất. Đánh giá trên phần file giữ lại so với `config` cố định tốt nhất. Luôn có phương án dự phòng: nếu mô hình không tự tin thì chạy nhiều `config` trong giới hạn thời gian. Mô hình không dùng dữ liệu cá nhân và giải thích được (hiển thị đặc trưng nào dẫn tới lựa chọn), phục vụ tiêu chí "AI có trách nhiệm".

### 5.9 Rủi ro chính và cách kiểm chứng

**Giả định chưa kiểm chứng:** "xếp khối rồi nhân bản" cho n đủ gần cận trên. Hao vải ở ranh giới khối có thể lớn hơn dự kiến.

**Kiểm chứng (mốc 15/12):** làm một bản thử nghiệm bỏ đi, chỉ xoay bội của 90°, chạy trên 20–30 file train. Trên cùng các file đó, so với một bản cơ sở đơn giản là xếp tuần tự từng bộ bằng Bottom-Left Fill trên cả tấm. Đo:
- tỉ lệ n / cận trên của mỗi cách;
- thời gian tạo hình vị trí ứng viên (có phải nút cổ chai không);
- số bộ được thêm khi mở rộng tập góc ngoài bội của 90°.

**Luật quyết định:** nếu nhân bản khối không hơn xếp tuần tự trên phần lớn các file thì đảo vai trò: xếp tuần tự làm nền, nhân bản khối chỉ dùng khi nó thắng. Code bản thử nghiệm không giữ lại; chỉ giữ số liệu và bài học.

**Kết quả (15/12):** chạy 30 file đầu tập train, hạn 100 s/file, 12 tiến trình song song trên máy 16 nhân. CSV nằm ở `results/checkpoint_*.csv`.

| Cấu hình | Hợp lệ | n trung bình | n / cận trên | Thời gian trung vị | Thời gian lớn nhất |
|---|---|---|---|---|---|
| nhân bản khối, góc 90° | 30/30 | 16,23 | 0,706 | 28,0 s | 70,5 s |
| nhân bản khối, góc bbox | 30/30 | 16,50 | 0,717 | 34,1 s | 97,6 s |
| xếp tuần tự, góc 90° | 30/30 | 9,50 | 0,425 | 100,6 s | 102,3 s |
| xếp tuần tự, góc bbox | 30/30 | 6,63 | 0,297 | 100,9 s | 105,4 s |

- Nhân bản khối so với xếp tuần tự: thắng 27 / hòa 2 / thua 1 file (góc 90°), thắng 30 / 0 / 0 (góc bbox).
- Góc bbox so với góc 90° (nhân bản khối): thắng 7 / hòa 18 / thua 5 file, trung bình thêm 0,27 bộ.
- Xếp tuần tự trên cả tấm luôn chạy hết giờ: mỗi mảnh mất ~0,5 s khi tấm đã có vài trăm mảnh.
- Profile (set_000000, 30 s): gần như toàn bộ thời gian nằm ở `STRtree.query` khi lấp chỗ trống trên cả tấm (~0,58 s/mảnh); tạo hình ứng viên chiếm ~1/4 thời gian của `_free`. Vì vậy solver giờ thử mọi cấu hình nhân bản trước (~0,2 s mỗi cấu hình) rồi mới lấp chỗ trống một lần.

**Chạy lại sau khi sửa theo review (15/12)** (`results/checkpoint_tiling_bbox_after_fix.csv`): công thức nới mới an toàn ở mọi góc, lấp chỗ trống không còn bị patience chặn. Kết quả 30/30 hợp lệ, n trung bình 16,50 (2 file tăng, 26 bằng, 2 giảm), thời gian trung vị 48,3 s, lớn nhất 106,5 s. Vượt hạn 100 s tối đa 6,5 s; còn dư so với 120 s trên máy nhóm, nhưng máy chấm chậm hơn thì nên giảm `--time-limit`.

**Sau khi sửa các lỗi Minor (15/12):** placer kiểm tra hạn giờ ở từng cột x. Trên 12 file với hạn 30 s, lần chạy lâu nhất là 30,2 s (vượt 0,2 s thay vì tới 6,5 s), 12/12 hợp lệ.

**Quyết định:** giữ nhân bản khối làm nền, mặc định `angle_mode="bbox"`. Thời gian vượt hạn tối đa 5,4 s (một lần đặt mảnh không bị ngắt giữa chừng), nên giữ hạn mặc định 100 s để còn dư so với 120 s.

**Việc tiếp theo:**
- Lấp chỗ trống nhanh hơn: chỉ quét vùng còn trống, không quét cả tấm.
- Thử nhiều cách xếp chặt khối hơn, vì n / cận trên mới đạt ~0,72.

**Xoay xen kẽ 180° (16/12, `SolverConfig.alternate`, mặc định bật):** mỗi khối thử thêm "khối đôi" = khối + khối xoay 180° quanh tâm (xếp đầu đuôi), ghép cạnh nhau theo x hoặc chồng theo y (lệch ngang 0 / ¼ / ½ chiều dài), rồi nhân bản như khối thường.
- 100 file ngẫu nhiên, góc 90°, hạn 100 s (đo trong `nesting-solver-hybrid`, cùng code): +0,14 bộ/file (95% CI +0,04…+0,24), thắng 17 / hòa 78 / thua 5, p = 0,017; thời gian trung vị không đổi.
- 30 file đầu, góc bbox mặc định (`results/alternate_*_bbox_f30.csv`): +0,23 bộ/file, thắng 5 / hòa 25 / thua 0.
- Các thử nghiệm khác cùng ngày (NFP lấp chỗ trống, kéo/SA thu ngắn khối) chỉ +0,02 bộ/file, không đưa vào: hao vải ~7,4 bộ/file nhưng chỉ 0,63 bộ ở đuôi tấm, phần lớn nằm trong khối.

**Lõi nhanh + lấp chỗ trống nhiều bố cục (16/12, mặc định):**
- *Thước đo:* đề xếp hạng theo **tổng WA** trên mọi bộ test, thời gian chỉ tính khi hai tổng lệch < 0,01 mm². Vì vậy so sánh bằng tỉ lệ sử dụng vải trung bình (`utilization`), không dùng n trung bình, và bỏ hẳn dừng sớm (`patience`).
- *Lõi nhanh:* ~99,5% vị trí ứng viên là va chạm, nên lọc trước bằng lưới ô 2 mm (ô nằm trọn trong mảnh đã đặt mà chứa một điểm của mảnh mới thì chắc chắn va chạm); tìm nhị phân gộp 4 bước một lô. Kết quả giống hệt bản cũ đến từng tọa độ (80/80 khối, 5 file), nhanh hơn khoảng 3,4 lần tính theo tổng thời gian.
- *Tìm kiếm:* thử cả hai tập góc (`angle_mode="both"`), `k` ∈ {1, 2}, tối đa 60% hạn giờ; phần còn lại lấp chỗ trống lần lượt các bố cục nhiều bộ nhất, mỗi cái tối đa 1/3 thời gian còn lại.
- *100 file ngẫu nhiên (seed 2026), không dùng để chỉnh, cấu hình mặc định* (`results/fill_*.csv`):

| Bản | Hạn | Sử dụng vải | n TB | So với bản cũ (95% CI) | Thắng/hòa/thua |
|---|---|---|---|---|---|
| cũ (`f57e4e4`) | 100 s | 69,57% | 15,25 | | |
| chỉ lõi nhanh | 100 s | 69,80% | 15,31 | +0,23 (+0,05…+0,48) | 5/95/0 |
| **mới** | 100 s | **72,36%** | **15,85** | **+2,79 (+2,16…+3,45)** | **49/51/0** |
| cũ | 30 s | 69,07% | 15,13 | | |
| mới | 30 s | 70,67% | 15,49 | +1,60 (+1,06…+2,19) | 29/70/1 |

- *13 đề khó, chạy lặp* (`results/fill_hard_cases.csv`): mọi lời giải hợp lệ. Hạn 100 s: tăng ở dải mỏng (27 → 45 và 73), 256 đỉnh (99 → 108), 30 loại, mảnh chéo, chữ L; giảm ở đa giác 12 cạnh (495/501 → 494/479); còn lại bằng nhau. Hạn 20 s: giảm ở 12 cạnh và hình sao. Lần chạy lâu nhất ở hạn 100 s là 105,1 s.
- *SA thứ tự mảnh không được đưa vào:* trên 24 file khác, trong cùng ngân sách một nhân, lấp nhiều bố cục cho kết quả ngang hoặc hơn các phương án có SA. SA chỉ thêm được khi có nhiều nhân.

**NFP đường quỹ đạo (16/12, `SolverConfig.placers`, `fill_placer`; nhánh `feat/nfp-placer`):**
- *Ý tưởng:* viền NFP chỉ nằm trên các đoạn do một đỉnh lồi của mảnh này vạch ra khi trượt dọc một cạnh của mảnh kia, nên chỉ dựng các đoạn đó (~n + m thay vì n × m), rồi dùng `union_all` + `polygonize` để tìm vùng. Trong tài liệu tên là *reduced convolution* (E. Behar, J.-M. Lien, IROS 2011, DOI 10.1109/IROS.2011.6094482). Ý tưởng biết qua readme của hw-sc-2026; code viết mới vì repo đó không có giấy phép.
- *Tốc độ:* 400 cặp mảnh train: 0,46 s so với 9,4 s của Clipper (~20 lần). Xếp khối nhanh hơn BLF đã tăng tốc 2–3 lần.
- *Cách dùng:* mỗi cấu hình xếp khối bằng BLF rồi NFP (BLF trước để luôn có lời giải an toàn), lấp chỗ trống bằng NFP. Trên 24 file thử nghiệm, NFP một mình: 6 tăng / 3 giảm; dùng cả hai: 6 tăng / 0 giảm.
- *Chốt an toàn:* (a) viền hơn 96 đỉnh được bớt điểm và nới bù; (b) cặp hơn 600 đoạn, hoặc viền không khép kín, dùng NFP của bao lồi; (c) đề có cặp quá lởm chởm thì bỏ hẳn NFP, chạy như trước; (d) kiểm tra hạn giờ giữa các NFP, trừ theo lô 200 mảnh; (e) GEOS báo lỗi thì mảnh đó đặt bằng BLF; (f) mọi vị trí được kiểm tra lại bằng hình nới. Không kích hoạt chốt nào trên 1000 file train (nhiều nhất 380 đoạn, 96 đỉnh).
- *100 file (seed 2026), cấu hình mặc định* (`results/nfp_*.csv`; "chỉ BLF" là `main` ở `c0b4995`):

| Bản | Hạn | Sử dụng vải | n TB | Chênh (95% CI) | Tăng/bằng/giảm |
|---|---|---|---|---|---|
| chỉ BLF | 100 s | 72,34% | 15,85 | | |
| **BLF + NFP** | 100 s | **73,75%** | **16,14** | **+1,41 (+0,90…+1,97)** | **28 / 70 / 2** |
| chỉ BLF | 30 s | 70,94% | 15,56 | | |
| BLF + NFP | 30 s | 72,29% | 15,82 | +1,35 (+0,77…+1,98) | 25 / 70 / 5 |

- *Đề tự tạo, hạn 100 s* (sử dụng vải trước → sau, tăng/bằng/giảm): 13 đề tổng hợp 56,43% → 59,05%, 5 / 8 / 0; 9 đề rập thật lấy mẫu dày 256 điểm 72,99% → 74,77%, 4 / 4 / 1; 14 đề viền lởm chởm hoặc rất nhiễu 63,39% → 63,89%, 2 / 12 / 0. Mọi lời giải hợp lệ, lần chạy lâu nhất 101,5 s.
- *100 đề mới, hạn 100 s* (17/12, bộ `NFP-Realistic-100`: 20 đề BTC, 70 rập mô phỏng, 10 đề đối kháng; `results/realistic100_*.csv`): 73,80% → 75,58%, +1,78 (+1,08…+2,62), 24 / 76 / 0. Hạn 30 s: 72,71% → 74,43%, 24 / 72 / 4. Mọi lời giải hợp lệ, lâu nhất 100,8 s. Bộ này có sẵn lời giải mẫu trung bình 85,20% (tìm không giới hạn giờ, đã kiểm lại bằng hai checker), tức còn cách ~10 điểm.
- *300 đề ngẫu nhiên, hạn 6 s* (17/12, `nesting-solver-trajnfp/comparison/diff_fuzz.py`): cả hai bản không sập, không có lời giải sai. 46 đề giảm bộ; chạy lại đúng 46 đề đó ở hạn 100 s thì 7 tăng / 34 bằng / 5 giảm, tổng số bộ ngang nhau.
- *Lỗi vượt hạn giờ, sửa ở `a6a0b6f`* (có sẵn từ `757b723`, lộ ra nhờ đề ngẫu nhiên): `surely_hits` tô lưới ô cho mọi mảnh trên tấm trong một lần gọi. Mảnh viền gồ ghề tốn tới 12 ms mỗi lần tô, nên tấm vài nghìn mảnh giữ solver hàng chục giây không dừng được (một đề mất 128 s). Giờ mỗi lần gọi chỉ tô 4 mảnh. 1.152 khối và 96 lần lấp trên 24 file giống hệt từng tọa độ trước và sau khi sửa. Giới hạn còn lại: lời giải hàng chục nghìn mảnh tí hon tốn thêm tới ~11 s sau hạn cho bước kiểm tra cuối.
- Các số so với `main` đo ở `dc2aa70` và `d581953`; các commit sau đó chỉ thêm xử lý mảnh bé hơn 0,001 mm và bản sửa ở trên.
- *Bước tiếp theo:* gom theo loại mảnh, xem ngay dưới.

**Gom theo loại mảnh (17/12, `nesting/grouped.py`, `SolverConfig.strategy="grouped"`, mặc định):**
- Đặt n bộ một lúc, hết mọi bản sao của một loại mới sang loại sau; leo đồi trên (thứ tự loại, kiểu hướng) với điểm là diện tích đặt được ở mục tiêu n + 1 bộ. Giả định "xếp toàn tấm không kịp trong Python" ở mục 4 không còn đúng: một lượt ~350 mảnh chỉ mất 2–5 s nhờ NFP nhanh.
- Chia giờ: 5% xếp khối lấy lời giải an toàn, tới 80% gom theo loại, còn lại xếp khối và lấp chỗ. Đo 80% và 100% cho cùng kết quả trên 44 file chỉnh. Đề lởm chởm, hoặc lượt đầu mất quá 40% thời gian, thì quay về xếp khối (từ đời 5, đề lởm chởm vẫn gom theo loại nếu có kernel quét hàng).
- *100 file (seed 2026), hạn 100 s:* 73,75% → **77,71%**, +3,96 (+3,30…+4,63), 66 / 33 / 1. Hạn 30 s: 72,29% → 75,87%. 100 đề mới: 75,58% → 79,53%, 61 / 39 / 0. `results/grouped_*.csv`.
- *Đã thử, chưa đưa vào:* giữ mảnh lớn trong hàng ngang cố định (78,68% so với 78,53% trên 44 file, trong mức nhiễu); ưu tiên sửa loại vừa bị thiếu chỗ (không hơn).
- *Yếu:* đề hàng nghìn mảnh nhỏ (`many_small_40`: 228 → 193 bộ).
- *Thêm giờ thì được bao nhiêu:* hạn 600 s trên 100 đề mới cho 80,10%, +0,57 (+0,23…+0,97), 10 / 90 / 0 so với 100 s (`results/realistic100_t600.csv`). Gấp 6 lần giờ chỉ thêm ~0,6 điểm, nên giữ hạn 100 s.
- *Đã đo và không áp dụng:* "hòa mép phải thì lấy chỗ thấp hơn" (khối dài thêm 0,3%, số bộ giảm); bớt điểm tới 2 mm và lấp chỗ bằng BLF trên đề nhiễu (không hơn).

**Đời 5 — kernel quét hàng cho pha gom theo loại (19/12, `nesting/scan.py`, `SolverConfig.grouped_placer="scan"`, mặc định):**
- *Nguồn:* phân tích solver Phase 12 của Dang (nhánh `dang/phase12-eda-submission`). Tắt dần từng phần solver đó cho thấy lợi thế của nó chỉ đến từ toán tử gom theo loại chạy trên bộ đặt mảnh C++ nhanh: bản chỉ giữ khởi tạo + `grouped` đạt 78,68% trên 100 file, hơn bản đầy đủ (78,30%); các toán tử sửa n+1, LNS, lai ghép không thêm bộ.
- *Kernel:* tấm chia 600 dải ngang (~2,5 mm); mỗi dải giữ các khoảng x còn trống; mảnh ở mỗi góc được chiếu thành khoảng x theo từng dải, nới khe 1,025 mm; điểm = phần vải bỏ phí phía sau mảnh + 10·(x + 0,45·rộng); có dò hốc phía sau mép. Vị trí luôn hợp lệ (2.510 lần kiểm tra chính xác của Dang, 0 lần loại; checker của mình cũng 100% hợp lệ). Mã C++ định dạng lại cho dễ đọc, bỏ các hàm không dùng, kết quả giống bản gốc từng bit trên 560.813 vị trí.
- *Ghép vào `Packer`:* đặt cả loạt bản sao của một loại một lần; trạng thái tấm lưu theo vị trí trong thứ tự (mã = vị trí + 1), nên lượt có chung phần đầu chỉ nạp lại như `trail`. Thuật toán tìm thứ tự giữ nguyên.
- *Tốc độ:* một lượt xếp trọn tấm (n = 80% cận trên, không dùng lại phần đầu), 20 file: trung vị 2,03 s (NFP) → 0,11 s, nhanh hơn 17 lần (4–37 lần). `set_000002`: 26 → 400 lượt trong pha gom. Trong lượt kernel, 93% thời gian đã nằm trong C++, nên chuyển thêm Python sang C++ không đáng.
- *An toàn:* không có g++, thư mục chỉ đọc, `.so` hỏng, hoặc tấm khác 6000 × 1500 thì lùi về NFP như đời 4. Dịch mất ~3,3 s, nằm trong hạn giờ.
- *Kết quả, hạn 100 s* (`results/scan_*_t100.csv`):

| Tập | Đời 4 | **Đời 5** | Chênh (95% CI) | Tăng/bằng/giảm |
|---|---|---|---|---|
| 100 file (seed 2026) | 77,71% | **78,69%** | +0,98 (+0,51…+1,47) | 24 / 71 / 5 |
| 100 đề mới | 79,53% | **80,02%** | +0,49 (−0,16…+1,25) | 8 / 87 / 5 |
| 44 file chỉnh (chạy lại đời 4 cùng máy) | 78,57% | 79,41% | +0,85 (+0,18…+1,51) | 11 / 32 / 1 |
| 9 rập lấy mẫu dày | 77,26% | 79,62% | +2,36 (+0,57…+4,46) | 4 / 5 / 0 |
| 14 đề lởm chởm | 64,13% | 67,87% | +3,74 (+1,14…+6,08) | 9 / 3 / 2 |
| 13 đề tổng hợp | 64,65% | 64,10% | −0,55 (−2,70…+1,94) | 3 / 4 / 6 |

- *300 đề ngẫu nhiên, hạn 6 s* (`diff_fuzz.py`): không sập, không lời giải sai, lâu nhất 10,3 s; so với đời 4: 206 tăng / 70 bằng / 24 giảm.
- *So với solver đầy đủ của Dang (cùng đề, một seed):* 44 file chỉnh 79,08% (TB 3 seed) so với 79,41%; 100 file 78,24% so với 78,69%; 100 đề mới 79,60% so với 80,02%.
- *Yếu:* mảnh dài nằm xiên kém khít trên lưới dải (`long_diagonal` 34 → 26 bộ, `stars` 43 → 39). Đã sửa cho đề ít loại mảnh, xem ngay dưới.
- *Đã thử, không đưa vào* (`results/scan_nfpfallback_*`, `scan_repack_dev44_t100.csv`, `scan_probe_calibration.csv`): xếp lại thứ tự tốt nhất bằng NFP ở cuối (79,32% so với 79,41% trên 44 file); chuyển sang NFP khi kernel 15 s không thêm bộ (13 đề tổng hợp +1,73 nhưng 100 file −0,28; 280 đề bằng nhau); thêm "cú đá" khi leo đồi đứng yên (chênh ±0,1); chọn NFP bằng một lượt thăm dò (lợi ~+0,06, đoán sai ở `dodecagons`).

**Dùng giờ thừa cho NFP (19/12, sau đời 5):**
- *Vấn đề:* đề ít loại mảnh có ít thứ tự để thử, kernel thử hết sau vài giây rồi pha gom dừng.
- *Cách làm:* `search_grouped` trả True khi dừng vì đã thử hết thứ tự. Khi đó, nếu đề dùng được NFP, `solve` chạy tiếp `search_grouped` với `Packer` đặt bằng NFP tới mốc 80%, từ số bộ kernel đã đạt. Kernel hết giờ hoặc một lượt quá chậm thì không chạy thêm. Khác phương án dự phòng 15 s đã bỏ, cách này không cắt giờ của kernel; phần giờ dùng thêm lấy từ bước xếp khối và lấp chỗ.
- *Kết quả so với đời 5, hạn 100 s* (`results/spare_*_t100.csv`), cột cuối là số đề chuyển sang NFP:

| Tập | Đời 5 → mới | Chênh (95% CI) | Tăng/bằng/giảm | Chuyển NFP |
|---|---|---|---|---|
| 13 đề tổng hợp | 64,10% → **65,77%** | +1,67 (+0,53…+3,04) | 6 / 7 / 0 | 10 |
| 14 đề lởm chởm | 67,87% → 68,49% | +0,63 (0,00…+1,80) | 2 / 12 / 0 | 1 |
| 9 đề rập dày 256 điểm | 79,62% → 79,62% | 0 | 0 / 9 / 0 | 0 |
| 100 đề mới | 80,02% → 79,93% | −0,10 (−0,29…0,00) | 0 / 99 / 1 | 12 |
| 44 file chỉnh | 79,41% → 79,26% | −0,15 (−0,39…0,00) | 0 / 42 / 2 | 3 |
| 100 file train | 78,69% → 78,72% | +0,03 (0,00…+0,09) | 1 / 99 / 0 | 8 |

- Trong 34 đề chuyển sang NFP: 8 tăng, 26 bằng, 0 giảm. Tăng: `long_diagonal` 26 → 34, `circles_small` 344 → 365, `stars` 39 → 43, `C_shapes` 83 → 86, `thin_strips` 80 → 82, `gon256_r100` 113 → 114, `moc_cau_120` 48 → 49, `set_000880` 25 → 26. 13 đề tổng hợp giờ không đề nào kém đời 4 (3 / 10 / 0).
- Bốn đề đổi 1 bộ mà không chuyển sang NFP (`T055`, `set_000439`, `set_000447` giảm, `blob40_30loai` tăng) là dao động giữa các lần chạy: chạy lại mỗi đề 4 lần, mã cũ cũng dao động 1 bộ ở cả bốn đề (`results/spare_repeat_old_t100.csv`, `spare_repeat_new_t100.csv`).
- *Không giúp:* 10 đề đối kháng của bộ 100 đề mới. 9 đề chuyển sang NFP, không đề nào thêm bộ.
- *Đo lại toàn bộ* (`results/final_*.csv`): 278/280 đề cho đúng số bộ cũ. Hạn 30 s: 100 file train 78,15%, 100 đề mới 79,60%.
- *300 đề ngẫu nhiên, hạn 6 s:* so với đời 5 là 28 / 237 / 35, vì bước NFP lấy giờ của bước lấp chỗ. Đo lại 63 đề bị lệch ở hạn 100 s: 17 / 40 / 6, nên giữ nguyên.
- *Sửa lỗi hết RAM (có từ đời 5):* `ScanPlacer.fill` cấp bộ đệm theo số bản sao, mà mảnh cỡ 0,2 mm trở xuống có cận trên hàng trăm triệu bộ. Chặn `_MAX_COPIES` = 100.000 mỗi lần gọi; đề lớn nhất trong các tập đo cần 7.500.

### 5.10 Phân công và lịch (đề xuất, nhóm tự chỉnh)

| Người | Việc |
|---|---|
| TV1 (thuật toán) | `geometry`, `collision` |
| TV2 (thuật toán) | `placer`, `module_tiling` |
| TV3 (thuật toán) | `gap_fill`, tìm kiếm cục bộ, tinh chỉnh `config` |
| TV4 | `verify`, `bench`, `render`, kiểm thử |
| TV5 | Thuyết minh (B1, B2, B4, B5, B6), mẫu khai báo AI, email hỏi BTC về Điều 9 |

| Ngày | Mốc |
|---|---|
| 14–15/12 | `io`, `geometry`, `verify` qua ví dụ đề; bản thử nghiệm kiểm chứng (5.9) và quyết định hướng nền; dàn ý thuyết minh |
| 16–17/12 | `placer` + `module_tiling` chạy hết 1000 file, 100% hợp lệ |
| 18/12 | `gap_fill`, tìm kiếm cục bộ, chỉnh tham số |
| 19/12 | Chạy `bench` lần cuối, lấy số liệu và hình cho B3; hoàn thiện thuyết minh |
| 20/12 | Rà soát, nộp form trước 23:59 |
| trước 26/12 | Công khai repo code |

### 5.11 Thuyết minh

- **B1**: tổng quan bài toán nesting / irregular strip packing (NFP, Bottom-Left Fill, metaheuristic, các công cụ mã nguồn mở như SVGnest/Deepnest). Mọi trích dẫn phải được kiểm tra nguồn thật.
- **B2**: điểm mới = (a) nhìn bài toán thành "tối đa số bộ", (b) xếp khối + nhân bản cài răng lược + lấp chỗ trống bằng trọn bộ, (c) lớp AI chọn cấu hình theo đặc trưng bộ rập. Chỉ khẳng định "mới" sau khi đối chiếu với B1.
- **B3**: số liệu từ `bench` và vài hình SVG.
- **B6**: 01 solver Python (CLI), 01 checker cục bộ, 01 bộ đo + công cụ trực quan hóa.

## 6. Để người làm tự quyết

- Cách sinh vị trí ứng viên và số lượng ứng viên mỗi lần đặt; có thể vector hóa việc tạo hình ứng viên (`shapely.transform` trên mảng tọa độ) nếu tạo hình là nút cổ chai.
- Có dùng NFP hay không cho riêng mảnh ít đỉnh hoặc đa giác đã đơn giản hóa (tính khi cần, không tính sẵn). pyclipper làm việc trên tọa độ nguyên nên phải nhân hệ số (ví dụ 1000) và làm tròn theo hướng an toàn.
- Giá trị δ và `quad_segs`.
- Tập góc cụ thể, lưới (h, k), thuật toán tìm kiếm cục bộ (simulated annealing, hoán đổi ngẫu nhiên, …), cách chia thời gian giữa bước 2 và 3.
- Đơn giản hóa đa giác nhiều đỉnh để kiểm tra va chạm nhanh hơn, **với điều kiện bản đơn giản hóa chứa trọn hình nới**.
- Cấu trúc repo, phiên bản Python (đề xuất ≥ 3.11), cách quản lý thư viện.
