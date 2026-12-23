#!/usr/bin/env python3
"""
listening_mode.py
==================
Chuẩn bị dữ liệu transcript kèm timestamp cho tính năng "luyện nghe"
(giống mô hình 4englishapp: mỗi dòng phụ đề có mốc thời gian riêng,
đồng bộ với video khi phát).

Ý TƯỞNG:
    fetch_news.py hiện tại (hàm get_youtube_transcript) đã gọi
    transcript.fetch() để lấy transcript, rồi GỘP LUÔN thành 1 chuỗi
    text phẳng (dùng cho tóm tắt TextRank/LSA...). Việc gộp đó làm mất
    timestamp gốc.

    Module này tách riêng bước "giữ nguyên timestamp" ra khỏi bước "gộp
    thành câu cho tóm tắt" — từ CÙNG một lần gọi transcript.fetch(),
    tạo ra 2 bản dữ liệu khác nhau cho 2 mục đích khác nhau:
        - listening_lines: giữ từng dòng ngắn + timestamp (luyện nghe)
        - (việc gộp câu cho tóm tắt đã có sẵn trong logic fetch_news.py,
          module này không đụng vào phần đó)

    KHÔNG gọi thêm bất kỳ request mạng nào mới, không tự implement lại
    việc gọi endpoint timedtext của YouTube — chỉ xử lý lại dữ liệu đã
    có sẵn từ youtube-transcript-api (thư viện đó đã lo phần gọi mạng).

CÁCH TÍCH HỢP VÀO fetch_news.py:
    1. Đặt file này cùng thư mục với fetch_news.py.
    2. Import ở đầu file:
           from listening_mode import build_listening_lines
    3. Trong get_youtube_transcript(), tại đoạn đang có:

           if transcript:
               import re
               raw_texts = []
               for t in transcript.fetch():
                   ...
               text = " ".join(raw_texts)
               ...
               if text:
                   return text

       Sửa thành lấy `entries = transcript.fetch()` MỘT LẦN, dùng entries
       đó cho cả 2 việc:

           if transcript:
               entries = transcript.fetch()

               # Bản cho luyện nghe (giữ timestamp)
               listening_lines = build_listening_lines(entries)

               # Bản cho tóm tắt (logic gộp câu hiện tại của bạn, giữ nguyên)
               raw_texts = [...]  # như code cũ, lặp qua entries thay vì transcript.fetch() lần 2
               text = " ".join(raw_texts)
               ...
               if text:
                   return text, listening_lines   # trả thêm listening_lines

    4. get_youtube_transcript() giờ trả về tuple (text, listening_lines)
       thay vì chỉ text — cần sửa lại nơi gọi hàm này để nhận cả 2 giá
       trị, và lưu listening_lines vào 1 cột mới trong DB, vd:
           item["listening_lines"] = json.dumps(listening_lines, ensure_ascii=False)
       Thêm cột ("listening_lines", "TEXT") vào init_db().

    5. Frontend đọc field listening_lines (list các {"time": float, "text": str})
       để render giao diện luyện nghe: highlight dòng đang phát theo
       thời gian video, cho phép click 1 dòng để tua video tới đó.
"""


def build_listening_lines(transcript_entries):
    """
    Chuyển transcript entries (từ transcript.fetch() của
    youtube-transcript-api) thành danh sách dòng kèm timestamp, giữ
    nguyên cách chia dòng gốc của YouTube — phù hợp hiển thị kiểu
    "luyện nghe" (mỗi dòng ngắn, đồng bộ theo thời gian thực).

    Args:
        transcript_entries: list các entry trả về từ transcript.fetch().
            Mỗi entry có thể là object có thuộc tính .text/.start/.duration
            (bản mới của youtube-transcript-api) hoặc dict có key
            'text'/'start'/'duration' (bản cũ) — hàm xử lý được cả 2.

    Returns:
        list[dict]: mỗi phần tử dạng
            {"time": float, "duration": float, "text": str}
        đã lược bỏ dòng rỗng và các chú thích dạng [Music]/(applause).
    """
    lines = []

    for entry in transcript_entries:
        text = entry.text if hasattr(entry, "text") else entry.get("text", "")
        start = entry.start if hasattr(entry, "start") else entry.get("start", 0.0)
        duration = (
            entry.duration if hasattr(entry, "duration") else entry.get("duration", 0.0)
        )

        clean_text = _clean_line(text)
        if not clean_text:
            continue

        lines.append({
            "time": round(float(start), 2),
            "duration": round(float(duration), 2),
            "text": clean_text,
        })

    return lines


def _clean_line(text):
    """
    Làm sạch 1 dòng phụ đề: bỏ xuống dòng thừa, bỏ chú thích dạng
    [Music]/[Applause]/(laughs) thường xuất hiện trong auto-caption.
    """
    import re

    if not text:
        return ""

    line = str(text).replace("\n", " ")
    line = re.sub(r"\[.*?\]|\(.*?\)", "", line)
    line = re.sub(r"^[✦>♪\s]+", "", line).strip()
    return line


def find_line_at_time(listening_lines, seconds):
    """
    Tiện ích phụ: tìm dòng phụ đề đang hiển thị tại thời điểm `seconds`
    của video — dùng cho frontend nếu muốn tính toán ở backend thay vì
    JS (vd để tạo preview "câu đang nói tại giây X" trong thumbnail).

    Args:
        listening_lines: list trả về từ build_listening_lines().
        seconds: float, thời điểm hiện tại của video.

    Returns:
        dict hoặc None: dòng phù hợp, hoặc None nếu không có dòng nào
        khớp (vd trước khi video bắt đầu nói).
    """
    current = None
    for line in listening_lines:
        if line["time"] <= seconds:
            current = line
        else:
            break
    return current


if __name__ == "__main__":
    # Demo với dữ liệu giả lập dạng dict (giống format transcript.fetch() trả về)
    fake_entries = [
        {"text": "Ho Chi Minh City is drafting an", "start": 0.0, "duration": 2.0},
        {"text": "ambitious master plan spanning 2025 to", "start": 2.0, "duration": 3.0},
        {"text": "[music]", "start": 5.0, "duration": 1.5},
        {"text": "2050 with a visionary 100-year outlook.", "start": 5.0, "duration": 3.0},
    ]

    lines = build_listening_lines(fake_entries)
    for l in lines:
        print(f"{l['time']:>6.2f}s  {l['text']}")

    print("\nDòng đang phát tại giây 4.5:", find_line_at_time(lines, 4.5))
