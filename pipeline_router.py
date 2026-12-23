#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pipeline_router.py
==================
Bộ lọc, phân loại ngôn ngữ & phân luồng xử lý tách biệt (zero-conflict pipeline):

  1. Pre-Filter Gate:
       Loại bỏ/bỏ qua sớm các bài `is_cve`, `title_only`, `skip_ml_summary` hoặc quá ngắn
       trước khi tốn tài nguyên dịch thuật / tóm tắt.
  2. Language Router:
       Phân biệt chính xác bài Tiếng Việt (`vi`) và Tiếng Anh (`en`) bằng tổ hợp
       dấu tiếng Việt + từ chức năng + gợi ý `region` (không tin tuyệt đối vào `region`).
  3. Isolated Multi-Lane Execution (không tranh chấp, mỗi bài chỉ do 1 worker giữ tại 1 thời điểm):
       - Luồng VI (`vi_lane`): đi THẲNG vào Summary Worker Pool (không chờ dịch).
       - Luồng EN (`en_lane`): đi qua Translation Worker Pool (giới hạn luồng chống 429)
         → dịch xong từng bài sẽ chuyển ngay sang Summary Worker Pool.
  4. Bảo toàn dữ liệu gốc:
       Các trường `original_title`, `original_summary`, `original_content` không bị ghi đè.
"""

from __future__ import annotations

import concurrent.futures
import re
from typing import Callable

# Dấu tiếng Việt đặc trưng (ngoài bảng chữ cái Latin cơ bản)
_VI_DIACRITIC_RE = re.compile(
    r"[ăâđêôơưàáảãạằắẳẵặầấẩẫậèéẻẽẹềếểễệìíỉĩịòóỏõọồốổỗộờớởỡợùúủũụừứửữựỳýỷỹỵ]",
    re.IGNORECASE,
)

# Từ chức năng tiếng Việt phổ biến (dùng kết hợp để giảm nhận diện sai)
_VI_STOP_RE = re.compile(
    r"\b(của|và|cho|trong|với|những|các|được|không|người|khi|này|nhiều|tại|nhưng|theo|sau|trước|làm|mới|nhất|công nghệ|việt nam)\b",
    re.IGNORECASE,
)


def detect_article_language(item: dict) -> str:
    """
    Nhận diện ngôn ngữ chính của bài viết ('vi' hoặc 'en').
    Ưu tiên phân tích văn bản thực tế (tiêu đề + tóm tắt), dùng `region` làm tie-breaker.
    """
    sample = " ".join(
        str(x) for x in (
            item.get("title") or "",
            item.get("summary") or "",
        ) if x
    ).strip()

    if not sample:
        return "vi" if item.get("region") == "vn" else "en"

    alpha_chars = sum(1 for c in sample if c.isalpha())
    vi_chars = len(_VI_DIACRITIC_RE.findall(sample))
    vi_hits = len(_VI_STOP_RE.findall(sample))

    # Nếu có tỷ lệ dấu tiếng Việt rõ rệt hoặc nhiều từ chức năng tiếng Việt -> luồng VI
    if alpha_chars > 0 and (vi_chars / alpha_chars) >= 0.04:
        return "vi"
    if vi_hits >= 2:
        return "vi"
    if item.get("region") == "vn" and vi_chars >= 1:
        return "vi"

    return "en"


def should_bypass_pipeline(item: dict) -> tuple[bool, str]:
    """
    Lọc sớm các bài không cần đi vào luồng dịch/tóm tắt nặng.
    Trả về (should_bypass, reason).
    """
    if item.get("is_cve"):
        return True, "cve_custom"
    if item.get("skip_ml_summary") or item.get("title_only"):
        return True, "title_only_or_social"

    title = (item.get("title") or "").strip()
    if len(title) < 10:
        return True, "title_too_short"

    return False, ""


def route_and_process_articles(
    items: list[dict],
    translate_fn: Callable[[dict], dict],
    summarize_fn: Callable[[dict], dict],
    max_translate_workers: int = 3,
    max_summarize_workers: int = 4,
) -> tuple[list[dict], dict]:
    """
    Phân loại & chạy song song 2 luồng tách biệt:
      - VI -> thẳng Summary Pool
      - EN -> Translation Pool -> Summary Pool (pipeline streaming theo từng bài)
    """
    stats = {
        "total": len(items),
        "vi_direct": 0,
        "en_translated": 0,
        "bypassed": 0,
        "translate_errors": 0,
        "summarize_errors": 0,
    }

    passthrough: list[dict] = []
    vi_lane: list[dict] = []
    en_lane: list[dict] = []

    for item in items:
        bypass, _reason = should_bypass_pipeline(item)
        if bypass:
            passthrough.append(item)
            stats["bypassed"] += 1
            continue

        lang = detect_article_language(item)
        item["detected_lang"] = lang
        if lang == "vi":
            vi_lane.append(item)
            stats["vi_direct"] += 1
        else:
            en_lane.append(item)

    print(
        f"\n[Router] 🔀 Phân luồng {len(items)} bài: "
        f"{len(vi_lane)} VI (tóm tắt ngay) | "
        f"{len(en_lane)} EN (dịch → tóm tắt) | "
        f"{len(passthrough)} bỏ qua/giữ nguyên (CVE/title_only/ngắn)"
    )

    # Snapshot read-only các trường gốc trước khi đưa vào luồng dịch để chống ghi đè
    for item in en_lane:
        if not item.get("original_title"):
            item["original_title"] = item.get("title") or ""
        if not item.get("original_summary"):
            item["original_summary"] = item.get("summary") or ""
        if not item.get("original_content") and item.get("content"):
            item["original_content"] = item.get("content")

    completed: list[dict] = list(passthrough)

    def _safe_translate(art: dict) -> dict:
        try:
            return translate_fn(art)
        except Exception as exc:
            stats["translate_errors"] += 1
            print(f"  [EN Translate Error] {str(art.get('title', ''))[:40]}: {exc}")
            return art

    def _safe_summarize(art: dict) -> dict:
        try:
            return summarize_fn(art)
        except Exception as exc:
            stats["summarize_errors"] += 1
            print(f"  [Summarize Error] {str(art.get('title', ''))[:40]}: {exc}")
            return art

    summary_futures: list[concurrent.futures.Future] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, max_summarize_workers)) as sum_pool:
        # 1. Đẩy toàn bộ luồng Tiếng Việt thẳng vào Summary Pool ngay lập tức
        for vi_item in vi_lane:
            summary_futures.append(sum_pool.submit(_safe_summarize, vi_item))

        # 2. Chạy Translation Pool riêng cho luồng Tiếng Anh; bài nào dịch xong chuyển ngay sang Summary Pool
        if en_lane:
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, max_translate_workers)) as tr_pool:
                tr_futures = [tr_pool.submit(_safe_translate, en_item) for en_item in en_lane]
                for fut in concurrent.futures.as_completed(tr_futures):
                    translated_item = fut.result()
                    stats["en_translated"] += 1
                    summary_futures.append(sum_pool.submit(_safe_summarize, translated_item))

        # 3. Thu thập kết quả hoàn tất từ Summary Pool
        for fut in concurrent.futures.as_completed(summary_futures):
            completed.append(fut.result())

    print(
        f"[Router] ✅ Hoàn tất phân luồng: "
        f"{stats['vi_direct']} VI trực tiếp | "
        f"{stats['en_translated']} EN đã qua dịch | "
        f"lỗi dịch: {stats['translate_errors']} | "
        f"lỗi tóm tắt: {stats['summarize_errors']}"
    )
    return completed, stats
