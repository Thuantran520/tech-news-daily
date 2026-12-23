#!/usr/bin/env python3
"""
translate_glossary.py
======================
Module dịch thuật có bảo vệ thuật ngữ chuyên ngành (glossary lock).

VẤN ĐỀ GIẢI QUYẾT:
    deep-translator (Google Translate free) dịch mù theo từ, dễ dịch sai
    các thuật ngữ công nghệ/bảo mật/AI (vd "container" -> "thùng chứa",
    "zero-day" -> dịch nghĩa đen sai). Module này khóa các thuật ngữ lại
    bằng placeholder trước khi gọi API dịch, sau đó thay lại bản dịch
    cố định đã định nghĩa sẵn trong GLOSSARY.

CÁCH TÍCH HỢP VÀO fetch_news.py:
    1. Đặt file này cùng thư mục với fetch_news.py
    2. Thêm import ở đầu fetch_news.py:
           from translate_glossary import translate_with_glossary
    3. Ở bất kỳ đâu đang gọi GoogleTranslator(...).translate(text) trực tiếp
       (thường trong phần xử lý bài quốc tế / is_international), thay bằng:
           from deep_translator import GoogleTranslator
           translator = GoogleTranslator(source="en", target="vi")
           translated = translate_with_glossary(text, translator)

    4. Tùy chỉnh / mở rộng GLOSSARY bên dưới theo domain tin của bạn
       (công nghệ, bảo mật, AI...). Càng thêm nhiều càng chính xác.

LƯU Ý:
    - Đây thuần là xử lý văn bản (regex + placeholder), không gọi thêm
      API nào ngoài GoogleTranslator sẵn có của bạn.
    - Không thay đổi cơ chế gọi mạng / rate-limit hiện tại của
      deep-translator.
"""

import re


# ─────────────────────────────────────────────────────────────────────────
# GLOSSARY: thuật ngữ tiếng Anh -> bản dịch tiếng Việt cố định (không để
# Google Translate tự quyết). Sắp xếp theo domain để dễ mở rộng.
# ─────────────────────────────────────────────────────────────────────────
GLOSSARY = {
    # --- Bảo mật / an ninh mạng ---
    "zero-day": "lỗ hổng zero-day",
    "zero day": "lỗ hổng zero-day",
    "exploit": "mã khai thác",
    "ransomware": "mã độc tống tiền",
    "malware": "phần mềm độc hại",
    "phishing": "lừa đảo phishing",
    "patch": "bản vá",
    "vulnerability": "lỗ hổng bảo mật",
    "backdoor": "cửa hậu",
    "botnet": "mạng botnet",
    "supply chain attack": "tấn công chuỗi cung ứng",
    "data breach": "rò rỉ dữ liệu",
    "threat actor": "tác nhân đe dọa",
    "CVE": "CVE",
    "CVSS": "CVSS",

    # --- AI / Machine Learning & Kiến trúc ---
    "large language model": "mô hình ngôn ngữ lớn",
    "large language models": "các mô hình ngôn ngữ lớn",
    "LLM": "LLM",
    "LLMs": "các mô hình LLM",
    "transformer": "kiến trúc Transformer",
    "transformers": "mô hình Transformer",
    "attention mechanism": "cơ chế chú ý (attention mechanism)",
    "dense attention": "cơ chế chú ý dày đặc",
    "fine-tuning": "tinh chỉnh (fine-tuning)",
    "inference": "suy luận (inference)",
    "training data": "dữ liệu huấn luyện",
    "neural network": "mạng nơ-ron",
    "reinforcement learning": "học tăng cường",
    "hallucination": "ảo giác (hallucination)",
    "prompt engineering": "kỹ thuật prompt",
    "context window": "cửa sổ ngữ cảnh",
    "token": "token",
    "embedding": "embedding",
    "agent": "AI agent",
    "open-weight": "trọng số mở (open-weight)",
    "world model": "mô hình thế giới (world model)",
    "world models": "các mô hình thế giới (world models)",

    # --- Tạp chí khoa học & Bản tin công nghệ uy tín ---
    "MIT Technology Review": "MIT Technology Review",
    "The Download": "Bản tin The Download",
    "The Algorithm": "Bản tin The Algorithm",
    "The Guardian": "The Guardian",
    "Nature": "Tạp chí Nature",
    "Wired": "Tạp chí Wired",
    "Fortune": "Tạp chí Fortune",
    "ScienceDaily": "ScienceDaily",

    # --- Công nghệ / dev nói chung ---
    "open source": "mã nguồn mở",
    "open-source": "mã nguồn mở",
    "container": "container",
    "containers": "các container",
    "kernel": "kernel",
    "API": "API",
    "cloud computing": "điện toán đám mây",
    "edge computing": "điện toán biên",
    "microservices": "kiến trúc microservices",
    "serverless": "serverless",
    "startup": "startup",
    "funding round": "vòng gọi vốn",
    "venture capital": "quỹ đầu tư mạo hiểm",
    "IPO": "IPO",
}


# ─────────────────────────────────────────────────────────────────────────
# Tích hợp tự động bộ từ điển EN→VI từ RMD (SQLite `data/news.db` bảng
# `rmd_dictionary`, fallback `data/rmd_dict.json`).
# Thuật ngữ công nghệ/bảo mật/AI trong `GLOSSARY` luôn được ưu tiên cao nhất.
# ─────────────────────────────────────────────────────────────────────────
def _load_merged_glossary() -> dict:
    merged = {}
    try:
        from import_rmd_dict import load_rmd_glossary_from_db
        rmd_terms = load_rmd_glossary_from_db(
            categories=("professional", "diplomatic", "idiom_bi", "proverb")
        )
        for en, vi in rmd_terms.items():
            # Chỉ giữ các cụm từ/thành ngữ nhiều từ hoặc thuật ngữ chuyên ngành rõ ràng
            if en and vi and (len(en) >= 5 or " " in en):
                clean_vi = vi.split("/")[0].strip() if "/" in vi else vi.strip()
                if clean_vi:
                    merged[en] = clean_vi
    except Exception:
        pass

    # Glossaries công nghệ gốc luôn ghi đè để giữ chính xác ngữ cảnh tech/security
    lower_existing = {k.lower(): k for k in GLOSSARY}
    for k in list(merged.keys()):
        if k.lower() in lower_existing:
            del merged[k]
    merged.update(GLOSSARY)
    return merged


GLOSSARY = _load_merged_glossary()


def protect_terms(text, glossary=GLOSSARY):
    """
    Thay các thuật ngữ trong `text` bằng placeholder duy nhất (__TERM0__,
    __TERM1__...) để tránh bị GoogleTranslator dịch sai. Trả về text đã
    thay placeholder + dict tra cứu placeholder -> bản dịch cố định.

    Sắp xếp thuật ngữ dài trước để tránh match nhầm cụm ngắn nằm bên
    trong cụm dài hơn (vd "zero-day" phải match trước "day").
    """
    if not text:
        return text, {}

    placeholders = {}
    protected_text = text
    terms_sorted = sorted(glossary.keys(), key=len, reverse=True)

    for i, term in enumerate(terms_sorted):
        # Dùng ranh giới không phải chữ/số/gạch dưới để an toàn hơn với cụm có dấu gạch nối
        pattern = r'(?<![\w])' + re.escape(term) + r'(?![\w])'
        if re.search(pattern, protected_text, flags=re.IGNORECASE):
            placeholder = f"__TERM{i}__"
            protected_text = re.sub(
                pattern, placeholder, protected_text, flags=re.IGNORECASE
            )
            placeholders[placeholder] = glossary[term]

    return protected_text, placeholders


def restore_terms(translated_text, placeholders):
    """Thay placeholder trong bản dịch bằng bản dịch cố định đã định nghĩa."""
    if not translated_text:
        return ""
    if not placeholders:
        return translated_text

    result = translated_text
    for placeholder, translation in placeholders.items():
        # Extract numeric id so we can still match if Google Translate inserts spaces
        # or alters underscores (e.g. "__ TERM 0 __", "_TERM0_").
        m = re.search(r'(\d+)', placeholder)
        if m:
            idx = m.group(1)
            flex_pattern = rf'_*\s*TERM\s*{idx}\s*_*'
            if re.search(flex_pattern, result, flags=re.IGNORECASE):
                result = re.sub(
                    flex_pattern, lambda _match, t=translation: t, result, flags=re.IGNORECASE
                )
                continue
        result = re.sub(
            re.escape(placeholder), lambda _match, t=translation: t, result, flags=re.IGNORECASE
        )
    return result


def _translate_single_chunk(chunk, translator, glossary):
    """Dịch an toàn một đoạn ngắn có bảo vệ thuật ngữ, tránh lỗi None/500."""
    if not chunk or not chunk.strip():
        return chunk
    protected, placeholders = protect_terms(chunk, glossary)
    translated = translator.translate(protected)
    if not translated or "500 (Server Error)" in translated:
        return chunk
    return restore_terms(translated, placeholders)


def translate_with_glossary(text, translator, glossary=GLOSSARY, chunk_size=4500):
    """
    Dịch `text` bằng `translator` (instance GoogleTranslator có sẵn) nhưng
    giữ nguyên các thuật ngữ trong glossary.

    Args:
        text: văn bản gốc tiếng Anh cần dịch.
        translator: instance đã khởi tạo, vd
                    GoogleTranslator(source="en", target="vi")
        glossary: dict thuật ngữ, mặc định dùng GLOSSARY ở trên.
        chunk_size: deep-translator giới hạn ký tự mỗi lần gọi (~5000),
                    nên cắt bớt nếu văn bản quá dài.

    Returns:
        str: văn bản đã dịch, thuật ngữ chuyên ngành được giữ đúng.
    """
    if not text or not text.strip():
        return text

    if len(text) <= chunk_size:
        return _translate_single_chunk(text, translator, glossary)

    # Văn bản dài -> cắt theo đoạn/câu rồi dịch từng phần, ghép lại
    parts = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    current = ""
    for part in parts:
        part = part.strip()
        if not part:
            continue
        if len(current) + len(part) + 1 > chunk_size:
            if current:
                chunks.append(current)
            # Nếu một câu đơn vẫn vượt chunk_size thì cắt theo khoảng trắng
            if len(part) > chunk_size:
                for start in range(0, len(part), chunk_size):
                    chunks.append(part[start:start + chunk_size].strip())
                current = ""
            else:
                current = part
        else:
            current = f"{current} {part}".strip()
    if current:
        chunks.append(current)

    translated_chunks = [
        _translate_single_chunk(chunk, translator, glossary) for chunk in chunks
    ]
    return " ".join(c for c in translated_chunks if c)


if __name__ == "__main__":
    # Demo nhanh không cần gọi API thật (chỉ kiểm tra protect/restore)
    sample = "The zero-day exploit allowed attackers to deploy ransomware via a supply chain attack."
    protected, ph = protect_terms(sample)
    print("Protected:", protected)
    fake_translated = protected  # giả lập không có mạng
    print("Restored :", restore_terms(fake_translated, ph))
