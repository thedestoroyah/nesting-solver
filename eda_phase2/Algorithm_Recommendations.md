# Đề xuất thiết kế thuật toán 120 giây

## Ưu tiên đầu tiên

Dùng **xếp đồng thời nhiều bộ, tự ghép làm điểm khởi đầu, thay cụm và thứ tự khi thử n + 1**. Giữ hai đối chứng pairs và fill_OBB. Mỗi lần có nghiệm đủ bộ, lưu riêng bản đã xác thực. Prototype refine64 tăng 468 bộ, giảm tổng WA khoảng 181,07 m² so với pairs trên 1.000 file. Chỉ phần khởi tạo và tìm kiếm hữu hạn này đã được đo. Phần kiến trúc sau đây cần thí nghiệm riêng.

## Đường đi của một input

| Giai đoạn | Công việc | Điều kiện chuyển |
|---|---|---|
| 0–2 s | Đọc dữ liệu, tính diện tích, cận và hướng hạt giống. Thử nhanh hai baseline và biến thể xáo. | Ưu tiên có nghiệm dự phòng sớm. Tách đường xử lý hình tròn. |
| 2–20 s | Tăng mục tiêu lên n + 1. Chọn lại bạn ghép, tỷ lệ bản đưa vào cụm, trật tự và góc. | Chuyển sang sửa hình học nếu nhiều lượt không tăng n hoặc tổng hộp vượt tấm. |
| 20–105 s | Khoanh vùng kẹt, thử tháo cụm và trượt theo biên. Xây NFP theo nhu cầu. Tăng độ phân giải góc ở tiếp điểm có triển vọng. | Dừng nếu chạm UB hoặc chi phí còn lại không đủ cho một lần sửa và kiểm. |
| 105–120 s | Phục hồi đỉnh đủ và đúng thứ tự, xuất JSON, đọc lại, kiểm rồi ghi bản tốt nhất còn hợp lệ. | Trả sớm khi có thể. Dùng thời gian thực tế để điều chỉnh dự trữ. |

Các khoảng trên là đề nghị thử nghiệm. 120 giây là trần. Không cần dùng hết nếu không thể cải thiện hoặc chi phí tiếp theo vượt thời gian còn lại.

## Quy tắc chuyển chiến lược

1. **Mảnh lớn nhiều hõm.** Xử lý trước theo q × A, thử cặp cùng loại ở hướng đảo 180° và hai hướng vuông góc. Giữ nhiều kích thước hộp để lấp được dải biên. Chọn theo lượng chỗ tiết kiệm tuyệt đối và số bản còn lại. Khi nhóm nhiều hõm chiếm 79,1% vật liệu, chỉ cải thiện các mảnh nhỏ có thể không đủ thêm một bộ.
2. **Hình lồi, hình dài và mảnh nhỏ.** Chữ nhật dùng phép kiểm khoảng trên trục. Dải hẹp thử cả hàng lẫn cột. Nếu có hốc thực sự nhận được mảnh nhỏ, đánh dấu số bản dự trữ tương ứng. Không mặc định giữ 50%. Ngưỡng “nhỏ” hiện tại chỉ là quy ước kiểm chứng.
3. **Lập ngân sách bản sao.** Mỗi lần thử tạo lượng còn thiếu rᵢ = (n + 1)qᵢ. Với cụm có aᵢ bản loại i, số cụm lặp bị chặn trên bởi min floor(rᵢ / aᵢ) trên các loại có aᵢ > 0. Giảm r khi chấp nhận. Khôi phục đúng số lượng khi tháo. Chỉ gán set_id ở cuối khi đủ mọi loại, rồi kiểm theo từng ID.
4. **Tách thất bại tại n + 1.** Nếu diện tích vật liệu vượt tấm, dừng ở cận diện tích. Nếu chỉ tổng hộp vượt, thay cụm hoặc cho phép hộp giao trong khi đường bao giữ khe. Nếu còn chữ nhật trống đủ lớn nhưng skyline kẹt, thử tìm vị trí bên dưới đường chân trời. Nếu dải trống dài, thử đổi trục hay đảo đầu nhóm cuối. Nếu không thành công thì quay lại nghiệm đã lưu. Xem [chẩn đoán theo file](bottlenecks.csv).
5. **Thay tìm kiếm toàn cục bằng thử nghiệm có mục tiêu khi cần.** Ở các file còn thiếu ít loại, giữ cố định phần tốt và giải lại vùng chứa cụm kẹt. Thử phép dịch tới tiếp điểm, xoay gần góc cạnh, rồi tái ghép mảnh còn thừa. Các thao tác cục bộ chưa được benchmark ở đây.

## Hình học và cache

- Giữ mảng đỉnh gốc bất biến. Chỉ loại thẳng hàng chính xác trong biểu diễn tăng tốc. Bản đơn giản hóa có sai số chỉ sinh đề xuất. Khi xuất, áp dụng cùng phép quay và dịch lên mọi đỉnh gốc. Không đổi thứ tự, không lật.
- Lọc bằng AABB và chỉ mục không gian. Với nhóm di động nhỏ, thử spatial hash có cập nhật thay cho dựng lại STRtree. Đo riêng chi phí hình lồi và lõm. Ưu tiên khoảng cách vector cho các ứng viên còn lại.
- Cache OBB, hướng cạnh, biên theo dải và đỉnh đã quay theo loại. NFP dùng cặp hình đúng, điểm neo, góc tương đối và khe. Chuẩn hóa đối xứng chỉ khi đã kiểm chính xác. Không tái sử dụng NFP theo nhãn cụm. Chu kỳ của 1.324 loại là 180° theo [Phase 1](../eda/shape_clusters.csv). Với 12 loại và 72 hướng, T²K² giảm từ 746.496 khóa xuống T²K = 10.368 nếu biểu diễn tương đối trước khi giảm tiếp bằng đối xứng.
- Hình tròn thật dùng tâm và bán kính. Thử lưới vuông, lục giác, các hàng lệch pha và lỗ trống ngoài đa giác. Kiểm khoảng cách hai tâm ≥ r₁ + r₂ + g, tâm đến đa giác đặc ≥ r + g, tâm cách từng mép ít nhất r. Chỉ áp dụng ε ở bước kiểm theo đề. Trường hợp sát biên phải thử nghiệm chính xác, không cộng đệm tùy tiện vào mép vải.

## Điều chưa nên đưa vào bản chính

Chưa cần huấn luyện policy lớn. Trước hết đo xem bộ xếp hạng cặp có giảm tổng thời gian mà không bỏ mất nước đi tăng n hay không. Khi thử học máy, dùng đặc trưng hình học, phần còn thiếu và hốc lân cận, tách họ giữa train và validation. Không định danh file để trả nghiệm dựng sẵn, không truy cập mạng lúc giải. Chưa có benchmark GPU, NFP thực hoặc checker của ban tổ chức. Các số đo hiện tại chỉ hỗ trợ ưu tiên phát triển prototype tiếp theo.
