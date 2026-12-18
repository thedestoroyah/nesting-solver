# Hướng nghiên cứu cho bài toán xếp bộ rập

## Bảy quyết định thiết kế

Các số liệu dưới đây lấy từ [benchmark](benchmark_results.csv), [thống kê cấp bộ](dataset_statistics.csv), [phân tích cặp](pairwise_compatibility.csv) và [đối chiếu hình dạng](shape_neighbors.csv). Kết quả chỉ mô tả 1.000 file huấn luyện. Những đề xuất về mô hình, NFP và phân bổ thời gian chưa được benchmark.

1. **Khai thác phần trống trong hộp bao.** Có 8.332 loại lõm. Tỷ lệ diện tích bộ trên tổng diện tích OBB có trọng số trung bình 72,18%. Ghép hai đường bao trước khi đóng hộp giúp baseline đạt 72,32% trên vải so với 66,98% của fill_OBB. Hai tỷ lệ 72,18% và 72,32% dùng mẫu số khác nhau. Một hộp cặp có thể nhỏ hơn tổng hai OBB.
2. **Đo chi phí kiểm tra trước khi tăng số bước tìm kiếm.** Trong pairs, tìm nghiệm và kiểm tra cùng chiếm khoảng 5,93 ms mỗi file trên máy đo. Lọc AABB đưa 92.327.571 cặp bản sao xuống 102.506 lần đo khoảng cách chính xác. Nên duy trì chỉ mục không gian và chỉ cập nhật vùng vừa thay đổi, sau đó kiểm toàn cục trước khi lưu. Chưa đo thời gian dựng NFP.
3. **Giảm kích thước bài toán đúng chỗ.** Chỉ bỏ chính xác 4.520/467.626 đỉnh. Ngưỡng 0,25 mm còn 199.686 đỉnh nhưng Hausdorff rời rạc lớn nhất tới 0,410 mm. Dùng đường giản lược để đề xuất nước đi, tránh loại ứng viên hoặc nhận nghiệm chỉ dựa trên nó. Với 12 loại và lưới 5°, 746.496 khóa góc tuyệt đối có thể biểu diễn bằng 10.368 khóa tương đối. Đối xứng 180° ở 1.324 loại giúp giảm tiếp khoảng 5,76% trên toàn tập nếu chỉ chuẩn hóa mảnh thứ hai.
4. **Tái sử dụng tri thức về hình dạng.** 2.246/2.341 loại validation có ứng viên cùng số đỉnh ở train với sai số đỉnh lớn nhất dưới 0,1% đường kính sau co giãn. Có thể dùng embedding để truy hồi thứ tự, góc và bạn ghép, rồi tính lại va chạm. Không có trùng rigid giữa các dòng. NFP gắn với kích thước thật, chiều, điểm neo, góc tương đối và khe tuyệt đối. Ngay cả khi hai đường bao đồng dạng, thay tỷ lệ riêng phá vỡ cấu hình tiếp xúc, và khuếch đại đồng thời cũng đổi khe.
5. **Tối ưu nhiều bộ bằng cụm nhỏ có thể tháo.** Ghép theo phần diện tích hộp tiết kiệm, xếp cụm lớn trước rồi dùng mảnh lẻ lấp chỗ trống. Khi một loại còn thiếu ngăn hoàn thành bộ, tháo cụm có lợi ích nhỏ nhất để thử vị trí mới. Giữ cả phương án xếp lẻ vì hiệu ứng ghép âm ở 6 file. Ô lặp theo nguyên 1–3 bộ chỉ đạt trung bình 38,50–44,76% trong thí nghiệm này. Hãy thử ô lặp theo cặp với vùng biên tự do.
6. **Dùng AI để xếp hạng nước đi.** Mỗi file có 6–16 loại và có thể cần đến 1.428 bản sao tại cận diện tích. Tính embedding theo loại một lần, thêm lượng còn thiếu và trạng thái lân cận khi chấm điểm. Ưu tiên mô hình CPU nhỏ, có thể bỏ qua nếu chi phí cao hoặc gặp hình mới. Không nhận diện test để trả bố cục có sẵn.
7. **Đánh giá bằng số bộ và WA.** Trung bình một bộ tăng thêm giảm 462.671 mm² WA nhưng lượng giảm khác nhau theo file. Báo cả tổng WA, số file thắng/hòa/thua, số lần sai, P95 và thời gian cực đại. Tăng diện tích lấp đầy của một cụm chỉ có giá trị cho điểm nếu giúp hoàn thành thêm bộ hoặc rút ngắn thời gian khi hòa.

## Liên hệ các phương pháp đã công bố

| Hướng và nguồn | Thành phần có thể chuyển sang bài này | Rủi ro và kiểm nghiệm |
|---|---|---|
| [Polygon Transformer trong Nester](https://github.com/alehuger/rl_nester) và [bài báo](https://arxiv.org/abs/2606.10611) | Tách lựa chọn góc và vị trí có điều kiện theo NFP. Thêm đặc trưng quantity còn thiếu và phần diện tích cặp tiết kiệm vào bộ mã hóa PoT. | So top-k của policy với xếp hạng hình học ở cùng số lần truy vấn. Vô hiệu hóa mọi phép phản xạ bố cục. |
| [GFPack++](https://github.com/TimHsue/GFPack-pp) | Trường gradient và attention cho phép đề xuất dời, xoay liên tục một nhóm lân cận. | Dùng trên vùng kẹt, đo tỷ lệ sửa được bằng vector với khe 1 mm. Mất mát nhỏ vẫn có thể tạo nghiệm sai. |
| [Huawei Software Elite Challenge 2026](https://github.com/MonsterFan-Cyber/hw-sc-2026) | Cyclic SA luân phiên dịch lớn và tinh chỉnh. Spatial hash lọc đối tượng, FastGrid hỗ trợ tra NFP, MTV đẩy tách hoặc trượt. | Chỉ dựng NFP cho cặp hay gặp. Đo tỷ lệ hit, byte mỗi khóa và sai số gần biên của lưới. Xác nhận khe Euclid sau mọi lần sửa. |
| [Santa 2025 của Jeroen Cottaar](https://github.com/jcottaar/packing) và [ô tuần hoàn của một dự án khác](https://github.com/Ozanize-ai/santa_2025_christmas_tree_packing) | Genetic Algorithm có thể lai thứ tự, nhóm ghép và góc. GPU relaxation có thể xử lý song song nhiều biến thể. Ô tuần hoàn có thể khởi tạo vùng giữa vải. | Santa lặp một hình, ở đây quantity ràng buộc nhiều hình. So với CPU cùng ngân sách gồm khởi tạo và truyền dữ liệu. Đo riêng tổn hao ở mép. |

## Kiến trúc thử nghiệm trong 120 giây

Đây là ngân sách đề xuất, chưa đo hiệu quả. Đặt hạn theo đồng hồ đơn điệu và giữ nghiệm đã kiểm gần nhất. Khi gần hết giờ, trả nghiệm này, không chờ quá trình sửa.

- **0–3 giây.** Đọc dữ liệu, tính đặc trưng và tiền xử lý chính xác. Chạy pairs và fill_OBB, lưu nghiệm tốt hơn theo WA.
- **3–25 giây.** Nhắm n + 1 bộ. Lập nhiều cách ghép với giới hạn số bản theo n × quantity. Thử cặp khác, đảo hướng và tháo cặp ở vùng biên. Với vòng tròn trong test mới, dùng tâm và bán kính thật, khoảng cách tâm–đa giác trừ bán kính hoặc khoảng cách hai tâm trừ tổng bán kính.
- **25–105 giây.** Tìm kiếm cục bộ có chu kỳ, thử di chuyển nhóm chiếm diện tích lớn, đổi vị trí và góc nhỏ. Chỉ dùng điểm phạt cho trạng thái trung gian. Ưu tiên lấp loại còn thiếu để đóng bộ. Học máy chỉ sắp thứ tự đề xuất, không được thay checker.
- **105–120 giây.** Dừng sinh ứng viên đủ sớm để còn thời gian phục hồi đỉnh gốc, kiểm trên JSON đã tuần tự hóa, ghi đầu ra. Dự trữ theo P99 thực đo trên máy chấm khi có thể, không cố tiêu hết ngân sách vì thời gian là tiêu chí phụ.

## Ablation cần triển khai

| Giả thuyết | Đối chứng và biến thay đổi | Dấu hiệu bác bỏ |
|---|---|---|
| Chọn cặp theo lượng còn thiếu tốt hơn tham lam | Cố định skyline, đổi greedy sang matching có dung lượng và phạt mảnh lẻ | Tổng WA không giảm sau khi tính cả timeout |
| Học được quy tắc ghép ngoài họ quen | So xếp hạng hình học, PoT và PoT không có quantity. Chia theo file, sau đó giữ riêng họ hình chính và loại láng giềng quá gần khỏi train | Lợi ích biến mất trên họ mới |
| Lưới thưa cộng tinh chỉnh đủ tốt | Cố định đề xuất ban đầu, so 15°, 5°, 1°, 0,5° và OBB cộng tinh chỉnh liên tục | Tiết kiệm truy vấn nhưng mất bộ sau kiểm |
| Cache hữu ích ở tải lớn | So STRtree hoặc spatial hash, thêm NFP tương đối rồi FastGrid và MTV. Đo lạnh và nóng | P95 hoặc RAM tăng mà số bộ không tăng |
| Xấp xỉ giúp tăng số lần thử an toàn | So đỉnh gốc, bỏ thẳng hàng, 0,1 và 0,25 mm trong sinh ứng viên | Chi phí kiểm lại và tỷ lệ loại làm mất lợi ích |
| Tìm kiếm đa khởi tạo vượt đơn khởi tạo | So Cyclic SA, GA và GA cộng relaxation ở cùng ngân sách thực | Không cải thiện tổng WA hoặc tăng lỗi |

Dùng lại đúng danh sách file giữa các cấu hình, chạy nhiều seed cho thuật toán ngẫu nhiên. Giữ ngưỡng phân họ và siêu tham số cố định trước khi đo trên holdout. Báo số mẫu còn lại sau khi loại láng giềng. Những kiểm nghiệm này chưa được thực hiện và không phải thành tích của các phương pháp được dẫn.
