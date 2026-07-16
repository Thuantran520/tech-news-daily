# Kế hoạch Phát triển Agile 5 Tuần - Tech News Daily 🚀

Dự án **Tech News Daily** (Trình đọc báo & Tổng hợp tin tức bằng AI) được thiết kế và triển khai theo phương pháp Agile. Kế hoạch dưới đây chia nhỏ quá trình phát triển thành 5 Sprint (mỗi Sprint kéo dài 1 tuần), tập trung vào việc liên tục bàn giao các giá trị cốt lõi cho người dùng và tinh chỉnh dựa trên phản hồi.

> [!TIP]
> Phương pháp Agile giúp dự án linh hoạt, dễ dàng thích ứng với các thay đổi (như lỗi API, thay đổi thiết kế) và đảm bảo các tính năng quan trọng nhất luôn được ưu tiên hoàn thiện trước.

---

## 🏃 Sprint 1: Nền tảng & Hệ thống lõi (Foundation & Core)
**Mục tiêu:** Xây dựng khung xương của ứng dụng, có khả năng cào tin và hiển thị cơ bản.

- **Backend (Python):**
  - Khởi tạo kho lưu trữ SQLite (`news.db`).
  - Xây dựng module đọc RSS/XML cơ bản sử dụng thư viện `feedparser`.
  - Viết luồng cào dữ liệu (`fetch_news.py`) để cào các nguồn báo tĩnh.
- **Frontend (Web):**
  - Xây dựng cấu trúc HTML/CSS cơ bản.
  - Hiển thị danh sách tin tức từ file JSON định dạng tĩnh.
- **DevOps:**
  - Khởi tạo Repository trên GitHub.
  - Cấu hình GitHub Actions cơ bản để tự động chạy file Python.

## 🧠 Sprint 2: Trí tuệ Nhân tạo & Cào dữ liệu Nâng cao (AI & Deep Scraping)
**Mục tiêu:** Ứng dụng AI để mang lại giá trị gia tăng (Tóm tắt, Dịch thuật).

- **Backend (Python):**
  - Tích hợp **Google Gemini AI API** để tạo tóm tắt thông minh và trích xuất điểm nhấn (Highlights).
  - Áp dụng cơ chế **Retry with Backoff** để xử lý lỗi giới hạn truy cập (Rate Limit 429) của AI.
  - Tích hợp `GoogleTranslator` để tự động dịch các tin quốc tế sang tiếng Việt.
- **Xử lý dữ liệu:**
  - Bổ sung khả năng cào nội dung đầy đủ (Full-text scraping) từ các thẻ HTML phức tạp bằng `BeautifulSoup`.
  - Mở rộng nguồn thu thập: Hỗ trợ YouTube RSS.

## 🎨 Sprint 3: UI/UX & Giao diện Hiện đại (Glassmorphism & Animations)
**Mục tiêu:** Biến hóa giao diện trở nên chuyên nghiệp, bóng bẩy và mang tính tương tác cao.

- **Thiết kế UI:**
  - Áp dụng ngôn ngữ thiết kế **Glassmorphism** (kính mờ) với các biến số CSS (CSS Variables) chuẩn mực.
  - Tích hợp font chữ hiện đại (Outfit/Inter) và thư viện icon Phosphor Icons.
- **Bố cục (Layout):**
  - Chuyển đổi danh sách tin tức sang dạng lưới động **Masonry Layout** (sử dụng CSS `column-count`).
  - Xây dựng thanh công cụ bên (Sidebar) cố định để phân loại nguồn (BÁO, MXH, VIDEO).
- **Trải nghiệm UX (Animations):**
  - Thêm hiệu ứng trình chiếu (Morph animations, Fade-in) khi tải trang.
  - Thêm hiệu ứng khi di chuột (Sway-hover, Transform Y) mượt mà thay vì giật lag.

> [!IMPORTANT]
> Từ Sprint 3, mọi thay đổi về giao diện đều phải đảm bảo tính Responsive (hoạt động hoàn hảo trên cả Mobile và Desktop).

## ⚡ Sprint 4: Chức năng Nâng cao & Cá nhân hóa (Advanced Features)
**Mục tiêu:** Nâng tầm trải nghiệm người dùng, biến web tĩnh thành một ứng dụng tương tác thực sự.

- **Tính năng Frontend:**
  - Cài đặt hệ thống **Lọc tin tức** (Trong nước, Quốc tế, Theo nguồn).
  - Xây dựng tính năng **Lưu tin tức (Bookmark)** bằng `localStorage` trực tiếp trên trình duyệt.
  - Phát triển tính năng **Chủ đề nóng (Trending)**: Hiển thị thanh cuộn tin tức nổi bật.
- **Tính năng Backend:**
  - Áp dụng thuật toán **Semantic Clustering (Phân cụm ngữ nghĩa)** bằng AI để gom các bài báo trùng lặp hoặc cùng chủ đề lại với nhau.
  - Phát triển trang **Quản lý Nguồn (sources.html)** cho phép người dùng thêm/xóa nguồn trực tiếp thông qua GitHub API (sử dụng PAT).

## 🚀 Sprint 5: Tối ưu hóa, CI/CD & Triển khai (Optimization & Launch)
**Mục tiêu:** Dọn dẹp mã nguồn, tối ưu hóa tốc độ và đưa dự án vào hoạt động tự động hoàn toàn.

- **Tối ưu Hiệu suất:**
  - Cài đặt **Service Worker** để lưu cache dữ liệu và tài nguyên, giúp ứng dụng tải ngay lập tức ở các lần truy cập sau (PWA support).
  - Áp dụng cơ chế **Lazy-loading** cho hình ảnh và phân trang (Load more) cho lưới tin tức.
- **Tự động hóa (CI/CD):**
  - Nâng cấp GitHub Actions Workflow (`fetch_daily.yml`) để tự động chạy định kỳ (6h, 12h, 18h).
  - Tích hợp logic **Auto-purge (Tự động thanh trừng)**: Tự động dọn dẹp các bài viết thuộc về các nguồn đã bị xóa khỏi cấu hình.
- **Đóng gói & Bàn giao:**
  - Hoàn thiện tài liệu README.
  - Kiểm thử toàn diện và ra mắt bản phát hành chính thức (Release v1.0).

---

## 🔄 Sơ đồ Quy trình Hoạt động (Agile Workflow)

```mermaid
graph TD
    A[Backlog Dự án] -->|Lên kế hoạch Sprint| B(Khởi tạo Sprint)
    B --> C{Thực thi trong tuần}
    C -->|Code Backend/Frontend| D[Phát triển Tính năng]
    C -->|Thử nghiệm| E[Kiểm thử & Fix Bug]
    D --> F(Tích hợp CI/CD)
    E --> F
    F --> G[Đánh giá Sprint Review]
    G -->|Phản hồi của người dùng| H[Cập nhật Backlog]
    H -->|Tiếp tục| A
```

> [!WARNING]
> Agile yêu cầu sự liên lạc liên tục. Nếu gặp bất kỳ vấn đề nào về giới hạn API hoặc hiệu năng (như GitHub Actions hết phút chạy), cần điều chỉnh ngay trong kỳ Đánh giá Sprint để giảm phạm vi cho Sprint tiếp theo.
