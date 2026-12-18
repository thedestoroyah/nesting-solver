# Kết quả nghiên cứu và giới hạn suy luận

## Cải thiện đã kiểm chứng

Trên cùng 1.000 file, [refine64](refine64.csv) đạt trung bình 17,272 bộ và 74,3342% diện tích sử dụng. So với [pairs chạy lại](benchmark.csv), 415 file tăng, 585 hòa, không có file giảm. 368 file tăng một bộ, 43 tăng hai, hai tăng ba và hai tăng bốn. Tổng WA giảm 181.065.694,69 mm². So với fill_OBB, 923 thắng và 77 hòa. Cả hai đối chứng được đưa vào tập nghiệm dự phòng. Vì thế tỷ lệ không thua là hệ quả của thiết kế, còn số file thắng phản ánh phần cải thiện thực tế.

| Giả thuyết | Bằng chứng | Đánh giá |
|---|---|---|
| Nên gom bản sao xuyên bộ | group đạt 15,534 so với sequential 14,196 bộ/file, cùng cơ chế lấp hốc và thứ tự giảm diện tích | Được ủng hộ trên train |
| Chỉ cần tự ghép | self thêm tổng cộng 2 bộ so với pairs nhưng thua ở 16 file | Là đối chứng mạnh, chưa đủ để bỏ ghép khác loại |
| Tăng số hướng luôn tốt | wide thêm 19 bộ tổng, thắng 29 nhưng thua 10 file | Bác bỏ tính đơn điệu của greedy |
| Cụm lớn có lợi đồng đều | multi bằng pairs về tổng n nhưng WA trung bình tăng khoảng 11.112 mm², thua 169 file | Không ép dùng cụm lớn |
| Giữ nửa số mảnh nhỏ cải thiện chất lượng | reserve mất 16 bộ so với pairs và 35 bộ so với wide | Không ủng hộ quy tắc cố định |
| Ưu tiên khó trước luôn tốt | hard thắng 47 nhưng thua 40 so với pairs và ít hơn wide tổng 11 bộ | Dùng làm phương án bổ sung |
| Đổi cấu trúc giúp hoàn thành n + 1 | Đổi thứ tự đơn thuần đạt 138 file, đổi cả cụm lẫn thứ tự đạt 325 trong 12 lần thử | Ủng hộ tổ hợp can thiệp, chưa phân lập ảnh hưởng từng yếu tố |
| Tăng thời gian xáo là đủ | Trên bốn ca, giữa giây 1 và 110 không tăng thêm bộ | Không ủng hộ trên bốn ca, không ngoại suy |

Nguồn gồm [bảng so sánh](performance.csv), [sửa nghiệm](repairs.csv) và [ngân sách](anytime.csv). Không cộng chồng số file thành công giữa các phương án. Tổng riêng theo file cho thấy lợi ích của refine64 phân bố không đều. Theo bốn tứ phân vị A_set từ thấp tới cao, mức tăng TB là 0,732, 0,568, 0,352 và 0,220 bộ. Tỷ lệ thắng tương ứng 60%, 50,4%, 33,6% và 22%. Đây là số liệu liên hệ, không khẳng định diện tích là nguyên nhân duy nhất.

## Phát hiện hình học

**Chỗ trống có thể dùng được phụ thuộc hình cần đặt.** Độ sâu lớn không đủ nếu cửa hẹp hoặc đường bao cong. Tỷ lệ lấp hộp 31,6% ở dải cong đi kèm tỷ lệ tự ghép có lợi 100%. Mọi chữ nhật đều không tiết kiệm hộp từ tự ghép. Họ nhiều hõm tạo 82,2% phần diện tích dư trong hộp, nên việc thu hồi một phần nhỏ có thể đáng giá hơn tối ưu triệt để nhóm mảnh ít vật liệu. Xem [họ hình](family_summary.csv) và [ma trận](compatibility_matrix.csv).

**Không lấy tổng diện tích hõm làm sức chứa.** Tìm được 5.223/35.167 hõm chứa trọn mảnh thật và 2.012 hõm chứa từ hai bản. Giới hạn bốn khách, một hướng miệng với hai trục OBB, có thể lấy nhiều bản từ các bộ khác nhau. Tỷ lệ lấp 9,07% là tổng vật liệu của các phép thử chia tổng diện tích hõm. Những phép thử này độc lập, có thể dùng trùng số lượng khách giữa nhiều chủ. Không suy ra số bộ tăng trực tiếp. Xem [tọa độ khách](pocket_placements.csv).

**Dữ liệu có tính lặp rất mạnh.** Chọn tám láng giềng thay vì tám mẫu ngẫu nhiên cùng số đỉnh tăng số trường hợp sai lệch dưới 0,1% đường kính từ 461 lên 2.246 trong 2.341 truy vấn. Đó là bằng chứng về họ gần đồng dạng. Hệ số scale và góc khớp không đủ để suy ra quy trình sinh của ban tổ chức. Trong 1.096 trường hợp scale dưới 1, chỉ 570 giữ được khe khi chuyển trực tiếp. Bốn ca còn thất bại sau sửa thuộc set_000242/piece3, set_000337/piece7, set_000118/piece1 và set_000542/piece11. Xem [đối chứng](scale_control.csv) và [chuyển cấu hình](transfer.csv).

**Mô hình hỗ trợ lọc cặp.** 48 cây ngẫu nhiên cho ROC AUC 0,958, AP 0,939 với nhãn tiết kiệm hộp. Tỷ lệ diện tích, độ lấp hộp mảnh lớn và độ tương đồng aspect đứng đầu theo suy giảm AUC khi hoán vị. Việc có nhiều mẫu gần nhau giữa train và validation khiến kết quả chưa chứng minh tổng quát hóa. Cần thử giữ riêng nhóm mẫu lớn, đo recall trên các cặp tạo thêm bộ, sau đó mới đưa vào vòng lặp. Chưa dùng dự đoán này để tạo kết quả benchmark.

## Chi phí và rủi ro

- [Vi chuẩn hình học](micro.csv) cho thấy AABB chênh ít giữa lồi và lõm, trong khi phân rã tam giác ràng buộc tốn gấp khoảng 11,5 lần theo trung vị. Độ lõm đi cùng số đỉnh, vì vậy đây chưa phải hiệu ứng thuần túy của độ lõm. Chưa chứng minh tam giác hóa giúp tăng n.
- [Thử nghiệm chỉ mục](index_control.csv) giảm mạnh số cặp cần đo. Cùng bộ lọc đó vẫn cần tính khoảng cách chính xác cho các hình gần nhau. Tỷ lệ giảm quan sát trên nghiệm đã khả thi không nhất thiết giữ nguyên khi các mảnh chồng lấn trong tìm kiếm.
- [Thử nghiệm đường tròn](synthetic_results.csv) cho thấy cấu hình lai mất hai bộ ở few_circles. Riêng limit đạt cùng 40 bộ nhưng hybrid mất 3,93 giây so với 0,052 giây của hộp. Các giả thuyết về tỷ lệ hình tròn trong test ẩn chưa có dữ liệu để đánh giá.
- [Thử nghiệm sai số](thresholds.csv) và [nhân chứng đúng khe](synthetic/tight_witness.layout) cho thấy thêm biên an toàn một cách máy móc có thể làm mất cả bộ. Chỉ chấp nhận sau khi kiểm số thực trên đỉnh gốc hoặc tâm và bán kính thật.

## Thí nghiệm kế tiếp

1. Cố định cùng ngân sách và cùng chuỗi seed. So thay thứ tự, thay bạn ghép, thay hướng, tháo cụm cục bộ và kết hợp. Đo n, WA, kiểm thất bại và chi phí đọc ghi. Hiện 12 lượt rematch thay nhiều yếu tố cùng lúc.
2. Dùng tập stress độc lập theo họ hình, thêm test đối xứng không hoàn hảo và trường hợp đúng khe. Kiểm hướng có lợi còn nguyên khi kích thước thay đổi.
3. So lưới bảo thủ với vị trí tiếp xúc cạnh và NFP tại vùng kẹt. Không dùng lưới để kết luận bất khả thi. Đo thêm bộ ở nhóm 352 file vượt tổng diện tích hộp.
4. Đo lạnh theo tiến trình độc lập, nhiều seed và nhiều lần chạy trên phần cứng chấm. Đường cong hiện tại chỉ kiểm bốn file. Chưa có bằng chứng phân bổ 120 giây tối ưu.
