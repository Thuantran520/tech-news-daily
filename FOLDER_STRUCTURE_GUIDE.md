# 📁 Hướng Dẫn Cấu Trúc Thư Mục & Kiến Trúc Dự Án (Developer Architecture Guide)

Dự án **Tech News Daily** là một nền tảng thu thập, xử lý, tóm tắt tự động bằng AI/Machine Learning và hiển thị tin tức công nghệ đa kênh (Báo chí RSS & YouTube). Tài liệu này cung cấp cái nhìn chi tiết về cấu trúc các thư mục, chức năng từng file, cơ chế lưu trữ dữ liệu và hướng dẫn tinh chỉnh dành cho lập trình viên.

---

## 🗂️ 1. Cấu Trúc Thư Mục Tổng Quan

```
tech-news-daily/
├── 📄 fetch_news.py              # Engine chính: Cào dữ liệu RSS/YouTube, trích xuất transcript, AI/ML tóm tắt & phân nhóm
├── 📄 smart_summarizer.py        # Mô hình ML tóm tắt thông minh (TextRank, LSA, LexRank, Luhn, SumBasic) + Thompson Sampling + Gemini API
├── 📄 neural_knowledge.py        # Mạng thần kinh học máy (Neural Knowledge Engine) học phân cụm từ vựng từ phản hồi người dùng
├── 📄 train_adaptive_engine.py   # Pipeline tự động huấn luyện trọng số Scorer & Thompson Sampling Bandit từ phản hồi
├── 📄 train_rlhf.py              # Backward-compatibility wrapper tương thích lệnh cũ
├── 📄 sources.json               # Danh sách cấu hình các nguồn báo chí RSS & kênh YouTube
├── 📄 requirements.txt           # Danh sách các thư viện Python phụ thuộc (NLTK 3.10.0, Sumy, Trafilatura, google-generativeai...)
│
├── 🌐 index.html                 # Giao diện chính (Masonry Smart Cards 16:9 / 2:1, Lọc khu vực/chủ đề, Tìm kiếm, Enterprise Footer)
├── 🌐 article.html               # Trang đọc chi tiết bài viết & Video YouTube (Tóm tắt TextRank, phụ đề tiếng Việt / English, Security CVE)
├── 🌐 sources.html               # Trang Quản lý Nguồn tin (Thêm/xóa nguồn, đồng bộ GitHub Token)
├── 🌐 dashboard.html             # Trang Dashboard theo dõi trạng thái hệ thống AI, tiến độ cào tin & tỷ lệ ML/AI
├── 🌐 hot.html                   # Trang đọc nhanh tin hot Hero Card
│
├── 📁 css/                       # Bộ CSS giao diện & hiệu ứng thiết kế
│   ├── theme.css                 # CSS Tokens, Minimalist SaaS Dark Mode, Animation Suite, Universal Firefox Scrollbars, Enterprise Footer
│   ├── index.css                 # CSS trang chủ, Masonry layout, Smart Card ratio (16:9 / 2:1), Video play badges
│   ├── article.css               # CSS trang đọc chi tiết (Unified Video Card, Security CVE Badges, Highlight metrics)
│   └── sources.css               # CSS trang quản lý nguồn tin & modal
│
├── 📁 js/                        # Bộ điều khiển logic JavaScript phía Client
│   ├── index.js                  # Controller trang chủ (Render Smart Cards, Bookmark, Phân trang, Search filter, Monospace CVE Badges)
│   ├── article.js                # Controller trang đọc chi tiết (Client-side TextRank, Video Highlights, Security Classifier, Rating)
│   ├── sources.js                # Controller quản lý nguồn (Local storage, GitHub Sync API)
│   └── utils.js                  # Utilities dùng chung (Relative time, Domain parser, Tactile bottom nav, Feedback modal với Gemini AI Notes)
│
├── 📁 data/                      # Cơ sở dữ liệu & Tri thức Machine Learning
│   ├── news.db                   # SQLite Database lưu trữ toàn bộ lịch sử bài viết & transcript video
│   ├── news.json                 # File JSON xuất tin tức 3-7 ngày gần nhất cho Frontend SPA
│   ├── stats.json                # Báo cáo thống kê tiến trình cào tin & tỷ lệ thuật toán
│   ├── heuristics_feedback.json  # Bộ đếm phản hồi người dùng (Up/Down/Reasons) cho từng thuật toán ML
│   ├── scorer_weights.json       # Trọng số học được của mô hình Ensemble Scoring
│   └── neural_knowledge.json     # Bộ nhớ tri thức phân cụm ngữ nghĩa & TF-IDF vector
│
└── 📁 .github/workflows/         # Tự động hóa CI/CD
    ├── fetch_daily.yml           # Workflow cào tin định kỳ (5:00, 12:00, 18:00 VN)
    ├── train_weekly.yml          # Workflow tự động huấn luyện mô hình Adaptive ML Engine hàng tuần
    └── deploy.yml                # Workflow tự động build & deploy lên GitHub Pages
```

---

## 🔍 2. Chi Tiết Chức Năng Từng Thư Mục & File

### 1️⃣ Thư Mục Gốc (Root Python Backend)
- **`fetch_news.py`**:
  - *Chức năng:* Điểm điều phối chính của backend. Đọc `sources.json`, cào bài từ RSS feeds và phụ đề YouTube (`youtube-transcript-api` + `yt-dlp` fallback).
  - *Tự động Dịch & Cào YouTube Nước Ngoài:* Tự động quét và ưu tiên phụ đề tiếng Việt (`vi`), nếu không có tiếng Việt sẽ tự động gọi API dịch phụ đề Google Translate (`youtube-transcript-api` with `preserve_formatting`) hoặc tự động dùng phụ đề mặc định tiếng Anh (`en`).
  - *Cào Bài Báo Bảo Mật CVE:* Tự động bóc tách JSON-LD `TechArticle` và `meta[name="description"]` trên `cvefeed.io`, xử lý giải mã HTML entities 2 lần (`html.unescape`) cho các ký tự lồng như `lib&#47;registry&#47;sfdx.js`, định dạng tiêu đề chuẩn dạng `CVE-2026-XXXX: <Mô tả>`.
  - *Xử lý AI/ML:* Gọi `smart_summarizer.py` để tạo tóm tắt song ngữ (Việt & Anh), phân loại bảo mật (CVE/CVSS), gom nhóm bài viết cùng chủ đề (Semantic Clustering).
  - *Lưu trữ:* Ghi bài mới vào SQLite `data/news.db` và xuất bản `data/news.json`.

- **`smart_summarizer.py`**:
  - *Chức năng:* Engine tóm tắt thông minh kết hợp AI Gemini 2.0 và 5 thuật toán NLP tiêu chuẩn: **TextRank**, **LSA**, **LexRank**, **Luhn**, và **SumBasic**.
  - *Thompson Sampling Bandit:* Tự động chọn thuật toán có tỷ lệ phản hồi tích cực cao nhất.
  - *Tích Hợp Gemini Phân Tích Ghi Chú Phản Hồi:* Hàm `analyze_feedback_note_with_gemini()` phân tích ghi chú góp ý tự do của người dùng thành các góc độ kỹ thuật (thiếu số liệu, lan man, sai lệch) để tự động điều chỉnh trọng số Scorer.
  - *Ensemble Scoring:* Tính điểm câu dựa trên tần suất từ khóa, tiêu đề, số liệu định lượng (%, USD, GB, RAM M4), mã CVE bảo mật và đoạn mở đầu.

- **`train_adaptive_engine.py` & `neural_knowledge.py`**:
  - *Chức năng:* Pipeline học máy tự động (Adaptive ML Engine). Cập nhật trọng số của `scorer_weights.json` và phân phối Beta Thompson Sampling dựa trên phản hồi 👍/👎 và lý do nhận xét từ người dùng.
  - *`train_rlhf.py`:* File Wrapper giữ tương thích với các lệnh CLI hoặc script cũ.

---

### 2️⃣ Thư Mục `js/` (Client JavaScript Controllers)
- **`js/article.js`**:
  - *Chức năng:* Quản lý trang xem bài viết & video YouTube (`article.html`).
  - *Unified Video Card:* Hợp nhất toàn bộ ý chính video và phụ đề vào **đúng 1 Card duy nhất** ("Ý chính video"), loại bỏ thẻ lặp lại.
  - *Client-side TextRank:* Thuật toán TextRank trực tiếp trên trình duyệt, trích xuất điểm tin chi tiết nếu bài viết chưa có tóm tắt backend.
  - *Security Classifier:* Tự động phát hiện bài báo bảo mật, trích xuất thẻ tag `CVE-XXXX-XXXX`, điểm số `CVSS`, loại lỗ hổng (`RCE`, `XSS`, `Auth Bypass`) và bản vá.
- **`js/index.js`**:
  - *Chức năng:* Đọc `data/news.json`, dựng lưới tin tức dạng Smart Card (Video 16:9 với badge `▶ Watch Video`, Bài viết 2:1, Card viền nhấn text-only và Monospace Red CVE Badges).
  - *Bộ Lọc & Tìm Kiếm:* Lọc khu vực (Việt Nam / Quốc tế), tìm kiếm thời gian thực và lưu bài viết cá nhân (`localStorage`).
- **`js/utils.js`**:
  - *Chức năng:* Hàm tiện ích dùng chung (`timeAgo`, `getDomain`, `initBottomNav`).
  - *Feedback Reason Modal (`promptFeedbackReason`):* Modal giao diện tối mờ hỗ trợ người dùng đánh giá tóm tắt, chọn nhóm nguyên nhân và nhập ghi chú góp ý tự do gửi về Gemini AI Engine.

---

### 3️⃣ Thư Mục `css/` (Design System & Theme Tokens)
- **`css/theme.css`**:
  - *Theme Tokens:* Khai báo CSS Variables cho Minimalist Dark Mode (`#0b0f19` / `#0f172a`, border `#1e293b`).
  - *Universal Scrollbars:* Tương thích hoàn hảo thanh cuộn mỏng nhẹ trên Firefox (`scrollbar-width: thin; scrollbar-color: #334155 #090e17;`) và Chrome/Edge/Safari.
  - *UI Animation Suite:* Bộ keyframe hoạt họa mượt mà (`fadeInUp`, `staggerFade`, `shimmerPulse`, hover scale).
  - *Enterprise Footer:* Chân trang 4 cột chuyên nghiệp chuẩn Tạp chí Công nghệ (Brand Mission, Verticals, Author Profile Trần Minh Thuận, Realtime Status).
- **`css/index.css`**: Quy tắc dựng bố cục trang chủ, Masonry layout linh động, Smart Card ratio (16:9 Video, 2:1 Article) và video play badges.
- **`css/article.css`**: Styling cho trang đọc bài viết, bao gồm Unified Video Card, Security CVE Cards, các thẻ highlighted metric (`strong.metric-highlight`), và danh sách ý chính bullet.

---

### 4️⃣ Thư Mục `data/` (Cơ Sở Dữ Liệu & Machine Learning)
- **`data/news.db`**: Cơ sở dữ liệu SQLite lưu trữ vĩnh viễn toàn bộ lịch sử tin tức, phụ đề YouTube và nội dung scrape đầy đủ.
- **`data/news.json`**: File JSON xuất ra cho trang web tĩnh hiển thị (được tối ưu dung lượng cho 3-7 ngày gần nhất).
- **`data/heuristics_feedback.json`**: Lưu trữ lịch sử số lượt đánh giá 👍/👎 và các lý do đóng góp từ người dùng cho từng thuật toán TextRank, LSA, LexRank.
- **`data/scorer_weights.json`**: Trọng số học được của mô hình Ensemble Scoring.

---

## 🛠️ 3. Hướng Dẫn Tinh Chỉnh Dành Cho Lập Trình Viên (Developer Guide)

### ➕ Thêm Nguồn Tin RSS / YouTube Mới
Sửa file `sources.json`:
```json
{
  "name": "Tên Nguồn",
  "url": "https://domain.com/rss",
  "region": "intl",
  "source_type": "rss"
}
```
*Đối với kênh YouTube:* Đặt `source_type: "youtube"` và truyền URL kênh dạng `https://www.youtube.com/@ChannelName`.

### ⚖️ Điều Chỉnh Trọng Số Thuật Toán Tóm Tắt (TextRank / Ensemble)
Trong `smart_summarizer.py`, chỉnh sửa dictionary `DEFAULT_WEIGHTS`:
```python
DEFAULT_WEIGHTS = {
    "title_sim":      12.00,  # Tăng trọng số nếu muốn câu tóm tắt bám sát tiêu đề hơn
    "numeric_signal":  4.50,  # Tăng trọng số nếu muốn ưu tiên câu chứa số liệu
    "security_signal": 6.00,  # Tăng trọng số cho các từ khóa bảo mật (CVE, CVSS)
}
```

### 🧠 Huấn Luyện Thủ Công Mô Hình Adaptive ML Engine
Chạy command line:
```bash
python train_adaptive_engine.py --mode adapt
```
Hoặc xem thống kê:
```bash
python train_adaptive_engine.py --mode stats
```

---
*Tài liệu được cập nhật cho dự án Tech News Daily Enterprise Edition.*
