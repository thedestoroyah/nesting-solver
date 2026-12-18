from statistics_eda import *
from tabulate import tabulate
def vi(value,spec=''):
    return format(value,spec).translate(str.maketrans(',.','.,'))
def table(cols,rows):
    rows=[[vi(v) if isinstance(v,(float,np.floating)) or (isinstance(v,str) and v[:1] in '0123456789+-') else v for v in row] for row in rows]
    return tabulate(rows,headers=cols.split('|'),tablefmt='github',disable_numparse=True)
def distribution(x,columns):
    return table('Biến|Min|Q1|Trung vị|Q3|P90|P95|P99|Max|TB|SD',
        [[k,*[f'{v:,.3f}' for v in [x[k].min(),*x[k].quantile([.25,.5,.75,.9,.95,.99]),x[k].max(),x[k].mean(),x[k].std()]]] for k in columns.split()])
def section(k,title):
    return f'<a id="s{k}"></a>\n\n## {k}　{title}'
def pct(v):return f'{v:.2%}'
def perf(m):
    g=M[M.method==m]
    return [m,f'{g.n.mean():.3f}',pct(g.utilization.mean()),f'{g.WA.mean():,.0f}',*[f'{1000*v:.2f}' for v in [g.solve_s.mean(),g.check_s.mean(),g.runtime_s.quantile(.95),g.runtime_s.max()]],int(g.valid.sum())]
def compare(a,b):
    d=W[a]-W[b]
    return [a,b,(d>0).sum(),(d==0).sum(),(d<0).sum(),f'{d.mean():+.3f}',f'{100*(G[a]-G[b]).mean():+.3f}']
def stress(label,k):
    i=D[k].idxmin() if k=='box_fill' else D[k].idxmax()
    return [label,i,f'{D.loc[i,k]:,.4f}',D.UB[i],W.pairs[i],pct(G.loc[i].max())]
def rot(k):
    g=R[R.method==k]
    return [k,*[f'{v:.2f}' for v in [g.width.mean(),g.height.mean(),g.long_side.mean(),g.short_side.mean(),g.box_area.mean()]],pct(g.excess.mean()),pct(g.excess.quantile(.95))]
def simp(t,g):
    return [t,g.vertices.sum(),pct(1-g.vertices.sum()/B.vertices.sum()),*[f'{v:.5f}' for v in [g.hausdorff_mm.mean(),g.hausdorff_mm.quantile(.95),g.hausdorff_mm.max()]],f'{g.abs_rel_error.mean():.4%}',f'{g.abs_rel_error.max():.4%}']
modes=G.mean().sort_values(ascending=False).index
near=N.query('pool=="cross" and not mirror')
titles=['Kiểm toán và quy tắc chấm','Quy mô và hình học ở ba cấp','Góc trong và giản lược đường bao','Họ hình và rò rỉ dữ liệu','Lựa chọn góc xoay','Ghép cặp và tận dụng vùng lõm','Cận diện tích và chi phí tính toán','Benchmark trên toàn bộ dữ liệu','Trường hợp khó và hướng nghiên cứu']
toc='\n'.join(f'{i}. [{x}](#s{i})' for i,x in enumerate(titles,1))
def sec(i):return section(i,titles[i-1])
def nfp(k):
    return [k,*[f'{D[f"nfp_{col}_{k}"].median():,.0f}' for col in ['abs','rel','sym','work']],f'{D[f"nfp_MiB_{k}"].median():.3f}']
report=f"""# Xếp bộ rập trên vải 6000 × 1500 mm

**IT Hackathon 2026 · Phân tích 1.000 file huấn luyện · 13.000 lượt thử**

Nên khởi tạo bằng cách **ghép các đường bao bổ sung nhau rồi xếp nhiều bộ cùng lúc**. Trên 1.000 file, phương án §pairs§ đạt {vi(pct(G.pairs.mean()))} diện tích sử dụng trung bình và xếp thêm {vi((W.pairs-W.fill_OBB).sum(),',')} bộ tính gộp so với §fill_OBB§. Giữ thêm nghiệm xếp lẻ cho 6 trường hợp ghép kém hơn. Chọn kết quả tốt nhất trong cả 13 cấu hình cho từng file đạt {vi(pct(G.max(axis=1).mean()))}. Không cấu hình nào đạt cận diện tích ở bất kỳ file nào.

Ví dụ dưới đây cho thấy tác động của việc ghép. Trên §set_000196.json§, các hàng mảnh lớn khít hơn, đủ chỗ cho thêm 5 bộ. Mỗi màu biểu thị một loại mảnh, trục đo bằng mm. Ví dụ này được chọn vì mức tăng cao, không đại diện cho trung bình.

![Bố cục gốc và ghép cặp](figures/layouts.png)

**Cách đọc.** Trung bình benchmark cho mỗi file trọng số bằng nhau. Báo cáo dùng dấu phẩy thập phân và dấu chấm phân cách hàng nghìn. Biểu đồ và CSV dùng dấu chấm thập phân. Đơn vị là mm, mm², độ và ms trừ nơi có ghi khác. Chỉ làm tròn khi hiển thị. Xem [hướng dẫn chạy](README.md), [các giả thuyết](research_insights.md) và [dữ liệu gốc tại commit đã đo](https://github.com/miqua2308/ITHackathon/tree/74dc598ba24ae50e4b483cc6d452a932927db66c/train).

## Mục lục

{toc}

{sec(1)}

Đã đọc [đề vòng loại ngày 02/12/2026](../02%20-%20Đề%20thi%20IT%20Hackathon%202026.docx). Xoay tùy ý trong [0°, 360°), tịnh tiến, giữ thứ tự và số đỉnh, cấm lật và biến dạng. Hai mảnh cách nhau ít nhất 1 mm, chạm mép vải được phép. Checker khớp phép cứng với ε = 10⁻⁶ mm. Theo mục chấm điểm cuối đề, nghiệm sai hoặc quá 120 s nhận WA = 9.000.000 mm². Có một đoạn trước đó đề cập trừ bộ vi phạm. Báo cáo dùng cách bảo thủ theo mục chấm điểm và yêu cầu của bài phân tích. Không nghiệm nào cần xử lý ngoại lệ này. Chênh WA dưới 0,01 mm² được xem là hòa, sau đó so thời gian.

| Nội dung | Giới hạn theo đề | Quan sát trên dữ liệu |
|---|---|---|
| Tên file và kích thước | L, W nguyên, đơn vị mm | Đủ set_000000.json đến set_000999.json, cùng 6000 × 1500, không có trường đơn vị riêng |
| Loại và bản sao | ≤30 loại, ≤40 bản sao | 6–16 loại, 9–40 bản. Đề mô tả train từ 8, thực đo nhỏ nhất 9 |
| Số đỉnh | 3–256 | 4–96, tổng {vi(B.vertices.sum(),',')} đỉnh |
| Tọa độ | Tối đa 6 số lẻ, CCW | Tối đa 3 số lẻ, toàn bộ CCW |
| Hình | Đa giác đơn không lỗ hoặc tròn thật | 11.593 đa giác, 0 hình tròn |
| Schema | L, W, pieces và id, quantity, vertices hoặc radius | 0 thiếu, null, sai kiểu, khóa trùng, ID trùng trong file hay quantity không nguyên dương |
| Hình học | Diện tích dương, biên đơn | 0 tự cắt, 0 diện tích bằng 0, 0 cạnh bằng 0, 0 đỉnh trùng |
| Bản sao dữ liệu | Kiểm tra bổ sung | 1.000 SHA-256 khác nhau, không trùng rigid giữa các dòng. ID lặp ở file khác là bình thường |

Đọc JSON với Decimal, nhân tọa độ với 1.000 để tính tích có hướng nguyên và hai lần diện tích theo công thức dây giày. So với diện tích GEOS ở từng mảnh, rồi cộng lại độc lập bằng cách lặp đúng quantity. Kiểm tra cả floor nguyên, floor số thực và bất đẳng thức UB × A_set ≤ 9.000.000 < (UB + 1) × A_set. Các kiểm tra đều qua.

**Dấu hiệu cần lưu ý.** Có 14.080 cạnh ngắn hơn 1 mm trên 4.762 loại. Cạnh ngắn nhất thuộc §set_000244.json / piece5§, dài {vi(B.min_edge.min(),'.6f')} mm. Có 257 loại chứa góc trong dưới 30° và 1.830 loại có đỉnh thẳng hàng. Đây là các ngưỡng chẩn đoán tự chọn. Xem toàn bộ [danh sách theo file và piece_id](data_quality_report.csv). Không loại bỏ mảnh chỉ vì cạnh ngắn hơn khe cắt.

{sec(2)}

Mỗi dòng của [bảng mảnh](piece_statistics.csv) là một loại trong một file. Cấp bản sao lặp dòng theo quantity để phản ánh công việc xếp một bộ. [Bảng bộ](dataset_statistics.csv) cộng diện tích, chu vi và số đỉnh theo trọng số. Bộ chưa có vị trí nên không có một hộp bao hoặc đường kính hình học duy nhất.

{table('Quantity|Số loại|Số bản sao',[[q,len(g),q*len(g)] for q,g in B.groupby('quantity')])}

### Theo loại mảnh

{distribution(B,'vertices area perimeter width height diameter aspect compactness rectangularity solidity convexity')}

### Theo 24.974 bản sao trong một lượt lấy mỗi bộ

{distribution(F,'vertices area perimeter width height diameter')}

### Theo 1.000 bộ

{distribution(D,'types pieces vertices A_set UB pieces_UB vertices_UB WA_UB')}

[Thống kê đầy đủ](summary.csv) bao gồm diện tích AABB, OBB, bao lồi, số cạnh bằng số đỉnh và các phân vị khác. SD là độ lệch chuẩn mẫu. Đường kính là khoảng cách lớn nhất giữa hai đỉnh bao lồi. Width và height theo trục đầu vào. Aspect = cạnh dài / cạnh ngắn của OBB. Compactness = 4πA/P², rectangularity = A/OBB, solidity = A/diện tích bao lồi, convexity = chu vi bao lồi/P. Độ lõm tương đối bằng 1 − solidity.

![Phân bố số mảnh, diện tích bộ, cận trên và ECDF](figures/population.png)

![Hình học theo diện tích và tương quan](figures/correlation.png)

**Hàm ý.** Spearman giữa diện tích và số đỉnh là 0,807, giữa số đỉnh và độ lõm là 0,871. Các mảnh chiếm nhiều diện tích thường cũng tốn chi phí hình học. Quantity và diện tích có ρ = 0,014. Vì vậy cần tính riêng tỷ trọng §share = qA/A_set§ khi ưu tiên loại. So sánh [hệ số theo loại](spearman_type.csv), [theo bản sao](spearman_copy.csv) và [cấp bộ](spearman_set.csv). Các ma trận Pearson tương ứng có cùng hậu tố.

{sec(3)}

Có {vi(B.convex.sum(),',')} loại lồi kể cả trường hợp thẳng hàng và {vi((~B.convex).sum(),',')} loại lõm. Các loại lõm chiếm {vi(pct(F.loc[~F.convex,'area'].sum()/F.area.sum()))} diện tích khi nhân quantity. Trên {vi(B.vertices.sum(),',')} đỉnh, có {vi(B.reflex.sum(),',')} đỉnh phản xạ với góc trong lớn hơn 180°. Góc nhỏ nhất {vi(A['angle'].min(),'.3f')}°, trung vị {vi(np.median(A['angle']),'.3f')}°, P99 {vi(np.quantile(A['angle'],.99),'.3f')}° và lớn nhất {vi(A['angle'].max(),'.3f')}°. Phân loại theo dấu tích có hướng chính xác, nên ngay cả vết lõm rất cạn vẫn được tính.

Độ sâu ở đây là khoảng cách lớn nhất từ các đỉnh gốc tới biên bao lồi, một đại lượng đại diện cho hõm. Giá trị cao không bảo đảm miệng hõm đủ rộng. Mức sâu lớn nhất ở §set_000500.json / piece7§.

{distribution(B,'reflex depth collinear vertices_exact min_edge')}

Chỉ bỏ đỉnh khi hai cạnh kề cùng hướng và thẳng hàng trên lưới nguyên. GEOS xác nhận đường bao trước và sau bằng nhau trên lưới này. Tổng giảm từ {vi(B.vertices.sum(),',')} xuống {vi(B.vertices_exact.sum(),',')} ({vi(pct(B.collinear.sum()/B.vertices.sum()))}). Theo bản sao giảm từ {vi(F.vertices.sum(),',')} xuống {vi(F.vertices_exact.sum(),',')}. Chỉ dùng để tìm vị trí, khi xuất vẫn xoay và dời toàn bộ đỉnh ban đầu.

{table('Ngưỡng mm|Đỉnh còn|Giảm|H TB|H P95|H max|Sai số A TB|Sai số A max',[simp(t,g) for t,g in S.groupby('tol_mm')])}

H là Hausdorff đối xứng **rời rạc** của hai biên, GEOS densify = 0,25, chia mỗi cạnh thành bốn đoạn để đánh giá. Đây là phép đo hữu hạn có thể thấp hơn Hausdorff liên tục. Sai số A dùng |A mới − A gốc| / A gốc. Hàng 0 dùng kiểm tra nguyên, các hàng dương dùng Douglas–Peucker bảo toàn topology từ bản gốc. [Kết quả từng ngưỡng](simplification.csv) có cả chênh lệch diện tích có dấu.

![Phân bố đỉnh, góc và mức giảm theo sai số](figures/geometry.png)

**Hàm ý.** Ở 0,5 mm, §set_000238.json / piece2§ lệch biên tới 0,753 mm dù sai lệch diện tích chỉ khoảng 0,051%. Nếu hai biên cùng sai về phía khe thì nguy cơ vi phạm cao. Chỉ nên dùng hình giản lược gần đúng để sinh ứng viên.

{sec(4)}

Sau khi bỏ đỉnh thẳng hàng chính xác, biểu diễn mỗi cạnh bằng bộ ba bình phương chiều dài, tích vô hướng và tích có hướng với cạnh kế. Chuẩn hóa điểm bắt đầu bằng dịch vòng nhỏ nhất theo thứ tự từ điển. Chữ ký rigid bất biến theo tịnh tiến và xoay. Chia chuỗi nguyên cho ước chung lớn nhất để bỏ tỷ lệ đồng nhất. Đảo thứ tự và phản xạ một trục để tìm ảnh gương, chỉ phục vụ nhận diện. Đếm số lần chuỗi tự trùng sau dịch vòng để xác định bậc đối xứng.

- Có {vi(H.rigid.nunique(),',')} chữ ký rigid và {vi(H.scale.nunique(),',')} chữ ký đồng dạng khác nhau. Không có cặp khác dòng trùng chính xác ngay cả khi cho phép gương và tỷ lệ. Bản sao theo quantity vẫn dùng cùng hình.
- {vi(H.mirror_symmetric.sum(),',')} loại tự đối xứng gương. {vi(H.rotation_order.eq(2).sum(),',')} loại có chu kỳ 180°, nên θ và θ + 180° là cùng hướng hình học sau tịnh tiến. {vi(H.rotation_order.eq(1).sum(),',')} loại còn lại có chu kỳ 360°. Đối xứng hình không cho phép đổi thứ tự đỉnh nộp.
- K-means với 12 cụm, 10 lần khởi tạo, seed 2026 trên 12 biên độ Fourier của bán kính từ trọng tâm lấy đều theo chu vi tại 128 điểm, chuẩn hóa theo hệ số DC, cộng aspect, solidity, compactness và rectangularity. Chuẩn hóa z-score từng cột. Số cụm được chọn để khảo sát, không ước lượng số mẫu gốc của nhà tạo dữ liệu.

![Mỗi cụm một đại diện gần trung bình Fourier, tỷ lệ vẽ riêng](figures/families.png)

{table('Cụm|Loại|File|Diện tích TV|Đỉnh TV|Aspect TV|Solidity TV',[[r.cluster,r.types,r.files,f'{r.area:,.1f}',r.vertices,f'{r.aspect:.2f}',f'{r.solidity:.3f}'] for r in read('cluster_summary').itertuples()])}

TV là trung vị. Cụm 4 gồm các dải cong, solidity trung vị khoảng 0,417. Cụm 3 dài và hẹp với aspect trung vị trên 21. Một cụm có thể hỗ trợ xếp hạng bạn ghép hoặc chọn góc dù không dùng chung NFP.

### Thí nghiệm rò rỉ theo họ

Chia ngẫu nhiên 800 file train và 200 validation, seed 2026. Cả {vi(len(near),',')} loại validation thuộc cụm đã xuất hiện ở train. Với từng loại, lấy 8 láng giềng train gần nhất trong không gian đặc trưng có cùng số đỉnh gốc. Khớp tâm trung bình đỉnh, dịch vòng bằng tương quan FFT, xoay và chọn tỷ lệ theo bình phương tối thiểu. Xếp hạng theo sai lệch đỉnh lớn nhất chia đường kính đích. Kiểm tra gương riêng. Đây là phép chẩn đoán, đặc trưng chuẩn hóa và cụm được khớp toàn tập, không dùng để báo độ chính xác mô hình.

Có **{vi((near.relative<.001).sum(),',')}/{vi(len(near),',')}** loại có ứng viên không lật sai khác dưới 0,1% đường kính. Trung vị tương đối {vi(near.relative.median(),'.5%')}, trung vị sai lệch tuyệt đối sau co giãn {vi(near.scaled_max_mm.median(),'.5f')} mm. Ví dụ §set_000507.json / piece1§ gần §set_000299.json / piece3§ khi nhân kích thước mẫu thứ hai khoảng 0,862095. Nếu chỉ xoay và dời, độ lệch lớn nhất vẫn là 4,159 mm. Trong file, 100 trên 2.703 dòng neo có ứng viên gương dưới ngưỡng trên khi xét j > i cùng số đỉnh. Đây không phải số cặp gương chính xác.

**Hàm ý.** Chia ngẫu nhiên dễ đánh giá quá cao khả năng khái quát sang kiểu rập mới. Giữ riêng họ của mảnh chiếm diện tích lớn, kiểm tra chéo khoảng cách tới train và huấn luyện bộ chuẩn hóa chỉ trên train khi đánh giá mô hình thật. Xem [nhãn và chữ ký](shape_clusters.csv) cùng [các cặp gần nhất được giữ](shape_neighbors.csv).

{sec(5)}

Tính độ trải theo x, y của các điểm bao lồi sau quay. Với lưới, chỉ cần quét nửa vòng cho mục tiêu diện tích hộp vì hai góc cách 180° cho cùng hộp. Cột edge đưa cạnh dài nhất song song x. OBB là nghiệm liên tục của bài toán hộp chữ nhật diện tích nhỏ nhất, đưa trục dài nằm ngang. Sai lệch = diện tích hộp chọn / OBB − 1. Mỗi giá trị trung bình cho các loại trọng số bằng nhau.

{table('Góc|X TB|Y TB|Dài TB|Ngắn TB|Diện tích TB|Vượt TB|Vượt P95',[rot(k) for k in ['0','90','180','270','edge','grid90','grid15','grid5','grid1','grid0.5','OBB']])}

![ECDF phần diện tích vượt OBB và ảnh hưởng khe](figures/angles_gap.png)

**Hàm ý.** Lưới 1° xuống 0,5° tăng từ 360 lên 720 hướng toàn vòng, giảm phần vượt trung bình chỉ khoảng 0,068 điểm phần trăm. Tốt hơn hết hãy thử OBB, vuông góc và góc tiếp xúc trước, rồi tinh chỉnh. Bốn hướng vuông góc bằng diện tích không nói lên sự tương đương khi luồn mảnh lõm. [Bảng góc](rotations.csv) không phải thí nghiệm packing với toàn bộ lưới.

{sec(6)}

Duyệt Σ T(T+1)/2 = {vi(len(C),',')} cặp không thứ tự trong file, gồm tự ghép. Trong đó {vi(C.sets_needed.eq(2).sum(),',')} cặp cần hai bộ do quantity = 1. Đặt OBB của hai mảnh nằm ngang, mảnh diện tích lớn hơn làm neo. Thử mảnh thứ hai ở hướng đã chuẩn hóa và thêm 180°, mỗi hướng tối đa 13 độ lệch quanh tâm trải từ −½ đến +½ chiều dài lớn hơn, làm tròn độ dời ngang về bội 2 mm. Trong mỗi dải dọc 2 mm, tính cực trị cạnh cắt dải có bù khe ngang, rồi nâng mảnh trên để cách theo chiều dọc 1,00001 mm tại các dải chung. So cả phương án đặt hai hộp cạnh nhau hoặc chồng tầng. Giữ hộp ngoài nhỏ nhất và đo lại khe bằng GEOS trên biên gốc.

| Phép đo trên cấu hình giữ lại | Kết quả |
|---|---:|
| Mật độ hộp thường → ghép tối ưu trong tập thử | {vi(pct(C.density_plain.mean()))} → {vi(pct(C.density.mean()))} |
| Mật độ nếu chỉ cho góc cơ sở hoặc chỉ thêm 180°, có dự phòng hộp | {vi(pct(C.density_0.mean()))} và {vi(pct(C.density_180.mean()))} |
| Cặp cải thiện khi cho thêm 180° so với cơ sở, chênh > 10⁻⁹ | {vi((C.density_180>C.density_0+1e-9).sum(),',')} |
| Cặp cải thiện khi cho so le so với căn tâm và hộp, chênh > 10⁻⁹ | {vi((C.density>C.density_center+1e-9).sum(),',')} |
| Mật độ > 90% / giảm diện tích hộp ngoài > 10% | {vi((C.density>.9).sum(),',')} / {vi((C.area_gain>.1).sum(),',')} |
| Hai bao lồi giao trên 1 mm² nhưng hai mảnh vẫn cách nhau đủ | {vi((C.hull_overlap>1).sum(),',')} |
| Trên 99,999% diện tích mảnh nhỏ nằm trong bao lồi mảnh lớn | {vi((C.smaller_in_hull>.99999).sum(),',')} |
| Khe nhỏ nhất đo lại | {vi(C.gap.min(),'.6f')} mm |

![Các cặp thực tế với góc và độ dời trong CSV](figures/pairs.png)

**Hàm ý.** Ví dụ đầu cho mức giảm hộp lớn nhưng mật độ sau ghép vẫn dưới 47%. Ở ví dụ thứ ba, mảnh cam nằm trong vùng trống của bao lồi xanh. Giao bao lồi là chỉ báo tận dụng hõm, không chứng minh khóa cơ học. [Bảng cặp](pairwise_compatibility.csv) lưu cả góc và dịch chuyển. Tìm kiếm chỉ thử một thứ tự trên dưới, hai hướng tương đối và dải hữu hạn, nên có thể bỏ lỡ cấu hình tốt hơn.

{sec(7)}

Diện tích bộ A_set = Σ qᵢAᵢ. UB = floor(9.000.000/A_set). WA_UB = 9.000.000 − UB × A_set là cận dưới lãng phí. Thêm một bộ giảm WA đúng A_set. Tổng số mảnh và đỉnh tại UB lần lượt là UB × Σ qᵢ và UB × Σ qᵢvᵢ. Trên 1.000 file, tổng UB là {vi(D.UB.sum(),',')} bộ. Phương án tốt nhất từng file còn cách cận {vi((D.UB-W.max(axis=1)).sum(),',')} bộ. Chưa biết bao nhiêu bộ trong phần chênh này có thể xếp được.

Mục tiêu đạt **ít nhất** u được tính bằng ceil(u × 9.000.000/A_set). Cột vượt UB là số file bất khả thi ngay theo diện tích. Các cột cuối đếm file có nghiệm đã kiểm tra.

{table('Mục tiêu|Số bộ trung vị|Min–max|Vượt UB|pairs đạt|Có cấu hình đạt',[[f'{t}%',f'{v.median():g}',f'{v.min()}–{v.max()}',(v>D.UB).sum(),(W.pairs>=v).sum(),(W.max(axis=1)>=v).sum()] for t in range(60,91,5) for v in [D[f'target_{t}']]])}

### Khe một milimét

Nới từng mảnh ra 0,5 mm bằng buffer bo tròn 32 đoạn mỗi góc phần tư, so diện tích tăng với diện tích gốc. Ước lượng bậc nhất là 0,5P/A. Ở cấp bộ, trung bình tỷ lệ nới đo được {vi(pct(D.gap_buffer.mean()))}, xấp xỉ tuyến tính {vi(pct(D.gap_proxy.mean()))}. Theo tứ phân vị diện tích mảnh từ nhỏ đến lớn, tỷ lệ nới trung bình là 10,06%, 5,13%, 1,98%, 1,10%. Biên vải không cần khe nên lượng nới không phải diện tích lãng phí bắt buộc. Mảnh nhỏ vẫn hữu ích nếu lấp được hốc khó dùng.

### Tải va chạm và bộ nhớ

Ở UB, N bản sao tạo N(N−1)/2 cặp, trung vị {vi(D.pairs_UB.median(),',.0f')}, cao nhất {vi(D.pairs_UB.max(),',')}. Nếu mỗi cặp đều so mọi cạnh thì số phép thử là ((Σv)² − Σv²)/2 trên các bản sao, trung vị {vi(D.edge_tests_UB.median(),',.0f')}. Đây là tải giả định khi không lọc. Trong nghiệm pairs, chỉ 102.506/92.327.571 cặp bản sao cần gọi khoảng cách vector sau lọc, khoảng 0,111%.

Với T loại, K góc đều, ma trận có thứ tự kể cả tự ghép có T²K² khóa tuyệt đối. Đổi về hệ quy chiếu mảnh neo còn T²K khóa tương đối. Cột đối xứng giảm tiếp theo chu kỳ của mảnh di động. Cột công dùng K(Σv chính xác theo loại)² làm chỉ số tích cạnh. Bộ nhớ giả định mỗi NFP tương đối có 128 điểm double x,y, chưa kể chỉ mục, lỗ và overhead. Các giá trị dưới đây là trung vị mỗi file và **không phải** phép đo thời gian hoặc RAM dựng NFP.

{table('K|Khóa tuyệt đối|Tương đối|Đối xứng|Chỉ số công|MiB tương đối',[nfp(k) for k in [4,24,72,360,720]])}

**Hàm ý.** Lưu theo loại và góc tương đối, thêm khóa khe và quy ước điểm neo. Số bản sao tác động đến số lần truy vấn nhưng không làm tăng số hình khác nhau trong cùng file. Với lưới dày nên dựng theo nhu cầu, theo dõi tỷ lệ trúng và giới hạn RAM.

{sec(8)}

Mỗi cấu hình chạy đủ 1.000 file, cùng seed gốc 2026, cùng máy và checker. Thời gian đo sau làm nóng, gồm đọc, giải và kiểm, loại trừ ghi JSON và khởi động. Mỗi lượt đo một lần. Đỉnh working set chung {vi(M.peak_RSS_MiB.max(),'.2f')} MiB tính cả JIT và môi trường. [Nhật ký](benchmark_results.csv) lưu đỉnh tích lũy khi kết thúc từng lượt, không tách RAM riêng từng thuật toán. Giới hạn 120 giây được kiểm sau mỗi lượt. Đây là benchmark nội bộ trên CPU, không phải thời gian chấm chính thức.

{table('Phương án|n TB|Dùng TB|WA TB|Giải TB|Kiểm TB|P95 tổng|Max tổng|Hợp lệ',[perf(m) for m in modes])}

### Định nghĩa baseline

- **BL** dùng đường chân trời, thử tại các điểm bắt đầu đoạn ngang, ưu tiên y thấp nhất rồi x trái nhất. Không tìm mọi đáy trong hốc. BL_fixed dùng AABB gốc, BL_area thêm hướng vuông góc, BL_length đổi thứ tự diện tích giảm dần sang cạnh dài AABB giảm dần. BL_OBB dùng hai hướng của OBB. BL_union kết hợp cả hai họ hướng. BL_exact chỉ bỏ đỉnh thẳng hàng khi tính độ trải cho BL_union.
- **mixed** bắt đầu từ UB rồi giảm n đến khi xếp đủ. Xếp theo diện tích trên toàn n bộ, các bản của cùng loại đi cùng nhau. **fill** thêm danh sách hốc chữ nhật bên dưới đường chân trời, khi có thể thì lấp trước và chia phần thừa. **fill_OBB** chỉ lấy hai hướng OBB. Các phương án BL tuần tự hoàn thành từng bộ rồi mới sang bộ sau.
- **pairs** dựng lại ghép từ chính input bằng cùng nguyên tắc dải với phân tích cặp. Lần lượt lấy tối đa số cặp còn khả dụng theo diện tích tiết kiệm so với tổng hai OBB, chỉ nhận tiết kiệm dương. Xếp các cụm và mảnh lẻ theo diện tích vật liệu giảm dần với hai hướng hộp và lấp hốc. Quy ước chọn chiều dài OBB trong solver có thể lệch 180° so với bảng cặp. Không tra bố cục hay nhận diện tên test.
- **tile1–3** xếp một mô-đun chứa 1, 2 hoặc 3 bộ bằng skyline ở ba chiều dài thử 1.500, 3.000 và 6.000 mm. Cắt sát hộp ngoài rồi lặp lưới có khe, giữ n tốt nhất. Không xoay xen kẽ cả mô-đun hoặc tối ưu mạng tinh thể.
- **Checker** đếm từng set_id, xác nhận thứ tự và phép cứng qua khớp số phức, kiểm biên, dùng STRtree và khoảng cách đa giác trên bản khớp. Dựng lại toàn bộ 4.086.520 lượt đặt với [mã kiểm thứ hai](verify.py), khớp băm rồi kiểm phép quay từ đỉnh neo, biên và dwithin. Không có hình tròn để kiểm nghiệm thuật toán cho đường tròn thật.

![So sánh phân bố và số bộ tăng giảm](figures/results.png)

### Đối chiếu ghép cặp trên cùng file

{table('A|B|A thắng|Hòa|A thua|Δ n TB|Δ điểm %', [compare(a,b) for a,b in [('BL_area','BL_fixed'),('BL_length','BL_area'),('BL_OBB','BL_area'),('BL_union','BL_OBB'),('BL_exact','BL_union'),('mixed','BL_union'),('fill','mixed'),('fill_OBB','fill'),('pairs','fill_OBB'),('tile3','tile1')]])}

**Hàm ý.** Tăng số góc có thể làm lựa chọn tham lam sớm kém đi. Xếp lẫn nhiều bộ có lợi hơn hoàn tất tuần tự trong thí nghiệm này. BL_exact không đổi n trên cả 1.000 file và tốn thêm thời gian tiền xử lý. Chi phí giảm đỉnh cho NFP chưa được đo. Ghép cặp thua fill_OBB trên {', '.join(W.index[W.pairs<W.fill_OBB])}. Không suy rộng kết quả tile sang mọi phương pháp xếp tuần hoàn.

{sec(9)}

Phân nhóm theo thứ tự ưu tiên để mỗi file có đúng một nhãn. Complex lấy 10% tải đỉnh tại UB cao nhất, voids lấy phần còn lại có tỷ lệ lấp OBB thuộc 10% thấp nhất, dominant lấy tiếp nhóm tỷ trọng loại lớn nhất thuộc 10% cao nhất. Regular là phần còn lại. Đây là nhóm phục vụ kiểm thử. Tải cao và mật độ thấp là hai vấn đề riêng.

{table('Nhóm|File|Dùng TB tốt nhất|Dùng thấp nhất|Giải pairs TB (ms)',[[label,len(g),pct(G.loc[g.index].max(axis=1).mean()),pct(G.loc[g.index].max(axis=1).min()),f"{1000*M[(M.method=='pairs')&M.file.isin(g.index)].solve_s.mean():.2f}"] for label,g in D.groupby('stress')])}

{table('Áp lực|File|Giá trị|UB|n pairs|Dùng tốt nhất',[stress(a,b) for a,b in [('Số đỉnh','vertices_UB'),('Số bản','pieces_UB'),('Tỷ lệ nới','gap_buffer'),('Tỷ trọng lớn','largest_share'),('Lấp OBB thấp','box_fill'),('Đường kính','max_diameter')]])}

Trong [danh sách stress-test](stress_tests.csv), §set_000659.json§ chỉ đạt {vi(pct(G.loc['set_000659.json'].max()))} dù tỷ lệ nới do khe thấp nhất tập. Mỗi bộ chiếm {vi(pct(D.loc['set_000659.json','A_set']/9e6))} tấm vải. Riêng piece14 và piece7 đã chiếm hơn 43% diện tích một bộ. Nên thử thay cách ghép các loại lớn và tìm cách hoàn tất thêm một bộ trước khi tinh chỉnh mảnh nhỏ.

**Đề xuất.** Khởi tạo hai nghiệm pairs và fill_OBB rồi giữ nghiệm hợp lệ tốt hơn. Dành ngân sách tiếp theo cho tháo cụm, đổi bạn ghép và tìm n + 1. Xem [bảy quyết định thiết kế và sáu ablation](research_insights.md) để đối chiếu PoT, GFPack++, Huawei 2026 và Santa 2025. Chưa huấn luyện mô hình, dựng NFP thực, chạy SA hoặc GPU relaxation. Những hướng này cần thí nghiệm riêng để xác định lợi ích trong 120 giây. Không có kết luận tối ưu toàn cục.
"""
Path('EDA_Report.md').write_text(report.replace('§',chr(96)),encoding='utf-8')
