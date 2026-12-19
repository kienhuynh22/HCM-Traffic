# DS111 · Phase 4A · Nội dung Machine Learning

**Nguyễn Gia Hiển** bàn giao riêng cho Huỳnh Chí Kiên trước **12:00 trưa Chủ nhật 20/12/2026, giờ Việt Nam**. Hiển phụ trách nội dung ML cho báo cáo, slide và phản biện. Kiên quản lý mô hình cuối và test. Không cần làm lại EDA, thống kê, huấn luyện, tuning, sửa code modeling hoặc mở dữ liệu quan sát.

## Nguồn và giới hạn
Dùng gói riêng được cấp và mã modeling tại 88231b19c39300c3450854a1ed3be99dd7e1e11e để giải thích. Xác minh SHA256SUMS. Chỉ dùng bảng tổng hợp, ghi nguồn từng bảng. Validation đã dùng 1/1. Test khóa cả metadata. Không suy đoán kết quả, không đăng dữ liệu, dự báo hay tài liệu nội bộ lên GitHub.

## Công việc
- [ ] **H-01 · Bài toán.** Dự báo CI(t+15) của cùng hướng tại mỗi t từ 16:00–18:45 ICT, bước 5 phút trên main12. Trình bày ý nghĩa 15 phút (ba bước, lựa chọn thiết kế), cutoff t−5 chính và t−10 độ nhạy, giới hạn ứng dụng. Tách mô phỏng độ trễ cố định khỏi khả năng vận hành thực. Không bịa căn cứ khoa học.
- [ ] **H-02 · Chia tập.** Vẽ bảng/sơ đồ 14/6/4 ngày. Train 19/11–03/12 thiếu 23/11, validation 04–09/12, test 10–13/12/2026. Giải thích vì sao tránh random split. Expanding window theo ngày quan sát 1–6 → 7–9, 1–9 → 10–12, 1–12 → 13–14, lần lượt 1.179, 1.175, 794 nhãn. Chỉ fit biến đổi trên phần fit của fold. Nêu cutoff, không nối lag qua ngày, H chỉ từ ngày trước, không điền nhãn. Interim 26/11 16:00 đến 16:06:03, tại 16:05 không điền ngược trong kiểm tra khả dụng thực, giữ 12 hướng.
- [ ] **H-03 · 32 biến.** Lập bảng tên, nhóm, kiểu, ý nghĩa, công thức, lúc khả dụng và lý do. Tách lịch, hạ tầng, lag, rolling, không gian, thời tiết, chỉ báo thiếu và lịch sử. Phân biệt biến theo mốc với H, imputer, encoder phụ thuộc tập fit. Giữ đúng thứ tự.
- [ ] **H-04 · Baseline.** Công thức và ví dụ số minh họa có ghi nhãn. P là CI hợp lệ gần nhất trong phiên đến cutoff. H là trung bình lịch sử theo thứ tự ưu tiên trong gói. B1_raw dùng P, vắng P thì không dự báo nên coverage khác và không xếp hạng chung. B1_fallback dùng P hoặc H, B2 dùng H, B3 dùng H + α(P−H) hoặc H. Nêu cách fit α, fallback và mẫu số.
- [ ] **H-05 · Mô hình.** Ridge, Random Forest và HistGradientBoosting, trình bày nguyên lý, ưu nhược điểm, lý do thử trên dữ liệu giao thông, tham số thực tế và bước xử lý thiếu riêng. Tránh lý thuyết chung dài.
- [ ] **H-06 · Thực nghiệm.** 18 cấu hình, ngân sách 75 lượt fit, seed 42. Chọn trong họ bằng MAE pooled OOF t−5, RMSE rồi thứ tự đơn giản. Giữ cấu hình ở t−10. Nêu MAE, RMSE, MAE cân bằng ngày, coverage, freeze, validation một lần và refit. So bốn ứng viên bằng MAE pooled t−5 chưa làm tròn, hòa mới dùng RMSE rồi B3, Ridge, RF, HGB. Không có bằng chứng độc lập về thời điểm khai báo lưới trước tuning, không tuyên bố preregistration.
- [ ] **H-07 · Kết quả.** Bảng đầy đủ CV, validation, chênh lệch và cải thiện RF so với từng baseline. Phân tích hai cutoff, Ridge_selected đổi thứ hạng với B3, khoảng cách RF–HGB và giới hạn tổng quát hóa. Phân biệt diễn giải giả thuyết với quan sát. Không kết luận ý nghĩa thống kê hoặc khẳng định RF sẽ thắng trên test.
- [ ] **H-08 · Mô hình cuối.** RF_selected, rf_d10_l15_sqrt, 200 cây, max_depth=10, min_samples_leaf=15, max_features=sqrt, random_state=42. Giải thích lựa chọn, refit mới 20 ngày không tuning và test độc lập duy nhất. B3 chính, B1_fallback và B2_hist_mean chỉ đối chiếu. Bảng test để trống kết quả, ghi PENDING.
- [ ] **H-09 · Hình.** Tối thiểu ba biểu đồ 2D gồm MAE CV và validation từng phương pháp, MAE theo hai độ trễ và % cải thiện RF trên validation so với ba baseline. Tùy chọn MAE theo ngày nếu có nguồn. Ghi tiếng Việt, đơn vị CI, chú thích, nguồn và tập, màu nhất quán dashboard, trục cột từ 0, không phóng đại. Xuất PNG rõ cho Word, SVG nếu tiện, kèm script tái tạo từ bảng.
- [ ] **H-10 · Thuyết trình.** Nội dung và hình cho 2–3 slide trong bài 7 phút, lời nói tổng 90–120 giây, không cần PowerPoint. Ít nhất 12 cặp hỏi đáp về lý do dùng ML, CI thay speed, horizon, chia thời gian, RF, deep learning, 24 ngày, overfit, leakage, baseline, ý nghĩa mức giảm khoảng 5%, không tuning validation, refit và realtime.
- [ ] **H-11 · Trích dẫn.** Ưu tiên bài gốc, sách và tài liệu chính thức scikit-learn về ML và kiểm định theo thời gian. Kiểm tác giả, năm, DOI hoặc URL, thống nhất kiểu trích dẫn báo cáo. Không tự tạo nguồn.

## Bàn giao
Gửi Kiên ML_REPORT_FULL.md (kỹ thuật và phụ lục), ML_REPORT_SHORT.md (1,5–2 trang Word trong báo cáo 10 trang), ML_SLIDE_CONTENT.md, ML_QA.md, FEATURE_DICTIONARY.md, ML_REFERENCES.md, figures/, scripts/, README.md và SHA256SUMS. Kiểm script từ thư mục sạch, đối chiếu số liệu và ghi hạn chế. Báo Kiên ngay nếu thiếu đầu vào, tiếp tục phần độc lập.

Gói bàn giao riêng **phase4a_Hien_ml_report_v1.zip** · SHA-256 `6c4c1e758d2a5cdf66eb1f1f3ddbfd5d4740bfef382d13de7055e9fcb752849b`.
