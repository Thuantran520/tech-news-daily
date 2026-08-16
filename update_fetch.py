import re

with open('/mnt/c/Tools/tech-news-daily/fetch_news.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Add LAST_TRANSLATOR_USED and update translate_text
if "LAST_TRANSLATOR_USED = " not in content:
    content = content.replace(
        'def translate_text(text, target_lang="vi"):',
        'LAST_TRANSLATOR_USED = "GoogleTranslator"\n\ndef translate_text(text, target_lang="vi"):'
    )

content = content.replace("translator = GoogleTranslator(source='auto', target=target_lang)", "global LAST_TRANSLATOR_USED\n                translator = GoogleTranslator(source='auto', target=target_lang)\n                LAST_TRANSLATOR_USED = 'GoogleTranslator'")
content = content.replace("res = MyMemoryTranslator(source='en', target=target_lang).translate(p)", "res = MyMemoryTranslator(source='en', target=target_lang).translate(p)\n                    if res:\n                        LAST_TRANSLATOR_USED = 'MyMemoryTranslator'")

# 2. Add translation source to translate_content
if "LAST_TRANSLATOR_USED" not in content.split("def translate_content")[1]:
    content = content.replace(
        'recursive_translate(root)',
        'recursive_translate(root)\n        global LAST_TRANSLATOR_USED\n        p = ET.Element("p")\n        small = ET.SubElement(p, "small")\n        small.set("style", "color:var(--text-muted); font-style:italic;")\n        small.text = f"[Nguồn dịch: {LAST_TRANSLATOR_USED}]"\n        root.append(p)'
    )

# 3. Add PDF handling
pdf_check = """
    is_pdf = item.get("link", "").lower().endswith(".pdf") or "[pdf]" in item.get("title", "").lower()
    if is_pdf:
        item["original_content"] = f'<embed src="{item["link"]}" width="100%" height="800px" type="application/pdf" style="border-radius:12px; border:1px solid var(--border-color);">'
        item["content"] = item["original_content"]
        item["has_ai_summary"] = 1
        item["heuristic_algo"] = "Trình xem PDF"
        if not item.get("summary"):
            item["summary"] = "Vui lòng xem chi tiết tài liệu PDF trong Trình xem PDF bên dưới."
        import json
        item["highlights"] = json.dumps([], ensure_ascii=False)
        item["highlights_en"] = json.dumps([], ensure_ascii=False)
        return item
"""
if "is_pdf =" not in content:
    content = re.sub(
        r'(def scrape_and_process_item\(item\):\s*.*?is_code_repo =.*?return item\n)',
        r'\1' + pdf_check,
        content,
        flags=re.DOTALL
    )

# Date removal function
date_filter = """
def remove_publish_date(text):
    if not text: return text
    lines = text.split('\\n')
    import re
    for i in range(min(3, len(lines))):
        line = lines[i].strip()
        if not line or len(line) > 60: continue
        line_lower = line.lower()
        if any(line_lower.startswith(p) for p in ("published", "updated", "cập nhật", "posted", "date:")):
            lines[i] = ""
            continue
        if re.search(r'\\b202\\d\\b', line):
            if re.search(r'\\b\\d{1,2}[/.-]\\d{1,2}[/.-]202\\d\\b', line) or re.search(r'\\b202\\d[-/]\\d{1,2}[-/]\\d{1,2}\\b', line):
                lines[i] = ""
                continue
            months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec", "tháng"]
            if any(m in line_lower for m in months):
                lines[i] = ""
                continue
    return '\\n'.join(lines).strip()
"""

if "def remove_publish_date" not in content:
    content = content.replace('def scrape_and_process_item(item):', date_filter + '\ndef scrape_and_process_item(item):')

# Apply remove_publish_date to best_raw_text
if "best_raw_text = remove_publish_date(best_raw_text)" not in content:
    content = content.replace(
        'if best_raw_text:\n                    extracted = "<doc>" + html.escape(best_raw_text.strip()) + "</doc>"',
        'if best_raw_text:\n                    best_raw_text = remove_publish_date(best_raw_text)\n                    extracted = "<doc>" + html.escape(best_raw_text.strip()) + "</doc>"'
    )
    content = content.replace(
        'if len(raw_text.strip()) > 100:\n                            extracted = "<doc>" + html.escape(raw_text.strip()) + "</doc>"',
        'if len(raw_text.strip()) > 100:\n                            raw_text = remove_publish_date(raw_text)\n                            extracted = "<doc>" + html.escape(raw_text.strip()) + "</doc>"'
    )
    content = content.replace(
        'if len(raw_text) > 100:\n                        extracted = "<doc>" + html.escape(raw_text) + "</doc>"',
        'if len(raw_text) > 100:\n                        raw_text = remove_publish_date(raw_text)\n                        extracted = "<doc>" + html.escape(raw_text) + "</doc>"'
    )

with open('/mnt/c/Tools/tech-news-daily/fetch_news.py', 'w', encoding='utf-8') as f:
    f.write(content)

