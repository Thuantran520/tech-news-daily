# Nhật Ký Phát Triển Dự Án Tech News Daily

*Cập nhật lần cuối: 19/07/2026*

Tài liệu này ghi lại toàn bộ tiến trình công việc, các tính năng đã phát triển và hướng dẫn cho những bước tiếp theo của dự án **Tech News Daily**.

---

## 1. Các Tính Năng Đã Hoàn Thiện

### 🤖 Tích Hợp AI & Machine Learning Tối Ưu
- **Tóm tắt bài viết bằng AI (Gemini/OpenRouter)**: Thay vì chỉ dùng thư viện trích xuất tóm tắt cơ bản, hệ thống giờ đây có thể tự động đọc và tóm tắt thành các ý chính bằng AI.
- **Nâng cấp model**: Đã nâng cấp API từ `gemini-1.5-flash-8b` lên `google/gemini-2.0-flash`, và mới nhất là hỗ trợ gọi thẳng **Gemini 2.5 Flash** thông qua nền tảng **OpenRouter**.
- **Cơ chế Fallback thông minh**: Nếu AI API gặp sự cố (như hết tiền sinh lỗi `402`, hoặc lỗi rate limit `429`), hệ thống sẽ KHÔNG BỊ SẬP mà tự động chuyển sang dùng thuật toán Machine Learning (Sumy) miễn phí để tóm tắt tạm.

### 💰 Thuật Toán Quản Lý Ngân Sách ($0.40 ~ 10.000đ/tháng)
- **Giới hạn thời gian (Age Limit)**: AI chỉ được phép đọc và tóm tắt những bài báo mới đăng tải trong vòng **24 đến 36 giờ (1.5 ngày)** qua. Các bài cũ hơn tự động đẩy về ML.
- **Quota AI (Chốt chặn tài chính)**: Thiết lập giới hạn cứng `AI_QUOTA_PER_RUN = 12`. Nghĩa là dù có hàng chục bài viết mới, mỗi lần hệ thống chạy (fetch), AI cũng chỉ được phép gọi tối đa **12 lần** để xử lý 12 bài nóng nhất. Điều này đảm bảo chi phí hàng tháng luôn nằm an toàn dưới ngưỡng 10.000 VNĐ.

### 🎨 Giao Diện (UI/UX)
- **Tag Lỗi Bảo Mật (CVE, CWSS)**: Viết thuật toán tự động quét Tiêu đề và Tóm tắt để tìm mã lỗ hổng bảo mật (`CVE-XXXX-XXXX`) hoặc điểm số rủi ro (`CWSS`). Khi tìm thấy, chúng sẽ được trích xuất thành các thẻ tag màu đỏ/cam cực kỳ trực quan nằm cạnh nhãn `✨ AI` ở dưới chân mỗi thẻ bài báo.
- **Hỗ trợ Masonry**: Các thẻ bài báo (card) được cải tiến để hiển thị dạng lưới (grid/masonry) không bị vỡ bố cục ngay cả khi có thêm các thẻ tag.

### 📊 API Dashboard (Theo dõi thời gian thực)
- Đã tạo trang `dashboard.html` hoạt động hoàn hảo trên điện thoại.
- Chức năng: Đọc dữ liệu từ file `data/stats.json` (do script python sinh ra sau mỗi lần cào) để hiển thị ngân sách đã xài trên OpenRouter, số lượng bài AI đã tóm tắt và tổng tiến độ cào tin trong ngày.

### ⚙️ CI/CD (Github Actions)
- Đã thêm cấu hình biến môi trường `OPENROUTER_API_KEY` vào file workflow `.github/workflows/fetch_daily.yml`.
- Tạm ngưng chạy tự động ngày hôm nay (19/07) theo yêu cầu.
- Lịch tự động `cron schedule` đã được khôi phục, hệ thống sẽ tự động thức dậy cào tin theo các khung giờ đã hẹn kể từ ngày mai.

---

## 2. Việc Cần Làm Tiếp Theo (Ngày Mai)

1. **Nạp tiền vào OpenRouter**: 
   - Hiện tại tài khoản OpenRouter của bạn đang báo lỗi `402 Client Error: Payment Required`.
   - Bạn cần đăng nhập vào `https://openrouter.ai/credits` để nạp thêm một khoản tiền nhỏ (ví dụ $1 - $5). Vì ngân sách đã được khóa chặt ở $0.40/tháng, $5 này sẽ đủ dùng cho cả năm.
2. **Kiểm tra luồng tự động (Auto-fetch)**:
   - Ngày mai (20/07), lịch tự động (cron schedule) trên Github Actions sẽ chính thức được kích hoạt lại. Bạn có thể mở lịch sử Actions để xem các đợt cào tự động có chạy suôn sẻ hay không.
3. **Kiểm tra Dashboard**:
   - Truy cập vào trang `/dashboard.html` để theo dõi thanh Progress Bar báo hiệu lượng tiền OpenRouter API đã được chi tiêu.
4. **Phát triển thêm (Tùy chọn)**:
   - Nếu bạn có ý định mở rộng nguồn cào tin (thêm RSS tiếng Trung, Hà Lan...), hãy cung cấp danh sách RSS để tích hợp thêm vào database.
   - Nâng cấp CSS để hỗ trợ Dark Mode tinh tế hơn hoặc thêm hiệu ứng chuyển động cho trang hiển thị tin tức chính.
