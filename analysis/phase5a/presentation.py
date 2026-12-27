"""Narrative for the locked v1 inputs. Bind claims to a reviewed table fingerprint."""
import json
from .figures import render
from .inputs import check, sha


def publish(dest,x,t):
    manifest = json.loads((dest/'RESEARCH_FULL24_MANIFEST.json').read_bytes())
    # Prose below was reviewed against this exact set of aggregate tables.
    check(sha(json.dumps(manifest['tables'],sort_keys=True).encode()) ==
          '134325e99d7666cefa07d81f619dcc0895de92139978897e2e7778b5dee82230',
          'Tables changed. Review findings before publishing.')
    def write(name,text):
        (dest/(name+'.md')).write_text(text.strip()+'\n',encoding='utf8')

    def table(name):
        df = t[name].round(6)
        return '| '+' | '.join(df.columns)+' |\n|'+'---|'*len(df.columns)+'\n'+'\n'.join(
            '| '+' | '.join(map(str,row))+' |' for row in df.itertuples(index=False,name=None))

    render(dest,x,t)
    write('FULL24_INTEGRITY_AUDIT',"""# research_full24_v1 · kiểm định kỹ thuật
Kiên cấp quyền mô tả sau đánh giá. Nguồn 1B ghim bằng SHA256.json, dùng calendar, exceptions và observations_full của từng partition. Kiểm tra lịch 25 ngày, loại duy nhất 23/11, ngày ICT, 12 ID registry, 37 mốc 16:00–19:00, 8 đường. Không có operational. Kiểm tra kiểu theo dictionary 2A, thời điểm, bất biến thuộc tính, 83 trường gốc và 7 mask. So train và test từng ô sau sắp xếp, validation theo byte chuẩn của refit. Dữ liệu xếp theo ngày, giờ và ID. Sidecar provenance nối bằng observation_id.
\x20
"""+table('integrity')+"""

missed, partial, complete đếm phiên ngày × mốc. is_* đếm hàng. Các tổng cộng được đối chiếu theo phần, số hướng và mốc là cardinality. Forecast chỉ đếm khóa đích từ 16:15 đến 19:00 và valid_ci tương ứng. Không sinh dự báo. Xem TEST_RESULTS.json và manifest.

## Tái tạo từ gốc dự án trong môi trường .venv-analysis đã cài requirements-analysis.txt
Giữ nguyên snapshot, các bản analytical đã khóa và báo cáo 2B, 3A. Chọn tên thư mục mới. Cần quyền đọc nội bộ.

```powershell
$env:PYTHONPATH='analysis'
.\\.venv-analysis\\Scripts\\python.exe -B -X utf8 -m analysis.phase5a --name phase5a_replay_01
```
Không có bước ngẫu nhiên. So SHA từng bảng trong hai manifest. Chỉ nhận lần chạy hoàn tất có TEST_RESULTS PASS và SHA256SUMS.""")
    write('DATA_QUALITY_REPORT',"""# P5-01 · chất lượng
Không mất khóa trong 24 ngày. 883 mốc complete, 4 partial và 1 missed trong 888 mốc. Complete mô tả trạng thái thu 13 hướng nguồn, không bảo đảm đủ chỉ tiêu trên main12. Partial ngày 19/11 16:00, 28/11 16:10, 01/12 16:45, 02/12 16:00. Giữ 12 hàng missed ngày 26/11 16:00.

"""+table('reasons')+"""

Phân loại theo thứ tự Phase 2A. raw_withheld là có CI thô nhưng thiếu CI được phát hành. qc_block là cờ chặn chất lượng. Không khẳng định nguyên nhân ngoài mã nguồn. Không có giá trị hiện hữu sai miền. Xem quality_day, quality_direction, quality_slot, quality_session, quality_capture.
\x20
Trong 288 hướng-ngày có 91 đủ CI (3367 hàng), 76 đủ tốc độ (2812), 236 đủ thời tiết (8732), 60 đủ đồng thời (2220). Mẫu chính giữ 10221, 10017 và 10604 giá trị tương ứng. Lọc phiên đủ có thể chọn thiên lệch theo hướng và ngày.""")
    write('DESCRIPTIVE_STATISTICS',"""# P5-02 · thống kê mô tả
CI không thứ nguyên, Speed km/h, Rain mm trong cửa sổ 900 giây. Đếm từng khóa hợp lệ theo mask, SD mẫu, phân vị tuyến tính, skew hiệu chỉnh. equal_day và equal_route lấy trung bình các trung bình nhóm. Không cộng cửa sổ mưa, không thay thế ô thiếu, giữ ngoại lệ.

"""+table('description')+'\n\n## Theo loại ngày\n\n'+table('week'))
    write('EDA_FINDINGS',FINDINGS)
    write('PHASE5B_READINESS',"""# Sẵn sàng cho rà soát Phase 5B
Chưa thực hiện suy diễn. Khóa định nghĩa và hướng hiệu trước khi tính. Giữ đồng thời mọi hướng và giờ khi lấy lại ngày theo loại ngày. Xem xét phụ thuộc liên ngày, bỏ từng cuối tuần. Đối chiếu trọng số, mẫu đủ và mẫu chính. Kiểm tra hỗ trợ cặp, mưa theo ngày và cửa sổ, Pearson/Spearman, lag đúng khóa không bắc cầu thiếu. Với hạ tầng thử bỏ từng đường. Không coi 10656 hàng độc lập. Những mốc chọn trên train hay toàn kỳ là khám phá. Không dùng kết quả để điều chỉnh ML hoặc trộn nguồn vận hành.""")


FINDINGS = """# P5-01–08 · kết quả mô tả trong 24 ngày
Các bảng ở tables/, hình ở figures/. Không suy rộng cho toàn thành phố hay ngoài 16:00–19:00. Full24 chứa train nên chỉ so sánh độ ổn định. Riêng 16:00 có 23 ngày, các mốc còn lại có 24 ngày. Cực trị lấy trên toàn bộ mốc có số liệu, chia đều trọng số nếu đồng hạng. Cửa sổ 15 phút gồm ba mẫu mỗi 5 phút, không nội suy sau 19:00. Các khoảng 16:00–16:55, 17:00–17:55 và 18:00–19:00 có CI gộp 0,32144, 0,38030 và 0,36693 (thirds).

| Câu hỏi | Bằng chứng, mẫu số và cách gộp | Ý nghĩa, giới hạn và bước 5B |
|---|---|---|
| Nên chỉ giữ phiên đủ? | quality_session, hình 01–02. Chỉ 60/288 hướng-ngày đủ đồng thời, mất 7720/9940 hàng hợp lệ chung nếu lọc. | Giữ mask riêng. Thiếu có thể có cấu trúc, so độ nhạy theo phiên. |
| Mức điển hình có đổi? | description, hình 03. CI gộp 0,35778 → 0,35647 (5948 → 10221), tốc độ 18,252 → 18,165 km/h (5840 → 10017). | Duy trì gần mức train. So cân bằng hướng vì cỡ mẫu khác nhau. |
| Trong phiên biến đổi thế nào? | profile, hình 04–05. Trung bình hướng từng mốc rồi bình quân ngày có số liệu. CI 16:00 / 17:55 / 19:00 là 0,3093 / 0,3947 / 0,3369. Tốc độ 19,24 / 16,30 / 18,72 km/h. Tại đỉnh có 271 CI và 264 tốc độ. | Cả hai cực trị giữ mốc train. Kiểm tra thành phần hướng và ngày thiếu, không ngoại suy sau 19 giờ. |
| Đỉnh có cố định? | window15, daily_peak, hình 06. Xét mọi bộ ba mốc liên tiếp, trung bình đều profile cao nhất 0,39268 cho [17:45,18:00). Trung bình 24 cực đại ngày 0,42231. 17:45 và 17:50 cùng dẫn đầu với 4 ngày mỗi mốc. | Nên mô tả cả vùng giờ. Đỉnh trung bình khác trung bình đỉnh. Bỏ từng ngày để xét ổn định. |
| Hướng nào thường có CI cao? | routes, route_slot, hình 07–08. Bình quân ngày Trương Định d430 A→B 0,49724, top 3 trong 23/24 ngày. Trường Chinh 26bd A→B 0,19498. | Ưu tiên mô tả đoạn cụ thể. So thứ hạng theo số hàng và theo ngày. |
| Hai chiều có giống nhau? | geometry, paired, hình 09. Chỉ một cặp hình học Nguyễn Oanh. 1166 B→A trừ 9f53 A→B, cùng mốc rồi cân bằng ngày, +0,05600 CI (808 cặp), −1,812 km/h (755 cặp). | Tách chiều khi trình bày. Không đại diện mọi cặp đường, kiểm tra độ nhạy ngày. |
| Cuối tuần khác gì? | week, route_days, comparison, hình 10. 8 cuối tuần trừ 16 ngày thường, −0,03675 CI và +1,130 km/h so với −0,03292 và +1,116 trên train. 9/12 hướng có CI thấp hơn. | Duy trì chiều hiệu, khác nhau theo hướng. Bootstrap ngày, kiểm tra ảnh hưởng từng cuối tuần. |
| Mưa tập trung ở đâu? | rain_day, rain_slot. 3780/10604 hướng-mốc >0 mm theo Phase 3A, 462/888 ngày-mốc có ít nhất một hướng mưa, 20/24 ngày. 28/11 đóng góp 434/3780. | Ngày-mốc có thể đồng thời khô ở hướng khác. Các cửa sổ 15 phút lặp, không tính tổng lượng. Xét bỏ ngày mưa nhiều. |
| Mưa đi kèm ùn tắc hơn? | rain, comparison, hình 11. Hiệu gộp mưa trừ khô −0,02656 CI (3644/6567), +1,076 km/h (3565/6442). Bình quân hiệu trong 444 ô hướng × mốc còn −0,00482 và +0,028. Train ghép ô +0,00340 và −0,177. | Gộp giữ dấu nhưng ghép ô đổi dấu, chưa ổn định. So theo ngày và trọng số, chưa thể nói mưa làm giảm ùn tắc. |
| Hạ tầng giải thích được gì? | routes, hình 12. 12 hướng trên 8 đường, dài 809–1213 m, 1,37–3,84 làn trung bình, 0–6 đèn, 0–5,90 đèn/km, 12–27 nút. Hai hướng CI cao nhất có 6 và 5 đèn, loại tertiary và primary. | Mô tả đồng xuất hiện, chưa đủ bằng chứng tác động. Các thuộc tính lặp theo giờ, chỉ dùng một dòng mỗi hướng. Thử bỏ từng đường. |
"""
