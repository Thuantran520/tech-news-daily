import re

with open('/mnt/c/Tools/tech-news-daily/fetch_news.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Thread safe translator tracking
if "import threading" not in content[:500]:
    content = content.replace("LAST_TRANSLATOR_USED = \"GoogleTranslator\"", "import threading\nthread_local = threading.local()\nthread_local.last_translator = 'Không xác định'")

content = content.replace("global LAST_TRANSLATOR_USED", "")
content = content.replace("LAST_TRANSLATOR_USED = 'GoogleTranslator'", "thread_local.last_translator = 'GoogleTranslator'")
content = content.replace("LAST_TRANSLATOR_USED = 'MyMemoryTranslator'", "thread_local.last_translator = 'MyMemoryTranslator'")

content = content.replace(
    "small.text = f\"[Nguồn dịch: {LAST_TRANSLATOR_USED}]\"",
    "algo = getattr(thread_local, 'last_translator', 'Không xác định')\n        small.text = f\"[Nguồn dịch: {algo}]\""
)

with open('/mnt/c/Tools/tech-news-daily/fetch_news.py', 'w', encoding='utf-8') as f:
    f.write(content)

