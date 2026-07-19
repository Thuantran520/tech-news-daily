#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_models.py — Kiểm tra nhanh Smart Summarizer (không dùng HuggingFace).
Thay thế file test HuggingFace Inference cũ.
"""

from smart_summarizer import summarize, get_algo_stats, ALGO_LIST

TEST_CASES = [
    {
        "title": "Google ra mắt Gemini 2.0 Ultra với khả năng lập trình cực mạnh",
        "content": """
        Google hôm nay chính thức công bố Gemini 2.0 Ultra, thế hệ mô hình AI mạnh nhất
        từ trước tới nay. Mô hình mới đạt điểm benchmark vượt trội so với GPT-4 và Claude
        trên bài kiểm tra lập trình, toán học. Theo Google, Gemini 2.0 Ultra được huấn
        luyện trên hơn 100 ngôn ngữ lập trình và viết code với ít lỗi hơn 40%.
        Sundar Pichai cho biết: "Đây là bước ngoặt quan trọng nhất trong lịch sử AI của Google."
        Mô hình tích hợp vào Google Workspace và Android trong quý 1 năm 2026.
        Giá mỗi 1 triệu token đầu vào là 3.5 USD và 10.5 USD cho token đầu ra.
        """,
    },
    {
        "title": "Lỗ hổng zero-day CVE-2026-1234 ảnh hưởng toàn bộ Windows 11",
        "content": """
        Microsoft vừa xác nhận lỗ hổng bảo mật nghiêm trọng CVE-2026-1234 với điểm CVSS 9.8.
        Lỗ hổng cho phép kẻ tấn công thực thi mã từ xa (RCE) mà không cần xác thực.
        CISA khuyến nghị vá lỗi ngay lập tức. Hơn 1 tỷ thiết bị Windows 11 bị ảnh hưởng.
        Bản vá khẩn cấp đã được phát hành hôm nay qua Windows Update.
        """,
    },
]

print("=" * 60)
print("  🧪 Test Smart Summarizer (Sumy + Thompson Sampling)")
print("=" * 60)

for i, tc in enumerate(TEST_CASES, 1):
    print(f"\n[Test {i}] {tc['title'][:55]}...")
    summary, highlights, algo = summarize(tc["title"], tc["content"])
    print(f"  Algo      : {algo}")
    print(f"  Summary   : {summary[:120]}...")
    print(f"  Highlights: {len(highlights)} điểm")
    for h in highlights:
        print(f"    • {h[:90]}")

print("\n" + "=" * 60)
print("  🎰 Thompson Sampling Stats:")
for algo, st in get_algo_stats().items():
    bar = "█" * int(st["win_rate"] * 20) + "░" * (20 - int(st["win_rate"] * 20))
    print(f"  {algo:<12} [{bar}] {st['win_rate']:.1%} (n={st['confidence']})")
print("=" * 60)
print("✅ Tất cả test đều chạy thành công!")
