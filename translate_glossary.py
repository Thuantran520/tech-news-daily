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


def protect_terms(text, glossary=GLOSSARY):
    """
    Thay các thuật ngữ trong `text` bằng placeholder duy nhất (__TERM0__,
    __TERM1__...) để tránh bị GoogleTranslator dịch sai. Trả về text đã
    thay placeholder + dict tra cứu placeholder -> bản dịch cố định.

    Sắp xếp thuật ngữ dài trước để tránh match nhầm cụm ngắn nằm bên
    trong cụm dài hơn (vd "zero-day" phải match trước "day").
    """
    placeholders = {}
    protected_text = text
    terms_sorted = sorted(glossary.keys(), key=len, reverse=True)

    for i, term in enumerate(terms_sorted):
        pattern = r'\b' + re.escape(term) + r'\b'
        if re.search(pattern, protected_text, flags=re.IGNORECASE):
            placeholder = f"__TERM{i}__"
            protected_text = re.sub(
                pattern, placeholder, protected_text, flags=re.IGNORECASE
            )
            placeholders[placeholder] = glossary[term]

    return protected_text, placeholders


def restore_terms(translated_text, placeholders):
    """Thay placeholder trong bản dịch bằng bản dịch cố định đã định nghĩa."""
    for placeholder, translation in placeholders.items():
        # Google Translate đôi khi viết hoa/thường placeholder khác đi
        # hoặc thêm khoảng trắng quanh nó -> so khớp không phân biệt hoa thường
        translated_text = re.sub(
            re.escape(placeholder), translation, translated_text, flags=re.IGNORECASE
        )
    return translated_text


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
        protected, placeholders = protect_terms(text, glossary)
        translated = translator.translate(protected)
        if translated and "500 (Server Error)" in translated:
            return text
        return restore_terms(translated, placeholders)

    # Văn bản dài -> cắt theo đoạn/câu rồi dịch từng phần, ghép lại
    parts = re.split(r'(?<=[.!?])\s+', text)
    chunks = []
    current = ""
    for part in parts:
        if len(current) + len(part) + 1 > chunk_size:
            chunks.append(current)
            current = part
        else:
            current = f"{current} {part}".strip()
    if current:
        chunks.append(current)

    translated_chunks = []
    for chunk in chunks:
        protected, placeholders = protect_terms(chunk, glossary)
        translated = translator.translate(protected)
        if translated and "500 (Server Error)" in translated:
            translated_chunks.append(chunk)
        else:
            translated_chunks.append(restore_terms(translated, placeholders))

    return " ".join(translated_chunks)


if __name__ == "__main__":
    # Demo nhanh không cần gọi API thật (chỉ kiểm tra protect/restore)
    sample = "The zero-day exploit allowed attackers to deploy ransomware via a supply chain attack."
    protected, ph = protect_terms(sample)
    print("Protected:", protected)
    fake_translated = protected  # giả lập không có mạng
    print("Restored :", restore_terms(fake_translated, ph))
