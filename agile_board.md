# 🚀 Kế Hoạch Giả Lập Quy Trình Làm Việc Agile (Chạy Local) - Tech News Daily

Tệp tin này được lưu và chạy thử nghiệm trực tiếp tại thư mục gốc của dự án: `c:\Tools\tech-news-daily\agile_board.md`. Kế hoạch này mô phỏng các phiên làm việc nhóm (Pair Programming & Daily Standups) diễn ra hoàn toàn trên máy cục bộ (không đẩy lên GitHub).

---

## 👥 Vai Trò Chi Tiết Trong Nhóm Phát Triển

### 🤖 Thành viên 1: AI & Logic Backend (Core Developer)
*   **Chuyên môn:** Xử lý ngôn ngữ tự nhiên (NLP), tích hợp API mô hình ngôn ngữ lớn (LLM), thiết lập giải thuật gom cụm (Clustering) và tối ưu hóa chi phí API.
*   **Công cụ chính:** Python (`smart_summarizer.py`, `train_adaptive_engine.py`), SQLite, OpenRouter API.

### 🎨 Thành viên 2: Frontend & UI/UX Designer
*   **Chuyên môn:** Thiết kế giao diện phản hồi (Responsive), tối ưu hóa trải nghiệm người dùng, thiết kế CSS hiện đại (Glassmorphism, Grid Masonry) và viết Javascript tương tác ở client-side.
*   **Công cụ chính:** HTML/CSS/JS (`index.html`, `dashboard.html`, `css/style.css`, `js/app.js`).

### 🕷️ Thành viên 3: Data Engineer & Crawler Specialist
*   **Chuyên môn:** Xây dựng bộ cào dữ liệu (Scraper) từ các nguồn RSS/XML và HTML thô, xử lý bóc tách nội dung chính, làm sạch dữ liệu đầu vào.
*   **Công cụ chính:** Python (`fetch_news.py`), BeautifulSoup4, Feedparser, `sources.json`.

### ⚙️ Thành viên 4: DevOps Local & Quality Assurance (QA)
*   **Chuyên môn:** Thiết lập môi trường ảo (`venv`), quản lý thư viện (`requirements.txt`), kiểm thử hiệu năng, cấu hình Progressive Web App (PWA) để chạy offline và theo dõi log hệ thống.
*   **Công cụ chính:** Service Worker (`sw.js`), script kiểm thử (`test_fetch.py`, `test_models.py`), hệ thống log và stats local.

---

## 📅 Nhật Ký Chi Tiết Các Phiên Làm Việc Giả Lập (Simulated Sessions)

### 📌 Phiên Khởi Động: Thiết Lập Môi Trường Hệ Thống (Done ✅)

#### 1. Khởi tạo môi trường ảo Python & Kiểm thử API
*   **Thành viên 4 (DevOps):**
    *   Tạo môi trường ảo thông qua lệnh: `python -m venv venv`.
    *   Kích hoạt môi trường ảo: `venv\Scripts\activate` (trên Windows) hoặc `source venv/bin/activate` (trên Linux).
    *   Cài đặt các thư viện cần thiết: `pip install -r requirements.txt`.
    *   Chạy script thử nghiệm `test_fetch.py` để đảm bảo hệ thống đọc được dữ liệu XML/RSS.
*   **Thành viên 1 (Backend):**
    *   Viết mã nguồn kiểm tra khóa OpenRouter API.
    *   Thiết lập logic kiểm tra mã lỗi `402` (Hết tiền/Chưa nạp tiền) và `429` (Quá số lượt yêu cầu).
    *   Tích hợp thư viện tóm tắt chữ viết học máy offline `Sumy` để làm phương án dự phòng (ML Fallback) khi API bị ngắt kết nối.

#### 2. Chuẩn hóa nguồn tin & Khung giao diện tĩnh
*   **Thành viên 3 (Crawler):**
    *   Kiểm tra định dạng file cấu hình `sources.json`.
    *   Lọc bỏ các nguồn báo cũ không còn hoạt động để tránh lỗi Timeout khi cào dữ liệu.
*   **Thành viên 2 (Frontend):**
    *   Tạo file cấu trúc HTML cơ bản cho trang chủ `index.html`.
    *   Nhúng phông chữ Inter và thư viện biểu tượng Phosphor Icons từ CDN.
    *   Thiết kế thẻ bài viết (News Card) tĩnh đầu tiên để định hình layout.

---

### 📌 Phiên Cao Điểm: Lập Trình Tính Năng Mới & Tương Tác Local (In Progress 🔄)

#### 1. Tối ưu hóa Crawler & Hỗ trợ Video (Thành viên 3 & Thành viên 1)
*   **Chi tiết công việc của Thành viên 3:**
    *   Nâng cấp file `fetch_news.py` để bóc tách thêm thẻ mô tả nội dung `<description>` và thẻ chứa ảnh đại diện `<media:content>` từ RSS của các trang tin công nghệ.
    *   Viết thêm hàm phân tích YouTube RSS Feed nhằm hỗ trợ hiển thị video trực tiếp từ kênh của các reviewer công nghệ.
*   **Chi tiết công việc của Thành viên 1:**
    *   Xây dựng thuật toán **Semantic Clustering (Phân cụm ngữ nghĩa)** trong file `smart_summarizer.py`.
    *   Sử dụng giải thuật so khớp từ khóa chính (Keyword Matching) để phát hiện và nhóm các bài viết trùng lặp tiêu đề hoặc nội dung thô lại với nhau, chỉ giữ lại một bài viết đầy đủ nhất và đính kèm các nguồn tham khảo khác ở bên dưới.

#### 2. Thiết kế Giao diện Masonry Layout & Quản lý Bookmark (Thành viên 2)
*   **Chi tiết công việc của Thành viên 2:**
    *   Áp dụng thuộc tính CSS `column-count` và `break-inside: avoid` trong file `css/style.css` để tạo giao diện hiển thị dạng lưới Masonry sinh động (tương tự Pinterest).
    *   Viết code Javascript (`js/app.js`) để xử lý sự kiện khi người dùng click vào biểu tượng Bookmark (Lưu tin tức). Dữ liệu ID bài viết sẽ được lưu tạm thời vào `localStorage` của trình duyệt để đọc lại khi chuyển tab.
    *   Thiết kế các nút bấm lọc nhanh danh mục bài viết: *Tất cả*, *Báo chí*, *Video*, *Mạng xã hội*.

#### 3. Chốt chặn Ngân sách & Service Worker Offline (Thành viên 4)
*   **Chi tiết công việc của Thành viên 4:**
    *   Viết cấu hình chốt chặn quota cứng `AI_QUOTA_PER_RUN = 12` vào mã nguồn python để giới hạn tối đa 12 bài viết được xử lý bằng AI trong mỗi lần chạy test trên máy local, giúp tiết kiệm chi phí API tối đa.
    *   Viết và tối ưu hóa file `sw.js` (Service Worker) để lưu cache các tài nguyên tĩnh như CSS, JS và font chữ. Khi người dùng tải lại trang web trong điều kiện mất mạng internet, trang web vẫn hiển thị giao diện bình thường và thông báo "Đang chạy ở chế độ offline".

---

### 📌 Phiên Hoàn Thiện: Tích Hợp Hệ Thống & Kiểm Thử Hiệu Năng (Current Sprint 🏃)

#### 1. Đồng bộ trang Dashboard đo lường hiệu năng
*   **Thành viên 1 & 4:**
    *   Cập nhật hàm ghi nhận logs để xuất thông tin chi tiết (Thời gian chạy, Số lượng bài AI tóm tắt thành công, Tổng chi phí ước tính) ra file JSON tĩnh tại `data/stats.json`.
*   **Thành viên 2:**
    *   Chỉnh sửa file `dashboard.html`. Sử dụng hàm Fetch API trong Javascript để đọc file `data/stats.json` này định kỳ mỗi 5 giây, sau đó vẽ biểu đồ tiến độ dạng thanh ngang (Progress Bar) trực quan cho người dùng theo dõi.

#### 2. Phát triển trang quản trị nguồn local
*   **Thành viên 3 & 2:**
    *   Thiết lập giao diện trang `sources.html` bao gồm một bảng danh sách các nguồn báo hiện tại và một biểu mẫu (Form) để nhập nguồn mới bao gồm các trường: *Tên nguồn*, *Địa chỉ RSS*, *Thể loại*.
    *   Khi người dùng bấm nút "Lưu", Javascript sẽ gọi một endpoint Python chạy ngầm trên máy local để ghi đè dữ liệu mới vào file `sources.json`.

---

## 📊 Bảng Theo Dõi Trạng Thái Công Việc Local (Kanban Board)

| ID Nhiệm Vụ | Phân Nhóm | Tên Nhiệm Vụ Chi Tiết | Thành Viên Đảm Nhận | Trạng Thái | Ghi Chú Kỹ Thuật |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **TSK-001** | Backend | Tích hợp thư viện ML Fallback (Sumy) | **Thành viên 1** | **Done ✅** | Đã hoàn thành cấu hình trong `smart_summarizer.py` |
| **TSK-002** | Frontend | Thiết kế layout dạng lưới Masonry | **Thành viên 2** | **Done ✅** | Đã căn chỉnh responsive trên thiết bị di động |
| **TSK-003** | DevOps | Cấu hình môi trường chạy python local | **Thành viên 4** | **Done ✅** | Thư viện ảo `venv` đã được kích hoạt ổn định |
| **TSK-004** | Backend | Thuật toán gom cụm tin tức trùng lặp | **Thành viên 1** | **In Progress 🔄**| Đang hoàn thiện giải thuật so sánh TF-IDF cục bộ |
| **TSK-005** | Frontend | Xây dựng chức năng Bookmark tin tức | **Thành viên 2** | **In Progress 🔄**| Đang hoàn thiện hàm lưu trữ bằng `localStorage` |
| **TSK-006** | Crawler | Thiết kế trang quản trị nguồn `sources.html` | **Thành viên 3** | **In Progress 🔄**| Đang tạo biểu mẫu nhập liệu và xử lý Javascript |
| **TSK-007** | DevOps | Cài đặt Service Worker chạy Offline | **Thành viên 4** | **In Progress 🔄**| Cần sửa lỗi caching của các file hình ảnh bên thứ ba |
| **TSK-008** | DevOps | Tối ưu hóa file ghi logs `data/stats.json` | **Thành viên 4** | **On Hold 🛑** | Đợi cấu trúc dữ liệu xuất ra cuối cùng từ Thành viên 1 |
| **TSK-009** | Crawler | Bypass Cloudflare cho các nguồn báo bảo mật | **Thành viên 3** | **On Hold 🛑** | Đang tìm giải pháp thay thế thư viện requests mặc định |
