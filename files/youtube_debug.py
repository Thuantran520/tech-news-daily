#!/usr/bin/env python3
"""
youtube_debug.py
=================
Tiện ích ghi log chi tiết khi youtube-transcript-api thất bại, để phân
biệt rõ NGUYÊN NHÂN thay vì chỉ biết "không lấy được phụ đề".

BỐI CẢNH:
    Trong fetch_news.py, hàm get_youtube_transcript() đã có cookie +
    4-layer fallback (youtube-transcript-api -> yt-dlp -> scrape metadata
    -> RSS description), nhưng một số video vẫn không lấy được phụ đề dù
    có cookie. Nguyên nhân thường là 1 trong 4 nhóm dưới đây — mỗi nhóm
    cần hướng xử lý khác nhau, không phải cứ "thêm cookie mạnh hơn" là
    xong.

CÁCH TÍCH HỢP VÀO fetch_news.py:
    1. Đặt file này cùng thư mục với fetch_news.py.
    2. Import ở đầu file:
           from youtube_debug import classify_transcript_error, log_transcript_failure
    3. Trong get_youtube_transcript(), ở khối except đang bắt lỗi của
       Layer 1 (đoạn "except Exception as e:" quanh dòng ~961), thay
       phần print bằng:
           log_transcript_failure(video_id, e)
    4. Chạy lại trên GitHub Actions, xem log để biết rõ mỗi video đang
       fail vì lý do gì (IP_BLOCKED / COOKIE_INVALID / SUBTITLES_DISABLED
       / RATE_LIMITED / UNKNOWN) — từ đó quyết định hướng xử lý:
         - SUBTITLES_DISABLED: video thật sự không có phụ đề, chấp nhận
           bỏ qua, để Layer 3/4 (metadata/RSS) xử lý thay.
         - IP_BLOCKED: do dải IP datacenter của GitHub Actions runner bị
           YouTube nghi ngờ - không có cách nào "sửa" bằng code, cần cân
           nhắc kiến trúc khác (vd chạy fetch phần này trên máy cá nhân
           / self-hosted runner thay vì GitHub-hosted runner).
         - COOKIE_INVALID: cookie đã hết hạn, cần export lại cookie mới
           từ trình duyệt đã đăng nhập YouTube.
         - RATE_LIMITED: đang gọi quá nhiều video liên tiếp, cân nhắc
           tăng delay giữa các lần gọi hoặc giảm số video xử lý mỗi lần
           chạy Actions.

    Module này CHỈ phân loại & ghi log lỗi — không thay đổi cách gọi
    mạng, không thêm proxy, không né bất kỳ cơ chế chống bot nào.
"""

from collections import Counter


ERROR_PATTERNS = {
    "SUBTITLES_DISABLED": [
        "subtitles are disabled",
        "no transcript",
        "transcriptsdisabled",
    ],
    "IP_BLOCKED": [
        "ipblocked",
        "requestblocked",
        "could not retrieve a transcript",
        "blocked",
    ],
    "COOKIE_INVALID": [
        "cookie",
        "login required",
        "sign in to confirm",
        "age restricted",
    ],
    "RATE_LIMITED": [
        "429",
        "too many requests",
        "rate limit",
    ],
    "VIDEO_UNAVAILABLE": [
        "video unavailable",
        "video is private",
        "video does not exist",
    ],
}


def classify_transcript_error(exception):
    """
    Phân loại exception từ youtube-transcript-api / yt-dlp thành 1 trong
    các nhóm nguyên nhân đã biết, dựa trên nội dung thông điệp lỗi.

    Args:
        exception: đối tượng Exception bắt được.

    Returns:
        str: mã phân loại lỗi (xem ERROR_PATTERNS), hoặc "UNKNOWN" nếu
             không khớp mẫu nào.
    """
    err_text = str(exception).lower()

    for category, patterns in ERROR_PATTERNS.items():
        if any(pattern in err_text for pattern in patterns):
            return category

    return "UNKNOWN"


def log_transcript_failure(video_id, exception, log_path=None):
    """
    Ghi log 1 dòng gọn cho mỗi lần lấy transcript thất bại, kèm phân
    loại nguyên nhân. In ra stdout (để thấy trong log GitHub Actions),
    và tùy chọn ghi thêm vào file để tổng hợp thống kê sau này.

    Args:
        video_id: str, ID video YouTube đang xử lý.
        exception: Exception bắt được.
        log_path: nếu truyền vào (vd "data/youtube_errors.log"), sẽ
                  append thêm 1 dòng vào file này để phân tích hàng loạt.
    """
    category = classify_transcript_error(exception)
    err_msg = str(exception).replace("\n", " ").strip()[:200]

    line = f"[YouTube][{category}] video_id={video_id} | {err_msg}"
    print(f"  {line}")

    if log_path:
        try:
            import os
            os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass  # logging không được phép làm crash pipeline chính

    return category


def summarize_error_log(log_path):
    """
    Đọc lại file log đã ghi bởi log_transcript_failure() và trả về thống
    kê số lượng lỗi theo từng nhóm nguyên nhân — hữu ích để xem sau vài
    lần chạy Actions, lỗi nào đang chiếm đa số.

    Ví dụ output:
        {'IP_BLOCKED': 14, 'SUBTITLES_DISABLED': 5, 'COOKIE_INVALID': 1}
    """
    counter = Counter()
    try:
        with open(log_path, "r", encoding="utf-8") as f:
            for line in f:
                for category in ERROR_PATTERNS:
                    if f"[{category}]" in line:
                        counter[category] += 1
                        break
                else:
                    if "[UNKNOWN]" in line:
                        counter["UNKNOWN"] += 1
    except FileNotFoundError:
        pass

    return dict(counter)


if __name__ == "__main__":
    # Demo phân loại với vài lỗi giả lập thường gặp
    class FakeError(Exception):
        pass

    test_cases = [
        FakeError("Subtitles are disabled for this video"),
        FakeError("RequestBlocked: your IP has been blocked"),
        FakeError("Sign in to confirm you're not a bot"),
        FakeError("HTTP Error 429: Too Many Requests"),
        FakeError("Video unavailable"),
        FakeError("Something completely unexpected happened"),
    ]

    for exc in test_cases:
        category = classify_transcript_error(exc)
        print(f"{category:20s} <- {exc}")
