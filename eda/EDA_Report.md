# Xếp bộ rập trên vải 6000 × 1500 mm

**IT Hackathon 2026 · Phân tích 1.000 file huấn luyện · 13.000 lượt thử**

Nên khởi tạo bằng cách **ghép các đường bao bổ sung nhau rồi xếp nhiều bộ cùng lúc**. Trên 1.000 file, phương án `pairs` đạt 72,32% diện tích sử dụng trung bình và xếp thêm 1.237 bộ tính gộp so với `fill_OBB`. Giữ thêm nghiệm xếp lẻ cho 6 trường hợp ghép kém hơn. Chọn kết quả tốt nhất trong cả 13 cấu hình cho từng file đạt 72,35%. Không cấu hình nào đạt cận diện tích ở bất kỳ file nào.

Ví dụ dưới đây cho thấy tác động của việc ghép. Trên `set_000196.json`, các hàng mảnh lớn khít hơn, đủ chỗ cho thêm 5 bộ. Mỗi màu biểu thị một loại mảnh, trục đo bằng mm. Ví dụ này được chọn vì mức tăng cao, không đại diện cho trung bình.

![Bố cục gốc và ghép cặp](figures/layouts.png)

**Cách đọc.** Trung bình benchmark cho mỗi file trọng số bằng nhau. Báo cáo dùng dấu phẩy thập phân và dấu chấm phân cách hàng nghìn. Biểu đồ và CSV dùng dấu chấm thập phân. Đơn vị là mm, mm², độ và ms trừ nơi có ghi khác. Chỉ làm tròn khi hiển thị. Xem [hướng dẫn chạy](README.md), [các giả thuyết](research_insights.md) và [dữ liệu gốc tại commit đã đo](https://github.com/miqua2308/ITHackathon/tree/74dc598ba24ae50e4b483cc6d452a932927db66c/train).

## Mục lục

1. [Kiểm toán và quy tắc chấm](#s1)
2. [Quy mô và hình học ở ba cấp](#s2)
3. [Góc trong và giản lược đường bao](#s3)
4. [Họ hình và rò rỉ dữ liệu](#s4)
5. [Lựa chọn góc xoay](#s5)
6. [Ghép cặp và tận dụng vùng lõm](#s6)
7. [Cận diện tích và chi phí tính toán](#s7)
8. [Benchmark trên toàn bộ dữ liệu](#s8)
9. [Trường hợp khó và hướng nghiên cứu](#s9)

<a id="s1"></a>

## 1　Kiểm toán và quy tắc chấm

Đã đọc [đề vòng loại ngày 02/12/2026](../02%20-%20Đề%20thi%20IT%20Hackathon%202026.docx). Xoay tùy ý trong [0°, 360°), tịnh tiến, giữ thứ tự và số đỉnh, cấm lật và biến dạng. Hai mảnh cách nhau ít nhất 1 mm, chạm mép vải được phép. Checker khớp phép cứng với ε = 10⁻⁶ mm. Theo mục chấm điểm cuối đề, nghiệm sai hoặc quá 120 s nhận WA = 9.000.000 mm². Có một đoạn trước đó đề cập trừ bộ vi phạm. Báo cáo dùng cách bảo thủ theo mục chấm điểm và yêu cầu của bài phân tích. Không nghiệm nào cần xử lý ngoại lệ này. Chênh WA dưới 0,01 mm² được xem là hòa, sau đó so thời gian.

| Nội dung | Giới hạn theo đề | Quan sát trên dữ liệu |
|---|---|---|
| Tên file và kích thước | L, W nguyên, đơn vị mm | Đủ set_000000.json đến set_000999.json, cùng 6000 × 1500, không có trường đơn vị riêng |
| Loại và bản sao | ≤30 loại, ≤40 bản sao | 6–16 loại, 9–40 bản. Đề mô tả train từ 8, thực đo nhỏ nhất 9 |
| Số đỉnh | 3–256 | 4–96, tổng 467.626 đỉnh |
| Tọa độ | Tối đa 6 số lẻ, CCW | Tối đa 3 số lẻ, toàn bộ CCW |
| Hình | Đa giác đơn không lỗ hoặc tròn thật | 11.593 đa giác, 0 hình tròn |
| Schema | L, W, pieces và id, quantity, vertices hoặc radius | 0 thiếu, null, sai kiểu, khóa trùng, ID trùng trong file hay quantity không nguyên dương |
| Hình học | Diện tích dương, biên đơn | 0 tự cắt, 0 diện tích bằng 0, 0 cạnh bằng 0, 0 đỉnh trùng |
| Bản sao dữ liệu | Kiểm tra bổ sung | 1.000 SHA-256 khác nhau, không trùng rigid giữa các dòng. ID lặp ở file khác là bình thường |

Đọc JSON với Decimal, nhân tọa độ với 1.000 để tính tích có hướng nguyên và hai lần diện tích theo công thức dây giày. So với diện tích GEOS ở từng mảnh, rồi cộng lại độc lập bằng cách lặp đúng quantity. Kiểm tra cả floor nguyên, floor số thực và bất đẳng thức UB × A_set ≤ 9.000.000 < (UB + 1) × A_set. Các kiểm tra đều qua.

**Dấu hiệu cần lưu ý.** Có 14.080 cạnh ngắn hơn 1 mm trên 4.762 loại. Cạnh ngắn nhất thuộc `set_000244.json / piece5`, dài 0,056143 mm. Có 257 loại chứa góc trong dưới 30° và 1.830 loại có đỉnh thẳng hàng. Đây là các ngưỡng chẩn đoán tự chọn. Xem toàn bộ [danh sách theo file và piece_id](data_quality_report.csv). Không loại bỏ mảnh chỉ vì cạnh ngắn hơn khe cắt.

<a id="s2"></a>

## 2　Quy mô và hình học ở ba cấp

Mỗi dòng của [bảng mảnh](piece_statistics.csv) là một loại trong một file. Cấp bản sao lặp dòng theo quantity để phản ánh công việc xếp một bộ. [Bảng bộ](dataset_statistics.csv) cộng diện tích, chu vi và số đỉnh theo trọng số. Bộ chưa có vị trí nên không có một hộp bao hoặc đường kính hình học duy nhất.

| Quantity   | Số loại   | Số bản sao   |
|------------|-----------|--------------|
| 1          | 3267      | 3267         |
| 2          | 4963      | 9926         |
| 3          | 1671      | 5013         |
| 4          | 1692      | 6768         |

### Theo loại mảnh

| Biến           | Min    | Q1        | Trung vị   | Q3         | P90        | P95        | P99        | Max        | TB         | SD         |
|----------------|--------|-----------|------------|------------|------------|------------|------------|------------|------------|------------|
| vertices       | 4,000  | 8,000     | 36,000     | 74,000     | 81,000     | 89,000     | 96,000     | 96,000     | 40,337     | 30,459     |
| area           | 96,360 | 1.522,517 | 7.925,339  | 33.917,216 | 53.102,294 | 61.293,652 | 74.699,917 | 95.040,774 | 18.417,439 | 21.183,007 |
| perimeter      | 39,274 | 178,228   | 515,809    | 923,245    | 1.124,185  | 1.203,796  | 1.313,083  | 1.462,746  | 561,379    | 389,274    |
| width          | 3,888  | 48,366    | 105,308    | 368,050    | 444,982    | 474,757    | 517,093    | 560,909    | 186,819    | 168,265    |
| height         | 9,850  | 37,200    | 115,540    | 170,877    | 218,806    | 311,487    | 413,333    | 518,331    | 118,895    | 91,345     |
| diameter       | 13,976 | 72,742    | 196,609    | 386,921    | 458,063    | 488,201    | 532,327    | 576,518    | 229,759    | 162,329    |
| aspect         | 1,000  | 1,627     | 2,416      | 3,431      | 9,877      | 20,125     | 23,142     | 28,119     | 3,993      | 5,078      |
| compactness    | 0,104  | 0,507     | 0,563      | 0,716      | 0,781      | 0,814      | 0,825      | 0,827      | 0,558      | 0,189      |
| rectangularity | 0,316  | 0,716     | 0,816      | 0,975      | 1,000      | 1,000      | 1,000      | 1,000      | 0,816      | 0,156      |
| solidity       | 0,417  | 0,897     | 0,935      | 1,000      | 1,000      | 1,000      | 1,000      | 1,000      | 0,929      | 0,109      |
| convexity      | 0,958  | 0,985     | 0,995      | 1,000      | 1,000      | 1,000      | 1,000      | 1,000      | 0,991      | 0,010      |

### Theo 24.974 bản sao trong một lượt lấy mỗi bộ

| Biến      | Min    | Q1        | Trung vị   | Q3         | P90        | P95        | P99        | Max        | TB         | SD         |
|-----------|--------|-----------|------------|------------|------------|------------|------------|------------|------------|------------|
| vertices  | 4,000  | 8,000     | 36,000     | 74,000     | 81,000     | 89,000     | 96,000     | 96,000     | 40,366     | 30,471     |
| area      | 96,360 | 1.543,308 | 7.987,012  | 34.451,291 | 53.039,428 | 61.409,172 | 74.439,579 | 95.040,774 | 18.526,113 | 21.216,659 |
| perimeter | 39,274 | 180,269   | 518,522    | 928,837    | 1.124,766  | 1.203,787  | 1.312,824  | 1.462,746  | 563,562    | 389,607    |
| width     | 3,888  | 48,326    | 105,780    | 369,472    | 445,016    | 474,814    | 517,881    | 560,909    | 187,884    | 168,611    |
| height    | 9,850  | 37,733    | 115,540    | 170,410    | 218,452    | 312,045    | 414,994    | 518,331    | 119,045    | 91,170     |
| diameter  | 13,976 | 73,265    | 197,367    | 387,745    | 458,063    | 488,302    | 532,483    | 576,518    | 230,692    | 162,466    |

### Theo 1.000 bộ

| Biến        | Min         | Q1          | Trung vị    | Q3          | P90         | P95         | P99           | Max           | TB          | SD          |
|-------------|-------------|-------------|-------------|-------------|-------------|-------------|---------------|---------------|-------------|-------------|
| types       | 6,000       | 9,000       | 12,000      | 14,000      | 16,000      | 16,000      | 16,000        | 16,000        | 11,593      | 3,060       |
| pieces      | 9,000       | 19,000      | 25,000      | 30,000      | 35,000      | 37,000      | 40,000        | 40,000        | 24,974      | 7,139       |
| vertices    | 307,000     | 751,000     | 968,500     | 1.232,000   | 1.475,000   | 1.604,200   | 1.855,250     | 2.501,000     | 1.008,103   | 339,190     |
| A_set       | 201.517,706 | 304.237,785 | 420.050,404 | 569.098,995 | 745.360,291 | 861.999,585 | 1.094.815,293 | 1.350.210,057 | 462.671,134 | 201.282,942 |
| UB          | 6,000       | 15,000      | 21,000      | 29,000      | 36,000      | 40,000      | 43,000        | 44,000        | 22,508      | 9,121       |
| pieces_UB   | 180,000     | 380,000     | 483,000     | 645,250     | 832,400     | 950,000     | 1.160,000     | 1.428,000     | 531,278     | 211,175     |
| vertices_UB | 9.443,000   | 15.780,000  | 19.595,500  | 24.259,500  | 28.952,700  | 31.930,350  | 38.389,640    | 45.560,000    | 20.540,475  | 6.220,703   |
| WA_UB       | 183,804     | 101.732,848 | 199.619,082 | 320.832,744 | 472.298,874 | 566.961,912 | 833.392,238   | 1.254.637,772 | 233.777,269 | 176.462,092 |

[Thống kê đầy đủ](summary.csv) bao gồm diện tích AABB, OBB, bao lồi, số cạnh bằng số đỉnh và các phân vị khác. SD là độ lệch chuẩn mẫu. Đường kính là khoảng cách lớn nhất giữa hai đỉnh bao lồi. Width và height theo trục đầu vào. Aspect = cạnh dài / cạnh ngắn của OBB. Compactness = 4πA/P², rectangularity = A/OBB, solidity = A/diện tích bao lồi, convexity = chu vi bao lồi/P. Độ lõm tương đối bằng 1 − solidity.

![Phân bố số mảnh, diện tích bộ, cận trên và ECDF](figures/population.png)

![Hình học theo diện tích và tương quan](figures/correlation.png)

**Hàm ý.** Spearman giữa diện tích và số đỉnh là 0,807, giữa số đỉnh và độ lõm là 0,871. Các mảnh chiếm nhiều diện tích thường cũng tốn chi phí hình học. Quantity và diện tích có ρ = 0,014. Vì vậy cần tính riêng tỷ trọng `share = qA/A_set` khi ưu tiên loại. So sánh [hệ số theo loại](spearman_type.csv), [theo bản sao](spearman_copy.csv) và [cấp bộ](spearman_set.csv). Các ma trận Pearson tương ứng có cùng hậu tố.

<a id="s3"></a>

## 3　Góc trong và giản lược đường bao

Có 3.261 loại lồi kể cả trường hợp thẳng hàng và 8.332 loại lõm. Các loại lõm chiếm 96,78% diện tích khi nhân quantity. Trên 467.626 đỉnh, có 263.888 đỉnh phản xạ với góc trong lớn hơn 180°. Góc nhỏ nhất 21,412°, trung vị 180,123°, P99 191,701° và lớn nhất 314,725°. Phân loại theo dấu tích có hướng chính xác, nên ngay cả vết lõm rất cạn vẫn được tính.

Độ sâu ở đây là khoảng cách lớn nhất từ các đỉnh gốc tới biên bao lồi, một đại lượng đại diện cho hõm. Giá trị cao không bảo đảm miệng hõm đủ rộng. Mức sâu lớn nhất ở `set_000500.json / piece7`.

| Biến           | Min   | Q1    | Trung vị   | Q3     | P90    | P95    | P99    | Max    | TB     | SD     |
|----------------|-------|-------|------------|--------|--------|--------|--------|--------|--------|--------|
| reflex         | 0,000 | 0,000 | 12,000     | 46,000 | 55,000 | 59,000 | 63,000 | 67,000 | 22,763 | 23,133 |
| depth          | 0,000 | 0,000 | 10,110     | 18,384 | 25,485 | 27,954 | 32,011 | 43,348 | 10,030 | 10,547 |
| collinear      | 0,000 | 0,000 | 0,000      | 0,000  | 1,000  | 2,000  | 8,000  | 8,000  | 0,390  | 1,180  |
| vertices_exact | 4,000 | 5,000 | 36,000     | 74,000 | 81,000 | 89,000 | 96,000 | 96,000 | 39,947 | 30,704 |
| min_edge       | 0,056 | 0,642 | 1,604      | 5,930  | 18,476 | 23,187 | 35,335 | 48,898 | 5,498  | 8,351  |

Chỉ bỏ đỉnh khi hai cạnh kề cùng hướng và thẳng hàng trên lưới nguyên. GEOS xác nhận đường bao trước và sau bằng nhau trên lưới này. Tổng giảm từ 467.626 xuống 463.106 (0,97%). Theo bản sao giảm từ 1.008.103 xuống 998.375. Chỉ dùng để tìm vị trí, khi xuất vẫn xoay và dời toàn bộ đỉnh ban đầu.

| Ngưỡng mm   | Đỉnh còn   | Giảm   | H TB    | H P95   | H max   | Sai số A TB   | Sai số A max   |
|-------------|------------|--------|---------|---------|---------|---------------|----------------|
| 0,0         | 463106     | 0,97%  | 0,00000 | 0,00000 | 0,00000 | 0,0000%       | 0,0000%        |
| 0,05        | 346375     | 25,93% | 0,02986 | 0,04957 | 0,08980 | 0,0089%       | 0,1458%        |
| 0,1         | 284812     | 39,09% | 0,06375 | 0,09960 | 0,14979 | 0,0256%       | 1,2754%        |
| 0,25        | 199686     | 57,30% | 0,15684 | 0,24899 | 0,40967 | 0,0784%       | 1,2757%        |
| 0,5         | 158763     | 66,05% | 0,30849 | 0,49729 | 0,75278 | 0,1797%       | 1,6389%        |
| 1,0         | 122758     | 73,75% | 0,61451 | 0,99735 | 1,68276 | 0,4319%       | 4,5873%        |
| 2,0         | 96432      | 79,38% | 1,12716 | 1,98727 | 2,99601 | 0,7247%       | 7,2419%        |

H là Hausdorff đối xứng **rời rạc** của hai biên, GEOS densify = 0,25, chia mỗi cạnh thành bốn đoạn để đánh giá. Đây là phép đo hữu hạn có thể thấp hơn Hausdorff liên tục. Sai số A dùng |A mới − A gốc| / A gốc. Hàng 0 dùng kiểm tra nguyên, các hàng dương dùng Douglas–Peucker bảo toàn topology từ bản gốc. [Kết quả từng ngưỡng](simplification.csv) có cả chênh lệch diện tích có dấu.

![Phân bố đỉnh, góc và mức giảm theo sai số](figures/geometry.png)

**Hàm ý.** Ở 0,5 mm, `set_000238.json / piece2` lệch biên tới 0,753 mm dù sai lệch diện tích chỉ khoảng 0,051%. Nếu hai biên cùng sai về phía khe thì nguy cơ vi phạm cao. Chỉ nên dùng hình giản lược gần đúng để sinh ứng viên.

<a id="s4"></a>

## 4　Họ hình và rò rỉ dữ liệu

Sau khi bỏ đỉnh thẳng hàng chính xác, biểu diễn mỗi cạnh bằng bộ ba bình phương chiều dài, tích vô hướng và tích có hướng với cạnh kế. Chuẩn hóa điểm bắt đầu bằng dịch vòng nhỏ nhất theo thứ tự từ điển. Chữ ký rigid bất biến theo tịnh tiến và xoay. Chia chuỗi nguyên cho ước chung lớn nhất để bỏ tỷ lệ đồng nhất. Đảo thứ tự và phản xạ một trục để tìm ảnh gương, chỉ phục vụ nhận diện. Đếm số lần chuỗi tự trùng sau dịch vòng để xác định bậc đối xứng.

- Có 11.593 chữ ký rigid và 11.593 chữ ký đồng dạng khác nhau. Không có cặp khác dòng trùng chính xác ngay cả khi cho phép gương và tỷ lệ. Bản sao theo quantity vẫn dùng cùng hình.
- 1.230 loại tự đối xứng gương. 1.324 loại có chu kỳ 180°, nên θ và θ + 180° là cùng hướng hình học sau tịnh tiến. 10.269 loại còn lại có chu kỳ 360°. Đối xứng hình không cho phép đổi thứ tự đỉnh nộp.
- K-means với 12 cụm, 10 lần khởi tạo, seed 2026 trên 12 biên độ Fourier của bán kính từ trọng tâm lấy đều theo chu vi tại 128 điểm, chuẩn hóa theo hệ số DC, cộng aspect, solidity, compactness và rectangularity. Chuẩn hóa z-score từng cột. Số cụm được chọn để khảo sát, không ước lượng số mẫu gốc của nhà tạo dữ liệu.

![Mỗi cụm một đại diện gần trung bình Fourier, tỷ lệ vẽ riêng](figures/families.png)

| Cụm   | Loại   | File   | Diện tích TV   | Đỉnh TV   | Aspect TV   | Solidity TV   |
|-------|--------|--------|----------------|-----------|-------------|---------------|
| 0     | 1365   | 734    | 11.530,0       | 48,0      | 2,44        | 0,928         |
| 1     | 716    | 520    | 463,3          | 4,0       | 1,63        | 1,000         |
| 2     | 1628   | 808    | 35.936,8       | 81,0      | 3,01        | 0,917         |
| 3     | 744    | 530    | 4.804,7        | 4,0       | 21,61       | 1,000         |
| 4     | 381    | 312    | 6.026,5        | 89,0      | 5,46        | 0,417         |
| 5     | 1002   | 648    | 16.499,3       | 42,0      | 1,73        | 0,904         |
| 6     | 268    | 238    | 2.069,3        | 10,0      | 4,01        | 0,988         |
| 7     | 1476   | 771    | 6.107,5        | 33,0      | 1,08        | 0,987         |
| 8     | 1357   | 742    | 1.901,5        | 40,0      | 3,45        | 0,971         |
| 9     | 1237   | 734    | 53.526,2       | 74,0      | 2,26        | 0,877         |
| 10    | 475    | 384    | 9.168,8        | 8,0       | 10,54       | 1,000         |
| 11    | 944    | 626    | 625,3          | 4,0       | 1,16        | 1,000         |

TV là trung vị. Cụm 4 gồm các dải cong, solidity trung vị khoảng 0,417. Cụm 3 dài và hẹp với aspect trung vị trên 21. Một cụm có thể hỗ trợ xếp hạng bạn ghép hoặc chọn góc dù không dùng chung NFP.

### Thí nghiệm rò rỉ theo họ

Chia ngẫu nhiên 800 file train và 200 validation, seed 2026. Cả 2.341 loại validation thuộc cụm đã xuất hiện ở train. Với từng loại, lấy 8 láng giềng train gần nhất trong không gian đặc trưng có cùng số đỉnh gốc. Khớp tâm trung bình đỉnh, dịch vòng bằng tương quan FFT, xoay và chọn tỷ lệ theo bình phương tối thiểu. Xếp hạng theo sai lệch đỉnh lớn nhất chia đường kính đích. Kiểm tra gương riêng. Đây là phép chẩn đoán, đặc trưng chuẩn hóa và cụm được khớp toàn tập, không dùng để báo độ chính xác mô hình.

Có **2.246/2.341** loại có ứng viên không lật sai khác dưới 0,1% đường kính. Trung vị tương đối 0,01010%, trung vị sai lệch tuyệt đối sau co giãn 0,01542 mm. Ví dụ `set_000507.json / piece1` gần `set_000299.json / piece3` khi nhân kích thước mẫu thứ hai khoảng 0,862095. Nếu chỉ xoay và dời, độ lệch lớn nhất vẫn là 4,159 mm. Trong file, 100 trên 2.703 dòng neo có ứng viên gương dưới ngưỡng trên khi xét j > i cùng số đỉnh. Đây không phải số cặp gương chính xác.

**Hàm ý.** Chia ngẫu nhiên dễ đánh giá quá cao khả năng khái quát sang kiểu rập mới. Giữ riêng họ của mảnh chiếm diện tích lớn, kiểm tra chéo khoảng cách tới train và huấn luyện bộ chuẩn hóa chỉ trên train khi đánh giá mô hình thật. Xem [nhãn và chữ ký](shape_clusters.csv) cùng [các cặp gần nhất được giữ](shape_neighbors.csv).

<a id="s5"></a>

## 5　Lựa chọn góc xoay

Tính độ trải theo x, y của các điểm bao lồi sau quay. Với lưới, chỉ cần quét nửa vòng cho mục tiêu diện tích hộp vì hai góc cách 180° cho cùng hộp. Cột edge đưa cạnh dài nhất song song x. OBB là nghiệm liên tục của bài toán hộp chữ nhật diện tích nhỏ nhất, đưa trục dài nằm ngang. Sai lệch = diện tích hộp chọn / OBB − 1. Mỗi giá trị trung bình cho các loại trọng số bằng nhau.

| Góc     | X TB   | Y TB   | Dài TB   | Ngắn TB   | Diện tích TB   | Vượt TB   | Vượt P95   |
|---------|--------|--------|----------|-----------|----------------|-----------|------------|
| 0       | 186,82 | 118,89 | 219,07   | 86,64     | 26467,44       | 9,10%     | 94,78%     |
| 90      | 118,89 | 186,82 | 219,07   | 86,64     | 26467,44       | 9,10%     | 94,78%     |
| 180     | 186,82 | 118,89 | 219,07   | 86,64     | 26467,44       | 9,10%     | 94,78%     |
| 270     | 118,89 | 186,82 | 219,07   | 86,64     | 26467,44       | 9,10%     | 94,78%     |
| edge    | 182,29 | 124,35 | 218,38   | 88,26     | 27140,61       | 6,15%     | 23,61%     |
| grid90  | 181,74 | 123,97 | 219,07   | 86,64     | 26467,44       | 9,10%     | 94,78%     |
| grid15  | 181,25 | 123,03 | 218,85   | 85,44     | 26305,16       | 2,19%     | 6,81%      |
| grid5   | 165,89 | 137,14 | 219,02   | 84,01     | 25825,80       | 1,12%     | 3,97%      |
| grid1   | 146,07 | 156,49 | 219,26   | 83,31     | 25649,63       | 0,15%     | 0,66%      |
| grid0.5 | 146,56 | 155,98 | 219,35   | 83,19     | 25626,93       | 0,08%     | 0,33%      |
| OBB     | 219,41 | 83,11  | 219,41   | 83,11     | 25606,85       | 0,00%     | 0,00%      |

![ECDF phần diện tích vượt OBB và ảnh hưởng khe](figures/angles_gap.png)

**Hàm ý.** Lưới 1° xuống 0,5° tăng từ 360 lên 720 hướng toàn vòng, giảm phần vượt trung bình chỉ khoảng 0,068 điểm phần trăm. Tốt hơn hết hãy thử OBB, vuông góc và góc tiếp xúc trước, rồi tinh chỉnh. Bốn hướng vuông góc bằng diện tích không nói lên sự tương đương khi luồn mảnh lõm. [Bảng góc](rotations.csv) không phải thí nghiệm packing với toàn bộ lưới.

<a id="s6"></a>

## 6　Ghép cặp và tận dụng vùng lõm

Duyệt Σ T(T+1)/2 = 77.671 cặp không thứ tự trong file, gồm tự ghép. Trong đó 3.267 cặp cần hai bộ do quantity = 1. Đặt OBB của hai mảnh nằm ngang, mảnh diện tích lớn hơn làm neo. Thử mảnh thứ hai ở hướng đã chuẩn hóa và thêm 180°, mỗi hướng tối đa 13 độ lệch quanh tâm trải từ −½ đến +½ chiều dài lớn hơn, làm tròn độ dời ngang về bội 2 mm. Trong mỗi dải dọc 2 mm, tính cực trị cạnh cắt dải có bù khe ngang, rồi nâng mảnh trên để cách theo chiều dọc 1,00001 mm tại các dải chung. So cả phương án đặt hai hộp cạnh nhau hoặc chồng tầng. Giữ hộp ngoài nhỏ nhất và đo lại khe bằng GEOS trên biên gốc.

| Phép đo trên cấu hình giữ lại | Kết quả |
|---|---:|
| Mật độ hộp thường → ghép tối ưu trong tập thử | 70,06% → 72,83% |
| Mật độ nếu chỉ cho góc cơ sở hoặc chỉ thêm 180°, có dự phòng hộp | 72,12% và 72,49% |
| Cặp cải thiện khi cho thêm 180° so với cơ sở, chênh > 10⁻⁹ | 16.176 |
| Cặp cải thiện khi cho so le so với căn tâm và hộp, chênh > 10⁻⁹ | 22.097 |
| Mật độ > 90% / giảm diện tích hộp ngoài > 10% | 8.670 / 12.462 |
| Hai bao lồi giao trên 1 mm² nhưng hai mảnh vẫn cách nhau đủ | 32.913 |
| Trên 99,999% diện tích mảnh nhỏ nằm trong bao lồi mảnh lớn | 1.307 |
| Khe nhỏ nhất đo lại | 1,000010 mm |

![Các cặp thực tế với góc và độ dời trong CSV](figures/pairs.png)

**Hàm ý.** Ví dụ đầu cho mức giảm hộp lớn nhưng mật độ sau ghép vẫn dưới 47%. Ở ví dụ thứ ba, mảnh cam nằm trong vùng trống của bao lồi xanh. Giao bao lồi là chỉ báo tận dụng hõm, không chứng minh khóa cơ học. [Bảng cặp](pairwise_compatibility.csv) lưu cả góc và dịch chuyển. Tìm kiếm chỉ thử một thứ tự trên dưới, hai hướng tương đối và dải hữu hạn, nên có thể bỏ lỡ cấu hình tốt hơn.

<a id="s7"></a>

## 7　Cận diện tích và chi phí tính toán

Diện tích bộ A_set = Σ qᵢAᵢ. UB = floor(9.000.000/A_set). WA_UB = 9.000.000 − UB × A_set là cận dưới lãng phí. Thêm một bộ giảm WA đúng A_set. Tổng số mảnh và đỉnh tại UB lần lượt là UB × Σ qᵢ và UB × Σ qᵢvᵢ. Trên 1.000 file, tổng UB là 22.508 bộ. Phương án tốt nhất từng file còn cách cận 5.697 bộ. Chưa biết bao nhiêu bộ trong phần chênh này có thể xếp được.

Mục tiêu đạt **ít nhất** u được tính bằng ceil(u × 9.000.000/A_set). Cột vượt UB là số file bất khả thi ngay theo diện tích. Các cột cuối đếm file có nghiệm đã kiểm tra.

| Mục tiêu   | Số bộ trung vị   | Min–max   | Vượt UB   | pairs đạt   | Có cấu hình đạt   |
|------------|------------------|-----------|-----------|-------------|-------------------|
| 60%        | 13               | 4–27      | 0         | 993         | 993               |
| 65%        | 14               | 5–30      | 0         | 952         | 956               |
| 70%        | 15               | 5–32      | 0         | 689         | 691               |
| 75%        | 17               | 5–34      | 0         | 285         | 285               |
| 80%        | 18               | 6–36      | 0         | 46          | 46                |
| 85%        | 19               | 6–38      | 0         | 0           | 0                 |
| 90%        | 20               | 6–41      | 5         | 0           | 0                 |

### Khe một milimét

Nới từng mảnh ra 0,5 mm bằng buffer bo tròn 32 đoạn mỗi góc phần tư, so diện tích tăng với diện tích gốc. Ước lượng bậc nhất là 0,5P/A. Ở cấp bộ, trung bình tỷ lệ nới đo được 1,61%, xấp xỉ tuyến tính 1,61%. Theo tứ phân vị diện tích mảnh từ nhỏ đến lớn, tỷ lệ nới trung bình là 10,06%, 5,13%, 1,98%, 1,10%. Biên vải không cần khe nên lượng nới không phải diện tích lãng phí bắt buộc. Mảnh nhỏ vẫn hữu ích nếu lấp được hốc khó dùng.

### Tải va chạm và bộ nhớ

Ở UB, N bản sao tạo N(N−1)/2 cặp, trung vị 116.403, cao nhất 1.018.878. Nếu mỗi cặp đều so mọi cạnh thì số phép thử là ((Σv)² − Σv²)/2 trên các bản sao, trung vị 191.495.067. Đây là tải giả định khi không lọc. Trong nghiệm pairs, chỉ 102.506/92.327.571 cặp bản sao cần gọi khoảng cách vector sau lọc, khoảng 0,111%.

Với T loại, K góc đều, ma trận có thứ tự kể cả tự ghép có T²K² khóa tuyệt đối. Đổi về hệ quy chiếu mảnh neo còn T²K khóa tương đối. Cột đối xứng giảm tiếp theo chu kỳ của mảnh di động. Cột công dùng K(Σv chính xác theo loại)² làm chỉ số tích cạnh. Bộ nhớ giả định mỗi NFP tương đối có 128 điểm double x,y, chưa kể chỉ mục, lỗ và overhead. Các giá trị dưới đây là trung vị mỗi file và **không phải** phép đo thời gian hoặc RAM dựng NFP.

| K   | Khóa tuyệt đối   | Tương đối   | Đối xứng   | Chỉ số công   | MiB tương đối   |
|-----|------------------|-------------|------------|---------------|-----------------|
| 4   | 2.304            | 576         | 528        | 819.026       | 1,125           |
| 24  | 82.944           | 3.456       | 3.168      | 4.914.156     | 6,750           |
| 72  | 746.496          | 10.368      | 9.504      | 14.742.468    | 20,250          |
| 360 | 18.662.400       | 51.840      | 47.520     | 73.712.340    | 101,250         |
| 720 | 74.649.600       | 103.680     | 95.040     | 147.424.680   | 202,500         |

**Hàm ý.** Lưu theo loại và góc tương đối, thêm khóa khe và quy ước điểm neo. Số bản sao tác động đến số lần truy vấn nhưng không làm tăng số hình khác nhau trong cùng file. Với lưới dày nên dựng theo nhu cầu, theo dõi tỷ lệ trúng và giới hạn RAM.

<a id="s8"></a>

## 8　Benchmark trên toàn bộ dữ liệu

Mỗi cấu hình chạy đủ 1.000 file, cùng seed gốc 2026, cùng máy và checker. Thời gian đo sau làm nóng, gồm đọc, giải và kiểm, loại trừ ghi JSON và khởi động. Mỗi lượt đo một lần. Đỉnh working set chung 169,55 MiB tính cả JIT và môi trường. [Nhật ký](benchmark_results.csv) lưu đỉnh tích lũy khi kết thúc từng lượt, không tách RAM riêng từng thuật toán. Giới hạn 120 giây được kiểm sau mỗi lượt. Đây là benchmark nội bộ trên CPU, không phải thời gian chấm chính thức.

| Phương án   | n TB   | Dùng TB   | WA TB     | Giải TB   | Kiểm TB   | P95 tổng   | Max tổng   | Hợp lệ   |
|-------------|--------|-----------|-----------|-----------|-----------|------------|------------|----------|
| pairs       | 16,804 | 72,32%    | 2.490.984 | 5,93      | 5,93      | 17,88      | 67,13      | 1000     |
| fill_OBB    | 15,567 | 66,98%    | 2.972.090 | 3,61      | 3,71      | 11,76      | 24,83      | 1000     |
| fill        | 15,079 | 64,87%    | 3.161.987 | 4,10      | 3,65      | 12,79      | 24,40      | 1000     |
| mixed       | 14,970 | 64,38%    | 3.205.796 | 3,98      | 3,65      | 12,69      | 27,80      | 1000     |
| BL_OBB      | 14,060 | 60,64%    | 3.542.848 | 3,25      | 3,64      | 11,09      | 56,07      | 1000     |
| BL_exact    | 13,863 | 59,80%    | 3.617.751 | 3,91      | 3,55      | 11,71      | 34,53      | 1000     |
| BL_union    | 13,863 | 59,80%    | 3.617.751 | 3,29      | 3,60      | 10,47      | 52,02      | 1000     |
| BL_area     | 13,649 | 58,91%    | 3.697.921 | 2,33      | 3,57      | 8,79       | 57,81      | 1000     |
| BL_length   | 13,537 | 58,37%    | 3.746.988 | 2,41      | 3,57      | 9,41       | 64,22      | 1000     |
| BL_fixed    | 13,065 | 56,28%    | 3.934.977 | 2,10      | 3,42      | 8,39       | 55,70      | 1000     |
| tile3       | 10,116 | 44,76%    | 4.971.839 | 3,06      | 2,98      | 9,29       | 49,71      | 1000     |
| tile2       | 9,730  | 42,98%    | 5.132.192 | 2,99      | 2,91      | 8,65       | 79,60      | 1000     |
| tile1       | 8,708  | 38,50%    | 5.535.361 | 2,98      | 2,73      | 8,46       | 26,94      | 1000     |

### Định nghĩa baseline

- **BL** dùng đường chân trời, thử tại các điểm bắt đầu đoạn ngang, ưu tiên y thấp nhất rồi x trái nhất. Không tìm mọi đáy trong hốc. BL_fixed dùng AABB gốc, BL_area thêm hướng vuông góc, BL_length đổi thứ tự diện tích giảm dần sang cạnh dài AABB giảm dần. BL_OBB dùng hai hướng của OBB. BL_union kết hợp cả hai họ hướng. BL_exact chỉ bỏ đỉnh thẳng hàng khi tính độ trải cho BL_union.
- **mixed** bắt đầu từ UB rồi giảm n đến khi xếp đủ. Xếp theo diện tích trên toàn n bộ, các bản của cùng loại đi cùng nhau. **fill** thêm danh sách hốc chữ nhật bên dưới đường chân trời, khi có thể thì lấp trước và chia phần thừa. **fill_OBB** chỉ lấy hai hướng OBB. Các phương án BL tuần tự hoàn thành từng bộ rồi mới sang bộ sau.
- **pairs** dựng lại ghép từ chính input bằng cùng nguyên tắc dải với phân tích cặp. Lần lượt lấy tối đa số cặp còn khả dụng theo diện tích tiết kiệm so với tổng hai OBB, chỉ nhận tiết kiệm dương. Xếp các cụm và mảnh lẻ theo diện tích vật liệu giảm dần với hai hướng hộp và lấp hốc. Quy ước chọn chiều dài OBB trong solver có thể lệch 180° so với bảng cặp. Không tra bố cục hay nhận diện tên test.
- **tile1–3** xếp một mô-đun chứa 1, 2 hoặc 3 bộ bằng skyline ở ba chiều dài thử 1.500, 3.000 và 6.000 mm. Cắt sát hộp ngoài rồi lặp lưới có khe, giữ n tốt nhất. Không xoay xen kẽ cả mô-đun hoặc tối ưu mạng tinh thể.
- **Checker** đếm từng set_id, xác nhận thứ tự và phép cứng qua khớp số phức, kiểm biên, dùng STRtree và khoảng cách đa giác trên bản khớp. Dựng lại toàn bộ 4.086.520 lượt đặt với [mã kiểm thứ hai](verify.py), khớp băm rồi kiểm phép quay từ đỉnh neo, biên và dwithin. Không có hình tròn để kiểm nghiệm thuật toán cho đường tròn thật.

![So sánh phân bố và số bộ tăng giảm](figures/results.png)

### Đối chiếu ghép cặp trên cùng file

| A         | B        | A thắng   | Hòa   | A thua   | Δ n TB   | Δ điểm %   |
|-----------|----------|-----------|-------|----------|----------|------------|
| BL_area   | BL_fixed | 491       | 455   | 54       | +0,584   | +2,634     |
| BL_length | BL_area  | 64        | 761   | 175      | -0,112   | -0,545     |
| BL_OBB    | BL_area  | 381       | 589   | 30       | +0,411   | +1,723     |
| BL_union  | BL_OBB   | 57        | 697   | 246      | -0,197   | -0,832     |
| BL_exact  | BL_union | 0         | 1000  | 0        | +0,000   | +0,000     |
| mixed     | BL_union | 791       | 208   | 1        | +1,107   | +4,577     |
| fill      | mixed    | 109       | 891   | 0        | +0,109   | +0,487     |
| fill_OBB  | fill     | 437       | 562   | 1        | +0,488   | +2,110     |
| pairs     | fill_OBB | 778       | 216   | 6        | +1,237   | +5,346     |
| tile3     | tile1    | 569       | 227   | 204      | +1,408   | +6,261     |

**Hàm ý.** Tăng số góc có thể làm lựa chọn tham lam sớm kém đi. Xếp lẫn nhiều bộ có lợi hơn hoàn tất tuần tự trong thí nghiệm này. BL_exact không đổi n trên cả 1.000 file và tốn thêm thời gian tiền xử lý. Chi phí giảm đỉnh cho NFP chưa được đo. Ghép cặp thua fill_OBB trên set_000255.json, set_000365.json, set_000465.json, set_000576.json, set_000604.json, set_000828.json. Không suy rộng kết quả tile sang mọi phương pháp xếp tuần hoàn.

<a id="s9"></a>

## 9　Trường hợp khó và hướng nghiên cứu

Phân nhóm theo thứ tự ưu tiên để mỗi file có đúng một nhãn. Complex lấy 10% tải đỉnh tại UB cao nhất, voids lấy phần còn lại có tỷ lệ lấp OBB thuộc 10% thấp nhất, dominant lấy tiếp nhóm tỷ trọng loại lớn nhất thuộc 10% cao nhất. Regular là phần còn lại. Đây là nhóm phục vụ kiểm thử. Tải cao và mật độ thấp là hai vấn đề riêng.

| Nhóm     | File   | Dùng TB tốt nhất   | Dùng thấp nhất   | Giải pairs TB (ms)   |
|----------|--------|--------------------|------------------|----------------------|
| complex  | 100    | 72,95%             | 65,55%           | 7,49                 |
| dominant | 81     | 74,08%             | 64,49%           | 4,87                 |
| regular  | 749    | 72,39%             | 54,38%           | 5,88                 |
| voids    | 70     | 69,10%             | 58,41%           | 5,42                 |

| Áp lực       | File            | Giá trị     | UB   | n pairs   | Dùng tốt nhất   |
|--------------|-----------------|-------------|------|-----------|-----------------|
| Số đỉnh      | set_000547.json | 45.560,0000 | 34   | 24        | 69,72%          |
| Số bản       | set_000749.json | 1.428,0000  | 42   | 33        | 77,29%          |
| Tỷ lệ nới    | set_000823.json | 0,0288      | 40   | 29        | 71,30%          |
| Tỷ trọng lớn | set_000600.json | 0,8678      | 37   | 29        | 78,17%          |
| Lấp OBB thấp | set_000768.json | 0,6162      | 19   | 12        | 62,25%          |
| Đường kính   | set_000828.json | 576,5180    | 13   | 9         | 71,85%          |

Trong [danh sách stress-test](stress_tests.csv), `set_000659.json` chỉ đạt 54,38% dù tỷ lệ nới do khe thấp nhất tập. Mỗi bộ chiếm 13,60% tấm vải. Riêng piece14 và piece7 đã chiếm hơn 43% diện tích một bộ. Nên thử thay cách ghép các loại lớn và tìm cách hoàn tất thêm một bộ trước khi tinh chỉnh mảnh nhỏ.

**Đề xuất.** Khởi tạo hai nghiệm pairs và fill_OBB rồi giữ nghiệm hợp lệ tốt hơn. Dành ngân sách tiếp theo cho tháo cụm, đổi bạn ghép và tìm n + 1. Xem [bảy quyết định thiết kế và sáu ablation](research_insights.md) để đối chiếu PoT, GFPack++, Huawei 2026 và Santa 2025. Chưa huấn luyện mô hình, dựng NFP thực, chạy SA hoặc GPU relaxation. Những hướng này cần thí nghiệm riêng để xác định lợi ích trong 120 giây. Không có kết luận tối ưu toàn cục.
