# Bản tin công nghệ sáng nay

Trang tĩnh tự động thu thập tin công nghệ (quốc tế + Việt Nam) mỗi sáng, host free trên GitHub Pages.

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

- Mỗi sáng lúc **6:00 giờ Việt Nam**, GitHub Actions tự động:
  1. Chạy `fetch_news.py` → lấy tin mới từ các RSS feed
  2. Ghi vào `data/news.json`
  3. Commit dữ liệu mới + deploy lại trang
- Bạn không cần làm gì cả, chỉ cần mở link trang mỗi sáng.

## Muốn chạy tay ngay lập tức (không đợi lịch)

Vào tab **Actions** trên GitHub → chọn workflow → **"Run workflow"**.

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
pip install -r requirements.txt
python fetch_news.py
# Sau đó mở index.html bằng 1 local server, ví dụ:
python -m http.server 8080
# rồi vào http://localhost:8080
```

## Cấu trúc project

```
tech-news-daily/
├── fetch_news.py              # Script fetch + xử lý RSS
├── requirements.txt
├── index.html                  # Giao diện trang
├── data/news.json              # Dữ liệu tin (tự động cập nhật)
└── .github/workflows/
    └── update-news.yml         # Lịch chạy tự động + deploy
```
