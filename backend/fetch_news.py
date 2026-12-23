#!/usr/bin/env python3
"""
Fetch tin tức công nghệ từ nhiều nguồn RSS và YouTube (quốc tế + Việt Nam),
scrape nội dung đầy đủ, tóm tắt thông minh (AI hoặc heuristics), dịch thuật,
gộp nhóm tin tức cùng chủ đề (clustering), lưu vào SQLite và xuất ra data/news.json.
"""

import json
import html
import socket

# Thiết lập timeout mặc định ngắn hơn để tránh treo CI quá lâu
socket.setdefaulttimeout(15)
try:
    import html2text
except ImportError:
    pass
import os
import re
import time
import random
import sqlite3
from dotenv import load_dotenv

# Tải biến môi trường từ file .env (nếu có)
load_dotenv()
from collections import deque
import hashlib
import unicodedata
import concurrent.futures
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
import xml.etree.ElementTree as ET

import feedparser
import trafilatura

from trafilatura.settings import use_config

import os
import time

try:
    from youtube_debug import classify_transcript_error, log_transcript_failure
except ImportError:
    pass

try:
    from reading_mode import build_reading_paragraphs
except ImportError:
    def build_reading_paragraphs(text): return []

try:
    from http_client import (
        fetch_rss_feed,
        fetch_text,
        get_browser_headers,
        is_bot_blocked_html,
        smart_get,
    )
    HAS_HTTP_CLIENT = True
except ImportError:
    HAS_HTTP_CLIENT = False
    def fetch_rss_feed(url, timeout=18):
        return feedparser.parse(url)
    def fetch_text(url, timeout=15, is_rss=False, extra_headers=None):
        return None
    def get_browser_headers(url=None, is_rss=False, extra=None):
        return {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"}
    def is_bot_blocked_html(text, status_code=200):
        return False
    def smart_get(url, **kwargs):
        return None

# ── Smart Summarizer v2 (Thompson Sampling + Adaptive Weights) ────────────────
try:
    from smart_summarizer import (
        summarize as _smart_summarize,
        select_algo as _select_algo,
        load_feedback as _load_feedback,
        load_weights as _load_weights,
        gemini_summarize as _gemini_summarize,
    )
    # Nạp trước để tránh I/O lặp lại trong vòng lặp
    _SMART_FEEDBACK = _load_feedback()
    _SMART_WEIGHTS  = _load_weights()
    HAS_SMART_SUMMARIZER = True
    print("[SmartSummarizer] ✅ Đã nạp smart_summarizer.py thành công.")
except ImportError as _e:
    HAS_SMART_SUMMARIZER = False
    print(f"[SmartSummarizer] ⚠️  Không tìm thấy smart_summarizer.py ({_e}). Dùng heuristics cũ.")

# ── Precision Filter Engine (4-Tier Quality Gating & Noise Suppression) ─────
try:
    from precision_filter_engine import PrecisionFilterEngine
    PRECISION_ENGINE = PrecisionFilterEngine()
    print("[PrecisionEngine] 🛡️ Đã kích hoạt Bộ Lọc Chuẩn Xác & Khử Nhiễu (Precision & Noise Filter)")
except Exception as _e:
    PRECISION_ENGINE = None
    print(f"[PrecisionEngine] ⚠️  Không nạp được precision_filter_engine: {_e}")

AI_MODEL_NAME = "gemini-2.0-flash"
ENABLE_GEMINI_API = False # Tắt vĩnh viễn Gemini API để tiết kiệm token (chạy 100% Local ML)

def gemini_api_summarize(text, is_international=False):
    """
    Tóm tắt văn bản bằng Gemini API chính chủ của Google.
    Tự động xử lý và định dạng chuẩn Chat.
    """
    if not ENABLE_GEMINI_API:
        return None
        
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("  [Gemini API] CẢNH BÁO: Không tìm thấy GEMINI_API_KEY.")
        return None
        
    if not text or len(text.strip()) < 50:
        return "Nội dung quá ngắn không thể tóm tắt."

    safe_text = text[:10000] # Gemini có giới hạn token rất lớn, cho phép 10k ký tự
    
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        
        # Cấu hình safety settings để tránh bị chặn những từ khóa công nghệ nhạy cảm
        safety_settings = [
            {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
        ]
        
        model = genai.GenerativeModel(AI_MODEL_NAME, safety_settings=safety_settings)
        
        prompt_content = (
            "Đóng vai một biên tập viên công nghệ. Hãy tóm tắt bài báo sau thành 1 đến 2 câu cực kỳ ngắn gọn.\n"
            "Bạn BẮT BUỘC phải trả về bằng định dạng JSON với 2 key là 'vi' (bản tóm tắt tiếng Việt) và 'en' (bản tóm tắt tiếng Anh). Không giải thích thêm.\n\n"
            f"Nội dung:\n{safe_text}"
        )
            
        response = model.generate_content(prompt_content)
        summary = response.text.strip()
        
        try:
            import json
            start = summary.find("{")
            end = summary.rfind("}") + 1
            if start != -1 and end != -1:
                json_str = summary[start:end]
                data = json.loads(json_str)
                return {"vi": data.get("vi", ""), "en": data.get("en", "")}
        except Exception as e:
            print(f"  [Gemini API Lỗi Parse JSON] {e} - Raw: {summary}")
            
        return summary

    except Exception as e:
        print(f"  [Gemini API Lỗi SDK] {e}")
        return None


# Thử import deep-translator để dịch tin quốc tế khi không dùng AI
try:
    from deep_translator import GoogleTranslator
    from translate_glossary import translate_with_glossary
    HAS_TRANSLATOR = True
except ImportError:
    HAS_TRANSLATOR = False

SOURCES_PATH = "sources.json"
DB_PATH = "data/news.db"
OUTPUT_PATH = "data/news.json"

MAX_ITEMS_PER_SOURCE = 5           # Giới hạn 5 bài mới nhất mỗi nguồn để CI chạy nhanh (~2-5 phút)
MAX_HOT_ITEMS_PER_SOURCE = 3        # Giới hạn thêm từ url_hot
MAX_ARTICLES_TO_PROCESS_PER_RUN = 45 # Giới hạn cứng số bài scrape/dịch/tóm tắt mỗi lần chạy (tránh vượt timeout CI)
MAX_FETCH_WORKERS = 8               # Luồng fetch RSS/Atom song song
MAX_SCRAPE_WORKERS = 8              # Luồng scrape full-text song song
MAX_TRANSLATE_WORKERS = 4           # Luồng dịch riêng cho bài EN
MAX_SUMMARIZE_WORKERS = 4           # Luồng tóm tắt CPU-bound tách biệt cho cả VI và EN
EXPORT_WINDOW_DAYS = 3             # xuất ra JSON các bài trong N ngày gần nhất (đọc "hot trong ngày")

# Cấu hình User-Agent giống Chrome hiện đại để tăng tỷ lệ scrape thành công
SCRAPE_CONFIG = use_config()
SCRAPE_CONFIG.set(
    "DEFAULT",
    "USER_AGENTS",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
)


def load_sources():
    with open(SOURCES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def init_db():
    output_dir = os.path.dirname(DB_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    
    # Tạo bảng với đầy đủ các trường mới để hỗ trợ giao diện đọc tin nâng cao
    conn.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            link TEXT NOT NULL,
            summary TEXT,
            content TEXT,
            source TEXT NOT NULL,
            region TEXT NOT NULL,
            published_ts REAL NOT NULL,
            published_is_estimated INTEGER NOT NULL DEFAULT 0,
            first_seen_ts REAL NOT NULL,
            original_title TEXT,
            original_summary TEXT,
            original_content TEXT,
            video_id TEXT,
            thumbnail TEXT,
            highlights TEXT,
            highlights_en TEXT,
            has_ai_summary INTEGER NOT NULL DEFAULT 0,
            type TEXT DEFAULT 'rss',
            human_feedback INTEGER DEFAULT 0,
            is_trained INTEGER DEFAULT 0,
            heuristic_algo TEXT
        )
    """)

    # Tự động nâng cấp cấu trúc bảng nếu database đã tồn tại từ trước
    new_cols = [
        ("original_title", "TEXT"),
        ("original_summary", "TEXT"),
        ("original_content", "TEXT"),
        ("video_id", "TEXT"),
        ("thumbnail", "TEXT"),
        ("highlights", "TEXT"),
        ("highlights_en", "TEXT"),
        ("has_ai_summary", "INTEGER NOT NULL DEFAULT 0"),
        ("type", "TEXT DEFAULT 'rss'"),
        ("human_feedback", "INTEGER DEFAULT 0"),
        ("is_trained", "INTEGER DEFAULT 0"),
        ("heuristic_algo", "TEXT"),
        ("reading_paragraphs", "TEXT"),
        ("listening_lines", "TEXT"),
        ("precision_index", "REAL DEFAULT 80.0"),
        ("factuality_score", "REAL DEFAULT 50.0"),
        ("noise_score", "REAL DEFAULT 0.0")
    ]
    for col_name, col_type in new_cols:
        try:
            conn.execute(f"ALTER TABLE articles ADD COLUMN {col_name} {col_type}")
        except sqlite3.OperationalError:
            pass  # Cột đã tồn tại

    conn.execute("CREATE INDEX IF NOT EXISTS idx_published_ts ON articles(published_ts)")
    conn.commit()

    # Tự động nạp bộ từ điển EN→VI tuyển chọn từ RMD vào bảng SQLite `rmd_dictionary` (chỉ chạy khi bảng rỗng)
    try:
        from import_rmd_dict import seed_rmd_dictionary
        seed_rmd_dictionary(db_path=DB_PATH, force=False)
    except Exception as _rmd_err:
        print(f"[RMD Dict] Bỏ qua nạp từ điển: {_rmd_err}")

    return conn


def parse_entry_time(entry, is_vn=False):
    """Lấy thời gian đăng bài từ RSS."""
    import calendar
    import dateparser
    for field in ("published", "updated", "pubDate", "published_at"):
        raw = entry.get(field)
        if raw:
            try:
                try:
                    dt = parsedate_to_datetime(raw)
                except Exception:
                    dt = dateparser.parse(raw)
                    if dt and not dt.tzinfo:
                        dt = dt.replace(tzinfo=timezone(timedelta(hours=7)) if is_vn else timezone.utc)
                if dt.tzinfo is None:
                    # Báo VN thường quên ghi múi giờ, mặc định là +0700
                    if is_vn:
                        dt = dt.replace(tzinfo=timezone(timedelta(hours=7)))
                    else:
                        dt = dt.replace(tzinfo=timezone.utc)
                
                utc_dt = dt.astimezone(timezone.utc)
                # Nếu thời gian vẫn ở tương lai (do feed bị cấu hình sai giờ hệ thống của báo), cap nó lại
                now_utc = datetime.now(timezone.utc)
                if utc_dt > now_utc + timedelta(minutes=5):
                    # Nếu báo VN hiển thị tương lai đúng 7 tiếng, khả năng cao là feed đã ghi giờ UTC thành giờ VN
                    # Hoặc hệ thống của họ bị lệch. Giải pháp an toàn nhất là lấy giờ hiện tại.
                    utc_dt = now_utc
                return utc_dt, False
            except Exception:
                pass
    for field in ("published_parsed", "updated_parsed"):
        raw = entry.get(field)
        if raw:
            try:
                # Dùng calendar.timegm vì feedparser luôn trả về mảng tuple chuẩn UTC
                utc_dt = datetime.fromtimestamp(calendar.timegm(raw), tz=timezone.utc)
                now_utc = datetime.now(timezone.utc)
                if utc_dt > now_utc + timedelta(minutes=5):
                    utc_dt = now_utc
                return utc_dt, False
            except Exception:
                pass
    return datetime.now(timezone.utc), True


def make_id(link, title):
    # Dùng SHA-256 từ link để có ID nhất quán, không đổi qua các lần chạy
    return hashlib.sha256(link.encode("utf-8")).hexdigest()[:16]


def clean_html(raw_html):
    if not raw_html:
        return ""
    text = re.sub(r"<[^>]+>", " ", raw_html)
    text = re.sub(r"\s+", " ", text)
    return text.strip()



def get_best_heuristic_algo():
    """Chọn thuật toán tốt nhất via Thompson Sampling (smart_summarizer v2)."""
    if HAS_SMART_SUMMARIZER:
        return _select_algo(_SMART_FEEDBACK)
    # Fallback: dùng logic cũ
    try:
        with open("data/heuristics_feedback.json", "r") as f:
            feedback = json.load(f)
    except Exception:
        feedback = {"TextRank": {"up": 1, "down": 0}}
    best_algo = max(
        feedback,
        key=lambda a: (
            feedback[a].get("up", 0) / max(feedback[a].get("up", 0) + feedback[a].get("down", 0), 1)
        )
    )
    return best_algo

import threading
thread_local = threading.local()
thread_local.last_translator = 'Không xác định'
_TRANSLATE_CACHE_LOCK = threading.Lock()
_TRANSLATE_CACHE: dict[tuple[str, str], str] = {}
_TRANSLATE_CACHE_MAX = 1500

def translate_text(text, target_lang="vi"):
    """Dịch văn bản bằng Google Translate thông qua deep-translator (có cache thread-safe)."""
    if not text or not HAS_TRANSLATOR:
        return text

    cache_key = (target_lang, text)
    if len(text) <= 600:
        with _TRANSLATE_CACHE_LOCK:
            cached = _TRANSLATE_CACHE.get(cache_key)
        if cached:
            return cached
    
    # Tách đoạn văn để giữ nguyên format xuống dòng
    paragraphs = text.split('\n')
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
                thread_local.last_translator = 'GoogleTranslator'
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
                    if res:
                        thread_local.last_translator = 'MyMemoryTranslator'
                    if res and "500 (Server Error)" not in res:
                        translated_p = res
                        break
                except Exception:
                    pass
                if attempt < 2:
                    time.sleep(1)
                    continue
        translated_paragraphs.append(translated_p)
        
    result = '\n'.join(translated_paragraphs)
    if len(text) <= 600 and result and result != text:
        with _TRANSLATE_CACHE_LOCK:
            if len(_TRANSLATE_CACHE) >= _TRANSLATE_CACHE_MAX:
                _TRANSLATE_CACHE.clear()
            _TRANSLATE_CACHE[cache_key] = result
    return result


def translate_content(xml_text, target_lang="vi"):
    """Dịch nội dung XML (scraped từ trafilatura) sang Tiếng Việt bằng deep-translator."""
    if not xml_text or not xml_text.strip() or not HAS_TRANSLATOR:
        return xml_text
    try:
        xml_to_parse = xml_text.strip()
        root = ET.fromstring(xml_to_parse)
        
        translated_chars = [0]
        max_chars = 5000
        
        def recursive_translate(element):
            if translated_chars[0] > max_chars:
                return
            
            if element.text and element.text.strip():
                text = element.text.strip()
                if len(text) > 2 and any(c.isalpha() for c in text):
                    translated_chars[0] += len(text)
                    try:
                        translated = translate_text(text, target_lang)
                        if translated:
                            element.text = translated
                    except Exception as ex:
                        pass
            
            if element.tail and element.tail.strip():
                tail = element.tail.strip()
                if len(tail) > 2 and any(c.isalpha() for c in tail):
                    translated_chars[0] += len(tail)
                    try:
                        translated = translate_text(tail, target_lang)
                        if translated:
                            element.tail = translated
                    except Exception as ex:
                        pass
            
            for child in element:
                recursive_translate(child)
                
        recursive_translate(root)
        
        p = ET.Element("p")
        small = ET.SubElement(p, "small")
        small.set("style", "color:var(--text-muted); font-style:italic;")
        algo = getattr(thread_local, 'last_translator', 'Không xác định')
        small.text = f"[Nguồn dịch: {algo}]"
        root.append(p)
        return ET.tostring(root, encoding="utf-8").decode("utf-8")
    except Exception as e:
        print(f"  [Dịch XML lỗi]: {e}")
        # Fallback an toàn: gỡ tag XML trước khi dịch để tránh Google Translate làm hỏng thẻ
        try:
            plain_text = html.unescape(re.sub(r"<[^>]+>", " ", xml_text))
            plain_text = re.sub(r"\s+", " ", plain_text).strip()
            if not plain_text:
                return xml_text
            translated_plain = translate_text(plain_text, target_lang)
            return f"<doc>{html.escape(translated_plain)}</doc>"
        except Exception:
            return xml_text


def migrate_translate_existing_articles(conn):
    """Quét database và dịch các bài viết tiếng Anh cũ chưa dịch sang tiếng Việt."""
    print("Kiểm tra các bài viết cũ cần dịch trong database...")
    cur = conn.execute("""
        SELECT id, title, original_content 
        FROM articles 
        WHERE region = 'intl' 
          AND original_content IS NOT NULL 
          AND (content IS NULL OR content = original_content)
    """)
    rows = cur.fetchall()
    if not rows:
        print("Không phát hiện bài viết cũ nào cần dịch.")
        return
        
    print(f"Phát hiện {len(rows)} bài viết cũ cần dịch...")
    for aid, title, orig_content in rows:
        print(f"  [Dịch bài viết cũ] Dịch nội dung cho: {title[:45]}...")
        translated = translate_content(orig_content)
        conn.execute("UPDATE articles SET content = ? WHERE id = ?", (translated, aid))
    conn.commit()
    print("Hoàn tất dịch bài viết cũ!")


def fetch_source(source):
    """Đọc RSS/YouTube feed hoặc quét HTML tự động và trả về danh sách bài viết sơ bộ."""
    items = []
    url = source["url"]
    source_type = source.get("type", "rss")
    
    class DummyFeed: pass
    feed = DummyFeed()
    feed.entries = []

    try:
        if source_type in ("auto", "html", "rss") and not ("youtube.com" in url or "youtu.be" in url):
            from bs4 import BeautifulSoup
            
            # 1. Thử parse RSS trước bằng browser headers + anti-bot client
            parsed = fetch_rss_feed(url)
            if parsed.entries or source_type == "rss":
                feed = parsed
            else:
                # 2. Không có RSS, cào HTML qua anti-bot client
                print(f"  [Auto] Đang quét giao diện để tìm link: {url}")
                html_content = fetch_text(url, timeout=15) or ""
                soup = BeautifulSoup(html_content, "html.parser")
                
                # Tìm thẻ rss
                rss_link = soup.find("link", type="application/rss+xml")
                if rss_link and rss_link.get("href"):
                    href = rss_link["href"]
                    if href.startswith("/"):
                        parsed_url = urllib.parse.urlparse(url)
                        href = f"{parsed_url.scheme}://{parsed_url.netloc}{href}"
                    feed = fetch_rss_feed(href)
                else:
                    # Tìm thẻ a
                    base_domain = urllib.parse.urlparse(url).netloc
                    seen_urls = set()
                    entries = []
                    for a in soup.find_all("a", href=True):
                        href = a["href"]
                        title = html.unescape(a.get_text(strip=True))
                        if len(href) > 20 and "-" in href and len(title) > 20 and len(title.split()) > 4:
                            full_link = href if href.startswith("http") else urllib.parse.urljoin(url, href)
                            if base_domain in full_link and full_link not in seen_urls:
                                seen_urls.add(full_link)
                                img = a.find("img")
                                thumb = img["src"] if img and img.has_attr("src") else ""
                                if thumb and thumb.startswith("/"):
                                    thumb = urllib.parse.urljoin(url, thumb)
                                
                                entry = {
                                    "title": title,
                                    "link": full_link,
                                    "published": datetime.now(timezone.utc).isoformat(),
                                    "summary": title
                                }
                                if thumb:
                                    entry["media_content"] = [{"url": thumb, "medium": "image"}]
                                entries.append(entry)
                    feed.entries = entries
                    source_type = "html"
        elif source_type == "youtube":
            rss_url = url
            if "youtube.com" in url and ("@" in url or "/c/" in url or "/user/" in url or "/channel/" in url):
                yt_html = fetch_text(url, timeout=15) or ""
                m = re.search(r'canonical" href="https://www\.youtube\.com/channel/([^"]+)"', yt_html)
                if not m:
                    m = re.search(r'channelId":"([^"]+)"', yt_html)
                if not m:
                    m = re.search(r'<meta itemprop="channelId" content="([^"]+)">', yt_html)
                if m:
                    channel_id = m.group(1)
                    rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
            feed = fetch_rss_feed(rss_url)
        else:
            feed = fetch_rss_feed(url)
    except Exception as e:
        print(f"[LỖI] Không fetch được {source['name']}: {e}")
        return items

    # Đảm bảo lưu đúng type
    source["type"] = source_type

    # Gom thêm các bài từ url_hot (nếu nguồn có cấu hình và khác url chính)
    all_entries = list(feed.entries[:MAX_ITEMS_PER_SOURCE])
    url_hot = (source.get("url_hot") or "").strip()
    if url_hot and url_hot != url and source_type != "youtube":
        try:
            hot_feed = fetch_rss_feed(url_hot)
            if hot_feed and getattr(hot_feed, "entries", None):
                seen_links = {e.get("link", "").strip() for e in all_entries if e.get("link")}
                for he in hot_feed.entries[:MAX_HOT_ITEMS_PER_SOURCE]:
                    hl = he.get("link", "").strip()
                    if hl and hl not in seen_links:
                        seen_links.add(hl)
                        all_entries.append(he)
        except Exception as e:
            print(f"  [url_hot] Không fetch được {source['name']} hot feed: {e}")

    for entry in all_entries:
        title = html.unescape(entry.get("title", "").strip())
        link = entry.get("link", "").strip()
        if not title or not link:
            continue

        # Chuẩn hóa link loại bỏ các tham số tracking thừa
        if PRECISION_ENGINE:
            link = PRECISION_ENGINE.normalize_url_canonical(link)

        published_dt, is_estimated = parse_entry_time(entry, is_vn=(source.get("region") == "vn"))

        video_id = None
        thumbnail = None
        summary = ""

        if source_type == "youtube":
            # Lấy video_id của YouTube
            video_id = entry.get("yt_videoid")
            if not video_id:
                m = re.search(r"(?:v=|youtu\.be/|/embed/|/shorts/|watch\?v=)([\w-]{11})", link)
                if m:
                    video_id = m.group(1)
            if video_id:
                thumbnail = f"https://i.ytimg.com/vi/{video_id}/maxresdefault.jpg"
            summary = html.unescape(clean_html(entry.get("summary", "") or entry.get("description", "")))
        else:
            summary = html.unescape(clean_html(entry.get("summary", "") or entry.get("description", "")))
            
        # Nâng cấp lấy ảnh đại diện (thumbnail/banner) từ nhiều nguồn RSS khác nhau
        if not thumbnail:
            # 1. Tìm trong media:content hoặc media:thumbnail
            media_content = entry.get("media_content")
            if media_content and isinstance(media_content, list):
                for mc in media_content:
                    if mc.get("url") and mc.get("medium") == "image":
                        thumbnail = mc["url"]
                        break
                    elif mc.get("url") and any(ext in mc["url"].lower() for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif")):
                        thumbnail = mc["url"]
                        break
            
            if not thumbnail:
                media_thumbnail = entry.get("media_thumbnail")
                if media_thumbnail and isinstance(media_thumbnail, list) and media_thumbnail[0].get("url"):
                    thumbnail = media_thumbnail[0]["url"]
                    
            # 2. Tìm trong enclosures
            if not thumbnail:
                enclosures = entry.get("enclosures")
                if enclosures and isinstance(enclosures, list):
                    for enc in enclosures:
                        if enc.get("url") and enc.get("type", "").startswith("image/"):
                            thumbnail = enc["url"]
                            break
                        elif enc.get("url") and any(ext in enc["url"].lower() for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif")):
                            thumbnail = enc["url"]
                            break

            # 3. Tìm trong links (rel=enclosure)
            if not thumbnail:
                links = entry.get("links")
                if links and isinstance(links, list):
                    for l in links:
                        if l.get("rel") == "enclosure" and l.get("type", "").startswith("image/"):
                            thumbnail = l.get("href")
                            break

            # 4. Fallback tìm ảnh đại diện trong RSS summary HTML
            if not thumbnail:
                raw_summary = entry.get("summary", "") or entry.get("description", "")
                if raw_summary:
                    raw_summary_unescaped = html.unescape(raw_summary)
                    img_match = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', raw_summary_unescaped, re.IGNORECASE)
                    if img_match:
                        thumbnail = img_match.group(1)

        # Chuẩn bị thông tin dịch cho tin quốc tế (nếu không có AI)
        original_title = title
        original_summary = summary

        if source["region"] == "intl" and HAS_TRANSLATOR:
            is_technical_source = source.get("skip_translate_title", False) or source["name"].startswith("CVE") or source["name"].startswith("CISA")
            if not is_technical_source:
                print(f"  [Dịch tiêu đề] {title[:40]}...")
                title = translate_text(title)
            else:
                print(f"  [Bỏ qua dịch tiêu đề] {title[:40]}...")
            # Luôn dịch summary vì đã bỏ Gemini
            if summary and len(summary) < 500:
                summary = translate_text(summary)

        items.append({
            "id": make_id(link, title),
            "title": title,
            "link": link,
            "summary": summary,
            "content": None,
            "source": source["name"],
            "region": source["region"],
            "published_ts": published_dt.timestamp(),
            "published_is_estimated": is_estimated,
            "original_title": original_title,
            "original_summary": original_summary,
            "original_content": None,
            "video_id": video_id,
            "thumbnail": thumbnail,
            "highlights": None,
            "has_ai_summary": 0,
            "type": source_type,
            "heuristic_algo": "TextRank",
            "title_only": source.get("title_only", False),
            "color": source.get("color", ""),
            "custom_icon": source.get("custom_icon", "")
        })
    return items


def clean_content_text(html_content):
    """Lọc text sạch từ HTML bài viết để làm tóm tắt, loại bỏ boilerplate và liên kết rác."""
    if not html_content:
        return ""
    text = re.sub(r"<script.*?>.*?</script>", "", html_content, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style.*?>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    cleaned = text.strip()
    if PRECISION_ENGINE:
        cleaned = PRECISION_ENGINE.clean_article_boilerplate(cleaned)
    return cleaned


def clean_sentence(text):
    """Làm sạch câu: Xóa ngoặc trích dẫn [1], khoảng trắng thừa, và credit ảnh/nguồn/boilerplate/reddit snippets."""
    import re
    text = re.sub(r'\[\d+\]', '', text)
    text = re.sub(r'\(Ảnh:.*?\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\(Nguồn:.*?\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'(?i)>>>.*?xem thêm:?.*', '', text)
    text = re.sub(r'(?i)(?:submitted by|được gửi bởi)\s*(?:/u/|u/)?[\w-]+(?:\s*\[(?:link|comments|liên kết|nhận xét)\])*.*', '', text)
    text = re.sub(r'\[(?:link|comments|liên kết|nhận xét|bình luận)\]', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\s+', ' ', text).strip()
    if PRECISION_ENGINE:
        text = PRECISION_ENGINE.clean_article_boilerplate(text)
    # Nếu câu kết thúc bằng ký tự lạ, thêm dấu chấm
    if text and text[-1] not in (".", "!", "?", '"', '”', '’'):
        text += "."
    return text

def summarize_with_ml(title, content, rss_summary, lang="english", algo=None):
    """
    Wrapper gọi smart_summarizer v2 (Thompson Sampling + Adaptive Scoring).
    Fallback về pipeline heuristic cũ nếu smart_summarizer không có.
    """
    # ── Smart Summarizer v2 ──────────────────────────────────────────────────
    if HAS_SMART_SUMMARIZER:
        try:
            # Xác định ngôn ngữ
            _lang = lang if lang in ("english", "vietnamese") else "english"
            summary, highlights, chosen_algo = _smart_summarize(
                title=title,
                content=content or "",
                rss_summary=rss_summary or "",
                lang=_lang,
                algo=algo,          # None = Thompson Sampling tự chọn
                feedback=_SMART_FEEDBACK,
                weights=_SMART_WEIGHTS,
            )
            if chosen_algo:
                try:
                    from ai_coach import record_algo_usage
                    record_algo_usage(chosen_algo)
                except Exception:
                    pass
            return summary, highlights
        except Exception as _err:
            print(f"  [SmartSummarizer] Lỗi fallback: {_err}")
            # Tiếp tục xuống heuristic cũ

    # ── Legacy heuristic (giữ nguyên code cũ làm safety net) ─────────────────
    return _legacy_summarize_with_ml(title, content, rss_summary, lang, algo or "TextRank")


def _legacy_summarize_with_ml(title, content, rss_summary, lang="english", algo="TextRank"):
    """Pipeline heuristic cũ — dùng làm fallback khi smart_summarizer lỗi."""
    clean_text = clean_content_text(content or "")
    if not clean_text or len(clean_text) < 150:
        # Fallback về RSS summary
        clean_sum = clean_html(rss_summary or "")
        if clean_sum.endswith("…") or clean_sum.endswith("..."):
            clean_sum = re.sub(r"\s*(\.\.\.|…)\s*$", "", clean_sum)
        return clean_sentence(clean_sum), []

    # 1. Tóm tắt (Summary): Ưu tiên đoạn Sapo (1-2 câu đầu tiên) theo nguyên tắc "Kim tự tháp ngược" của báo chí
    sentences = re.split(r"(?<=[.!?])\s+", clean_text)
    
    # Kỹ thuật tiền xử lý: Nếu văn bản quá dài mà không có dấu câu (thường là Transcript Video YouTube)
    # Chúng ta phải ngắt câu nhân tạo (Artificial Sentence Chunking) để thuật toán NLP (TextRank/LSA) có thể hoạt động
    if len(sentences) <= 2 and len(clean_text) > 300:
        words = clean_text.split()
        chunks = []
        # Cắt mỗi câu khoảng 25 từ và thêm dấu chấm để biến thành câu hợp lệ cho NLP
        for i in range(0, len(words), 25):
            chunks.append(" ".join(words[i:i+25]) + ".")
        clean_text = " ".join(chunks)
        sentences = chunks
        
    sentences = [clean_sentence(s) for s in sentences if len(s.strip()) > 15]
    
    if not sentences:
        return clean_sentence(clean_html(rss_summary or "")), []
        
    summary = sentences[0]
    if len(summary) < 100 and len(sentences) > 1:
        summary += " " + sentences[1]
        
    # Lọc tiền tố tòa soạn thừa thãi trong Sapo (ví dụ: "VTV.vn - ")
    summary = re.sub(r'^(VietNamNet|VTV\.vn|Dân trí|Tuổi Trẻ|Thanh Niên|GenK)\s*-\s*', '', summary, flags=re.IGNORECASE)

    # 2. Rút trích Ý chính (Highlights): Kết hợp Sumy NLP + Chấm điểm nâng cao
    highlights = []
    
    # Tập từ khóa của Tiêu đề để tính độ tương đồng (Title Similarity)
    import string
    title_words = set([w.lower().strip(string.punctuation) for w in title.split() if len(w) > 3])
    
    try:
        from sumy.parsers.plaintext import PlaintextParser
        from sumy.nlp.tokenizers import Tokenizer
        from sumy.summarizers.text_rank import TextRankSummarizer
        import nltk
        
        try:
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            nltk.download('punkt', quiet=True)
            nltk.download('punkt_tab', quiet=True)
            
        parser = PlaintextParser.from_string(clean_text, Tokenizer(lang))
        
        if algo == "LSA":
            from sumy.summarizers.lsa import LsaSummarizer
            summarizer = LsaSummarizer()
        elif algo == "LexRank":
            from sumy.summarizers.lex_rank import LexRankSummarizer
            summarizer = LexRankSummarizer()
        else:
            from sumy.summarizers.text_rank import TextRankSummarizer
            summarizer = TextRankSummarizer()
        
        # Lấy top 12 câu để có không gian chấm điểm rộng hơn
        nlp_sentences = [clean_sentence(str(s)) for s in summarizer(parser.document, 12)]
    except Exception as e:
        print(f"  [Sumy ML Error] {e}")
        nlp_sentences = sentences[2:12]

    # Tự động trích xuất Top 15 từ khóa quan trọng nhất của bài viết (Dynamic Term Frequency)
    from collections import Counter
    import string
    
    stop_words = {"và", "của", "cho", "trong", "với", "tại", "nhà", "người", "ngày", "được", "the", "and", "for", "with", "that", "this", "from", "tin", "bài", "về", "có", "thể", "đã", "sẽ", "đang", "là", "nhiều", "một", "những", "các", "như", "để", "không", "nhưng", "khi", "đến", "bởi", "ra", "vào", "cũng", "đó", "này", "chỉ", "từ", "lại", "rất", "nó", "vì", "nào", "hay", "thì", "làm", "trên", "dưới"}
    
    # Kỹ thuật NLP: Tách từ theo ngữ cảnh (Contextual Word Segmentation)
    # Nếu cài đặt 'underthesea', máy sẽ giữ nguyên cụm "trí_tuệ_nhân_tạo" thay vì cắt nát thành 4 từ.
    try:
        from smart_summarizer import safe_word_tokenize
        all_words = [w.lower().strip(string.punctuation) for w in safe_word_tokenize(clean_text) if "_" in w or len(w) > 2]
    except Exception:
        all_words = [w.lower().strip(string.punctuation) for w in clean_text.split()]
        
    valid_words = [w for w in all_words if len(w) >= 3 and w not in stop_words and not w.isnumeric()]
    
    # Lấy Core Entity (Từ khóa thống trị toàn bài)
    word_freq = Counter(valid_words).most_common(15)
    top_keywords = set([word for word, count in word_freq])
    core_entity = word_freq[0][0] if word_freq else ""
    
    # Phân tích Lead Paragraph (Đoạn mở đầu - Nơi chứa trọng tâm Inverted Pyramid)
    lead_sentences = sentences[:3]
    lead_words = set()
    for ls in lead_sentences:
        lead_words.update([w.lower().strip(string.punctuation) for w in ls.split() if len(w) >= 3 and w not in stop_words])
        
    scored_sentences = []
    for idx, s in enumerate(nlp_sentences):
        if s in summary: # Tránh trùng lặp với tóm tắt chính
            continue
            
        score = 0
        s_lower = s.lower()
        words = s.split()
        if len(words) < 8 or len(words) > 45: # Bỏ qua câu quá ngắn hoặc quá dài
            continue
            
        # 1. Điểm nền NLP (TextRank/LSA/LexRank)
        # Giảm dần theo cấp số nhân (để tránh các câu rank thấp bị cộng điểm quá nhiều)
        score += (15 / (idx + 1)) * 0.8
        
        # 2. Độ tương đồng với Tiêu đề (Title Similarity) - Tỷ lệ phần trăm thay vì đếm số lượng tuyệt đối
        s_words = [w.strip(string.punctuation) for w in s_lower.split()]
        shared_words = sum(1 for w in set(s_words) if w in title_words)
        title_sim_ratio = shared_words / len(title_words) if title_words else 0
        score += title_sim_ratio * 12.0
        
        # 3. Thực thể Proper Nouns (Từ viết hoa giữa câu)
        capitalized_words = sum(1 for w in words[1:] if w and w[0].isupper() and w[0].isalpha())
        # Phạt nhẹ nếu 1 câu có QUÁ NHIỀU từ viết hoa (thường là danh sách liệt kê rác)
        if capitalized_words > 8:
            score -= 2
        else:
            score += capitalized_words * 0.6
        
        # 4. Cộng điểm từ khóa Động (Dynamic TF)
        kw_hits = sum(1 for kw in top_keywords if kw in set(s_words))
        score += kw_hits * 1.2
        
        # 5. Thông số định lượng và Bảo mật cực kỳ quan trọng
        if re.search(r"\d+%|\d+\s*(triệu|tỷ|nghìn|đọc|đồng|usd|euro|cải thiện|nhân viên|thiết bị|million|billion|thousand|k)", s_lower):
            score += 4.5
            
        if re.search(r"cve-\d+-\d+|cvss\s*\d+(\.\d+)?|cwss|cisa|zero-day|rce", s_lower):
            score += 6.0
            
        # Thưởng thêm cho câu có tính thời sự, hành động
        if re.search(r"tính năng|phiên bản|cập nhật|ra mắt|phát hành|lỗ hổng|khắc phục|vá lỗi", s_lower):
            score += 3.5
            
        # 6. Trích dẫn chuyên gia (chuyên nghiệp hơn)
        if re.search(r'["“].*?["”]', s) or re.search(r'(chia sẻ|cho biết|nhấn mạnh|tuyên bố|cảnh báo)\s*:', s_lower):
            score += 2.5
            
        # 8. Lead Paragraph Alignment (Tính bám sát Trọng tâm mở đầu)
        lead_hits = sum(1 for w in set(s_words) if w in lead_words)
        score += (lead_hits / len(lead_words)) * 8.0 if lead_words else 0
        
        # 9. Đánh giá Core Entity (Xác nhận câu này đang nói về Chủ thể chính của bài)
        if core_entity and core_entity in set(s_words):
            score += 3.5
            
        # 7. Length Penalty (Phạt câu quá dài lan man hoặc quá cụt lủn)
        if len(words) > 35:
            score -= (len(words) - 35) * 0.2  # Càng dài quá 35 từ càng bị trừ điểm
        if len(words) < 12:
            score -= 2.0
            
        scored_sentences.append((s, score))
        
    # Sắp xếp theo điểm số ưu tiên cao nhất
    scored_sentences.sort(key=lambda x: x[1], reverse=True)
    
    total_words = len(clean_text.split())
    # Tính số lượng highlight tối đa (từ 3 đến 5 câu dựa trên độ dài bài báo)
    max_highlights = min(5, max(3, total_words // 200))
    
    seen = set()
    for s, score in scored_sentences:
        if len(highlights) >= max_highlights:
            break
            
        s_words = set(get_words(s))
        if not s_words:
            continue
            
        # Kiểm tra trùng lặp ý (MMR / Jaccard Similarity) với các highlight đã chọn
        is_duplicate = False
        for h in highlights:
            h_words = set(get_words(h))
            if not h_words:
                continue
            sim = len(s_words & h_words) / len(s_words | h_words)
            if sim > 0.35: # Trùng lặp từ vựng hơn 35% thì bỏ qua để lấy ý khác
                is_duplicate = True
                break
                
        if not is_duplicate:
            # Dọn dẹp từ thừa ở đầu câu
            clean_s = re.sub(r'^(Theo đó|Tuy nhiên|Ngoài ra|Mặc dù vậy|Mặt khác|Bên cạnh đó|Đồng thời|Trong khi đó|Đáng chú ý|Nhìn chung|Thực tế|Ví dụ),\s*', '', s, flags=re.IGNORECASE)
            if clean_s:
                clean_s = clean_s[0].upper() + clean_s[1:]
            
            # Tránh câu quá giống nhau về phần mở đầu
            s_trim = clean_s[:30].lower()
            if s_trim not in seen:
                seen.add(s_trim)
                highlights.append(clean_s)
            
    if not highlights:
        # Fallback nếu chấm điểm không ra gì
        highlights = [s for s in nlp_sentences if s not in summary][:3]
        
    return summary, highlights


def get_youtube_transcript(url, use_proxy=None):
    """
    Multi-layer YouTube transcript extraction.
    Layer 1: youtube-transcript-api (works locally)
    Layer 2: yt-dlp subtitle extraction (works on CI/GitHub Actions) 
    Layer 3: Scrape video description + chapters from page HTML
    Layer 4: Use RSS feed description as last resort
    """
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        import os, tempfile
        
        parsed = urllib.parse.urlparse(url)
        video_id = None
        if "youtu.be" in url:
            video_id = parsed.path[1:]
        elif "youtube.com" in url:
            qs = urllib.parse.parse_qs(parsed.query)
            if "v" in qs:
                video_id = qs["v"][0]
        
        if not video_id:
            return None, []

        # Prepare cookie file for both layers
        tmp_dir_obj = tempfile.TemporaryDirectory()
        try:
            proxy_url = os.environ.get("PROXY_URL")
            if proxy_url and not globals().get('_PROXY_LOGGED_ONCE'):
                import re
                masked = re.sub(r'(://)([^:]+):([^@]+)@', r'\1***:***@', proxy_url)
                print(f"  [Proxy] 🌐 Đã bật đường hầm Proxy: {masked}")
                globals()['_PROXY_LOGGED_ONCE'] = True
                
            proxies_dict = {"http": proxy_url, "https": proxy_url} if proxy_url else None
            
            cookie_file = None
            youtube_cookie = resolve_youtube_cookie()
            if youtube_cookie:
                cookie_file = os.path.join(tmp_dir_obj.name, 'cookies.txt')
                with open(cookie_file, 'w', encoding='utf-8') as f:
                    f.write(youtube_cookie)

            # Layer 1: youtube-transcript-api
            try:
                import time
                import random
                time.sleep(random.uniform(2, 5))  # Tránh bị YouTube block do quét quá nhanh
                
                if hasattr(YouTubeTranscriptApi, 'list_transcripts'):
                    if cookie_file:
                        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id, proxies=proxies_dict, cookies=cookie_file)
                    else:
                        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id, proxies=proxies_dict)
                else:
                    import requests
                    session = requests.Session()
                    if proxies_dict:
                        session.proxies.update(proxies_dict)
                    if cookie_file:
                        from http.cookiejar import MozillaCookieJar
                        cj = MozillaCookieJar(cookie_file)
                        cj.load(ignore_discard=True, ignore_expires=True)
                        session.cookies.update(cj)
                    api = YouTubeTranscriptApi(http_client=session)
                    transcript_list = api.list(video_id)
                    
                transcript = None
                
                # 1. Thử lấy Tiếng Việt gốc (Manually created hoặc Auto-generated)
                try:
                    transcript = transcript_list.find_transcript(['vi', 'vi-VN'])
                except Exception:
                    try:
                        transcript = transcript_list.find_generated_transcript(['vi', 'vi-VN'])
                    except Exception:
                        pass

                # 2. Thử tự động dịch sang Tiếng Việt nếu transcript hiện tại hỗ trợ translate
                if transcript and transcript.language_code != 'vi' and transcript.is_translatable:
                    try:
                        translated = transcript.translate('vi')
                        if translated:
                            transcript = translated
                    except Exception:
                        pass

                # 3. Nếu chưa có Tiếng Việt, ưu tiên lấy Tiếng Anh (Manual hoặc Auto-generated)
                if not transcript:
                    try:
                        transcript = transcript_list.find_transcript(['en', 'en-US', 'en-GB'])
                    except Exception:
                        try:
                            transcript = transcript_list.find_generated_transcript(['en', 'en-US', 'en-GB'])
                        except Exception:
                            pass

                # 4. Thử dịch bất kỳ phụ đề ngôn ngữ nước ngoài nào sang Tiếng Việt
                if not transcript:
                    try:
                        for t in transcript_list:
                            if t.is_translatable:
                                try:
                                    transcript = t.translate('vi')
                                    break
                                except Exception:
                                    pass
                    except Exception:
                        pass

                # 5. Fallback lấy bất kỳ phụ đề nào có sẵn trong danh sách (kể cả Auto-generated)
                if not transcript:
                    try:
                        transcript = next(iter(transcript_list))
                    except StopIteration:
                        transcript = None
                        
                if transcript:
                    import re
                    sentences = []
                    current_chunk = []
                    prev_end = None
                    pause_threshold = 1.2
                    max_words = 30
                    
                    try:
                        from listening_mode import build_listening_lines
                    except ImportError:
                        def build_listening_lines(x): return []
                        
                    entries = transcript.fetch()
                    listening_lines = build_listening_lines(entries)
                    
                    for t in entries:
                        text_val = t.text if hasattr(t, 'text') else (t.get('text', '') if isinstance(t, dict) else '')
                        start = t.start if hasattr(t, 'start') else (t.get('start', 0) if isinstance(t, dict) else 0)
                        duration = t.duration if hasattr(t, 'duration') else (t.get('duration', 0) if isinstance(t, dict) else 0)
                        
                        line = str(text_val).replace('\n', ' ')
                        line = re.sub(r'\[.*?\]|\(.*?\)', '', line)
                        line = re.sub(r'^[✦>♪\s]+', '', line).strip()
                        if not line:
                            continue
                            
                        # Ngắt câu nếu có khoảng lặng
                        if prev_end is not None and (start - prev_end) >= pause_threshold and current_chunk:
                            sentences.append(" ".join(current_chunk) + ".")
                            current_chunk = []
                            
                        current_chunk.append(line)
                        
                        # Ngắt câu nếu quá dài
                        if len(" ".join(current_chunk).split()) >= max_words:
                            sentences.append(" ".join(current_chunk) + ".")
                            current_chunk = []
                            
                        prev_end = start + duration
                        
                    if current_chunk:
                        sentences.append(" ".join(current_chunk) + ".")
                        
                    text = " ".join(sentences)
                    text = re.sub(r'\s+', ' ', text).strip()
                    if text:
                        return text, listening_lines
            except Exception as e:
                is_ip_blocked = False
                err_msg = str(e)
                err_low = err_msg.lower()
                if "blocking" in err_low or "bot" in err_low or "too many requests" in err_low or "ipblocked" in err_low:
                    is_ip_blocked = True
                    
                if not is_ip_blocked:
                    try:
                        log_transcript_failure(video_id, e, log_path="data/youtube_errors.log")
                    except NameError:
                        if "Subtitles are disabled" not in err_msg and "No transcripts were found" not in err_msg:
                            clean_err = err_msg.replace(chr(10), ' ').strip()
                            print(f"  [youtube-transcript-api] Lỗi: {clean_err[:150]}...")
            
            # Layer 2: yt-dlp fallback (Bỏ qua nếu IP đã bị YouTube chặn để tránh spam lỗi bot, ngoại trừ khi có proxy)
            if proxy_url or (not locals().get('is_ip_blocked', False) and os.environ.get("GITHUB_ACTIONS") != "true"):
                yt_dlp_res = _get_transcript_via_ytdlp(video_id)
                if yt_dlp_res:
                    yt_dlp_text, yt_dlp_lines = yt_dlp_res
                    if yt_dlp_text:
                        return yt_dlp_text, yt_dlp_lines
            # Layer 3: Direct YouTube Page HTML metadata & Chapter Timestamps extraction fallback
            try:
                page_url = f"https://www.youtube.com/watch?v={video_id}"
                html_text = fetch_text(page_url, timeout=12)
                if html_text:
                    layer3_text = scrape_video_metadata(html_text, page_url)
                    if layer3_text:
                        return layer3_text, []
            except Exception:
                pass
                
            return None, []
        finally:
            tmp_dir_obj.cleanup()
    except Exception as e:
        print(f"  [YouTube Transcript] Lỗi tổng quát: {e}")
        return None


def _get_transcript_via_ytdlp(video_id):
    return None


def _parse_vtt(vtt_text):
    return "", []


def scrape_video_metadata(html_content, url):
    """Trích xuất thông tin mô tả, từ khóa, phụ đề hoặc transcript từ HTML của trang video ngoài YouTube."""
    try:
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html_content, "html.parser")
        text_content = []
        
        # Thử trích xuất ytInitialPlayerResponse đối với các trang YouTube (dùng làm fallback khi timedtext bị 429)
        if "youtube.com" in url or "youtu.be" in url:
            import re
            pattern = r"ytInitialPlayerResponse\s*=\s*({.+?});"
            match = re.search(pattern, html_content)
            if not match:
                pattern_alt = r"var ytInitialPlayerResponse\s*=\s*({.+?});"
                match = re.search(pattern_alt, html_content)
            if match:
                try:
                    player_response = json.loads(match.group(1))
                    video_details = player_response.get("videoDetails", {})
                    yt_desc = video_details.get("shortDescription", "")
                    if yt_desc:
                        text_content.append(f"Mô tả video YouTube:\n{yt_desc.strip()}")
                        
                        # Extract chapters/timestamps from description
                        chapters = []
                        for line in yt_desc.split('\n'):
                            if re.match(r'^\s*(?:\d{1,2}:)?\d{1,2}:\d{2}', line) or re.search(r'(?:\d{1,2}:)?\d{1,2}:\d{2}\s+-', line):
                                chapters.append(line.strip())
                        if chapters:
                            text_content.append("Chương/Timestamps:\n" + "\n".join(chapters))
                except Exception:
                    pass

            # Extract ytInitialData for more details
            pattern_data = r"ytInitialData\s*=\s*({.+?});(?:</script>)?\s*"
            match_data = re.search(pattern_data, html_content)
            if not match_data:
                pattern_data_alt = r"var ytInitialData\s*=\s*({.+?});"
                match_data = re.search(pattern_data_alt, html_content)
            if match_data:
                try:
                    initial_data = json.loads(match_data.group(1))
                    # Check for macro markers (chapters) in initial data
                    try:
                        engagement_panels = initial_data.get("engagementPanels", [])
                        for panel in engagement_panels:
                            content = panel.get("engagementPanelSectionListRenderer", {}).get("content", {})
                            macro_markers = content.get("macroMarkersListRenderer", {}).get("contents", [])
                            if macro_markers:
                                chapters = []
                                for marker in macro_markers:
                                    macro = marker.get("macroMarkersListItemRenderer", {})
                                    title = macro.get("title", {}).get("simpleText", "")
                                    time_str = macro.get("timeDescription", {}).get("simpleText", "")
                                    if title and time_str:
                                        chapters.append(f"{time_str} - {title}")
                                if chapters:
                                    text_content.append("Chương (Macro Markers):\n" + "\n".join(chapters))
                    except Exception:
                        pass
                except Exception:
                    pass
        
        # Tiêu đề gốc
        title_tag = soup.find("title") or soup.find("h1")
        if title_tag:
            text_content.append(f"Tiêu đề video: {title_tag.get_text().strip()}")
            
        # Meta description
        meta_desc = (
            soup.find("meta", attrs={"name": "description"}) or 
            soup.find("meta", attrs={"property": "og:description"}) or
            soup.find("meta", attrs={"name": "twitter:description"})
        )
        if meta_desc and meta_desc.get("content"):
            desc_text = meta_desc['content'].strip()
            # Bỏ qua mô tả mặc định của YouTube
            if "youtube.com" in url or "youtu.be" in url:
                if "Thưởng thức video và nhạc bạn yêu thích" in desc_text or "Enjoy the videos and music you love" in desc_text or "Share your videos with friends, family, and the world" in desc_text:
                    desc_text = ""
            if desc_text:
                text_content.append(f"Mô tả video:\n{desc_text}")
            
        # Meta keywords
        meta_keywords = soup.find("meta", attrs={"name": "keywords"}) or soup.find("meta", attrs={"name": "video:tag"})
        if meta_keywords and meta_keywords.get("content"):
            text_content.append(f"Từ khóa: {meta_keywords['content'].strip()}")
            
        # JSON-LD Schema VideoObject
        for script in soup.find_all("script", type="application/ld+json"):
            if not script.string:
                continue
            try:
                data = json.loads(script.string)
                
                def extract_video_info(obj):
                    parts = []
                    if not isinstance(obj, dict):
                        return parts
                    if obj.get("@type") == "VideoObject":
                        if obj.get("description"):
                            parts.append(f"Mô tả Schema: {obj['description'].strip()}")
                        if obj.get("transcript"):
                            parts.append(f"Lời thoại/Phụ đề: {obj['transcript'].strip()}")
                        if obj.get("uploadDate"):
                            parts.append(f"Ngày tải lên: {obj['uploadDate']}")
                    return parts

                if isinstance(data, dict):
                    text_content.extend(extract_video_info(data))
                    if "@graph" in data:
                        for g in data["@graph"]:
                            text_content.extend(extract_video_info(g))
                elif isinstance(data, list):
                    for d in data:
                        text_content.extend(extract_video_info(d))
            except Exception:
                pass
                
        if text_content:
            return "\n\n".join(text_content)
    except Exception as e:
        print(f"  [Video Scraper Error] {url}: {e}")
    return None



def remove_publish_date(text):
    if not text: return text
    lines = text.split('\n')
    import re
    # Quét tối đa 15 dòng đầu để tìm các metadata (ScienceDaily format, etc.)
    i = 0
    while i < min(15, len(lines)):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        line_lower = line.lower()
        
        # Nếu dòng là các tiêu đề metadata
        if line_lower.startswith(("date:", "ngày:", "source:", "nguồn:", "summary:", "bản tóm tắt:")):
            prefix = ""
            for p in ("date:", "ngày:", "source:", "nguồn:", "summary:", "bản tóm tắt:"):
                if line_lower.startswith(p):
                    prefix = p
                    break
                    
            value_on_same_line = line_lower[len(prefix):].strip()
            is_summary = prefix in ("summary:", "bản tóm tắt:")
            idx = line_lower.find(prefix)
            
            if value_on_same_line:
                if is_summary:
                    lines[i] = line[idx + len(prefix):].strip()
                else:
                    lines[i] = ""
            else:
                lines[i] = ""
                if not is_summary and i + 1 < len(lines):
                    next_line = lines[i+1].strip()
                    if len(next_line) > 0 and len(next_line) < 80 and not next_line.lower().startswith(("date:", "ngày:", "source:", "nguồn:", "summary:", "bản tóm tắt:")):
                        lines[i+1] = ""
                        i += 1
            i += 1
            continue
            
        # Lọc các dòng chỉ chứa ngày tháng chung chung
        if len(line) < 60 and any(line_lower.startswith(p) for p in ("published", "updated", "cập nhật", "posted")):
            lines[i] = ""
        elif len(line) < 60 and re.search(r'\b202\d\b', line):
            if re.search(r'\b\d{1,2}[/.-]\d{1,2}[/.-]202\d\b', line) or re.search(r'\b202\d[-/]\d{1,2}[-/]\d{1,2}\b', line):
                lines[i] = ""
            else:
                months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec", "tháng"]
                if any(m in line_lower for m in months):
                    lines[i] = ""
        i += 1
        
    # Lọc bỏ các dòng rỗng dư thừa ở đầu
    while lines and not lines[0].strip():
        lines.pop(0)
        
    # Pass 2: Lọc các dòng là caption ảnh
    new_lines = []
    for line in lines:
        if len(line) < 150:
            # End with "Ảnh: Name" (tối đa 30 ký tự cho tên tác giả/nguồn)
            if re.search(r'(?i)\b(?:ảnh|photo|nguồn|nguồn ảnh)\s*:\s*([^\.!?]{1,30})$', line):
                continue
            # Start with "Ảnh:"
            if re.match(r'(?i)^\s*(?:ảnh|photo|nguồn ảnh|ảnh minh họa|hình ảnh)\s*:', line):
                continue
        new_lines.append(line)
        
    return '\n'.join(new_lines).strip()

def scrape_and_process_item(item):
    """Scrape nội dung đầy đủ và sinh Tóm tắt + Highlights."""
    # Bỏ qua cào nội dung chi tiết đối với link GitHub, GitLab để tránh cào README rác
    is_code_repo = any(domain in item["link"].lower() for domain in ("github.com", "gist.github.com", "gitlab.com"))
    if is_code_repo:
        sum_text, _ = summarize_with_ml(item["title"], None, item["summary"])
        item["summary"] = sum_text
        item["highlights"] = json.dumps([], ensure_ascii=False)
        item["highlights_en"] = json.dumps([], ensure_ascii=False)
        return item

    is_pdf = item.get("link", "").lower().endswith(".pdf") or "[pdf]" in item.get("title", "").lower()
    if is_pdf:
        encoded_url = urllib.parse.quote(item["link"], safe='')
        viewer_url = f"https://docs.google.com/viewer?url={encoded_url}&embedded=true"
        pdf_html = f'''
        <div style="margin-bottom: 20px; padding: 16px; background: var(--bg-elevated); border: 1px solid var(--border-light); border-radius: var(--radius-lg); display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; gap: 12px;">
            <p style="margin: 0; color: var(--text-primary); font-weight: 600; font-size: 15px;"><i class="ph-bold ph-file-pdf"></i> Trình xem trước PDF</p>
            <p style="margin: 0; color: var(--text-muted); font-size: 14px;">Nếu PDF không hiển thị do bị chặn bảo mật (X-Frame-Options), hãy nhấn nút bên dưới để mở trong thẻ mới.</p>
            <a href="{item["link"]}" target="_blank" rel="noopener noreferrer" class="btn btn-primary" style="text-decoration: none;">
                <i class="ph-bold ph-arrow-square-out"></i> Mở PDF trong thẻ mới
            </a>
        </div>
        <iframe src="{viewer_url}" width="100%" height="800px" style="border-radius:12px; border:1px solid var(--border-color); background: #f8fafc;"></iframe>
        '''
        item["original_content"] = pdf_html
        item["content"] = item["original_content"]
        item["has_ai_summary"] = 1
        item["heuristic_algo"] = "Trình xem PDF"
        if not item.get("summary"):
            item["summary"] = "Vui lòng xem chi tiết tài liệu PDF trong Trình xem PDF bên dưới."
        item["highlights"] = json.dumps([], ensure_ascii=False)
        item["highlights_en"] = json.dumps([], ensure_ascii=False)
        return item

    is_youtube = (
        item.get("type") == "youtube"
        or item.get("source_type") == "youtube"
        or "youtube.com" in item.get("link", "")
        or "youtu.be" in item.get("link", "")
    )
    is_other_video = any(v in item.get("link", "").lower() for v in ("vimeo.com", "tiktok.com", "bilibili.com", "dailymotion.com", "facebook.com/watch")) or item.get("type") == "video"
    is_any_video = is_youtube or is_other_video
    
    # Kiểm tra xem có phải mạng xã hội không (loại trừ link xem video trên Facebook)
    is_mxh = False
    try:
        domain = urllib.parse.urlparse(item.get("link", "")).netloc.lower()
        if any(d in domain for d in ['facebook.com', 'twitter.com', 'x.com', 'reddit.com', 't.me', 'tiktok.com', 'instagram.com']) and not "facebook.com/watch" in item.get("link", ""):
            is_mxh = True
    except Exception:
        pass

    # Nếu nguồn là Chỉ hiển thị tựa đề (title_only) hoặc là trang mạng xã hội (MXH)
    # Bỏ qua hoàn toàn việc cào nội dung chi tiết, dịch thuật để tiết kiệm tối đa tài nguyên
    if item.get("title_only") or is_mxh:
        item["summary"] = item.get("summary", "")
        item["highlights"] = json.dumps([], ensure_ascii=False)
        item["highlights_en"] = json.dumps([], ensure_ascii=False)
        item["content"] = ""
        item["original_content"] = ""
        item["skip_ml_summary"] = True
        return item
        
    # Nâng cấp hiển thị riêng biệt chuyên sâu cho cvefeed.io
    # Nâng cấp hiển thị riêng biệt chuyên sâu cho cvefeed.io
    if "cvefeed.io/vuln/detail/CVE-" in item.get("link", ""):
        print(f"  [CVE NVD API] Đang bóc tách dữ liệu thông qua NVD cho: {item['link']}")
        try:
            import requests, time
            cve_url = item.get("link", "")
            cve_id = cve_url.split("/")[-1].split("?")[0].upper()
            if not cve_id.startswith("CVE-"):
                tm = re.search(r'(CVE-\d{4}-\d+)', cve_url, re.IGNORECASE)
                if tm: cve_id = tm.group(1).upper()
                
            scraped_sol_text = ""
            scraped_sol_items = []
            
            try:
                from bs4 import BeautifulSoup
                cve_html = fetch_text(cve_url, timeout=12)
                if cve_html:
                    soup_cvefeed = BeautifulSoup(cve_html, 'html.parser')
                    sol_title = soup_cvefeed.find(lambda tag: tag.name == 'h6' and tag.text and 'Solution' in tag.text)
                    if sol_title:
                        sol_card = sol_title.find_parent('div', class_='card')
                        if sol_card:
                            sol_body = sol_card.find('div', class_='card-body')
                            if sol_body:
                                c_text = sol_body.find('div', class_='card-text')
                                if c_text:
                                    scraped_sol_text = c_text.get_text(strip=True)
                                for li in sol_body.find_all('li'):
                                    scraped_sol_items.append(li.get_text(strip=True))
            except Exception as e:
                print(f"  [CVE Solution Fetch Error] {e}")
            
            cve_desc = ""
            cvss_score = ""
            cvss_vector = ""
            severity = ""
            references_html = ""
            cwe_html = ""
            radar_html = ""
            
            if cve_id.startswith("CVE-"):
                resp = smart_get(
                    f"https://services.nvd.nist.gov/rest/json/cves/2.0?cveId={cve_id}",
                    timeout=18,
                    max_retries=2,
                    allow_cloudscraper=False,
                    min_delay=6.5,
                )
                if resp is not None and resp.status_code == 200:
                    data = resp.json()
                    vulns = data.get("vulnerabilities", [])
                    if vulns:
                        cve_data = vulns[0].get("cve", {})
                        
                        descs = cve_data.get("descriptions", [])
                        for d in descs:
                            if d.get("lang") == "en":
                                cve_desc = d.get("value", "")
                                break
                                
                        metrics = cve_data.get("metrics", {})
                        v31 = metrics.get("cvssMetricV31", [])
                        if not v31: v31 = metrics.get("cvssMetricV30", [])
                        if v31:
                            cvss_data = v31[0].get("cvssData", {})
                            cvss_score = str(cvss_data.get("baseScore", ""))
                            cvss_vector = cvss_data.get("vectorString", "")
                            severity = cvss_data.get("baseSeverity", "")
                            
                            av = cvss_data.get("attackVector", "")
                            ac = cvss_data.get("attackComplexity", "")
                            pr = cvss_data.get("privilegesRequired", "")
                            ci = cvss_data.get("confidentialityImpact", "")
                            radar_html = f"""
                            <div style="margin-top:20px; padding:16px; background:rgba(0,0,0,0.1); border-radius:8px; border:1px solid var(--border-light);">
                              <h4 style="margin-top:0; margin-bottom:12px; font-size:14px; color:var(--text-secondary); text-transform:uppercase;"><i class="ph-bold ph-chart-radar"></i> Phân tích kỹ thuật (CVSS Details)</h4>
                              <ul style="margin:0; padding-left:20px; font-size:14px; color:var(--text-primary); line-height:1.8;">
                                <li><strong>Access Vector:</strong> {av}</li>
                                <li><strong>Access Complexity:</strong> {ac}</li>
                                <li><strong>Authentication / Privileges:</strong> {pr}</li>
                                <li><strong>Impact (C/I/A):</strong> {ci} / {cvss_data.get("integrityImpact", "")} / {cvss_data.get("availabilityImpact", "")}</li>
                              </ul>
                            </div>
                            """
                            
                        weaknesses = cve_data.get("weaknesses", [])
                        cwes = []
                        for w in weaknesses:
                            for d in w.get("description", []):
                                if "CWE" in d.get("value", "") and d.get("value") not in cwes:
                                    cwes.append(d.get("value"))
                        if cwes:
                            cwe_html = f"<div style='margin-top:16px;'><strong style='color:var(--text-primary);'>Mã phân loại (CWE):</strong> <span style='color:var(--accent-primary); font-family:monospace;'>{', '.join(cwes)}</span></div>"
                            
                        refs = cve_data.get("references", [])
                        ref_links = []
                        for r in refs[:5]:
                            u = r.get("url", "")
                            if u: ref_links.append(f"<li><a href='{u}' target='_blank' style='color:var(--accent-primary); text-decoration:none;'>{u[:50]}...</a></li>")
                        if ref_links:
                            references_html = f"<div style='margin-top:16px;'><strong style='color:var(--text-primary);'>Tài liệu tham khảo (References):</strong><ul style='margin-top:8px; padding-left:20px; font-size:14px;'>{''.join(ref_links)}</ul></div>"
                            
            if not cve_desc and item.get("original_summary"):
                cve_desc = html.unescape(html.unescape(item.get("original_summary", "")))
                
            item["original_summary"] = cve_desc
            
            cve_desc_vi = cve_desc
            if item["region"] == "intl" and HAS_TRANSLATOR and cve_desc:
                cve_desc_translated = translate_text(cve_desc)
                if cve_desc_translated:
                    cve_desc_vi = cve_desc_translated
            
            item["summary"] = cve_desc_vi
            
            severity_html_vi = ""
            severity_html_en = ""
            if cvss_score:
                score_val = float(cvss_score)
                if score_val >= 9.0:
                    sev_color, sev_text_vi, sev_text_en = "var(--accent-rose)", "NGHIÊM TRỌNG (CRITICAL)", "CRITICAL"
                elif score_val >= 7.0:
                    sev_color, sev_text_vi, sev_text_en = "#ff6600", "CAO (HIGH)", "HIGH"
                elif score_val >= 4.0:
                    sev_color, sev_text_vi, sev_text_en = "var(--accent-amber)", "TRUNG BÌNH (MEDIUM)", "MEDIUM"
                else:
                    sev_color, sev_text_vi, sev_text_en = "var(--accent-emerald)", "THẤP (LOW)", "LOW"
                    
                def make_severity_html(sev_text):
                    return f"""
                    <div style="display:flex; gap: 16px; margin-bottom: 20px; align-items: center; flex-wrap: wrap;">
                      <div style="background: {sev_color}; color: #fff; padding: 12px 20px; border-radius: 8px; font-weight: bold; font-size: 24px; display: inline-flex; align-items: center; gap: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.2);">
                        CVSS {cvss_score} <span style="font-size: 14px; opacity: 0.9;">{sev_text}</span>
                      </div>
                      {f'<div style="font-family: monospace; font-size: 13px; color: var(--text-muted); background: rgba(0,0,0,0.2); border: 1px solid var(--border-strong); padding: 10px 16px; border-radius: 8px; word-break: break-all;">{cvss_vector}</div>' if cvss_vector else ''}
                    </div>
                    """
                severity_html_vi = make_severity_html(sev_text_vi)
                severity_html_en = make_severity_html(sev_text_en)
                
            cve_desc_html_vi = f"<div style='font-size: 15px; line-height: 1.7; color: var(--text-secondary);'>{cve_desc_vi.replace(chr(10), '<br>')}</div>" if cve_desc_vi else ""
            cve_desc_html_en = f"<div style='font-size: 15px; line-height: 1.7; color: var(--text-secondary);'>{cve_desc.replace(chr(10), '<br>')}</div>" if cve_desc else ""
            
            cve_id_header = item.get('title', '').split(':')[0] if ':' in item.get('title', '') else (cve_id if cve_id else 'CVE')
            
            if scraped_sol_text or scraped_sol_items:
                sol_desc_en = scraped_sol_text
                sol_items_en = scraped_sol_items
                
                sol_desc_vi = translate_text(sol_desc_en) if HAS_TRANSLATOR else sol_desc_en
                sol_items_vi = [translate_text(li) if HAS_TRANSLATOR else li for li in sol_items_en]
            else:
                sol_desc_en = ""
                sol_items_en = [
                    "Check and update systems, software, or firmware to the latest version from the vendor.",
                    "Apply security patches related to the vulnerable component.",
                    "Restrict remote access and configure firewalls if immediate updates are not possible."
                ]
                sol_desc_vi = ""
                sol_items_vi = [
                    "Kiểm tra và cập nhật hệ thống, phần mềm hoặc firmware lên phiên bản mới nhất từ nhà cung cấp.",
                    "Áp dụng các bản vá bảo mật (Security Patches) liên quan đến thành phần bị lỗi.",
                    "Hạn chế quyền truy cập từ xa (Remote Access) và cấu hình tường lửa nếu chưa thể cập nhật ngay."
                ]
                
            def build_sol_html(title, desc, items):
                desc_html = f"<p style='margin-top:0; margin-bottom:12px; font-size:14px; color:var(--text-primary);'>{desc}</p>" if desc else ""
                lis = "".join([f"<li>{li}</li>" for li in items])
                return f"""
                <div style="margin-top:20px; padding:16px; background:rgba(16,185,129,0.1); border-radius:8px; border:1px solid rgba(16,185,129,0.3);">
                  <h4 style="margin-top:0; margin-bottom:12px; font-size:15px; color:var(--accent-emerald);"><i class="ph-bold ph-check-circle"></i> {title}</h4>
                  {desc_html}
                  <ul style="margin:0; padding-left:20px; font-size:14px; color:var(--text-primary); line-height:1.6;">
                    {lis}
                  </ul>
                </div>
                """
                
            solution_html_vi = build_sol_html("Giải pháp khắc phục (Solution)", sol_desc_vi, sol_items_vi)
            solution_html_en = build_sol_html("Solution", sol_desc_en, sol_items_en)
            
            def build_custom_html(is_vi=True):
                title = "BÁO CÁO LỖ HỔNG BẢO MẬT" if is_vi else "SECURITY ADVISORY"
                sev_html = severity_html_vi if is_vi else severity_html_en
                desc_html = cve_desc_html_vi if is_vi else cve_desc_html_en
                sol_html = solution_html_vi if is_vi else solution_html_en
                return f"""
                <div class="cve-custom-box" style="background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 12px; padding: 24px; margin-top: 16px;">
                  <h3 style="color: var(--text-primary); margin-top: 0; margin-bottom: 20px; display: flex; align-items: center; gap: 8px; font-size: 18px;">
                    <i class="ph-fill ph-shield-warning" style="color: var(--accent-rose);"></i> {title} ({cve_id_header})
                  </h3>
                  {sev_html}
                  {desc_html}
                  {sol_html}
                  {cwe_html}
                  {references_html}
                  {radar_html}
                </div>
                """
            
            item["original_content"] = build_custom_html(is_vi=False)
            item["content"] = build_custom_html(is_vi=True)
            item["is_cve"] = True
            item["has_ai_summary"] = 1
            item["heuristic_algo"] = "NVD API"
            return item
        except Exception as e:
            print(f"  [CVE NVD Error] {e}")

    has_youtube_transcript = False
    if is_youtube:
        print(f"  [YouTube] Đang trích xuất phụ đề: {item['title'][:40]}...")
        transcript, listening_lines = get_youtube_transcript(item["link"])
        if transcript and len(transcript.strip()) > 50:
            item["original_content"] = transcript.strip()
            item["content"] = transcript.strip()
            item["listening_lines"] = json.dumps(listening_lines, ensure_ascii=False) if listening_lines else "[]"
            has_youtube_transcript = True
            print(f"  [YouTube] ✅ Cào phụ đề thành công qua Proxy: {item['title'][:40]}...")
        else:
            item["listening_lines"] = "[]"
            print(f"  [YouTube] Không lấy được transcript phụ đề. Sẽ cào thông tin trang làm fallback...")

    downloaded = None
    raw_text = ""
    try:
        if not has_youtube_transcript:
            downloaded = trafilatura.fetch_url(
                item["link"],
                config=SCRAPE_CONFIG,
            )
            # Kiểm tra nếu trafilatura trả về trang bị chặn bot (Cloudflare/CAPTCHA/403)
            if downloaded and is_bot_blocked_html(downloaded):
                print(f"  [Anti-Bot] Phát hiện bot-block trên {item['link']} -> thử curl_cffi/cloudscraper...")
                downloaded = None

            # Fallback anti-bot: dùng smart_get / curl_cffi / cloudscraper + browser headers xoay vòng
            if not downloaded:
                downloaded = fetch_text(item["link"], timeout=10)
                if not downloaded:
                    print(f"  [Anti-Bot] Không vượt qua được bot-block/lỗi HTTP: {item['link']}")

        if not has_youtube_transcript and downloaded:
            # Nếu là trang video (hoặc YouTube bị lỗi transcript), cào video metadata
            if is_any_video:
                video_details = scrape_video_metadata(downloaded, item["link"])
                if video_details and len(video_details.strip()) > 50:
                    item["original_content"] = video_details.strip()
                    if item["region"] == "intl":
                        item["content"] = translate_text(video_details.strip())
                    else:
                        item["content"] = video_details.strip()

            # Nếu là bài viết thông thường hoặc cào video metadata không thành công
            if not item.get("original_content"):
                extracted = None
                best_raw_text = None
                
                def score_extraction(text):
                    if not text: return 0

                    sentences = re.split(r'[.!?]\s+', text)
                    valid_sentences = [s for s in sentences if len(s.split()) >= 5]
                    if not valid_sentences: return 0
                    avg_len = sum(len(s.split()) for s in valid_sentences) / len(valid_sentences)
                    return len(valid_sentences) * min(avg_len, 30)
                
                candidates = []
                
                # Layer 1: Trafilatura (ưu tiên precision)
                try:
                    lang = "vi" if item.get("region") != "intl" else "en"
                    trafi_text = trafilatura.extract(
                        downloaded,
                        include_comments=False,
                        include_tables=False,
                        favor_precision=True,
                        target_language=lang
                    )
                    if trafi_text:
                        candidates.append(("Trafilatura", trafi_text, score_extraction(trafi_text)))
                except Exception as e:
                    print(f"  [Trafilatura] Lỗi: {e}")

                # Layer 2: Newspaper3k
                try:
                    import nltk
                    from newspaper import Article
                    for corpus in ('punkt', 'punkt_tab'):
                        try:
                            nltk.data.find(f'tokenizers/{corpus}')
                        except LookupError:
                            nltk.download(corpus, quiet=True)
                            
                    article = Article(item["link"])
                    article.set_html(downloaded)
                    article.parse()
                    if article.text:
                        candidates.append(("Newspaper3k", article.text, score_extraction(article.text)))
                except Exception as e:
                    print(f"  [Newspaper3k] Lỗi: {e}")
                
                # Chấm điểm chéo
                if candidates:
                    candidates.sort(key=lambda x: x[2], reverse=True)
                    best_name, best_text, best_score = candidates[0]
                    if best_score > 10 and len(best_text.strip()) > 100:
                        best_raw_text = best_text
                        print(f"  [{best_name}] Trích xuất thành công (Điểm: {best_score:.1f})")
                
                if best_raw_text:
                    best_raw_text = remove_publish_date(best_raw_text)
                    extracted = "<doc>" + html.escape(best_raw_text.strip()) + "</doc>"
                
                # Fallback thông minh với readability-lxml
                if not extracted:
                    try:
                        from readability import Document

                        safe_html = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', downloaded) if downloaded else ""
                        doc = Document(safe_html)
                        h = html2text.HTML2Text()
                        h.ignore_links = True
                        h.ignore_images = False
                        
                        html_summary = doc.summary()
                        # Chỉ chạy OCR ảnh khi bật biến môi trường ENABLE_IMAGE_OCR=true (tránh treo CI vì tải & OCR từng ảnh)
                        if os.environ.get("ENABLE_IMAGE_OCR", "false").lower() in ("1", "true", "yes"):
                            try:
                                import pytesseract
                                from PIL import Image
                                import io
                                from bs4 import BeautifulSoup
                                s = BeautifulSoup(html_summary, "html.parser")
                                for img in s.find_all("img")[:3]:
                                    src = img.get("src")
                                    if src and not src.startswith("data:"):
                                        if not src.startswith("http"):
                                            src = urllib.parse.urljoin(item["link"], src)
                                        img_resp = requests.get(src, timeout=6)
                                        if img_resp.status_code == 200:
                                            image = Image.open(io.BytesIO(img_resp.content))
                                            text = pytesseract.image_to_string(image, lang='vie+eng', timeout=10)
                                            if len(text.strip()) > 10:
                                                new_tag = s.new_tag("p")
                                                new_tag.string = f"[OCR từ Hình ảnh]: {text.strip()}"
                                                img.insert_after(new_tag)
                                html_summary = str(s)
                            except Exception as e:
                                print(f"  [OCR Error General] {e}")
                        
                        raw_text = h.handle(html_summary)
                        if len(raw_text.strip()) > 100:
                            raw_text = remove_publish_date(raw_text)
                            extracted = "<doc>" + html.escape(raw_text.strip()) + "</doc>"
                            print("  [Readability] Fallback trích xuất thành công.")
                    except Exception as e:
                        pass
                        
                # Fallback thô thiển cuối cùng nếu tất cả thất bại
                if not extracted:
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(downloaded, "html.parser")
                    for elem in soup(["script", "style", "nav", "footer", "header", "aside", "figure", "figcaption"]):
                        elem.decompose()
                    raw_text = ' '.join(soup.stripped_strings)
                    if len(raw_text) > 100:
                        raw_text = remove_publish_date(raw_text)
                        extracted = "<doc>" + html.escape(raw_text) + "</doc>"
                        print("  [BeautifulSoup] Fallback thô thiển thành công.")
                        
                if extracted and len(extracted.strip()) > 100:
                    item["original_content"] = extracted.strip()
                    # Không dịch đồng bộ trong scrape pool nữa — chuyển hết sang Translation Pool của pipeline_router
                    item["content"] = extracted.strip()
                    if item["region"] == "intl":
                        item["reading_paragraphs"] = json.dumps(
                            build_reading_paragraphs(best_raw_text if best_raw_text else raw_text),
                            ensure_ascii=False
                        )
                    else:
                        item["reading_paragraphs"] = "[]"
            
            # Nâng cấp lấy ảnh đại diện từ HTML bằng BeautifulSoup (xử lý Open Graph, JSON-LD, và Lazy-load)
            if not item.get("thumbnail") and downloaded:
                try:
                    from bs4 import BeautifulSoup
                    soup = BeautifulSoup(downloaded, "html.parser")
                    thumb_url = None
                    
                    # 1. Tìm thẻ meta og:image, og:image:secure_url, twitter:image, twitter:image:src, link[rel="image_src"]
                    meta_img = soup.find("meta", property="og:image") or \
                               soup.find("meta", property="og:image:secure_url") or \
                               soup.find("meta", attrs={"name": "twitter:image"}) or \
                               soup.find("meta", attrs={"name": "twitter:image:src"}) or \
                               soup.find("meta", property="twitter:image") or \
                               soup.find("link", rel="image_src") or \
                               soup.find("meta", itemprop="image")
                    
                    if meta_img and meta_img.has_attr("content"):
                        thumb_url = meta_img["content"]
                        
                    # 2. Tìm trong JSON-LD schema (phổ biến ở các trang báo lớn)
                    if not thumb_url:
                        for script in soup.find_all("script", type="application/ld+json"):
                            if script.string and "image" in script.string.lower():
                                try:
                                    ld_data = json.loads(script.string)
                                    if isinstance(ld_data, dict):
                                        if "image" in ld_data:
                                            img_data = ld_data["image"]
                                            if isinstance(img_data, str): thumb_url = img_data
                                            elif isinstance(img_data, list) and len(img_data) > 0:
                                                thumb_url = img_data[0] if isinstance(img_data[0], str) else img_data[0].get("url")
                                            elif isinstance(img_data, dict): thumb_url = img_data.get("url")
                                        elif "@graph" in ld_data:
                                            for g_item in ld_data["@graph"]:
                                                if "image" in g_item:
                                                    if isinstance(g_item["image"], str): thumb_url = g_item["image"]
                                                    elif isinstance(g_item["image"], dict): thumb_url = g_item["image"].get("url")
                                                    if thumb_url: break
                                except Exception:
                                    pass
                            if thumb_url: break

                    def make_abs_url(url, base_link):
                        if not url: return None
                        url = url.strip()
                        if url.startswith("data:image"): return None
                        if url.startswith("//"): return "https:" + url
                        if url.startswith("/"):
                            p = urllib.parse.urlparse(base_link)
                            return f"{p.scheme}://{p.netloc}{url}"
                        if not url.startswith("http"):
                            p = urllib.parse.urlparse(base_link)
                            return f"{p.scheme}://{p.netloc}/{url}"
                        return url

                    thumb_url = make_abs_url(thumb_url, item["link"])
                    
                    if thumb_url:
                        item["thumbnail"] = thumb_url
                    else:
                        # 3. Fallback: Tìm ảnh <img> trong thân bài viết, hỗ trợ Lazy-load
                        content_tag = soup.find('div', class_=re.compile(r'content|article|post|body', re.I)) or soup
                        for img in content_tag.find_all("img"):
                            img_src = img.get("data-src") or img.get("data-lazy-src") or img.get("src")
                            abs_url = make_abs_url(img_src, item["link"])
                            if not abs_url: continue
                            
                            abs_url_lower = abs_url.lower()
                            # Loại trừ ảnh rác, logo, icon
                            if any(x in abs_url_lower for x in ("logo", "icon", "avatar", "pixel", "tracker", "sprite", "ad-", "banner", ".svg")):
                                continue
                                
                            item["thumbnail"] = abs_url
                            break
                except Exception as ex:
                    print(f"  [Parse HTML lỗi] {item['link']}: {ex}")
    except Exception as e:
        print(f"  [Scrape lỗi] {item['title'][:40]}: {e}")

    # Xử lý dọn dẹp tạm thời (Tóm tắt AI sẽ chạy sau theo batch)
    if not item.get("content"):
        sum_text, _ = summarize_with_ml(item["title"], None, item["summary"],
                                        lang="vietnamese" if item.get("region") == "vn" else "english")
        item["summary"] = sum_text
        item["highlights"] = json.dumps([], ensure_ascii=False)
        item["highlights_en"] = json.dumps([], ensure_ascii=False)

    return item


def is_valid_article(item: dict) -> bool:
    """Kiểm tra và lọc dữ liệu rác, giật tít và tin tức phi công nghệ (Intelligent Quality Gating)."""
    title = item.get("title", "")
    summary = item.get("summary", "")
    source = item.get("source", "")
    link = item.get("link", "")

    # 1. Tiêu đề không được quá ngắn hoặc chứa toàn khoảng trắng
    if not title or len(title.strip()) < 10:
        return False

    # 2. URL (link) phải hợp lệ
    if not link.startswith("http://") and not link.startswith("https://"):
        return False

    # 3. Phải có ID
    if not item.get("id"):
        return False

    # 4. Tránh mã độc HTML hoặc JS rác trong nội dung
    if "<script" in summary.lower() or "<?php" in summary.lower():
        return False

    # 5. Bộ lọc Chọn lọc Chủ đề Công nghệ (Tech Relevance Gate)
    if PRECISION_ENGINE:
        # Kiểm tra độ liên quan công nghệ
        rel_eval = PRECISION_ENGINE.evaluate_tech_relevance(title, summary, source_name=source)
        if not rel_eval.get("is_tech_relevant", True):
            reason = rel_eval.get("reject_reason", "Phi công nghệ")
            print(f"  🚫 [Tech Relevance Filter] Bỏ qua bài viết ngoài ngành: '{title[:50]}...' ({reason})")
            return False

        # Kiểm tra giật tít / rác quảng cáo cực đoan
        noise_eval = PRECISION_ENGINE.detect_noise_and_clickbait(title, summary)
        if noise_eval.get("noise_score", 0) > 0.60:
            print(f"  🚫 [Anti-Clickbait Shield] Chặn bài viết giật tít/quảng cáo rác ({noise_eval.get('noise_score'):.2f}): '{title[:50]}...'")
            return False

    return True


def upsert_articles(conn, items):
    """Ghi bài viết mới vào DB với cơ chế chống trùng lặp đa nguồn & chấm điểm định lượng."""
    
    # 1. Nạp danh sách các bài viết gần đây vào bộ nhớ để so sánh ngữ nghĩa (Semantic Deduplication)
    recent_cur = conn.execute("SELECT id, title, summary FROM articles ORDER BY published_ts DESC LIMIT 300")
    recent_articles = recent_cur.fetchall()
    
    def extract_keywords(text):
        if not text: return set()
        return get_words(text)
        
    recent_features = []
    for r in recent_articles:
        combined_text = (r[1] or "") + " " + (r[2] or "")
        recent_features.append({
            "id": r[0],
            "title": r[1],
            "keywords": extract_keywords(combined_text)
        })
        if PRECISION_ENGINE:
            PRECISION_ENGINE.lsh_index.index_document(r[0], combined_text, metadata={"title": r[1]})
        
    now_ts = datetime.now(timezone.utc).timestamp()
    new_count = 0
    for item in items:
        if not is_valid_article(item):
            continue
            
        cur = conn.execute("SELECT 1 FROM articles WHERE id = ?", (item["id"],))
        if cur.fetchone() is not None:
            continue
            
        # 2. Kiểm tra Semantic Duplicate đa tầng (Precision Engine + Jaccard / Overlap)
        is_semantic_duplicate = False
        if PRECISION_ENGINE and item.get("type") != "youtube":
            is_dup, match_title, score = PRECISION_ENGINE.check_semantic_duplicate(item, recent_articles)
            if is_dup:
                is_semantic_duplicate = True
                print(f"  [Semantic Deduplication] 🚫 Bỏ qua: '{item.get('title', '')[:45]}...'")
                print(f"      -> Trùng sự kiện (Similarity: {score:.2f}) với bài: '{str(match_title)[:45]}...'")

        if not is_semantic_duplicate and item.get("type") != "youtube":
            combined_new = (item.get("title") or "") + " " + (item.get("summary") or "")
            new_keywords = extract_keywords(combined_new)
            if len(new_keywords) >= 8:
                for feat in recent_features:
                    if len(feat["keywords"]) < 8: continue
                    intersection = len(new_keywords.intersection(feat["keywords"]))
                    union = len(new_keywords.union(feat["keywords"]))
                    jaccard = intersection / union if union > 0 else 0
                    overlap = intersection / min(len(new_keywords), len(feat["keywords"]))
                    if jaccard > 0.35 or overlap > 0.65:
                        is_semantic_duplicate = True
                        print(f"  [Keyword Deduplication] Bỏ qua: '{item.get('title', '')[:45]}...' (Jaccard: {jaccard:.2f})")
                        break
        
        if is_semantic_duplicate:
            continue
            
        # Đưa vào bộ nhớ để check chéo các bài trong cùng 1 lần cào
        combined_new = (item.get("title") or "") + " " + (item.get("summary") or "")
        new_keywords = extract_keywords(combined_new)
        recent_features.append({"id": item["id"], "title": item.get("title", ""), "keywords": new_keywords})
        recent_articles.append((item["id"], item.get("title", ""), item.get("summary", "")))

        # 3. Tính toán trước điểm chuẩn xác kỹ thuật định lượng
        prec_val = 80.0
        fact_val = 50.0
        noise_val = 0.0
        if PRECISION_ENGINE:
            n_eval = PRECISION_ENGINE.detect_noise_and_clickbait(item.get("title", ""), item.get("summary", ""))
            f_eval = PRECISION_ENGINE.extract_factual_elements(item.get("title", ""), item.get("summary", ""))
            noise_val = n_eval.get("noise_score", 0.0)
            fact_val = f_eval.get("factuality_score", 50.0)
            prec_val = round(max(30.0, min(99.0, fact_val * 0.6 + (1.0 - noise_val) * 40.0)), 1)

        conn.execute("""
            INSERT INTO articles
                (id, title, link, summary, content, source, region,
                 published_ts, published_is_estimated, first_seen_ts,
                 original_title, original_summary, original_content,
                 video_id, thumbnail, highlights, has_ai_summary, type, reading_paragraphs, listening_lines,
                 precision_index, factuality_score, noise_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item["id"], item["title"], item["link"], item["summary"], item["content"],
            item["source"], item["region"],
            item["published_ts"], int(item["published_is_estimated"]), now_ts,
            item["original_title"], item["original_summary"], item["original_content"],
            item["video_id"], item["thumbnail"], item["highlights"],
            item["has_ai_summary"], item["type"], item.get("reading_paragraphs", "[]"), item.get("listening_lines", "[]"),
            prec_val, fact_val, noise_val
        ))
        new_count += 1
    conn.commit()
    return new_count


def get_words(title):
    """Trích xuất đặc trưng (Từ đơn + Cụm từ đôi) để so khớp tương đồng tiêu đề báo."""
    if not title:
        return set()
        
    # 1. Chuẩn hóa Unicode (NFC) để đồng nhất cách gõ dấu tiếng Việt
    title = unicodedata.normalize("NFC", title.lower())
    
    # Tách mã CVE ra trước để không bị regex xóa mất gạch ngang
    cves = set(re.findall(r'cve-\d{4}-\d+', title))
    
    # Chuẩn hóa từ đồng nghĩa (Synonym Mapping)
    synonyms = {
        r'\bhoãn\b': 'hủy', r'\bdời\b': 'hủy', r'\bngừng\b': 'hủy',
        r'\btrình làng\b': 'ra mắt', r'\bcông bố\b': 'ra mắt', r'\bgiới thiệu\b': 'ra mắt', r'\bphát hành\b': 'ra mắt',
        r'\blỗ hổng\b': 'bảo mật', r'\bhacker\b': 'tấn công', r'\bmã độc\b': 'tấn công', r'\bvirus\b': 'tấn công',
        r'\bsmartphone\b': 'điện thoại', r'\btrí tuệ nhân tạo\b': 'ai',
        r'\bdoanh thu\b': 'tài chính', r'\blợi nhuận\b': 'tài chính', r'\bcổ phiếu\b': 'tài chính',
        r'\bgalaxy z\b': 'samsung_fold', r'\bz fold\b': 'samsung_fold', r'\bz flip\b': 'samsung_flip'
    }
    for k, v in synonyms.items():
        title = re.sub(k, v, title)
        
    # 2. Xóa ký tự đặc biệt, chỉ giữ lại chữ cái, số và khoảng trắng
    title = re.sub(r"[^\w\s]", " ", title)
    raw_words = title.split()
    
    # 3. Stop words mở rộng
    stop_words = {
        "và", "của", "cho", "trong", "với", "tại", "nhà", "người", "ngày", "được",
        "the", "and", "for", "with", "that", "this", "from", "tin", "bài", "về",
        "có", "thể", "đã", "sẽ", "đang", "là", "nhiều", "một", "những", "các",
        "cơ", "sự", "lại", "đến", "theo", "sau", "qua", "như", "nhưng", "khi", "từ",
        "nóng", "công", "nghệ", "thế", "giới", "nhất", "bị", "ở", "cuối", "cùng"
    }
    
    # Hạ giới hạn độ dài xuống >= 2 để giữ lại: AI, IT, IP, OS, 5G, RCE, CVE...
    filtered_words = [w for w in raw_words if w not in stop_words and len(w) >= 2]
    
    # 4. Tạo Bigrams (Cụm 2 từ liền kề)
    bigrams = []
    for i in range(len(filtered_words) - 1):
        bigrams.append(f"{filtered_words[i]}_{filtered_words[i+1]}")
        
    # Trả về tập hợp gồm cả từ đơn chất lượng, cụm từ đôi và CVE
    features = set(filtered_words + bigrams)
    return features.union(cves)


def title_similarity(title1, title2, words1, words2):
    """Tính độ tương đồng Jaccard giữa hai tiêu đề kết hợp trọng số ngữ nghĩa mạnh."""
    if not words1 or not words2:
        return 0.0
        
    # 1. Trùng khớp mã CVE -> Chắc chắn 100% cùng cụm
    cve1 = set(re.findall(r'cve-\d{4}-\d+', title1.lower()))
    cve2 = set(re.findall(r'cve-\d{4}-\d+', title2.lower()))
    if cve1 and cve2 and cve1.intersection(cve2):
        return 1.0
        
    intersection = words1.intersection(words2)
    union = words1.union(words2)
    
    # 2. Danh từ thực thể công nghệ / tên riêng làm tăng độ liên quan ngữ cảnh cực mạnh
    tech_keywords = {
        "openai", "google", "apple", "microsoft", "nvidia", "intel", "amd", "samsung", 
        "gpt", "chatgpt", "gemini", "claude", "meta", "facebook", "tiktok", "youtube",
        "windows", "ios", "android", "linux", "gpu", "cpu", "ai", "ps5", "nintendo",
        "starship", "spacex", "musk", "elon", "nasa", "boeing", "starliner", "cursor",
        "crowdstrike", "kaspersky", "cisa", "ransomware", "malware", "hacker"
    }
    
    tech_intersection = intersection.intersection(tech_keywords)
    bonus = 0.0
    if tech_intersection:
        bonus = 0.15 * len(tech_intersection) # Trọng số cao hơn cho tên riêng
        
    # 3. Phân tích ngữ nghĩa theo cụm từ (Heuristics cho tiếng Việt)
    t1, t2 = title1.lower(), title2.lower()
    if ("phóng" in intersection or "tên lửa" in t1 and "tên lửa" in t2) and "starship" in tech_intersection:
        bonus += 0.2 # Chắc chắn nói về vụ phóng Starship
        
    return min(1.0, (len(intersection) / len(union)) + bonus)


def group_articles_into_topics(articles):
    """Phân cụm và tổng hợp tóm tắt đa nguồn cho các bài viết cùng chủ đề/sự kiện."""
    try:
        from topic_synthesizer import synthesize_trending_topics
        return synthesize_trending_topics(articles)
    except Exception as _synth_err:
        print(f"  [TopicSynthesizer] Fallback clustering cũ: {_synth_err}")

    clusters = []
    
    # Sắp xếp theo ngày mới nhất lên trước
    sorted_articles = sorted(articles, key=lambda x: x.get("published_ts", 0), reverse=True)
    
    # Thuật toán Jaccard truyền thống
    for art in sorted_articles:
        art_words = get_words(art["title"])
        best_cluster = None
        best_sim = 0.0
        
        for cluster in clusters:
            lead_art = cluster["lead"]
            lead_words = get_words(lead_art["title"])
            sim = title_similarity(art["title"], lead_art["title"], art_words, lead_words)
            if sim > best_sim:
                best_sim = sim
                best_cluster = cluster
                
        if best_sim >= 0.22:
            best_cluster["articles"].append(art)
        else:
            clusters.append({
                "id": art["id"],
                "lead": art,
                "articles": [art]
            })
            
    trending_topics = []
    for c in clusters:
        arts = c["articles"]
        
        # Thống kê các nguồn đưa tin trong cụm này
        sources = []
        seen_sources = set()
        for a in arts:
            src_name = a["source"]
            if src_name not in seen_sources:
                seen_sources.add(src_name)
                domain = urllib.parse.urlparse(a["link"]).netloc
                favicon = f"https://www.google.com/s2/favicons?domain={domain}&sz=64"
                sources.append({
                    "name": src_name,
                    "link": a["link"],
                    "favicon": favicon
                })
        
        # Chọn bài viết đại diện (Lead Article) là bài có content đầy đủ và mới nhất
        lead = c["lead"]
        content_articles = [a for a in arts if a.get("content")]
        if content_articles:
            lead = content_articles[0]
            
        # Một tin là Tin Nóng (is_hot) nếu được đăng bởi >= 2 nguồn khác nhau
        is_hot = len(seen_sources) >= 2
        
        trending_topics.append({
            "id": lead["id"],
            "title": lead["title"],
            "summary": lead["summary"],
            "highlights": lead.get("highlights") or [],
            "published": lead["published"],
            "published_ts": lead["published_ts"],
            "lead_article": lead,
            "articles": arts,
            "sources": sources,
            "is_hot": is_hot
        })
        
    # Sắp xếp theo thời gian mới nhất
    trending_topics.sort(key=lambda x: x["published_ts"], reverse=True)
    return trending_topics


def export_recent_to_json(conn, active_sources=None):
    """Xuất bài viết trong 3 ngày gần nhất ra JSON kèm theo thông tin Tin Nóng phân cụm."""
    cutoff_ts = (datetime.now(timezone.utc) - timedelta(days=EXPORT_WINDOW_DAYS)).timestamp()
    
    source_map = {s["name"]: s for s in (active_sources or [])}
    active_source_names = list(source_map.keys())

    if active_source_names:
        placeholders = ",".join("?" for _ in active_source_names)
        query_params = [cutoff_ts] + active_source_names
        rows = conn.execute(f"""
            SELECT id, title, link, summary, content, source, region,
                   published_ts, published_is_estimated,
                   original_title, original_summary, original_content,
                   video_id, thumbnail, highlights, highlights_en, has_ai_summary, type,
                   human_feedback, is_trained, heuristic_algo,
                   reading_paragraphs, listening_lines
            FROM articles
            WHERE published_ts >= ? AND source IN ({placeholders})
            ORDER BY published_ts DESC
        """, query_params).fetchall()
    else:
        rows = conn.execute("""
            SELECT id, title, link, summary, content, source, region,
                   published_ts, published_is_estimated,
                   original_title, original_summary, original_content,
                   video_id, thumbnail, highlights, highlights_en, has_ai_summary, type,
                   human_feedback, is_trained, heuristic_algo,
                   reading_paragraphs, listening_lines
            FROM articles
            WHERE published_ts >= ?
            ORDER BY published_ts DESC
        """, (cutoff_ts,)).fetchall()

    articles = []
    for row in rows:
        (id_, title, link, summary, content, source, region,
         published_ts, published_is_estimated,
         original_title, original_summary, original_content,
         video_id, thumbnail, highlights_json, highlights_en_json, has_ai_summary, source_type,
         human_feedback, is_trained, heuristic_algo,
         reading_paragraphs_json, listening_lines_json) = row
         
        published_dt = datetime.fromtimestamp(published_ts, tz=timezone.utc)
        
        highlights = []
        if highlights_json:
            try:
                highlights = json.loads(highlights_json)
            except Exception:
                pass

        highlights_en = []
        if highlights_en_json:
            try:
                highlights_en = json.loads(highlights_en_json)
            except Exception:
                pass

        src_info = source_map.get(source, {})
        title_only = src_info.get("title_only", False)
        color = src_info.get("color", "")
        custom_icon = src_info.get("custom_icon", "")
        glow_intensity = src_info.get("glow_intensity", 0.5)
        glow_fill = src_info.get("glow_fill", False)
        is_english_learning = src_info.get("is_english_learning", False)
        
        reading_paragraphs = []
        if reading_paragraphs_json:
            try: reading_paragraphs = json.loads(reading_paragraphs_json)
            except Exception: pass
            
        listening_lines = []
        if listening_lines_json:
            try: listening_lines = json.loads(listening_lines_json)
            except Exception: pass

        articles.append({
            "id": id_,
            "title": title,
            "link": link,
            "summary": summary,
            "content": content,
            "source": source,
            "region": region,
            "published": published_dt.isoformat(),
            "published_ts": published_ts,
            "published_is_estimated": bool(published_is_estimated),
            "original_title": original_title,
            "original_summary": original_summary,
            "original_content": original_content,
            "video_id": video_id,
            "thumbnail": thumbnail,
            "highlights": highlights,
            "highlights_en": highlights_en,
            "has_ai_summary": bool(has_ai_summary),
            "type": source_type or "rss",
            "title_only": title_only,
            "color": color,
            "custom_icon": custom_icon,
            "glow_intensity": glow_intensity,
            "glow_fill": glow_fill,
            "is_english_learning": is_english_learning,
            "reading_paragraphs": reading_paragraphs,
            "listening_lines": listening_lines,
            "human_feedback": human_feedback or 0,
            "is_trained": bool(is_trained),
            "heuristic_algo": heuristic_algo or "TextRank"
        })

    # Thực hiện Topic Clustering bằng thuật toán Jaccard
    trending = group_articles_into_topics(articles)

    # Thực hiện kiểm chứng chéo và gán chỉ số chuẩn xác chất lượng cao
    if PRECISION_ENGINE:
        try:
            articles = PRECISION_ENGINE.verify_articles_corpus(articles)
        except Exception as ex:
            print(f"  [Precision Engine Corpus] Cảnh báo: {ex}")

    scraped_count = sum(1 for item in articles if item.get("content"))
    estimated_count = sum(1 for item in articles if item["published_is_estimated"])

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(articles),
        "scraped_full": scraped_count,
        "estimated_dates": estimated_count,
        "items": articles,
        "trending": trending
    }

    output_dir = os.path.dirname(OUTPUT_PATH)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)

    # Xuất bản file JavaScript tĩnh để chống chặn CORS khi mở file trực tiếp
    news_js_path = os.path.join(output_dir, "news.js")
    with open(news_js_path, "w", encoding="utf-8") as f:
        f.write(f"window.__TECH_NEWS_DATA__ = {json.dumps(output, ensure_ascii=False)};\n")

    return len(articles), scraped_count, estimated_count, len(trending)


def prune_old_articles(conn, keep_days=90):
    # Xóa các bài viết cũ hơn keep_days ngày để giữ DB gọn và chống trùng lặp tin cũ bị đẩy lại lên feed
    now_ts_utc = int(datetime.now(timezone.utc).timestamp())
    cutoff_ts = now_ts_utc - (max(1, int(keep_days)) * 86400)
    conn.execute("UPDATE articles SET published_ts = ? WHERE published_ts > ?", (now_ts_utc, now_ts_utc))
    total_deleted = 0

    cur = conn.execute("DELETE FROM articles WHERE published_ts < ?", (cutoff_ts,))
    total_deleted += max(0, cur.rowcount or 0)
    
    youtube_cutoff_ts = now_ts_utc - (5 * 86400)
    cur = conn.execute("DELETE FROM articles WHERE type = 'youtube' AND published_ts < ?", (youtube_cutoff_ts,))
    total_deleted += max(0, cur.rowcount or 0)
    
    # Xóa các bài viết thuộc nguồn đã bị xóa khỏi sources.json
    try:
        with open(SOURCES_PATH, 'r', encoding='utf-8') as f:
            sources = json.load(f)
        valid_source_names = [s.get('name') for s in sources if s.get('name')]
        if valid_source_names:
            placeholders = ','.join(['?'] * len(valid_source_names))
            cur = conn.execute(f"DELETE FROM articles WHERE source NOT IN ({placeholders})", valid_source_names)
            total_deleted += max(0, cur.rowcount or 0)
    except Exception as e:
        print(f"Lỗi khi xóa bài từ nguồn đã xóa: {e}")
        
    conn.commit()
    return total_deleted


def json_cookie_to_netscape(raw: str) -> str:
    """Chuyển đổi cookie JSON (định dạng Cookie Editor / browser extension) sang Netscape tab-separated (yt-dlp chuẩn)."""
    import json as _json, math
    raw = raw.strip()
    # Hỗ trợ cả {"url":..., "cookies":[...]} lẫn [...] thuần
    parsed = _json.loads(raw)
    if isinstance(parsed, dict):
        cookies = parsed.get("cookies", [])
    elif isinstance(parsed, list):
        cookies = parsed
    else:
        return raw  # không nhận dạng được, trả về nguyên bản

    lines = ["# Netscape HTTP Cookie File", "# Generated by tech-news-daily cookie converter"]
    for c in cookies:
        domain     = c.get("domain", "")
        include_subdomains = "TRUE" if domain.startswith(".") else "FALSE"
        path       = c.get("path", "/")
        secure     = "TRUE" if c.get("secure", False) else "FALSE"
        exp        = c.get("expirationDate", 0)
        exp_int    = str(int(math.floor(exp))) if exp else "0"
        name       = c.get("name", "")
        value      = c.get("value", "")
        lines.append(f"{domain}\t{include_subdomains}\t{path}\t{secure}\t{exp_int}\t{name}\t{value}")
    return "\n".join(lines)


def resolve_youtube_cookie() -> str:
    """Đọc YOUTUBE_COOKIE từ env, tự động detect JSON và convert sang Netscape nếu cần."""
    raw = os.environ.get('YOUTUBE_COOKIE', '').strip()
    if not raw:
        return ''
    if raw.startswith('{') or raw.startswith('['):
        try:
            converted = json_cookie_to_netscape(raw)
            print("  [Cookie] ✅ Đã tự động chuyển đổi cookie từ JSON → Netscape format.")
            return converted
        except Exception as e:
            print(f"  [Cookie] ⚠️ Không thể parse JSON cookie: {e}")
            return ''
    return raw


def check_youtube_cookie():
    import time
    cookie = resolve_youtube_cookie()
    if not cookie:
        print("  [Cookie Check] Biến môi trường YOUTUBE_COOKIE không tồn tại hoặc rỗng.")
        return
        
    try:
        current_time = time.time()
        lines = cookie.strip().split('\n')
        expired_count = 0
        valid_count = 0
        
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split('\t')
            if len(parts) >= 7:
                try:
                    exp_time = int(parts[4])
                    if exp_time == 0 or exp_time > current_time:
                        valid_count += 1
                    else:
                        expired_count += 1
                except ValueError:
                    pass
                    
        if valid_count == 0 and expired_count > 0:
            print("  [Cookie Check] ⚠️ CẢNH BÁO: TẤT CẢ COOKIE YOUTUBE ĐÃ HẾT HẠN! Hãy cập nhật lại GitHub Secret YOUTUBE_COOKIE.")
        elif valid_count > 0:
            print(f"  [Cookie Check] ✅ YOUTUBE_COOKIE hợp lệ — {valid_count} cookie còn hạn, {expired_count} đã hết hạn.")
        else:
            print("  [Cookie Check] ⚠️ Không tìm thấy dòng cookie hợp lệ trong Secret. Kiểm tra lại định dạng.")
    except Exception as e:
        print(f"  [Cookie Check] Lỗi khi kiểm tra cookie: {e}")


def main():
    check_youtube_cookie()
    print("Bắt đầu lấy tin tức (Chế độ tự động/thủ công)...")
    
    import sys

    print("[INFO] Hệ thống đang chạy 100% bằng Máy học cục bộ (Neural Engine & Heuristics) để tiết kiệm token.")
    if not HAS_TRANSLATOR:
        print("[WARN] Chưa cài đặt deep-translator. Việc dịch tin tức quốc tế sẽ bị bỏ qua.")

    sources = load_sources()
    source_meta_map = {s["name"]: s for s in sources}
    
    youtube_only = '--youtube-only' in sys.argv
    no_youtube = '--no-youtube' in sys.argv
    
    if youtube_only:
        sources = [s for s in sources if s.get('type') == 'youtube']
        print(f"[MODE] Chế độ Local: Chỉ lấy {len(sources)} nguồn YouTube.")
    elif no_youtube:
        sources = [s for s in sources if s.get('type') != 'youtube']
        print(f"[MODE] Chế độ GitHub Actions: Bỏ qua YouTube, chỉ lấy {len(sources)} nguồn (RSS/HTML).")
    conn = init_db()

    # Chạy di cư dịch bài viết cũ
    if HAS_TRANSLATOR:
        migrate_translate_existing_articles(conn)

    all_items = []
    seen_ids = set()

    # Bước 1: Fetch các tin tức mới từ RSS và YouTube bằng ĐA LUỒNG (Multithreading giới hạn)
    print(f"\n[1/3] Đang fetch đa luồng ({MAX_FETCH_WORKERS} workers) từ {len(sources)} nguồn...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_FETCH_WORKERS) as executor:
        future_to_source = {executor.submit(fetch_source, source): source for source in sources}
        for future in concurrent.futures.as_completed(future_to_source):
            source = future_to_source[future]
            try:
                items = future.result()
                for item in items:
                    if item["id"] not in seen_ids:
                        seen_ids.add(item["id"])
                        all_items.append(item)
                print(f"  ✅ [OK] {source['name']} ({source['type']}): {len(items)} bài")
            except Exception as exc:
                print(f"  ❌ [LỖI] {source['name']}: {exc}")

    # Lưu tạm bài viết thô vào DB (trùng lặp sẽ bị bỏ qua)
    new_count = upsert_articles(conn, all_items)
    print(f"\nĐã ghi {new_count} bài viết MỚI vào database.")

    # Bước 2: Chỉ lọc ra các bài viết thực sự mới của các nguồn đang hoạt động chưa được cào/tóm tắt
    active_source_names = [s["name"] for s in sources]
    placeholders = ",".join("?" for _ in active_source_names)
    cutoff_ts = (datetime.now(timezone.utc) - timedelta(days=EXPORT_WINDOW_DAYS)).timestamp()
    query_params = active_source_names + [cutoff_ts, cutoff_ts]

    rows_needing_process = conn.execute(f"""
        SELECT id, title, link, summary, source, region, published_ts, published_is_estimated,
               original_title, original_summary, video_id, thumbnail, type
        FROM articles
        WHERE source IN ({placeholders}) AND (
            (content IS NULL AND type != 'youtube' AND published_ts >= ?)
            OR (has_ai_summary = 0 AND published_ts >= ?)
        )
        ORDER BY published_ts DESC, first_seen_ts DESC
        LIMIT {MAX_ARTICLES_TO_PROCESS_PER_RUN}
    """, query_params).fetchall()

    scraped_items = []
    if rows_needing_process:
        print(f"\nBắt đầu scrape nội dung & tóm tắt cho {len(rows_needing_process)} bài viết...")
        targets = []
        for r in rows_needing_process:
            src_meta = source_meta_map.get(r[4], {})
            targets.append({
                "id": r[0], "title": r[1], "link": r[2], "summary": r[3] or "", "content": None,
                "source": r[4], "region": r[5], "published_ts": r[6], "published_is_estimated": bool(r[7]),
                "original_title": r[8], "original_summary": r[9], "original_content": None,
                "video_id": r[10], "thumbnail": r[11], "highlights": None, "highlights_en": None,
                "has_ai_summary": 0, "type": r[12],
                "title_only": src_meta.get("title_only", False),
                "color": src_meta.get("color", ""),
                "custom_icon": src_meta.get("custom_icon", ""),
            })

        # Chạy cào dữ liệu song song với giới hạn thời gian cứng (tránh treo vô hạn ở 40/45)
        scrape_executor = concurrent.futures.ThreadPoolExecutor(max_workers=MAX_SCRAPE_WORKERS)
        futures = {scrape_executor.submit(scrape_and_process_item, item): item for item in targets}
        try:
            for i, future in enumerate(concurrent.futures.as_completed(futures, timeout=180), 1):
                try:
                    scraped_items.append(future.result(timeout=5))
                except Exception as _f_err:
                    raw_it = futures[future]
                    print(f"  [Scrape Skip] Lỗi/timeout bài: {raw_it.get('link', '')} ({_f_err})")
                    scraped_items.append(raw_it)
                if i % 10 == 0 or i == len(targets):
                    print(f"  đã scrape dữ liệu {i}/{len(targets)}")
        except concurrent.futures.TimeoutError:
            pending_items = [it for fut, it in futures.items() if not fut.done()]
            print(f"  ⚠️ [Scrape Timeout] Đạt giới hạn 180s — giữ {len(scraped_items)}/{len(targets)} bài đã xong, bỏ qua scrape {len(pending_items)} bài bị treo.")
            for raw_it in pending_items:
                scraped_items.append(raw_it)
        finally:
            scrape_executor.shutdown(wait=False, cancel_futures=True)

        # Phân luồng tách biệt:
        #   - Bài Tiếng Việt (VI) -> đi THẲNG vào Summary Pool (không chờ dịch)
        #   - Bài Tiếng Anh (EN)  -> đi qua Translation Pool riêng -> dịch xong chuyển ngay sang Summary Pool
        def _translate_en_item(item):
            if not HAS_TRANSLATOR:
                return item
            # Chỉ dịch nếu chưa được dịch trước đó (tránh dịch lặp gây xung đột & 429)
            orig_title = item.get("original_title") or ""
            if item.get("title") and orig_title and item["title"].strip() == orig_title.strip():
                item["title"] = translate_text(orig_title, target_lang="vi")
            orig_sum = item.get("original_summary") or ""
            if orig_sum and item.get("summary", "").strip() == orig_sum.strip():
                item["summary"] = translate_text(orig_sum[:1200], target_lang="vi")
            orig_content = item.get("original_content") or ""
            if orig_content and (not item.get("content") or item.get("content") == orig_content):
                item["content"] = translate_content(orig_content, target_lang="vi")
            return item

        def _summarize_routed_item(item):
            success_ai = False
            is_recent_enough = True
            if item.get("published_ts"):
                age_days = (datetime.now(timezone.utc).timestamp() - item["published_ts"]) / 86400
                is_recent_enough = age_days <= 1.5

            # Chạy Gemini API (nếu được bật)
            if ENABLE_GEMINI_API and item.get("content") and is_recent_enough:
                print(f"  [Gemini API] Đang tóm tắt: {item['title'][:40]}")
                is_intl = item.get("detected_lang", "en" if item.get("region") != "vn" else "vi") != "vi"
                ai_result = gemini_api_summarize(item["content"], is_international=is_intl)

                if ai_result:
                    if isinstance(ai_result, dict):
                        orig_sum = item.get("original_summary", "")
                        en_text = ai_result.get("en", "")
                        vi_text = ai_result.get("vi", "")

                        if "<b>CVSS:</b>" in orig_sum or "CVE-" in orig_sum:
                            item["original_summary"] = orig_sum + "<br><br>" + en_text
                            item["summary"] = orig_sum + "<br><br>" + vi_text
                        else:
                            item["original_summary"] = en_text
                            item["summary"] = vi_text

                        item["highlights"] = json.dumps([], ensure_ascii=False)
                        item["highlights_en"] = json.dumps([], ensure_ascii=False)
                        item["has_ai_summary"] = 1
                        success_ai = True
                    elif isinstance(ai_result, str):
                        item["summary"] = ai_result
                        item["highlights"] = json.dumps([], ensure_ascii=False)
                        item["has_ai_summary"] = 1
                        success_ai = True
                else:
                    print(f"  [Gemini API Fail/Skip] Fallback heuristics cho {item['title'][:40]}")

            # Fallback heuristics local ML
            if not success_ai and not item.get("is_cve"):
                algo = get_best_heuristic_algo()
                item["heuristic_algo"] = algo
                sum_text, hi_list = summarize_with_ml(
                    item["title"], item.get("content"), item.get("summary"), lang="vietnamese", algo=algo
                )
                item["summary"] = sum_text
                item["highlights"] = json.dumps(hi_list, ensure_ascii=False)
                item["has_ai_summary"] = 0
                lane_label = "VI" if item.get("detected_lang") == "vi" else "EN→VI"
                print(f"  [Auto ML | {lane_label}] Tóm tắt ({algo}): {item['title'][:55]}...")
            elif success_ai:
                print(f"  [Gemini AI] Tóm tắt thành công: {item['title'][:55]}...")

            # Heuristics giữ bản tiếng Anh cho bài EN (nếu chưa có AI xử lý)
            if item.get("region") != "vn":
                if (not success_ai or not item.get("original_summary")) and not item.get("is_cve"):
                    algo = get_best_heuristic_algo()
                    item["heuristic_algo"] = algo
                    _orig_sum, orig_hi = summarize_with_ml(
                        item.get("original_title") or item["title"],
                        item.get("original_content"),
                        item.get("original_summary"),
                        lang="english",
                        algo=algo,
                    )
                    item["highlights_en"] = json.dumps(orig_hi, ensure_ascii=False)
            else:
                item["highlights_en"] = "[]"

            return item

        try:
            from pipeline_router import route_and_process_articles
            scraped_items, _route_stats = route_and_process_articles(
                scraped_items,
                translate_fn=_translate_en_item,
                summarize_fn=_summarize_routed_item,
                max_translate_workers=MAX_TRANSLATE_WORKERS,
                max_summarize_workers=MAX_SUMMARIZE_WORKERS,
            )
        except Exception as _router_err:
            print(f"  [Router] Fallback tuần tự do lỗi import/chạy: {_router_err}")
            for i, it in enumerate(scraped_items):
                if it.get("skip_ml_summary") or it.get("title_only") or it.get("is_cve"):
                    continue
                scraped_items[i] = _summarize_routed_item(it)

        # Cập nhật kết quả vào DB
        for result in scraped_items:
            conn.execute("""
                UPDATE articles 
                SET content = ?, original_content = ?, summary = ?, original_summary = ?, highlights = ?, highlights_en = ?, has_ai_summary = ?, heuristic_algo = ?, reading_paragraphs = ?, listening_lines = ?
                WHERE id = ?
            """, (
                result.get("content"), result.get("original_content"), result.get("summary"), result.get("original_summary"),
                result.get("highlights"), result.get("highlights_en"), result.get("has_ai_summary"), result.get("heuristic_algo"), result.get("reading_paragraphs", "[]"), result.get("listening_lines", "[]"), result.get("id")
            ))
        conn.commit()

    # Bước 3: Xuất dữ liệu bản tin hoàn chỉnh ra JSON (chỉ bao gồm các nguồn đang hoạt động)
    total, scraped, estimated, topics = export_recent_to_json(conn, load_sources())

    # Dọn dẹp dữ liệu quá cũ để tối ưu DB
    pruned = prune_old_articles(conn, keep_days=90)
    print(f"Đã xóa {pruned} bài viết quá cũ khỏi database.")
    conn.close()

    # Ghi file thống kê để hiển thị lên Dashboard
    stats_data = {
        "last_updated": datetime.now(timezone.utc).isoformat(),
        "total_scraped_this_run": len(scraped_items),
        "ml_used_this_run": len([i for i in scraped_items if i.get("has_ai_summary")]),
        "model_name": AI_MODEL_NAME,
        "daily_history": []
    }
    
    os.makedirs("data", exist_ok=True)
    if os.path.exists("data/stats.json"):
        try:
            with open("data/stats.json", "r", encoding="utf-8") as f:
                old_stats = json.load(f)
                stats_data["daily_history"] = old_stats.get("daily_history", [])
        except Exception:
            pass
            
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    today_found = False
    for day_stat in stats_data["daily_history"]:
        if day_stat.get("date") == today_str:
            day_stat["total_scraped"] = day_stat.get("total_scraped", 0) + stats_data["total_scraped_this_run"]
            day_stat["ml_used"] = day_stat.get("ml_used", 0) + stats_data["ml_used_this_run"]
            today_found = True
            break
            
    if not today_found:
        stats_data["daily_history"].append({
            "date": today_str,
            "total_scraped": stats_data["total_scraped_this_run"],
            "ml_used": stats_data["ml_used_this_run"]
        })
        
    # Giữ lại lịch sử 30 ngày gần nhất
    stats_data["daily_history"] = stats_data["daily_history"][-30:]

    with open("data/stats.json", "w", encoding="utf-8") as f:
        json.dump(stats_data, f, ensure_ascii=False, indent=2)
    print("Đã lưu báo cáo thống kê vào data/stats.json.")

    print(f"\nHoàn tất xuất dữ liệu -> {OUTPUT_PATH}:")
    print(f"  - {total} bài viết tổng cộng")
    print(f"  - {scraped} bài viết cào được nội dung đầy đủ và tóm tắt")
    print(f"  - {estimated} bài phải ước lượng ngày đăng do nguồn thiếu pubDate")

    try:
        with open(OUTPUT_PATH, 'r', encoding='utf-8') as f:
            news_data = json.load(f)
            items = news_data.get('items', [])
            yt_items = [i for i in items if i.get('type') == 'youtube']
            if yt_items:
                yt_with_transcript = [i for i in yt_items if i.get('listening_lines') and len(i['listening_lines']) > 0]
                yt_fallback = [i for i in yt_items if not i.get('listening_lines')]
                print(f"  - YouTube: {len(yt_items)} video tổng cộng")
                print(f"    + {len(yt_with_transcript)} video lấy được phụ đề (transcript)")
                print(f"    + {len(yt_fallback)} video phải dùng mô tả thay thế (fallback)")
    except Exception as e:
        pass

    # Tự động kích hoạt huấn luyện mô hình khi tích lũy đủ 50 phản hồi người dùng
    try:
        from smart_summarizer import load_feedback
        fb = load_feedback()
        total_votes = 0
        if isinstance(fb, dict):
            for algo, data in fb.items():
                if isinstance(data, dict):
                    up = data.get("up") or 0
                    down = data.get("down") or 0
                    reasons = data.get("reasons") or {}
                    total_votes += (up + down + len(reasons))
        
        print(f"\n🧠 [AutoTrain Check] Tổng lượt đánh giá tích lũy: {total_votes}/50")
        if total_votes >= 50:
            print("🚀 [AutoTrain Trigger] Đã đạt ngưỡng 50 đánh giá! Tự động chạy train_adaptive_engine.py --mode adapt...")
            import subprocess
            subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "train_adaptive_engine.py"), "--mode", "adapt"], check=False)
    except Exception as e:
        print(f"⚠️ [AutoTrain Check] Không thể kiểm tra threshold: {e}")


if __name__ == "__main__":
    main()
