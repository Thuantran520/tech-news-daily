# Bản tin công nghệ sáng nay (Tech News Daily)

Trang tĩnh tự động thu thập tin công nghệ (quốc tế + Việt Nam), các video YouTube mỗi sáng. Sử dụng **Gemini AI** để tóm tắt thông minh, tự động dịch, nhóm tin tức (Clustering). Host free trên GitHub Pages.

## 🌟 Các tính năng nổi bật
- **Thu thập tự động (RSS & YouTube):** Tự động lấy bài báo từ RSS và phụ đề từ các video YouTube.
- **Tóm tắt Song ngữ Song hành (Highlights song ngữ):** Tích hợp Google Gemini AI tự động dịch thuật và tóm tắt ý chính của mọi bài viết ra **cả Tiếng Việt và Tiếng Anh** đồng thời ở hậu kỳ.
- **Dịch chuyển Ngôn ngữ mượt mà:** Người đọc có thể dễ dàng chuyển đổi qua lại giữa Tiếng Việt và Tiếng Anh bằng nút chọn ngôn ngữ trực quan; tiêu đề, nội dung và cả bảng ý chính AI tóm tắt đều sẽ thay đổi theo ngôn ngữ tương ứng tức thì.
- **Tự động dịch thuật Video YouTube:** Các video YouTube nước ngoài tự động trích xuất phụ đề và dịch trực tiếp trước khi AI tóm tắt.
- **Nhóm tin thông minh (Clustering):** AI tự động gom các bài viết về cùng chủ đề thành cụm tin tức chính để người đọc tiện theo dõi luồng sự kiện.
- **Giao diện di động cao cấp (Tab Tin Hot di động):** Nâng cấp trang chủ điện thoại với tab "Tin hot" hiển thị tin tức số #1 dưới dạng **Hero Card lấp lánh**, các tin tiếp theo dưới dạng khối **Glassmorphism mờ kính** hiện đại, kết hợp hoạt họa cascade Morph trượt nẩy mượt mà.
- **Trải nghiệm tải trang Neon cực ngầu**: Hiệu ứng vòng tròn Neon đồng tâm quay ngược chiều nhau tạo cảm giác hiện đại và mượt mà khi chờ tải trang.

## 🗺️ Sơ đồ cơ chế hoạt động (Architecture)

```mermaid
graph TD
    A[Lịch GitHub Actions<br/>Cập nhật 3 lần/ngày] -->|Kích hoạt| B(fetch_news.py)
    B --> C{Nguồn tin}
    C -->|Báo chí RSS| D[Dùng trafilatura<br/>để cào nội dung bài viết]
    C -->|Kênh YouTube| E[Dùng youtube-transcript-api<br/>Lấy phụ đề]
    
    D --> F{Quốc tế hay VN?}
    E --> F
    
    F -->|Quốc tế| G[Dịch thuật sang Tiếng Việt<br/>& Giữ nội dung gốc Tiếng Anh]
    F -->|Tiếng Việt| H[Giữ nguyên nội dung]
    
    G --> I[Gemini AI Batching<br/>Tóm tắt song ngữ Việt & Anh]
    H --> I
    
    I --> J[Gemini AI Clustering<br/>Phân nhóm Chủ đề]
    J --> K[(Lưu trữ dài hạn<br/>vào SQLite data/news.db)]
    K --> L[Xuất 3 ngày gần nhất<br/>ra data/news.json]
    L --> M[GitHub Actions Push<br/>Cập nhật GitHub Pages]
```

## 🛡️ Vượt giới hạn AI (Rate Limit) trên GitHub Actions
Do hệ thống sử dụng API **Gemini AI phiên bản miễn phí** của Google (giới hạn ngặt nghèo 15 lệnh/phút), chúng ta đã xử lý triệt để nguy cơ quá tải (Lỗi 429) khi chạy trên server tốc độ cao của GitHub:
- **Gom lô thông minh (Batching):** AI gộp 10 bài viết thành 1 lần hỏi (1 request) thay vì hỏi lắt nhắt từng bài.
- **Điều phối nhịp độ (Pacing):** Sau mỗi lô thành công, script bắt buộc "ngủ" (Sleep) 4 giây trước khi bắn lô tiếp theo.
- **Tự động phục hồi (Exponential Backoff):** Nếu API của Google từ chối do quá tải (Lỗi HTTP 429), script không chết mà sẽ kiên nhẫn lùi lại và chờ **15 giây -> 30 giây -> 45 giây** rồi gửi lại.
👉 **Kết luận:** Khi bạn treo tool trên GitHub Actions, tính năng AI hoàn toàn 100% **KHÔNG bị giới hạn** và không bao giờ chết giữa chừng. Nó chỉ đơn giản là chạy thong thả chậm lại một chút để luôn tuân thủ giới hạn của Google!


## Cách setup (làm 1 lần)

1. Tạo repo mới trên GitHub (public hoặc private đều được), tên gì cũng được, ví dụ `tech-news-daily`.
2. Push toàn bộ thư mục này lên repo:
   ```bash
   cd tech-news-daily
   git init
   git add .
   git commit -m "Khởi tạo bản tin công nghệ"
   git branch -M main
   git remote add origin https://github.com/<username>/<repo>.git
   git push -u origin main
   ```
3. Vào **Settings → Pages** trên GitHub repo:
   - Ở mục "Build and deployment" → Source, chọn **"GitHub Actions"** (không phải "Deploy from a branch").
4. Vào tab **Actions** → chọn workflow "Cập nhật tin tức & deploy" → bấm **"Run workflow"** để chạy lần đầu tiên ngay (không cần đợi tới sáng mai).
5. Sau khi chạy xong (khoảng 1-2 phút), vào lại **Settings → Pages**, sẽ thấy link dạng:
   `https://<username>.github.io/<repo>/`
   → Đây chính là trang bạn vào đọc mỗi sáng. Bookmark lại hoặc đặt làm trang chủ trình duyệt.

## Cách hoạt động

- Tự động cập nhật 3 lần mỗi ngày lúc **5:00 sáng**, **12:00 trưa**, và **18:00 chiều** (giờ Việt Nam). GitHub Actions sẽ tự động:
  1. Chạy `fetch_news.py` → lấy tin mới từ các nguồn RSS feed và kênh YouTube.
  2. Phân tích nội dung gốc đầy đủ, dịch thuật và sinh tóm tắt ý chính song ngữ qua Gemini AI (được cấu hình gom lô và giãn cách an toàn để tiết kiệm Token/tránh lỗi Rate Limit 429 trên tài khoản miễn phí).
  3. Cập nhật cơ sở dữ liệu `data/news.db`, kết xuất 3 ngày gần nhất ra `data/news.json` và deploy lại trang tĩnh.

## Muốn chạy tay ngay lập tức (không đợi lịch)

Vào tab **Actions** trên GitHub → chọn workflow **🕷️ Auto Fetch News Daily** → **"Run workflow"**.

## Lưu trữ: SQLite thay vì chỉ ghi đè JSON

Từ giờ, dữ liệu được lưu vào `data/news.db` (SQLite) — đây là nguồn dữ liệu chính, giữ **toàn bộ lịch sử** các bài đã fetch. Mỗi lần chạy, script chỉ **thêm bài mới**, không đụng vào bài đã có sẵn trong DB — nên ngày đăng của một bài không bao giờ bị ghi đè ở lần fetch sau.

`data/news.json` vẫn được tạo ra mỗi lần chạy, nhưng giờ nó chỉ là **bản xuất tạm thời** từ DB — mặc định chứa các bài trong 3 ngày gần nhất (`EXPORT_WINDOW_DAYS` trong `fetch_news.py`, có thể chỉnh), phục vụ đúng nhu cầu "đọc tin hot trong ngày". Trang web chỉ đọc `news.json`, không cần đọc thẳng `.db`.

Bài cũ hơn 90 ngày sẽ tự động bị xóa khỏi DB (`keep_days=90` trong hàm `prune_old_articles`) để tránh DB phình to vô hạn theo thời gian. Muốn giữ lâu hơn/ngắn hơn, chỉnh số này.

## Thời gian tin tức: dùng giờ đăng thật, không phải giờ fetch

Trước đây có lỗi: nếu 1 nguồn RSS không cung cấp `pubDate`, script sẽ âm thầm dùng giờ chạy script làm giờ đăng — khiến tin cũ hiển thị như vừa đăng. Giờ đã sửa:

- Nếu feed **có** ngày đăng thật → dùng chính xác ngày đó, không đổi qua các lần fetch sau.
- Nếu feed **không có** ngày đăng (một số feed thiếu `pubDate`) → script in cảnh báo rõ ràng trong log, đánh dấu bài đó là `published_is_estimated: true`, và trên web sẽ hiện dấu `~` trước thời gian (ví dụ `~2 giờ trước`) kèm tooltip giải thích khi hover — để bạn biết đây là ước lượng, không phải giờ đăng chính xác từ tòa soạn.
- Vì bài chỉ được ghi 1 lần vào DB, thời điểm ước lượng đó cũng được "đóng băng" ngay từ lần đầu tiên phát hiện bài, không bị nhảy lung tung ở các lần fetch sau.

## Đọc bài viết ngay trong trang

Bấm vào bất kỳ tin nào để mở modal đọc nội dung ngay trong giao diện của bạn, không rời khỏi trang.

**Cách hoạt động:** ban đầu bản thử nghiệm dùng iframe để nhúng thẳng trang gốc, nhưng hầu hết các trang báo lớn (TechCrunch, The Verge...) chủ động chặn việc bị nhúng (qua header `X-Frame-Options`/`Content-Security-Policy`) để bảo vệ traffic — đây là giới hạn từ chính server của họ, trình duyệt bắt buộc phải tuân theo, không có cách nào vượt qua từ phía JavaScript/HTML.

Vì vậy, `fetch_news.py` giờ **scrape nội dung phía server** (bằng `trafilatura`, kèm User-Agent giống trình duyệt thật để tăng tỷ lệ thành công) — Python tải trang về, tách phần bài viết chính (bỏ menu/quảng cáo), lưu vào database. Trang web sau đó hiển thị lại nội dung đó bằng giao diện của chính bạn, ghi rõ nguồn ở đầu và cuối bài. Đây cũng là cách các RSS reader chuyên nghiệp (Feedly, Inoreader) vận hành — không có công cụ tổng hợp tin nào nhúng trực tiếp trang báo lớn bằng iframe cả, vì ai cũng bị chặn giống nhau.

Một số trang vẫn có thể scrape thất bại (chặn bot mạnh hơn, cần JavaScript render, hoặc cấu trúc HTML lạ). Khi đó modal hiện tạm mô tả ngắn từ RSS kèm ghi chú, và nút "Đọc bài gốc" để mở trang thật.

## Thêm/bớt nguồn tin

**Cách 1 — sửa trực tiếp file (khuyên dùng, áp dụng ngay khi chạy Actions):**
Sửa `sources.json` ở thư mục gốc. Mỗi nguồn cần: `name`, `url` (link RSS), `region` (`"intl"` hoặc `"vn"`). Ví dụ:
```json
{"name": "Wired", "url": "https://www.wired.com/feed/rss", "region": "intl"}
```
Tìm RSS feed của 1 trang bất kỳ: thường là `<domain>/feed/`, `<domain>/rss`, hoặc `<domain>/rss.xml`. Có thể tìm bằng cách search "<tên trang> RSS feed url".

**Cách 2 — dùng nút "+ Quản lý nguồn" ngay trên trang web:**
Bấm nút này, nhập tên + URL RSS + khu vực, bấm "Thêm nguồn". Nguồn mới sẽ lưu trên trình duyệt bạn đang dùng (localStorage), hiện ngay trong danh sách quản lý. Nhưng vì đây là trang tĩnh (không có server để tự ghi file), nguồn này **chưa được fetch tin** cho tới khi bạn:
1. Bấm "Sao chép JSON" trong modal đó
2. Dán đè nội dung vào file `sources.json`
3. Commit + push lên GitHub (hoặc chờ lần chạy Actions tiếp theo tự lấy)

Nói cách khác: tool trên web giúp bạn **soạn sẵn** danh sách nguồn mới mà không cần tự gõ JSON tay, nhưng bước đồng bộ vào file vẫn cần làm thủ công 1 lần.

## Chạy thử ở máy cá nhân (không bắt buộc)

```bash
pip install -r requirements.ci.txt
python backend/fetch_news.py --no-youtube
# Sau đó mở index.html bằng 1 local server, ví dụ:
python -m http.server 8080
# rồi vào http://localhost:8080
```

## Cấu trúc project

```
tech-news-daily/
├── backend/                   # Toàn bộ 20 module Python (crawler, anti-bot, router VI/EN, NLP, ML, RMD dict)
│   ├── fetch_news.py          # Crawler & điều phối chính
│   ├── run_pipeline.py        # Pipeline tổng hợp & làm giàu dữ liệu
│   ├── http_client.py         # Anti-bot client (requests + curl_cffi + cloudscraper)
│   ├── browser_fetcher.py     # Fallback Playwright Chromium + nạp extension
│   ├── pipeline_router.py     # Phân luồng tách biệt VI / EN
│   ├── topic_synthesizer.py   # Gom cụm & tổng hợp tóm tắt đa nguồn
│   ├── translate_glossary.py  # Dịch thuật khóa thuật ngữ chuyên ngành
│   ├── import_rmd_dict.py     # Nạp từ điển EN→VI từ RMD vào SQLite
│   └── ...                    # Smart summarizer, Quantum NLP, Precision Filter, AI League...
├── extension/                 # Chrome/Edge Extension (Manifest V3) cào tin bằng IP máy nhà
├── css/                       # Bộ CSS giao diện và hoạt họa
├── js/                        # Bộ điều khiển JavaScript phía Client
├── data/                      # SQLite news.db, rmd_dict.json, news.json, news.js, graph, stats
├── index.html                 # Giao diện trang chủ (PC + Di động)
├── article.html               # Trang đọc bài viết chi tiết
├── sources.html               # Trang quản lý nguồn báo
├── dashboard.html             # Trang Dashboard thống kê hệ thống
├── sources.json               # Danh sách 28 nguồn tin RSS/Atom
└── .github/workflows/
    ├── fetch_daily.yml        # Lịch chạy tự động cập nhật tin (06:00 & 22:00 VN)
    ├── train_weekly.yml       # Lịch huấn luyện mô hình Adaptive ML hàng tuần
    └── deploy.yml             # Cấu hình tự động triển khai trang GitHub Pages
```

## Bản quyền & Điều khoản sử dụng

**Copyright © 2026 Trần Minh Thuận (`Thuantran520`). All Rights Reserved.**

Dự án này được đăng tải **chỉ nhằm mục đích chứng minh quyền tác giả, học thuật và portfolio cá nhân**.

- **Không cho phép** sao chép, phân phối lại, chỉnh sửa, thương mại hóa hoặc tái sử dụng bất kỳ phần nào của mã nguồn nếu chưa có sự đồng ý bằng văn bản của tác giả.
- Xem chi tiết tại tệp [LICENSE](LICENSE).

