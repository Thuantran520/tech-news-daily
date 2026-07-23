# 🚀 Kế hoạch Phát triển Agile & Phân chia Nhiệm vụ Nhóm - Tech News Daily

Tài liệu này là bản kế hoạch Agile giả lập chạy trên môi trường cục bộ (local), phân bổ chi tiết các đầu việc cho **4 thành viên** theo các cột trạng thái: **Done (Đã hoàn thành)**, **Current Sprint (Sprint hiện tại)**, **In Progress (Đang thực hiện)**, và **On Hold (Tạm dừng)**.

---

## 👥 Vai Trò Chi Tiết Trong Nhóm Giả Lập

*   **Thành viên 1 (Backend & AI Lead):** Phụ trách logic xử lý dữ liệu Python, tích hợp API OpenRouter/Gemini, thuật toán gom cụm (Clustering) và tối ưu hóa chi phí API.
*   **Thành viên 2 (Frontend & UI/UX):** Phụ trách giao diện Web (HTML, CSS Masonry, JS), các bộ lọc động và tính năng lưu bookmark ở client.
*   **Thành viên 3 (Crawler & Data Specialist):** Xây dựng và quản lý các luồng cào tin RSS, parsing XML/HTML bằng BeautifulSoup, và quản lý danh mục nguồn tin.
*   **Thành viên 4 (DevOps Local & QA):** Phụ trách môi trường ảo (`venv`), Service Worker lưu cache offline, kiểm thử hiệu năng và xuất file log thống kê chi tiêu (`stats.json`).

---

## 📊 Bảng Quản Lý Trạng Thái Công Việc (Kanban Board)

```mermaid
kanban
  Done
    [TSK-001] Khởi tạo CSDL SQLite & Lưu trữ bài viết - Thành viên 1
    [TSK-002] Khung giao diện HTML/CSS tĩnh đầu tiên - Thành viên 2
    [TSK-003] Cài đặt môi trường ảo venv & chạy test - Thành viên 4
    [TSK-004] Tích hợp API Gemini & Thuật toán ML Fallback Sumy - Thành viên 1
    [TSK-005] Giao diện Masonry Layout & Tag lỗi bảo mật CVE - Thành viên 2
  Current Sprint
    [TSK-006] Giải thuật gom cụm bài trùng Semantic Clustering - Thành viên 1
    [TSK-007] Phát triển tính năng Bookmark lưu tin vào localStorage - Thành viên 2
    [TSK-008] Nâng cấp Crawler đọc YouTube RSS Feed & Thumbnail - Thành viên 3
    [TSK-009] Viết Service Worker để hỗ trợ load app Offline - Thành viên 4
  In Progress
    [TSK-010] Thiết kế trang quản lý nguồn tin sources.html - Thành viên 3 & 2
    [TSK-011] Đồng bộ hóa API Dashboard local qua file stats.json - Thành viên 4 & 1
  On Hold
    [TSK-012] Bypass Cloudflare / Captcha đối với một số trang chống cào - Thành viên 3
    [TSK-013] Tự động hóa kiểm thử UI trên local trước khi build - Thành viên 4
```

---

## 📅 Chi Tiết Phân Chia Nhiệm Vụ Cho Từng Thành Viên

### 🤖 Thành viên 1: AI & Core Backend
*   **Done ✅**:
    *   `TSK-001`: Thiết lập cấu trúc cơ sở dữ liệu SQLite cục bộ để lưu trữ metadata bài viết và dữ liệu tóm tắt.
    *   `TSK-004`: Tích hợp **Gemini 2.5 Flash** qua OpenRouter. Viết logic Fallback tự động gọi thư viện offline **Sumy** khi lỗi API hoặc hết tiền.
    *   Cài đặt chốt chặn quota cứng `AI_QUOTA_PER_RUN = 12` nhằm tránh hao phí tiền API khi chạy thử nhiều lần trên local.
*   **Current Sprint 🏃**:
    *   `TSK-006`: Phát triển thuật toán **Semantic Clustering (Phân cụm ngữ nghĩa)** trong `smart_summarizer.py` giúp nhóm các bài viết trùng lặp.
*   **In Progress 🔄**:
    *   `TSK-011`: Thiết kế API nội bộ để xuất dữ liệu thống kê ngân sách thực tế ra file JSON tại `data/stats.json`.

---

### 🎨 Thành viên 2: Frontend & UI/UX
*   **Done ✅**:
    *   `TSK-002`: Xây dựng layout cơ bản cho giao diện web và tích hợp Google Fonts (Outfit).
    *   `TSK-005`: Thiết kế lưới bài viết dạng **Masonry Grid** thông qua thuộc tính CSS `column-count` và thêm các nhãn tag lỗi bảo mật (CVE/CWSS) nổi bật.
*   **Current Sprint 🏃**:
    *   `TSK-007`: Viết hàm xử lý lưu/bookmark bài viết yêu thích vào `localStorage` của trình duyệt và hiển thị chúng trên tab riêng biệt.
*   **In Progress 🔄**:
    *   `TSK-010`: Hỗ trợ Thành viên 3 xây dựng các nút thao tác Thêm/Sửa/Xóa nguồn trên trang quản trị `sources.html`.

---

### 🕷️ Thành viên 3: Data Crawling & Processing
*   **Done ✅**:
    *   Viết module cào dữ liệu RSS tĩnh từ các trang tin khoa học công nghệ hàng đầu Việt Nam và thế giới.
*   **Current Sprint 🏃**:
    *   `TSK-008`: Nâng cấp module cào tin để lấy ảnh thumbnail từ kênh video YouTube RSS, làm phong phú thêm giao diện thẻ bài viết.
*   **In Progress 🔄**:
    *   `TSK-010`: Thiết kế trang quản trị `sources.html` cho phép cập nhật trực tiếp nguồn cào tin vào file cấu hình `sources.json`.
*   **On Hold 🛑**:
    *   `TSK-012`: Xử lý lỗi cản trở thu thập tin do bị chặn IP bởi các trang tin bảo mật nâng cao.

---

### ⚙️ Thành viên 4: DevOps Local, QA & Performance
*   **Done ✅**:
    *   `TSK-003`: Cấu hình môi trường chạy python cục bộ (`venv`), cài đặt thư viện cần thiết. Chạy thử nghiệm script crawler để kiểm tra lỗi cú pháp.
*   **Current Sprint 🏃**:
    *   `TSK-009`: Thiết lập và tối ưu file `sw.js` (Service Worker) để lưu cache các tài nguyên tĩnh, tăng tốc độ phản hồi khi tải trang.
*   **In Progress 🔄**:
    *   `TSK-011`: Tích hợp dữ liệu thống kê ngân sách từ `data/stats.json` để vẽ biểu đồ và hiển thị tiến trình trên trang `dashboard.html`.
*   **On Hold 🛑**:
    *   `TSK-013`: Xây dựng kịch bản automation test kiểm thử luồng hoạt động giao diện.
