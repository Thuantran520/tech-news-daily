import re

def fix_fetch_news():
    with open('/mnt/c/Tools/tech-news-daily/fetch_news.py', 'r', encoding='utf-8') as f:
        content = f.read()

    new_func = """def translate_text(text, target_lang="vi"):
    \"\"\"Dịch văn bản bằng Google Translate thông qua deep-translator.\"\"\"
    if not text or not HAS_TRANSLATOR:
        return text
    
    # Tách đoạn văn để giữ nguyên format xuống dòng
    paragraphs = text.split('\\n')
    translated_paragraphs = []
    
    import time
    for p in paragraphs:
        if not p.strip():
            translated_paragraphs.append('')
            continue
            
        translated_p = p
        for attempt in range(3):
            try:
                from deep_translator import GoogleTranslator
                translator = GoogleTranslator(source='auto', target=target_lang)
                # translate_with_glossary is defined elsewhere in the file
                res = translate_with_glossary(p, translator) if target_lang == "vi" else translator.translate(p)
                if res and "500 (Server Error)" in res:
                    raise Exception("Google Translate 500 Error")
                if res:
                    translated_p = res
                break
            except Exception as e:
                try:
                    from deep_translator import MyMemoryTranslator
                    res = MyMemoryTranslator(source='en', target=target_lang).translate(p)
                    if res and "500 (Server Error)" not in res:
                        translated_p = res
                        break
                except Exception:
                    pass
                if attempt < 2:
                    time.sleep(1)
                    continue
        translated_paragraphs.append(translated_p)
        
    return '\\n'.join(translated_paragraphs)"""
    
    import re
    # Match the whole translate_text function
    content = re.sub(
        r'def translate_text\(text, target_lang="vi"\):.*?return text\n(?! {4})',
        new_func + '\n',
        content,
        flags=re.DOTALL
    )
    
    with open('/mnt/c/Tools/tech-news-daily/fetch_news.py', 'w', encoding='utf-8') as f:
        f.write(content)

fix_fetch_news()
