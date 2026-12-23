#!/usr/bin/env python3
"""
reading_mode.py
================
Chuẩn bị dữ liệu cho tính năng "Đọc bản gốc + dịch từng đoạn khi cần"
(chế độ học tiếng Anh qua tin tức).

Ý TƯỞNG:
    Người đọc thấy bài viết gốc bằng tiếng Anh trước. Mỗi đoạn văn có
    một nút/nhãn nhỏ để bấm dịch RIÊNG đoạn đó sang tiếng Việt (không
    dịch sẵn toàn bộ bài -> tiết kiệm quota dịch, và khuyến khích người
    đọc tự đọc gốc trước).

CÁCH TÍCH HỢP VÀO fetch_news.py:
    1. Đặt file này cùng thư mục với fetch_news.py.
    2. Import:
           from reading_mode import build_reading_paragraphs
    3. Sau khi có `original_content` (bài gốc tiếng Anh đã scrape xong,
       biến "item['original_content']" trong scrape_and_process_item),
       gọi:
           item["reading_paragraphs"] = json.dumps(
               build_reading_paragraphs(item["original_content"]),
               ensure_ascii=False
           )
    4. Thêm cột mới trong init_db():
           ("reading_paragraphs", "TEXT")
       và thêm "reading_paragraphs" vào câu lệnh UPDATE khi ghi kết quả
       scrape vào DB (đoạn "UPDATE articles SET ..." trong main()).
    5. Frontend (JS) đọc field `reading_paragraphs` (list các đoạn) và
       render mỗi đoạn kèm 1 nút "Dịch đoạn này" -> gọi API dịch
       on-demand (không dịch trước, chỉ dịch khi user bấm) dùng hàm
       translate_with_glossary() trong translate_glossary.py.

    Đây CHỈ xử lý bước tách đoạn — việc dịch on-demand từng đoạn cụ thể
    do frontend + endpoint dịch xử lý (có thể là 1 GitHub Actions/serverless
    function nhỏ, hoặc gọi lại translate_glossary lúc build).
"""

import re


def build_reading_paragraphs(original_content, min_sentences_per_chunk=3, max_words_per_chunk=80):
    """
    Tách bài viết gốc (tiếng Anh) thành danh sách các đoạn phù hợp để
    hiển thị dạng "click-to-translate".

    Ưu tiên giữ đoạn văn tự nhiên (ngăn cách bởi xuống dòng) nếu nguồn
    có sẵn cấu trúc đó. Nếu nội dung là một khối văn bản liền không có
    xuống dòng rõ ràng (thường gặp khi trafilatura/newspaper3k trả về
    text đã làm phẳng), sẽ tự nhóm 3 câu/đoạn để tạo đoạn đọc hợp lý.

    Args:
        original_content: str, nội dung bài viết gốc tiếng Anh.
        min_sentences_per_chunk: số câu tối thiểu gộp thành 1 đoạn khi
            phải tự tách (áp dụng cho trường hợp không có xuống dòng).
        max_words_per_chunk: giới hạn mềm số từ mỗi đoạn để tránh đoạn
            quá dài khi tự gộp câu.

    Returns:
        list[str]: danh sách các đoạn văn bản gốc, đã lược bỏ dòng trắng.
    """
    if not original_content or not original_content.strip():
        return []

    text = original_content.strip()

    # Trường hợp 1: nguồn có sẵn xuống dòng phân đoạn rõ ràng -> dùng luôn
    raw_paragraphs = [p.strip() for p in text.split("\n") if p.strip()]
    if len(raw_paragraphs) > 1:
        return _merge_too_short_paragraphs(raw_paragraphs)

    # Trường hợp 2: một khối text liền -> tự tách theo câu rồi nhóm lại
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if s.strip()]

    paragraphs = []
    current_chunk = []
    current_word_count = 0

    for sentence in sentences:
        current_chunk.append(sentence)
        current_word_count += len(sentence.split())

        enough_sentences = len(current_chunk) >= min_sentences_per_chunk
        too_many_words = current_word_count >= max_words_per_chunk

        if enough_sentences or too_many_words:
            paragraphs.append(" ".join(current_chunk))
            current_chunk = []
            current_word_count = 0

    if current_chunk:
        paragraphs.append(" ".join(current_chunk))

    return paragraphs


def _merge_too_short_paragraphs(paragraphs, min_words=8):
    """
    Gộp các đoạn quá ngắn (thường là tiêu đề phụ, caption ảnh còn sót lại
    sau khi trích xuất) vào đoạn kế tiếp, để tránh hiển thị đoạn 1-2 từ
    kèm nút dịch trông thừa thãi trên giao diện.
    """
    if not paragraphs:
        return paragraphs

    merged = []
    buffer = ""

    for p in paragraphs:
        if buffer:
            p = f"{buffer} {p}"
            buffer = ""

        if len(p.split()) < min_words:
            buffer = p
        else:
            merged.append(p)

    if buffer:
        if merged:
            merged[-1] = f"{merged[-1]} {buffer}"
        else:
            merged.append(buffer)

    return merged


if __name__ == "__main__":
    # Demo nhanh với 2 trường hợp: có xuống dòng sẵn / không có
    sample_with_breaks = (
        "OpenAI announced a new model today.\n\n"
        "The model reportedly improves reasoning benchmarks by 12%.\n\n"
        "Analysts say this could pressure competitors like Anthropic and Google."
    )
    sample_flat = (
        "OpenAI announced a new model today. The model reportedly improves "
        "reasoning benchmarks by 12%. Analysts say this could pressure "
        "competitors like Anthropic and Google. The company plans to roll "
        "out access gradually starting next week. Pricing details have not "
        "yet been announced."
    )

    print("--- Có xuống dòng sẵn ---")
    for para in build_reading_paragraphs(sample_with_breaks):
        print("•", para)

    print("\n--- Không có xuống dòng (tự nhóm câu) ---")
    for para in build_reading_paragraphs(sample_flat):
        print("•", para)
