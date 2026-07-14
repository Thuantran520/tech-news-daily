# Tech News Daily Backend Scraper

Đây là hệ thống Backend tự động hóa cào tin tức (Scraping), dịch thuật và lưu trữ Database cho ứng dụng Tech News Daily.

## 🚀 Tính năng nổi bật
1. **Quản lý Database SQLite (`articles.db`)**: Lưu trữ vĩnh viễn tin tức, ngăn ngừa trùng lặp dữ liệu.
2. **Cào dữ liệu chuyên sâu (Full-text Scraping)**: Tự động truy cập link bài báo và cào toàn bộ nội dung HTML sạch bằng `readability-lxml`. 
3. **Lọc nội dung lỗi**: Nếu bài quá ngắn (nhỏ hơn 50 từ) hoặc trang web chặn bot, hệ thống sẽ bỏ qua phần `content` (trả về null), lúc này Frontend của bạn sẽ tự động hiển thị iFrame hoặc cảnh báo theo đúng luồng đã thiết kế!
4. **Tự động dịch thuật (Auto Translate)**: Sử dụng `deep-translator` dịch tự động tiêu đề, tóm tắt và toàn bộ nội dung của tin tức Quốc tế (ví dụ: TechCrunch, The Verge) sang Tiếng Việt.
5. **Xuất file JSON**: Đẩy tự động dữ liệu sang `../data/news.json` cho giao diện Frontend.

## ⚙️ Cài đặt & Sử dụng

Yêu cầu: Python 3.8+

1. Cài đặt thư viện:
```bash
pip install -r requirements.txt
```

2. Chạy Scraper để lấy tin mới:
```bash
python scraper.py
```

*Bạn có thể thiết lập CronJob (Linux) hoặc Task Scheduler (Windows) để chạy file `scraper.py` mỗi 30 phút, hoặc đẩy lên GitHub Actions để tự động cập nhật.*
