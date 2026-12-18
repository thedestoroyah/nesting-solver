from common import *
from docx import Document
from docx.shared import Pt,Cm,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from tabulate import tabulate
doc=Document()
sec=doc.sections[0]
sec.page_height=Cm(29.7);sec.page_width=Cm(21)
sec.left_margin=sec.right_margin=Cm(1.95)
sec.top_margin=Cm(1.85);sec.bottom_margin=Cm(1.8)
sec.header_distance=sec.footer_distance=Cm(.85)
normal=doc.styles['Normal']
normal.font.name='Arial';normal.font.size=Pt(10.6)
normal.paragraph_format.line_spacing=1.12
normal.paragraph_format.space_after=Pt(6)
for name,sz in [('Title',25),('Heading 1',18),('Heading 2',12.5)]:
    t=doc.styles[name]
    t.font.name='Arial';t.font.size=Pt(sz);t.font.bold=True;t.font.color.rgb=RGBColor(0,0,0)
    t.paragraph_format.space_before=Pt(6);t.paragraph_format.space_after=Pt(7)
    for node in list(t.element.xpath('.//w:pBdr')):node.getparent().remove(node)
head=sec.header.paragraphs[0]
r=head.add_run('IT HACKATHON 2026     /     HÌNH HỌC TÍNH TOÁN                                         NGHIÊN CỨU  02')
r.font.name='Arial';r.font.size=Pt(8);r.bold=True
ft=sec.footer.paragraphs[0];ft.alignment=WD_ALIGN_PARAGRAPH.RIGHT
r=ft.add_run('PHÂN TÍCH BỘ RẬP     /     THÁNG 12 NĂM 2026                              ')
r.font.size=Pt(8);r.font.name='Arial'
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');ft._p.append(field)
md=[]
def heading(x):
    if md:doc.add_page_break()
    doc.add_paragraph(x,style='Title' if not md else 'Heading 1')
    md.append(('# ' if not md else '## ')+x)
def sub(x):
    doc.add_heading(x,2);md.append('### '+x)
def para(x):
    doc.add_paragraph(x);md.append(x)
def note(x):
    r=doc.add_paragraph().add_run(x)
    r.font.size=Pt(9);r.italic=True;r.font.color.rgb=RGBColor.from_string('38545D')
    md.append('*'+x+'*')
def pic(name,caption,width=16.8):
    p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after=Pt(1)
    p.add_run().add_picture('figures/'+name+'.png',width=Cm(width))
    md.append(f'![{caption}](figures/{name}.png)')
    note(caption)
def table(title,body,weights=None):
    headers=title.split('|')
    rows=[headers]+[[str(x) for x in row] for row in body]
    md.append(tabulate(rows[1:],headers,tablefmt='github',disable_numparse=True))
    tb=doc.add_table(rows=len(rows),cols=len(headers))
    tb.alignment=WD_TABLE_ALIGNMENT.CENTER
    tb.autofit=False
    weights=weights or [1]*len(headers)
    for j,col in enumerate(tb.columns):col.width=Cm(17*weights[j]/sum(weights))
    for i,row in enumerate(rows):
        for j,txt in enumerate(row):
            cell=tb.cell(i,j)
            cell.width=Cm(17*weights[j]/sum(weights))
            sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'184866' if i==0 else ('E8F2F3' if i%2 else 'F6F8FA'))
            cell._tc.get_or_add_tcPr().append(sh)
            p=cell.paragraphs[0]
            p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(3);p.paragraph_format.line_spacing=1.04
            if j>0 and len(txt)<14:p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
            r=p.add_run(txt);r.bold=i==0;r.font.name='Arial';r.font.size=Pt(9.2)
            if not i:r.font.color.rgb=RGBColor.from_string('FFFFFF')
    r=doc.add_paragraph();r.paragraph_format.space_after=Pt(0);r.paragraph_format.line_spacing=Pt(5)
def num(v,d=1):return format(v,f',.{d}f').translate(str.maketrans('.,',',.'))
def pct(v,d=1):return num(v*100,d)+'%'
B=read('pieces')
F=read('family_summary')
M=read('performance')
Z=read('refine64')
labels=['Dải cong','Lồi khác','Lõm sâu','Lõm nhẹ','Nhiều hõm','Chữ nhật','Hình thang']
heading('Hình học và chiến lược xếp bộ rập')
para('Kết quả nổi bật trên 1.000 file huấn luyện là tăng số bộ bằng cách thay đổi bạn ghép và thứ tự xếp. Sau 64 lượt thử, mức sử dụng trung bình đạt 74,33%, tăng 2,01 điểm phần trăm so với pairs. Tổng cộng thêm 468 bộ trên 415 file. Giữ lại nghiệm cũ bảo toàn kết quả trên 585 file còn lại.')
table('Phương án|Bộ TB|Diện tích dùng|WA TB (mm²)',[[r.method,num(r.n,3),pct(r.util,2),num(r.WA,0)] for r in M[M.method.isin(['pairs','fill_OBB','refine64'])].iloc[::-1].itertuples()],[1.2,1,1.4,1.3])
pic('layouts','Hình 1. Trên set_000255.json, cùng tỷ lệ vẽ và cùng màu theo loại. Đây là một trong hai file tăng bốn bộ, mức tăng cao nhất của thử nghiệm.')
sub('Quyết định thiết kế')
para('Khởi tạo bằng ghép hai bản sao và xếp đồng thời nhiều bộ. Duy trì nghiệm dự phòng đã kiểm, nhắm thêm đúng một bộ rồi thay đổi cụm, thứ tự và góc. Nếu không tiến bộ, chuyển sang tìm kiếm trong vùng trống thực của đường bao.')
note('Phạm vi gồm train và một bộ kiểm thử tổng hợp riêng. Kết quả là số đo prototype trên máy cục bộ. Không có chứng nhận tối ưu hay kết quả checker chính thức.')
heading('01 Phương pháp và cách đọc kết quả')
sub('Mục lục theo chủ đề')
table('Phần|Nội dung|Nguồn số liệu chính',[
['02–03','Họ hình, kích thước và tỷ trọng','pieces.csv, sizes.csv'],
['04','Vùng lõm và sức chứa','pockets.csv'],
['05','Mẫu hình và chuyển cấu hình','scale_control.csv, transfer.csv'],
['06–07','Cặp, cụm và cấu trúc lặp','compatibility.csv, clusters.csv'],
['08','Tìm thêm một bộ','bottlenecks.csv, repairs.csv'],
['09–10','Đối chứng và ngân sách','performance.csv, anytime.csv'],
['11','Hình tròn và giới hạn đề','synthetic_results.csv'],
['12','Thời gian, RAM và sai số','micro.csv, json_io.csv'],
['13','Kiến trúc đề xuất','Algorithm_Recommendations.md']],[.65,2.2,2.2])
sub('Tiêu chí để ghi nhận một bộ')
para('Theo đề vòng loại ngày 02/12/2026, một bộ phải đủ quantity của từng ID. Trên tấm 6.000 × 1.500 mm, WA = 9.000.000 − n × A_bộ. Mỗi file có cùng trọng số khi tính trung bình. Chênh lệch WA dưới 0,01 mm² xét thời gian. Dùng quy tắc bảo thủ khi nghiệm sai hoặc quá 120 giây là n = 0.')
para('Đỉnh gốc được xoay và tịnh tiến theo đúng thứ tự. Không lật hoặc đổi tỷ lệ. Kiểm phép khớp số phức, biên đóng và khoảng cách Euclid giữa mọi cặp có thể vi phạm. Cho phép chạm biên. Khe danh nghĩa 1 mm, sai số kiểm 10⁻⁶ mm. Tọa độ tâm và bán kính dùng riêng cho hình tròn.')
sub('Đối chứng và giới hạn')
para('Đã đọc đề, báo cáo, mã và 22 CSV Phase 1. Hai baseline được chạy lại, cả 2.000 mã băm bố cục trùng với lần trước. Sàng lọc 24 file, sáu file mỗi nhóm stress, rồi đo toàn train. Phép thử kéo dài 110 giây chỉ dùng bốn file. Seed gốc 2026. Không dùng tên file để chọn nghiệm.')
note('Các bảng dùng mm và mm² nếu không ghi đơn vị khác. Số liệu CSV giữ độ chính xác tính toán. Chỉ các bảng trình bày làm tròn. Các đường dẫn và lệnh chạy có trong README.md.')
heading('02 Họ hình nào chiếm nhiều vật liệu')
pic('families','Hình 2. Sáu chữ số là phần số của set_XXXXXX.json. Hình giữ đúng tỷ lệ hai trục trong từng ô. Dài hẹp là thuộc tính có thể đồng thời thuộc một họ khác.')
table('Họ|Loại|Bản sao|Vật liệu|Hao hộp|Tự ghép tốt',[[l,r.types,r.copies,pct(r.material),pct(r.loss),pct(r.self_win)] for l,r in zip(labels,F.itertuples())],[1.4,1,1,1,1,1.25])
para('Hao hộp là tỷ trọng trong tổng Σq(OBB − A), không phải diện tích thừa bắt buộc. Họ nhiều hõm chiếm 79,1% vật liệu và 82,2% hao hộp. Ghép chính xác đường bao của họ này đáng ưu tiên hơn việc tối ưu thêm các chữ nhật.')
sub('Quy tắc phân họ')
para('Trên lưới 0,001 mm, bỏ đỉnh thẳng hàng chính xác để nhận ra tứ giác. Chữ nhật có hai cặp cạnh đối song song và một góc vuông. Hình thang ở đây gồm các tứ giác lồi khác có cạnh đối song song, kể cả hình bình hành. Còn lại là lồi khác.')
para('Trong nhóm lõm, ưu tiên dải cong nếu solidity < 0,65 và aspect > 3. Sau đó chọn họ nhiều hõm nếu có từ hai vùng, mỗi vùng đạt 1% diện tích mảnh. Với phần còn lại, ngưỡng lõm sâu là 1 − solidity ≥ 0,10. Đây là quy ước phân tích. 1.219 loại có aspect ≥ 8.')
note('Tự ghép tốt nghĩa là có ít nhất một phương án giảm tổng diện tích hai OBB, chưa xét các mảnh khác. Xem family_summary.csv.')
heading('03 Kích thước quyết định thứ tự xếp')
pic('size','Hình 3. Chiều rộng Feret là độ trải nhỏ nhất theo pháp tuyến các cạnh bao lồi. Biểu đồ phải xếp loại theo q × diện tích, không theo diện tích của một bản.')
table('Nhóm|Loại|Bản sao|Vật liệu|Hao hộp|Kẹt đầu',[[int(r['size']),int(r.types),int(r.copies),pct(r.material),pct(r.loss),pct(r.first_rate)] for _,r in read('size_summary').iterrows()])
para('K-means chia bốn cụm trên log diện tích, chiều dài OBB và bề rộng Feret, chuẩn hóa từng cột, đánh số theo trung vị diện tích. Không có ngưỡng diện tích đơn lẻ phân tách hết các cụm. Nhóm 2 chứa 987 mảnh dài hẹp theo loại. Nhóm 4 chiếm 79,5% vật liệu. Nhóm 3 thường gây kẹt đầu hơn nhóm 4.')
para('Trong cùng file, trung vị tỷ lệ diện tích lớn nhất trên nhỏ nhất là 153,19 lần. Trung bình ba mức tích lũy Top 1, 2, 3 đạt 35,75%, 57,98% và 72,49%. Nhóm dưới 10% diện tích mảnh lớn nhất chỉ chiếm trung bình 4,97% vật liệu. Dù vậy, thiếu một bản nhỏ vẫn có thể làm mất cả bộ.')
sub('Phân biệt độ cong và số đỉnh')
para('Độ cong rời rạc dùng tổng trị tuyệt đối góc đổi hướng chia chu vi, đơn vị độ/mm. Đếm chỗ nhô bằng số lần rẽ lồi trên 30°, chỉ là chỉ báo. Dải cong có trung vị 41 đỉnh phản xạ, solidity 0,417 và rectangularity 0,316. Họ nhiều hõm có tới 54 đỉnh phản xạ nhưng solidity 0,877. Vì vậy không dùng riêng số đỉnh lõm để xếp hạng khó.')
note('distributions.csv chứa các phân vị theo loại, bản sao và file, gồm góc trong cực trị, bề rộng, compactness, diện tích, AABB, OBB và đường kính. size_family.csv lưu giao các nhóm.')
heading('04 Bao nhiêu hõm thật sự dùng được')
pic('pocket','Hình 4. Hõm số 0 của set_000285.json / piece0 nhận bốn bản piece8. Nét đứt là bao lồi. Số bản có thể lấy từ nhiều bộ. Phép thử cục bộ chưa phân phối quantity cho cả tấm.')
table('Điều kiện|Vùng|Tỷ lệ trên mọi hõm',[[l,n,pct(n/35167)] for l,n in [('Có diện tích dương',35167),('Còn diện tích sau khe',18264),('Đặt trọn ít nhất một mảnh',5223),('Đặt được hai mảnh trở lên',2012),('Đạt trần thử bốn mảnh',438)]],[2,1,1.4])
para('Lấy từng thành phần có diện tích dương của bao lồi trừ đa giác trên lưới nguyên. Đối chiếu tổng diện tích với chênh lệch bao lồi. Miệng là dây nối hai điểm chạm bao, độ sâu là khoảng cách vuông góc lớn nhất tới đường miệng. Hướng mở là pháp tuyến hướng ra, tính ngược chiều kim đồng hồ từ trục x.')
para('Tính đường tròn nội tiếp lớn nhất bằng tâm nội tiếp tam giác hoặc GEOS với dung sai 0,01 mm. Thử hình vuông trong tròn và chữ nhật dọc miệng có tỷ lệ 2, 4, 8, 16, 32. Đây là kích thước khả thi, chưa tối đa. Trừ vùng đệm 1 mm quanh chủ thể, không thu hẹp miệng nhân tạo. Biên đệm dùng 32 đoạn mỗi góc phần tư nên diện tích và bán kính sau khe là ước lượng.')
para('Thử mảnh nhỏ trước, hai hướng OBB theo miệng, tâm đường tròn và lưới 7 × 5. Kiểm toàn bộ mảnh trong hõm và khoảng cách tới chủ thể cùng các mảnh đã chọn trên đường gốc. Tổng diện tích lấp được bằng 9,07% diện tích hõm. Các vùng còn lại có thể cần ghép một phần hoặc góc khác.')
para('Khi tính cả mảnh chủ, 4.262 trong 5.223 cách lấp trọn có đủ bản sao ngay trong một bộ. Có 737 cách cần ít nhất hai bộ, 136 cần ba và 88 cần bốn. Đây là một lý do nên tìm bạn ghép trên tổng số bản của nhiều bộ trước khi gán set_id.')
note('pockets.csv lưu từng vùng. pocket_placements.csv lưu góc và vị trí đỉnh đầu. pocket_demand.csv đối chiếu lượng bản cần có với quantity của từng loại.')
heading('05 Mẫu hình lặp và giới hạn tái sử dụng')
pic('scale','Hình 5. Bên trái so hai cách chọn ứng viên, cùng tám mẫu mỗi truy vấn. Bên phải đường ngang là khe 1 mm. Điểm cam chưa đạt khe sau khi chuyển cấu hình.')
sub('Đối chứng cho giả thuyết mẫu cơ sở')
para('Giữ nguyên chia 800/200 file của Phase 1. Trong 2.341 truy vấn, chọn tám láng giềng train cùng số đỉnh theo đặc trưng so với tám mẫu ngẫu nhiên cùng số đỉnh. Khớp tâm, dịch vòng, xoay và tỷ lệ trong phân tích. Dùng sai lệch đỉnh lớn nhất trên đường kính. Dưới ngưỡng 0,1% có 2.246 trường hợp với láng giềng, chỉ 461 với đối chứng.')
para('P5, trung vị và P95 hệ số tỷ lệ lần lượt là 0,770, 1,017 và 1,354. Góc khớp tuyệt đối trung vị 0,001°. Dữ liệu phù hợp giả thuyết dùng lại mẫu và đổi kích thước. Chưa xác định được quy trình sinh, số mẫu gốc hay một cơ chế xoay ngẫu nhiên. Phân chia ngẫu nhiên có thể khiến mô hình học thuộc họ.')
table('Chuyển tự ghép|Truy vấn|Đạt ngay|Sau sửa',[
['Hệ số < 1',1096,570,1096],['Hệ số ≥ 1',1245,1212,1241],['Tổng',2341,1782,2337]],[1.7,1,1,1])
para('Chuyển góc và nhân vectơ dịch chuyển với tỷ lệ ước lượng, luôn đặt đúng đỉnh gốc của hình đích. Thử tăng độ dời thêm 0,25 đến 4 mm theo tia tâm hộp quy ước. Khi hệ số nhỏ hơn 1, khe tuyệt đối dễ bị co dưới chuẩn. Sau sửa còn bốn ca thất bại. Mật độ trung bình 84,48% khi tính thất bại bằng 0, so với 84,70% tìm lại từ đầu.')
note('Có thể dùng mẫu gần để xếp hạng góc. Cache va chạm phải gắn với đường bao đúng kích thước, hướng, điểm neo và khe. Xem transfer.csv và scale_control.csv.')
heading('06 Cặp nào đáng thử trước')
pic('matrix','Hình 6. Mỗi ô là tỷ lệ có lợi trên các cặp cùng file thuộc hai họ. Ma trận đối xứng gồm cả tự ghép. Hình thang và chữ nhật ít có khoảng trống nội tại để thu hồi.',15.7)
para('Mở rộng 77.671 cặp thành 466.026 cấu hình. Thử OBB và góc tương đối bổ sung 0°, 90°, 180°, 270°, rồi căn cạnh dài nhất của từng hình với trục x ở hai hướng. Mỗi hướng dùng biên theo dải 2 mm và tối đa 13 độ lệch. Giữ riêng kích thước, góc, tọa độ và khe mỗi hướng, kể cả phương án không tiết kiệm.')
table('Cặp|Số cặp|Tiết kiệm|Mật độ TB',[[name,int(r['count']),pct(r.benefit),pct(r.density)] for name,(_,r) in zip(['Lõm và lõm','Lồi và lõm','Lồi và lồi','Lớn và lớn','Lớn và nhỏ','Nhỏ và nhỏ'],read('pair_groups').head(6).iterrows())],[1.6,1,1,1])
para('Mọi cấu hình lưu đều có khe vector ≥ 1 mm. Đây là tỷ lệ hợp lệ sau chọn phương án bảo thủ từng hướng. Có 30.748 cặp giảm diện tích so với tổng hai OBB hơn 10⁻⁶ mm². Lớn gồm cụm kích thước 3–4. Khi tỷ lệ diện tích nhỏ/lớn ≤ 0,1, tỷ lệ có lợi là 63,66%, nhưng chỉ 9,04% ở khoảng trên 0,25 tới 0,5.')
note('poses.csv nối compatibility.csv bằng pair. pocket_use đo phần của toàn bộ hõm bên lớn bị mảnh nhỏ chiếm, guest_inside đo theo diện tích mảnh nhỏ. Đây là hai mẫu số khác nhau.')
heading('07 Lặp theo cặp hay đóng cụm lớn')
pic('groups','Hình 7. Hai cụm thật được chọn theo mức tiết kiệm hộp. ID là phần số sau piece. Mỗi cụm chỉ dùng xoay và dời, có thể cần bản sao từ nhiều bộ.')
para('Tự ghép tiết kiệm hộp ở 60,16% trường hợp, so với 35,98% khi khác loại. Ghép cùng họ đạt 42,36%, khác họ đạt 38,05%. Thử lặp một ô cặp có khe theo hàng và cột trên cả tấm, 4.658/11.593 loại đặt được nhiều bản hơn lặp ô đơn tốt nhất. Đây là sức chứa đơn loại theo công thức bước lưới, chưa phải số bộ.')
sub('Thu hẹp khe và ghép thêm mảnh')
para('Từ cặp Phase 1, thử trượt theo đường nối trung bình đỉnh với chín bước chia đôi. Giữ điểm cuối đã kiểm. Phân loại đường nối ngắn nhất được 67.589 đỉnh–cạnh, 6.098 đỉnh–đỉnh và 3.984 trường hợp cạnh song song theo dung sai góc. Với đường bao lõm, kết quả phụ thuộc tiếp điểm GEOS trả về. Có 401 cặp tăng diện tích hộp sau trượt. Luôn giữ phương án trước khi sửa.')
para('Từ tối đa 2T cặp tiết kiệm nhất, thêm từng mảnh theo biên trên của cụm, chỉ nhận khi tiết kiệm tăng. Đo được 21.458 cụm ba và 18.877 cụm bốn, mật độ trung bình 76,97% và 75,75%. Có 24.679 cấu hình có tỷ lệ diện tích nhỏ nhất/lớn nhất dưới 0,1. Cùng một hình có thể tham gia nhiều cấu hình. Không cộng trực tiếp lợi ích của chúng.')
sub('Dự đoán cặp có lợi')
para('Random forest 48 cây sâu tối đa 10 đạt ROC AUC 0,958 và average precision 0,939 trên 200 file validation có tỷ lệ dương 39,33%. Hoán vị tỷ lệ kích thước làm giảm AUC nhiều nhất, sau đó là rectangularity của mảnh lớn. Mô hình dự đoán tiết kiệm hộp, chưa được đưa vào solver hay thử trên họ mới.')
note('Nguồn gồm periodic.csv, contacts.csv, clusters.csv, predictors.csv và predictions.csv.')
heading('08 Vì sao chưa thêm được một bộ')
pic('blocked','Hình 8. Cam là các file có tổng hộp vượt diện tích tấm ở mục tiêu n + 1. Biểu đồ phải lấy số loại thuộc cụm kẹt đầu chia số loại trong họ. Một cụm có thể chứa hai loại.')
para('Dùng n của pairs, dựng lại đúng danh sách tham lam cho n + 1. Tất cả 1.000 file còn đủ diện tích vật liệu theo lý thuyết, trung vị dư 2,04 m². Riêng 352 file đã vượt diện tích tấm khi cộng các hộp được chọn, ngay cả trước khe. Chỉ loại được cách đóng hộp đó, không loại được mọi nghiệm.')
para('Tại lúc dừng, trung vị diện tích chưa phủ là 2,50 m². Đo bảo thủ trên ô 10 mm ngoài hộp đã nới khe chỉ còn 0,43 m². Trung vị 10 thành phần liên thông bốn hướng. Cạnh x và y của chữ nhật trống lớn nhất có trung vị lần lượt 2.790 và 60 mm. Có 26 file vẫn lọt cụm đầu bị từ chối trong chữ nhật này. Skyline có thể bỏ qua hốc nằm dưới đường chân trời.')
table('Can thiệp từ đầu tại n + 1|Lượt tối đa|File đạt',[
['Tháo toàn bộ cặp',1,5],['Thêm hướng vuông góc của bạn ghép',1,29],['Đổi thứ tự, giữ nguyên thành phần',12,138],['Đổi thứ tự, bạn ghép và số cụm',12,325],['Hợp của bốn thí nghiệm','',359]],[3,1,1])
para('Ưu tiên xử lý dải cong. Có 117/381 loại dải cong góp mặt trong cụm kẹt đầu. Ngược lại, 93,4% loại kích thước nhóm 1 chưa được xếp đủ khi dừng, phần lớn do xếp sau. Không quy mọi thiếu hụt cho mảnh cuối danh sách. Các can thiệp chạy lại từ đầu, chưa thử tháo cục bộ trên bố cục đang có.')
note('Các nhóm thành công giao nhau. Đổi bạn ghép đồng thời thay cách phân bổ và hướng, nên chưa tách được đóng góp riêng. Xem missing.csv, bottlenecks.csv, repairs.csv.')
heading('09 So sánh trên 1.000 file')
table('Biến thể|Bộ TB|Dùng|WA TB|Thắng|Hòa|Thua',[[r.method,num(r.n,3),pct(r.util,2),num(r.WA,0),r.wins,r.ties,r.losses] for r in M.itertuples()],[1.6,1.1,1.1,1.5,.9,.9,.8])
para('Thắng, hòa, thua theo số bộ so với pairs trên cùng file. Mọi cấu hình đều qua kiểm tra. Hai baseline của Phase 1 giữ nguyên mã. Các phương án mới cùng dùng skyline và hai hướng hộp. Khi bằng y rồi x, thứ tự xét góc có thể làm group khác fill_OBB.')
sub('Tách ảnh hưởng của các lựa chọn')
para('sequential xếp hết từng bộ. round lần lượt lấy một bản mỗi loại còn thiếu trong từng bộ. group gom tất cả bản theo loại, giảm dần theo diện tích, no_fill bỏ lấp hốc. Gom loại tăng 1,338 bộ/file so với sequential. Lấp hốc thêm 0,113 bộ/file khi so group và no_fill.')
para('self chỉ ghép cùng loại. wide cho bạn ghép thêm hai hướng vuông góc. hard ưu tiên cụm dài và khó lấp, reserve giữ riêng một nửa làm tròn xuống của các bản nhỏ. Hai biến thể này dựa trên wide. multi cho phép cụm ba và bốn. Cụm lớn thắng 193 file nhưng thua 169 file so với pairs. Số bộ trung bình bằng nhau trong khi tổng WA tăng vì giá trị một bộ khác nhau giữa các file.')
para('refine64 lấy nghiệm tốt hơn của pairs và fill_OBB rồi thử đúng 64 lần ở mục tiêu đang giữ cộng một. Xáo thứ hạng tiết kiệm và thứ tự xếp, thay tỷ lệ bản được ghép, cho phép cụm 2–4. Chỉ tăng n khi xếp đủ. Giữ nghiệm dự phòng giải thích vì sao không có file thua. Đây là hiệu quả của tổ hợp thay đổi.')
note('benchmark.csv và refine64.csv có delta và W/T/L theo cả hai đối chứng. Đơn vị WA là mm². Mức tăng 468 bộ không đồng nghĩa mỗi file tăng 0,468 bộ khả thi.')
heading('10 Ngân sách tìm kiếm và điểm dừng')
pic('budget','Hình 9. Phân bố thay đổi n trên 1.000 file và bốn đường theo thời gian. Hai đường gần 77,4% gần như trùng nhau. Trục thời gian dùng thang log.')
para('Trên 1.000 file, sau 1, 4, 12, 32 và 64 đề xuất, trung bình có lần lượt 16,860, 17,056, 17,161, 17,236 và 17,272 bộ. Từ 32 lên 64 lần chỉ thu thêm 36 bộ tính gộp. Tới đây nên thử thay cấu trúc thay vì chỉ tăng số lần xáo.')
table('File|1 s|5 s|10 s|30 s|60 s|110 s|Lượt thử',[[file[4:10],*g.n.tolist(),num(g.attempts.iloc[-1],0)] for file,g in read('anytime').groupby('file')],[1,.7,.7,.7,.7,.7,.85,1.3])
para('Chọn ngẫu nhiên một file mỗi nhóm độ khó Phase 1, seed 2026. Phiên dài khởi tạo thêm wide và multi trước khi xáo. Mỗi lần cải thiện phải qua checker. Bốn file đều dừng tăng trước một giây. Hạn chót mỗi mốc chừa 30 ms. Không có căn cứ để tuyên bố toàn bộ train bão hòa sau một giây.')
sub('Kết quả refine64 theo nhóm file')
table('Nhóm|File|Dùng TB|Tăng bộ TB|Tỷ lệ thắng',[[r.group,r.cases,pct(r.util,2),num(r.gain,3),pct(r.win)] for r in read('strata').query('axis=="stress" and method=="refine64"').itertuples()],[1.4,1,1,1.4,1.4])
para('Nhóm voids có tỷ lệ lấp OBB thấp vẫn đạt mật độ thấp nhất. Nhóm complex có nhiều đỉnh lại hưởng lợi nhiều từ xáo thứ tự. Tách tải tính toán và mức khó tăng n khi chọn thuật toán tiếp theo.')
note('anytime.csv lưu thời điểm có nghiệm và số lần thử. strata.csv phân nhóm thêm theo họ và kích thước loại chủ đạo cùng tứ phân vị diện tích bộ.')
heading('11 Kiểm thử riêng với hình tròn')
pic('circles','Hình 10. Bố cục synthetic của equal.json và many_circles.json. Màu xanh là đường tròn giải tích, màu cam là đa giác gốc.',14.2)
table('Ca tổng hợp|Đối chứng|Biến thể|Số bộ',[
['equal','Lưới vuông','Lục giác','28 → 31'],['radii','Hộp đa bán kính','Lai','11 → 12'],['many_circles','Hộp kết hợp','Lai','12 → 14'],['few_circles','Hộp kết hợp','Lai','22 → 20'],['limit','Hộp kết hợp','Lai','40 → 40'],['tight','Dư khe','Đúng khe','0 → 1']],[1.5,1.7,1.2,1])
para('Tạo 14 đầu vào riêng, đo 39 lượt. limit đạt 30 loại, 40 bản và có đa giác 256 đỉnh. peaks có cạnh ngắn, góc nhọn, dải hẹp, ngôi sao và hình tròn bán kính 1 mm. edge cho bán kính 750 mm, oversize cho 751 mm và không có nghiệm dương. Không dùng synthetic để ước lượng tần suất test ẩn.')
para('Với cùng bán kính, lưới lục giác lệch nửa bước và bước dọc bằng √3/2 bước ngang. Hỗn hợp dùng hộp ngoại tiếp theo diện tích giảm dần. mixed_radius bật lấp hốc. hybrid tách hình tròn bán kính ≤ 92 mm để thử trên lưới sau. Với r < 5 mm, chỉ thử dọc hai mép ngang. Kết quả few_circles cho thấy cần giữ đối chứng.')
para('Kiểm tâm cách biên ít nhất r, khoảng cách tâm–tâm trừ hai bán kính và khoảng cách tâm–đa giác đặc trừ r. Ca tight thất bại khi chừa 1,00001 mm. Kiểm riêng hai miếng 6.000 × 749,5 mm cách đúng 1 mm đạt một bộ, lưu làm nhân chứng, không sửa điểm benchmark.')
note('synthetic_results.csv và thresholds.csv ghi rõ các phương án. Thử 12 tổ hợp ngưỡng, cả ba loại cặp đều chấp nhận 0,9999995 mm theo ε và từ chối 0,999998 mm.')
heading('12 Thời gian và độ tin cậy số')
table('Phương án|TB|P50|P95|P99|Max|RAM',[[r.method,*[num(v,2) for v in [r.mean,r.median,r.p95,r.p99,r.maximum]],num(r.peak,1)] for r in M.itertuples()],[1.5,1,1,1,1,1,1])
note('Thời gian bằng ms, gồm đọc, tìm nghiệm và kiểm. RAM là đỉnh working set tích lũy của tiến trình tính bằng MiB, không tách được theo thuật toán. Mã đã làm nóng. Máy Ryzen 5 6600H, Windows 11. Một lượt mỗi file, có tác vụ phân tích chạy đồng thời.')
para('Phase 1 đo bằng perf_counter theo giây. Nhân 1.000, pairs từ 11,86 ms trong lần cũ lên 13,64 ms khi đo lại, nhưng toàn bộ băm nghiệm trùng khớp. Với refine64, riêng chuyển sang chuỗi JSON trung bình 42,87 ms, đọc lại và dựng mảng 20,55 ms, kiểm lại 7,95 ms. Tổng trung bình cộng các công đoạn khoảng 139 ms, chưa tính ghi đĩa và khởi động.')
para('Trên 24 file sàng lọc, chỉ mục STRtree giảm 2.359.841 phép đo xuống 2.606 với cùng kết luận hợp lệ. Tổng thời gian 18,65 s so với 0,064 s cho lõi khoảng cách và lọc. Với pairs, tương quan hạng của thời gian giải với số loại là 0,75, số đỉnh bộ 0,52, số cạnh ngắn theo loại 0,35 và độ lõm trung bình 0,06. Thời gian kiểm với số bản đặt có ρ = 0,60.')
para('Trung vị phân rã tam giác ràng buộc GEOS là 214,6 µs cho loại lõm và 18,6 µs cho loại lồi. Tương quan số đỉnh với chi phí này là 0,93. Giản lược 0,25 mm tốn 99,1 và 21,2 µs. Tạo 24 góc của một loại lõm mất 374 µs, 240 lần đọc cache khoảng 11 µs. Đây là phép đo riêng từng thao tác, chưa đo tốc độ NFP.')
para('Xoay rồi dời và đảo ngược cho sai số lớn nhất 5,49 × 10⁻¹³ mm. Làm tròn 3 số lẻ có thể lệch 0,000707 mm, vượt ε. Sau ghi đọc JSON chín số lẻ, cả 407.714 bản của refine64 đều qua kiểm, sai lệch lớn nhất dưới 7,08 × 10⁻¹⁰ mm.')
heading('13 Thiết kế solver trong 120 giây')
para('Ưu tiên tạo nghiệm hợp lệ sớm, sau đó tối ưu số bộ hoàn chỉnh. Mật độ cặp dùng để chọn nước đi. Khi hai cách ghép cho cùng n, chỉ giữ cách phức tạp hơn nếu nó làm tăng cơ hội hoàn tất bộ tiếp theo.')
sub('Điều đã đo được')
table('Giả thuyết|Kết quả đối chứng|Quyết định',[
['Gom nhiều bộ tốt hơn tuần tự','group tăng 1,338 bộ/file','Xếp theo loại và lượng còn thiếu'],
['Bắt buộc cụm lớn luôn tốt','multi có WA trung bình cao hơn pairs','Cho phép tháo cụm'],
['Giữ một nửa mảnh nhỏ luôn giúp','reserve thua pairs ở 41 file, thắng 25','Dự trữ theo hốc thực'],
['Mẫu gần cho phép chuyển ngay','559 trên 2.341 tự ghép vi phạm khe','Chuyển góc, tính lại vị trí'],
['Xáo có dự phòng giúp tăng n','refine64 thêm 468 bộ trên train','Dùng làm khởi tạo'],
['Cứ chạy dài sẽ tăng điểm','Bốn file không tăng từ 1 tới 110 giây','Theo dõi đình trệ từng file']],[1.45,1.7,1.5])
sub('Lịch thử tiếp theo')
para('0–2 giây. Kiểm schema và khả năng lọt bề ngang. Chuẩn hóa nội bộ, giữ nguyên bản gốc. Khởi tạo pairs, fill_OBB, refine64. Có đường tròn thì thử cả lưới và hỗn hợp trước khi khóa cấu hình.')
para('2–20 giây. Nhắm n + 1. Thử ưu tiên tự ghép, cụm thay thế và chuyển hướng nhóm kẹt đầu. Khi tổng hộp vượt tấm, đổi hình cụm thay vì chỉ đổi thứ tự. Khi có hốc lọt hộp, ưu tiên sửa thuật toán tìm vị trí.')
para('20–105 giây. Thử tháo cục bộ, trượt tiếp xúc, xoay liên tục quanh biên và NFP theo nhu cầu. Spatial hash hoặc STRtree lọc từ xa. Khi đình trệ, đổi nhóm mảnh hoặc kết thúc sớm nếu thời gian là tiêu chí phụ.')
para('105–120 giây. Phục hồi đỉnh, kiểm tọa độ sau tuần tự hóa, đối chiếu số bản và lưu nghiệm dự phòng. Điều chỉnh quỹ dự trữ theo máy chấm. Không dồn lần kiểm đầu tiên tới cuối.')
note('Đây là lịch đề xuất. Chưa benchmark NFP, SA, học tăng cường hoặc GPU. Báo cáo không khẳng định tối ưu hay suy rộng sang test ẩn. Xem Research_Insights.md và README.md để tái lập.')
doc.core_properties.title='Hình học và chiến lược xếp bộ rập'
doc.core_properties.author='IT Hackathon 2026'
doc.save('EDA_DeepDive_Report.docx')
Path('EDA_DeepDive_Report.md').write_text('\n\n'.join(md)+'\n',encoding='utf8')
