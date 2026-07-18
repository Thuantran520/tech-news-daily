#!/usr/bin/env python3
"""
Fetch tin tức công nghệ từ nhiều nguồn RSS và YouTube (quốc tế + Việt Nam),
scrape nội dung đầy đủ, tóm tắt thông minh (AI hoặc heuristics), dịch thuật,
gộp nhóm tin tức cùng chủ đề (clustering), lưu vào SQLite và xuất ra data/news.json.
"""

import json
import html
import os
import re
import time
import random
import sqlite3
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

# Thử import deep-translator để dịch tin quốc tế khi không dùng AI
try:
    from deep_translator import GoogleTranslator
    HAS_TRANSLATOR = True
except ImportError:
    HAS_TRANSLATOR = False

SOURCES_PATH = "sources.json"
DB_PATH = "data/news.db"
OUTPUT_PATH = "data/news.json"

MAX_ITEMS_PER_SOURCE = 12          # số bài lấy từ mỗi nguồn RSS mỗi lần fetch
MAX_SCRAPE_WORKERS = 8             # số luồng scrape song song
EXPORT_WINDOW_DAYS = 3             # xuất ra JSON các bài trong N ngày gần nhất (đọc "hot trong ngày")

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

# Cấu hình User-Agent giống Chrome để tăng tỷ lệ scrape thành công
SCRAPE_CONFIG = use_config()
SCRAPE_CONFIG.set(
    "DEFAULT",
    "USER_AGENTS",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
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
            type TEXT DEFAULT 'rss'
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
        ("type", "TEXT DEFAULT 'rss'")
    ]
    for col_name, col_type in new_cols:
        try:
            conn.execute(f"ALTER TABLE articles ADD COLUMN {col_name} {col_type}")
        except sqlite3.OperationalError:
            pass  # Cột đã tồn tại

    conn.execute("CREATE INDEX IF NOT EXISTS idx_published_ts ON articles(published_ts)")
    conn.commit()
    return conn


def parse_entry_time(entry):
    """Lấy thời gian đăng bài từ RSS."""
    for field in ("published", "updated"):
        raw = entry.get(field)
        if raw:
            try:
                dt = parsedate_to_datetime(raw)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc), False
            except Exception:
                pass
    for field in ("published_parsed", "updated_parsed"):
        raw = entry.get(field)
        if raw:
            try:
                return datetime.fromtimestamp(time.mktime(raw), tz=timezone.utc), False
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


def translate_text(text, target_lang="vi"):
    """Dịch văn bản bằng Google Translate thông qua deep-translator."""
    if not text or not HAS_TRANSLATOR:
        return text
    try:
        translator = GoogleTranslator(source='auto', target=target_lang)
        return translator.translate(text)
    except Exception as e:
        print(f"  [Dịch lỗi] {e}")
        return text


def translate_content(xml_text, target_lang="vi"):
    """Dịch nội dung XML (scraped từ trafilatura) sang Tiếng Việt bằng deep-translator."""
    if not xml_text or not xml_text.strip() or not HAS_TRANSLATOR:
        return xml_text
    try:
        xml_to_parse = xml_text.strip()
        root = ET.fromstring(xml_to_parse)
        translator = GoogleTranslator(source='auto', target=target_lang)
        
        def recursive_translate(element):
            if element.text and element.text.strip():
                text = element.text.strip()
                if len(text) > 2 and any(c.isalpha() for c in text):
                    try:
                        translated = translator.translate(text)
                        if translated:
                            element.text = translated
                    except Exception as ex:
                        pass
            
            if element.tail and element.tail.strip():
                tail = element.tail.strip()
                if len(tail) > 2 and any(c.isalpha() for c in tail):
                    try:
                        translated = translator.translate(tail)
                        if translated:
                            element.tail = translated
                    except Exception as ex:
                        pass
            
            for child in element:
                recursive_translate(child)
                
        recursive_translate(root)
        return ET.tostring(root, encoding="utf-8").decode("utf-8")
    except Exception as e:
        print(f"  [Dịch XML lỗi]: {e}")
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
            import requests
            from bs4 import BeautifulSoup
            
            # 1. Thử parse RSS trước
            parsed = feedparser.parse(url)
            if parsed.entries or source_type == "rss":
                feed = parsed
            else:
                # 2. Không có RSS, cào HTML
                print(f"  [Auto] Đang quét giao diện để tìm link: {url}")
                headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
                resp = requests.get(url, headers=headers, timeout=15)
                soup = BeautifulSoup(resp.text, "html.parser")
                
                # Tìm thẻ rss
                rss_link = soup.find("link", type="application/rss+xml")
                if rss_link and rss_link.get("href"):
                    href = rss_link["href"]
                    if href.startswith("/"):
                        parsed_url = urllib.parse.urlparse(url)
                        href = f"{parsed_url.scheme}://{parsed_url.netloc}{href}"
                    feed = feedparser.parse(href)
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
                import requests
                headers = {"User-Agent": "Mozilla/5.0"}
                resp = requests.get(url, headers=headers, timeout=15)
                m = re.search(r'canonical" href="https://www\.youtube\.com/channel/([^"]+)"', resp.text)
                if not m:
                    m = re.search(r'channelId":"([^"]+)"', resp.text)
                if not m:
                    m = re.search(r'<meta itemprop="channelId" content="([^"]+)">', resp.text)
                if m:
                    channel_id = m.group(1)
                    rss_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
            feed = feedparser.parse(rss_url)
        else:
            feed = feedparser.parse(url)
    except Exception as e:
        print(f"[LỖI] Không fetch được {source['name']}: {e}")
        return items

    # Đảm bảo lưu đúng type
    source["type"] = source_type

    for entry in feed.entries[:MAX_ITEMS_PER_SOURCE]:
        title = html.unescape(entry.get("title", "").strip())
        link = entry.get("link", "").strip()
        if not title or not link:
            continue

        published_dt, is_estimated = parse_entry_time(entry)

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
            print(f"  [Dịch tiêu đề] {title[:40]}...")
            title = translate_text(title)
            # Chỉ dịch summary nếu không dùng Gemini (Gemini sẽ dịch lại sau)
            if not GEMINI_API_KEY and summary and len(summary) < 500:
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
            "title_only": source.get("title_only", False),
            "color": source.get("color", ""),
            "custom_icon": source.get("custom_icon", "")
        })
    return items


def clean_content_text(html_content):
    """Lọc text sạch từ HTML bài viết để làm tóm tắt."""
    if not html_content:
        return ""
    text = re.sub(r"<script.*?>.*?</script>", "", html_content, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<style.*?>.*?</style>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()

GEMINI_QUOTA_EXHAUSTED = False

def safe_gemini_call(api_func, *args, max_retries=6, base_delay=4, **kwargs):
    """Hàm bọc gọi API Gemini an toàn với Exponential Backoff + Jitter."""
    global GEMINI_QUOTA_EXHAUSTED
    if GEMINI_QUOTA_EXHAUSTED:
        raise Exception("Gemini Quota đã hết.")

    delay = base_delay
    for attempt in range(max_retries):
        try:
            return api_func(*args, **kwargs)
        except urllib.error.HTTPError as e:
            error_body = ""
            try:
                error_body = e.read().decode("utf-8").lower()
            except:
                pass
            error_msg = str(e).lower() + " " + error_body
            if "429" in error_msg or "exhausted" in error_msg:
                if "quota" in error_msg:
                    print("  [Gemini 429] Phát hiện hết Quota (ResourceExhausted). Dừng sử dụng Gemini.")
                    GEMINI_QUOTA_EXHAUSTED = True
                    raise Exception("Gemini Quota Exhausted")

                jitter = random.uniform(0.5, 1.5)
                sleep_time = delay * jitter
                print(f"  [Gemini 429] Đụng trần API. Thử lại lần {attempt + 1}/{max_retries} sau {sleep_time:.2f}s...")
                time.sleep(sleep_time)
                delay *= 2
            elif "50" in str(e.code): # 500, 503, 504
                print(f"  [Gemini {e.code}] Lỗi server. Thử lại lần {attempt + 1}/{max_retries} sau 5s...")
                time.sleep(5)
            else:
                raise e
        except Exception as e:
            error_msg = str(e).lower()
            if "json" in error_msg:
                print(f"  [Gemini Lỗi JSON] Thử lại lần {attempt + 1}/{max_retries} sau 5s...")
                time.sleep(5)
            else:
                raise e
    
    # Nếu hết vòng lặp mà vẫn không thành công -> API đang bị block / rate limit nặng
    print("  [Gemini] Thất bại hoàn toàn sau nhiều lần thử. Khả năng cao do Rate Limit / Bot Protection.")
    GEMINI_QUOTA_EXHAUSTED = True
    raise Exception(f"[Lỗi nặng] Thất bại hoàn toàn sau {max_retries} lần thử lại do nghẽn API.")

def batch_summarize_with_gemini(items, api_key):
    """Sử dụng Gemini API để tóm tắt BATCH nhiều bài báo cùng lúc."""
    if not api_key or not items:
        return

    # Load sources config to inspect properties like title_only
    try:
        with open("sources.json", "r", encoding="utf-8") as f:
            sources = json.load(f)
    except Exception:
        sources = []

    source_map = {s["name"]: s for s in sources}

    # Lọc bài viết hợp lệ cần tóm tắt (Bỏ qua tin MXH hoặc nguồn Chỉ xem tựa đề/Direct)
    valid_items = []
    for i in items:
        if i.get("title_only"):
            continue
            
        src_name = i.get("source")
        src_info = source_map.get(src_name, {})
        if src_info.get("title_only"):
            continue
            
        # Kiểm tra mạng xã hội dựa trên link
        link = i.get("link", "")
        is_mxh = False
        try:
            domain = urllib.parse.urlparse(link).netloc.lower()
            if any(d in domain for d in ['facebook.com', 'twitter.com', 'x.com', 'reddit.com', 't.me', 'tiktok.com', 'instagram.com']):
                is_mxh = True
        except Exception:
            pass
            
        if is_mxh:
            continue
            
        valid_items.append(i)

    if not valid_items:
        return

    # Tăng số lượng bài mỗi lô lên 15 để giảm số lần gọi API (tiết kiệm Request/Phút)
    batch_size = 15
    queue = deque()
    
    for i in range(0, len(valid_items), batch_size):
        queue.append(valid_items[i:i+batch_size])
        
    batch_index = 0
    while queue:
        batch_index += 1
        current_batch = queue.popleft()
        
        prompt = (
            "Bạn là chuyên gia tóm tắt và dịch thuật tin công nghệ. Hãy phân tích các bài viết dưới đây "
            "và trích xuất tóm tắt cốt lõi cùng các ý chính (highlights) bằng CẢ TIẾNG VIỆT VÀ TIẾNG ANH (tối đa 4 ý chính/ngôn ngữ).\n"
            "Các ý chính phải bao quát toàn bộ bài viết (bối cảnh, diễn biến, số liệu, kết luận), viết cực kỳ ngắn gọn, cô đọng, dưới 25 từ mỗi câu để tiết kiệm tối đa token đầu ra.\n"
            "Yêu cầu dịch nghĩa chuẩn xác thuật ngữ, tóm tắt súc tích, bám sát số liệu thực tế.\n\n"
        )
        for idx, item in enumerate(current_batch):
             # Sử dụng nội dung gốc (tiếng Anh nếu có) để AI tóm tắt chuẩn xác nhất
             text_content = item.get("original_content") or item.get("content") or item.get("summary") or ""
             clean_text = clean_content_text(text_content)[:6000]
             prompt += f"--- Bài {idx} ---\nTiêu đề gốc: {item.get('original_title') or item['title']}\nNội dung: {clean_text}\n\n"
             
        prompt += """Trả về ĐÚNG định dạng JSON array sau (không dùng markdown block, chỉ JSON thuần). Mảng JSON phải chứa danh sách tóm tắt tương ứng theo đúng thứ tự bài báo.
[
  {
    "summary_vi": "Tóm tắt cốt lõi bằng tiếng Việt (1-2 câu).",
    "summary_en": "English core summary (1-2 sentences).",
    "highlights_vi": [
      "Ý chính tiếng Việt 1", "Ý chính tiếng Việt 2"
    ],
    "highlights_en": [
      "English highlight 1", "English highlight 2"
    ]
  }
]
Quy tắc: Không lặp lại tiêu đề. Highlights phải phản ánh đúng sự thật và số liệu chính xác của bài báo. Không sử dụng ký tự gạch đầu dòng (như - hoặc *) hay đánh số thứ tự trong mảng highlights.
"""
        data = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"}
        }
        
        def _call_api():
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                },
                method="POST"
            )
            with urllib.request.urlopen(req, timeout=180) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                text_response = res_data['candidates'][0]['content']['parts'][0]['text']
                
                clean_text = text_response.strip()
                if clean_text.startswith("```json"):
                    clean_text = clean_text[7:]
                elif clean_text.startswith("```"):
                    clean_text = clean_text[3:]
                if clean_text.endswith("```"):
                    clean_text = clean_text[:-3]
                clean_text = clean_text.strip()
                
                return json.loads(clean_text)

        try:
            print(f"  [Gemini AI] Đang tóm tắt lô {batch_index} ({len(current_batch)} bài)...")
            parsed = safe_gemini_call(_call_api)
            
            if isinstance(parsed, list):
                for j, result in enumerate(parsed):
                    if j < len(current_batch):
                        orig_sum = current_batch[j].get("summary", "")
                        
                        cvss_cve = re.search(r'(Severity:\s*[\d.]+\s*\|\s*[A-Z]+)', orig_sum, re.IGNORECASE)
                        cvss_cisa = re.search(r'(CVSS Vendor Equipment Vulnerabilities.*?v[234]\s+[\d.]+)', orig_sum, re.IGNORECASE) or re.search(r'(CVSS[^\d]+[\d.]+)', orig_sum, re.IGNORECASE)
                        
                        current_batch[j]["summary"] = result.get("summary_vi", orig_sum)
                        current_batch[j]["original_summary"] = result.get("summary_en", current_batch[j].get("original_summary", ""))
                        
                        if "cvefeed.io" in current_batch[j]["link"] and cvss_cve:
                            current_batch[j]["summary"] += f" <br> {cvss_cve.group(1)}"
                            current_batch[j]["original_summary"] += f" <br> {cvss_cve.group(1)}"
                        elif "cisa.gov" in current_batch[j]["link"] and cvss_cisa:
                            current_batch[j]["summary"] += f" <br> {cvss_cisa.group(1)}"
                            current_batch[j]["original_summary"] += f" <br> {cvss_cisa.group(1)}"
                            
                        current_batch[j]["highlights"] = json.dumps(result.get("highlights_vi", []), ensure_ascii=False)
                        current_batch[j]["highlights_en"] = json.dumps(result.get("highlights_en", []), ensure_ascii=False)
                        current_batch[j]["has_ai_summary"] = 1
            print(f"  [Gemini] Lô {batch_index} thành công.")
        except Exception as e:
            if GEMINI_QUOTA_EXHAUSTED:
                print(f"  [Ngừng tóm tắt AI] Bỏ qua lô {batch_index} vì đã hết Quota.")
                # Không đưa lại vào queue
            elif len(current_batch) > 1:
                print(f"  [Tách lô] Lô {batch_index} thất bại ({e}). Đang chia nhỏ thành 2 phần và đưa lại vào cuối hàng đợi...")
                mid = len(current_batch) // 2
                queue.append(current_batch[:mid])
                queue.append(current_batch[mid:])
            else:
                title = current_batch[0].get('title', 'Không rõ')
                print(f"  [Thất bại hoàn toàn] Bài viết '{title}' không thể tóm tắt do lỗi API/Nội dung. Bỏ qua bài.")

def summarize_with_ml(title, content, rss_summary, lang="english"):
    """Tóm tắt sử dụng máy học (thuật toán LSA của thư viện Sumy) làm phương án cuối cùng."""
    try:
        from sumy.parsers.plaintext import PlaintextParser
        from sumy.nlp.tokenizers import Tokenizer
        from sumy.summarizers.lsa import LsaSummarizer
        import nltk
        
        try:
            nltk.data.find('tokenizers/punkt')
        except LookupError:
            nltk.download('punkt', quiet=True)
            nltk.download('punkt_tab', quiet=True)
        
        clean_text = clean_content_text(content or "")
        if not clean_text or len(clean_text) < 150:
            return summarize_without_ai(title, content, rss_summary)

        parser = PlaintextParser.from_string(clean_text, Tokenizer(lang))
        summarizer = LsaSummarizer()
        
        # Tóm tắt khoảng 2 câu đầu làm summary
        summary_sentences = summarizer(parser.document, 2)
        summary = " ".join(str(s) for s in summary_sentences)
        
        # Lấy thêm 3 câu làm highlights
        from sumy.summarizers.lex_rank import LexRankSummarizer
        lex_summarizer = LexRankSummarizer()
        highlight_sentences = lex_summarizer(parser.document, 4)
        highlights = [str(s) for s in highlight_sentences if str(s) not in summary][:3]

        if not summary:
            return summarize_without_ai(title, content, rss_summary)

        return summary, highlights
    except ImportError:
        # Nếu chưa cài sumy, fallback về Heuristics
        return summarize_without_ai(title, content, rss_summary)
    except Exception as e:
        print(f"  [Sumy ML Error] {e}")
        return summarize_without_ai(title, content, rss_summary)

def summarize_without_ai(title, content, rss_summary):
    """Tự động tóm tắt tin tức bằng Heuristics (extractive summarization) không cần AI."""
    clean_text = clean_content_text(content or "")
    if not clean_text or len(clean_text) < 100:
        # Nếu không cào được nội dung bài viết đầy đủ, dùng chính RSS summary
        clean_summary = clean_html(rss_summary or "")
        # Tránh các chấm lửng cắt cụt do RSS feed tự cắt
        if clean_summary.endswith("…") or clean_summary.endswith("..."):
            # Lấy phần trước dấu chấm lửng
            clean_summary = re.sub(r"\s*(\.\.\.|…)\s*$", "", clean_summary)
            # Thêm dấu chấm nếu chưa có
            if clean_summary and clean_summary[-1] not in (".", "!", "?"):
                clean_summary += "."
        return clean_summary, []

    # Tách bài viết thành danh sách câu
    sentences = re.split(r"(?<=[.!?])\s+", clean_text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 15]

    if not sentences:
        return rss_summary, []

    # Tóm tắt: Lấy 1-2 câu đầu tiên của bài viết (thường là Sapo đầy đủ)
    summary = sentences[0]
    if len(summary) < 100 and len(sentences) > 1:
        summary += " " + sentences[1]

    # Heuristics lấy Highlights: chấm điểm các câu trong bài viết
    scored_sentences = []
    keywords = [
        "đầu tiên", "phát hiện", "công bố", "kết quả", "giá bán", "ra mắt", 
        "thị phần", "kỷ lục", "triệu", "tỷ", "đô la", "tăng", "giảm", "nâng cấp", 
        "hủy bỏ", "thông báo", "báo cáo", "nghiên cứu", "phát triển", "chính thức"
    ]
    
    for idx, s in enumerate(sentences):
        score = 0
        s_lower = s.lower()
        
        words = s.split()
        if len(words) < 8 or len(words) > 35:
            continue
            
        # Cộng điểm từ khóa
        for kw in keywords:
            if kw in s_lower:
                score += 2
                
        # Cộng điểm nếu có số liệu, phần trăm hoặc tiền tệ
        if re.search(r"\d+%|\d+\s*(triệu|tỷ|nghìn|đọc|đồng|usd|euro|cải thiện)", s_lower):
            score += 3
            
        # Cộng điểm trích dẫn
        if '"' in s or "“" in s or "”" in s:
            score += 1.5
            
        # Ưu tiên các câu ở đầu bài viết (nhưng bỏ qua câu 1 vì đã dùng làm tóm tắt)
        if 0 < idx < 6:
            score += 1.5
            
        scored_sentences.append((s, score))
        
    scored_sentences.sort(key=lambda x: x[1], reverse=True)
    
    highlights = []
    seen = set()
    for s, score in scored_sentences:
        if len(highlights) >= 3:
            break
        s_trim = s[:30].lower()
        if s_trim not in seen and s.lower() not in summary.lower():
            seen.add(s_trim)
            highlights.append(s)
            
    if not highlights:
        # Fallback lấy các câu tiếp theo làm highlights
        highlights = sentences[2:5]

    return summary, highlights


def get_youtube_transcript(url):
    """Trích xuất phụ đề từ video YouTube để AI tóm tắt thay vì cào HTML."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        import urllib.parse
        
        parsed = urllib.parse.urlparse(url)
        video_id = None
        if "youtu.be" in url:
            video_id = parsed.path[1:]
        elif "youtube.com" in url:
            qs = urllib.parse.parse_qs(parsed.query)
            if "v" in qs:
                video_id = qs["v"][0]
        
        if not video_id:
            return None
            
        # Lấy danh sách các loại phụ đề đang có của video này
        transcript_list = YouTubeTranscriptApi().list(video_id)
        try:
            transcript = transcript_list.find_transcript(['vi'])
        except Exception:
            # Fallback to English first (since AI is best at English), then any available
            try:
                transcript = transcript_list.find_transcript(['en'])
            except Exception:
                available = [t.language_code for t in transcript_list]
                transcript = transcript_list.find_transcript(available)
                
        import re
        raw_texts = []
        for t in transcript.fetch():
            # Thay thế dòng mới bằng khoảng trắng, xóa khoảng trắng thừa
            line = t.text.replace('\n', ' ').strip()
            # Bỏ qua các thẻ chú thích âm thanh rỗng như [Music], (applause)
            line = re.sub(r'^\[.*?\]$|^\(.*?\)$', '', line).strip()
            if line:
                raw_texts.append(line)
                
        text = " ".join(raw_texts)
        text = re.sub(r'\s+', ' ', text).strip()
        return text
    except Exception as e:
        err_msg = str(e)
        if "Subtitles are disabled" in err_msg:
            print(f"  [YouTube] Video không bật phụ đề: {url}")
        else:
            print(f"  [YouTube Transcript] Lỗi: {err_msg.split(chr(10))[0][:100]}")
        return None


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


def scrape_and_process_item(item):
    """Scrape nội dung đầy đủ và sinh Tóm tắt + Highlights."""
    # Bỏ qua cào nội dung chi tiết đối với link GitHub, GitLab để tránh cào README rác
    is_code_repo = any(domain in item["link"].lower() for domain in ("github.com", "gist.github.com", "gitlab.com"))
    if is_code_repo:
        sum_text, _ = summarize_without_ai(item["title"], None, item["summary"])
        item["summary"] = sum_text
        item["highlights"] = json.dumps([], ensure_ascii=False)
        item["highlights_en"] = json.dumps([], ensure_ascii=False)
        return item

    is_youtube = item.get("source_type") == "youtube" or "youtube.com" in item.get("link", "") or "youtu.be" in item.get("link", "")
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
        return item
        
    # Nâng cấp hiển thị riêng biệt chuyên sâu cho cvefeed.io
    if "cvefeed.io/vuln/detail/CVE-" in item.get("link", ""):
        print(f"  [CVEFeed] Đang bóc tách dữ liệu hiển thị riêng cho: {item['link']}")
        try:
            import requests
            from bs4 import BeautifulSoup
            req_headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept-Language": "vi,en-US;q=0.9,en;q=0.8"
            }
            resp = requests.get(item["link"], headers=req_headers, timeout=15)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, "html.parser")
                cve_desc = ""
                # Lấy Description
                for script in soup.find_all("script", type="application/ld+json"):
                    if script.string:
                        try:
                            ld_data = json.loads(script.string)
                            if ld_data.get("@type") == "TechArticle":
                                cve_desc = ld_data.get("articleBody", "")
                                break
                        except Exception:
                            pass
                            
                # Lấy CVSS
                cvss_score = ""
                cvss_btn = soup.find("button", class_="cvss-tab-btn")
                if cvss_btn and cvss_btn.has_attr("data-cvss-score"):
                    cvss_score = cvss_btn["data-cvss-score"]
                else:
                    cvss_h5 = soup.find(lambda tag: tag.name == "h5" and "CVSS Score:" in tag.text)
                    if cvss_h5:
                        cvss_score = cvss_h5.text.split(":")[-1].strip()
                        
                # Lấy Vector
                cvss_vector = ""
                vector_inp = soup.find("input", attrs={"value": re.compile(r"^CVSS:")})
                if vector_inp:
                    cvss_vector = vector_inp["value"]
                    
                # Xử lý màu sắc
                severity_html = ""
                if cvss_score:
                    try:
                        score_val = float(cvss_score)
                        if score_val >= 9.0:
                            sev_color, sev_text = "var(--accent-rose)", "NGHIÊM TRỌNG (CRITICAL)"
                        elif score_val >= 7.0:
                            sev_color, sev_text = "#ff6600", "CAO (HIGH)"
                        elif score_val >= 4.0:
                            sev_color, sev_text = "var(--accent-amber)", "TRUNG BÌNH (MEDIUM)"
                        else:
                            sev_color, sev_text = "var(--accent-emerald)", "THẤP (LOW)"
                            
                        severity_html = f"""
                        <div style="display:flex; gap: 16px; margin-bottom: 20px; align-items: center; flex-wrap: wrap;">
                          <div style="background: {sev_color}; color: #fff; padding: 12px 20px; border-radius: 8px; font-weight: bold; font-size: 24px; display: inline-flex; align-items: center; gap: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.2);">
                            {cvss_score} <span style="font-size: 14px; opacity: 0.9;">{sev_text}</span>
                          </div>
                          {f'<div style="font-family: monospace; font-size: 13px; color: var(--text-muted); background: rgba(0,0,0,0.2); border: 1px solid var(--border-strong); padding: 10px 16px; border-radius: 8px; word-break: break-all;">{cvss_vector}</div>' if cvss_vector else ''}
                        </div>
                        """
                    except ValueError:
                        pass
                
                # Nếu không có AI để dịch mà dùng translator thường
                if item["region"] == "intl" and not GEMINI_API_KEY and HAS_TRANSLATOR and cve_desc:
                    cve_desc_translated = translate_text(cve_desc)
                    if cve_desc_translated:
                        cve_desc = cve_desc_translated
                
                cve_desc_html = f"<div style='font-size: 15px; line-height: 1.7; color: var(--text-secondary);'>{cve_desc.replace(chr(10), '<br>')}</div>" if cve_desc else ""
                
                custom_html = f"""
                <div class="cve-custom-box" style="background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: 12px; padding: 24px; margin-top: 16px;">
                  <h3 style="color: var(--text-primary); margin-top: 0; margin-bottom: 20px; display: flex; align-items: center; gap: 8px; font-size: 18px;">
                    <i class="ph-fill ph-shield-warning" style="color: var(--accent-rose);"></i> BÁO CÁO LỖ HỔNG BẢO MẬT
                  </h3>
                  {severity_html}
                  {cve_desc_html}
                </div>
                """
                
                item["original_content"] = custom_html
                item["content"] = custom_html
                
                # Có thể gán luôn summary để tránh trafilatura chạy summary fallback.
                if not item["summary"] and cve_desc:
                    item["summary"] = cve_desc[:200] + "..."
                    
                return item
        except Exception as e:
            print(f"  [CVEFeed Error] {e}")

    has_youtube_transcript = False
    if is_youtube:
        print(f"  [YouTube] Đang trích xuất phụ đề: {item['title'][:40]}...")
        transcript = get_youtube_transcript(item["link"])
        if transcript and len(transcript.strip()) > 50:
            item["original_content"] = transcript.strip()
            item["content"] = transcript.strip()
            has_youtube_transcript = True
        else:
            print(f"  [YouTube] Không lấy được transcript phụ đề. Sẽ cào thông tin trang làm fallback...")

    downloaded = None
    try:
        if not has_youtube_transcript:
            downloaded = trafilatura.fetch_url(
                item["link"],
                config=SCRAPE_CONFIG,
            )
            # Nâng cấp: cơ chế fallback dùng urllib.request với trình duyệt thật
            if not downloaded:
                try:
                    import requests
                    req_headers = {
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                        "Accept-Language": "vi,en-US;q=0.7,en;q=0.3",
                        "Referer": "https://www.google.com/"
                    }
                    resp = requests.get(item["link"], headers=req_headers, timeout=12)
                    if resp.status_code == 200:
                        downloaded = resp.text
                except Exception:
                    pass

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
                extracted = trafilatura.extract(
                    downloaded,
                    include_comments=False,
                    include_tables=True,
                    favor_recall=True,
                    output_format="xml"
                )
                if extracted and len(extracted.strip()) > 100:
                    item["original_content"] = extracted.strip()
                    if item["region"] == "intl":
                        print(f"  [Dịch nội dung] Đang dịch sang Tiếng Việt: {item['title'][:40]}...")
                        item["content"] = translate_content(extracted.strip())
                    else:
                        item["content"] = extracted.strip()
            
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
                        article_body = soup.find("article") or soup.find("div", class_=re.compile(r"content|detail|article|body", re.I)) or soup
                        for img in article_body.find_all("img"):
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
    if not item["content"]:
        sum_text, _ = summarize_without_ai(item["title"], None, item["summary"])
        item["summary"] = sum_text
        item["highlights"] = json.dumps([], ensure_ascii=False)
        item["highlights_en"] = json.dumps([], ensure_ascii=False)

    return item


def upsert_articles(conn, items):
    """Ghi bài viết mới vào DB."""
    now_ts = datetime.now(timezone.utc).timestamp()
    new_count = 0
    for item in items:
        cur = conn.execute("SELECT 1 FROM articles WHERE id = ?", (item["id"],))
        if cur.fetchone() is not None:
            continue

        conn.execute("""
            INSERT INTO articles
                (id, title, link, summary, content, source, region,
                 published_ts, published_is_estimated, first_seen_ts,
                 original_title, original_summary, original_content,
                 video_id, thumbnail, highlights, has_ai_summary, type)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item["id"], item["title"], item["link"], item["summary"], item["content"],
            item["source"], item["region"],
            item["published_ts"], int(item["published_is_estimated"]), now_ts,
            item["original_title"], item["original_summary"], item["original_content"],
            item["video_id"], item["thumbnail"], item["highlights"],
            item["has_ai_summary"], item["type"]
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
        r'\bdoanh thu\b': 'tài chính', r'\blợi nhuận\b': 'tài chính', r'\bcổ phiếu\b': 'tài chính'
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


def group_articles_into_topics(articles, api_key=None):
    """Phân cụm các bài viết liên quan (Topic Clustering) cùng một sự kiện."""
    clusters = []
    
    # Sắp xếp theo ngày mới nhất lên trước
    sorted_articles = sorted(articles, key=lambda x: x.get("published_ts", 0), reverse=True)
    
    if api_key and len(sorted_articles) > 0:
        # Sử dụng Gemini để phân cụm thông minh (dựa trên ngữ nghĩa)
        # Lấy top 80 bài mới nhất để tránh quá tải token
        top_articles = sorted_articles[:80]
        titles_data = [{"id": a["id"], "title": a["title"]} for a in top_articles]
        
        prompt = f"""
Bạn là AI chuyên gia phân tích và tổng hợp thông tin. Hãy phân cụm các bài viết nói về CÙNG MỘT SỰ KIỆN hoặc CÙNG MỘT CHỦ ĐỀ CỐT LÕI (tin đăng cùng một sự việc chính, nhưng có thể có tiêu đề khác nhau, góc tiếp cận hoặc ngữ cảnh đưa tin khác nhau).

Yêu cầu phân tích thông minh:
1. Nhóm các bài báo chia sẻ chung thực thể chính (primary entity) và sự kiện trung tâm (core event) - Ví dụ: Sự kiện OpenAI ra mắt GPT-5, vụ rò rỉ dữ liệu của AMD, Apple phát hành iOS mới.
2. Cho phép nhóm các bài viết dù có góc nhìn hoặc ngữ cảnh đưa tin khác nhau (ví dụ: một bài viết phân tích thông số kỹ thuật, một bài viết đưa tin về giá bán, một bài viết bàn về phản ứng của người dùng, hoặc một bài dịch lại nguồn quốc tế) miễn là chúng đều xoay quanh cùng một sự kiện gốc.
3. Không nhóm các tin tức độc lập, chung chung hoặc thuộc các chủ đề quá rộng (ví dụ: hai bài viết đánh giá hai chiếc điện thoại khác nhau không được nhóm).

Danh sách bài báo:
{json.dumps(titles_data, ensure_ascii=False)}

Yêu cầu đầu ra: Chỉ trả về JSON thuần túy, tuyệt đối không dùng code block ```json.
Định dạng: Mảng các mảng ID bài báo. Ví dụ:
[
  ["id_bai_1", "id_bai_2"],
  ["id_bai_3", "id_bai_4", "id_bai_5"]
]
Chỉ xuất các nhóm có từ 2 bài trở lên.
"""
        ai_clusters = None
        max_attempts = 5
        for attempt in range(max_attempts):
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
                data = {
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"responseMimeType": "application/json"}
                }
                req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"), headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=60) as response:
                    res_data = json.loads(response.read().decode("utf-8"))
                    text_res = res_data["candidates"][0]["content"]["parts"][0]["text"]
                    text_res = text_res.replace('```json', '').replace('```', '').strip()
                    ai_clusters = json.loads(text_res)
                    break # Success
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    wait_time = (attempt + 1) * 30
                    print(f"  [Gemini Clustering Lỗi 429] Quá tải. Chờ {wait_time}s rồi thử lại ({attempt+1}/{max_attempts})...")
                    time.sleep(wait_time)
                else:
                    print(f"  [Gemini Clustering Lỗi] {e}")
                    ai_clusters = None
                    break
            except (urllib.error.URLError, TimeoutError) as e:
                wait_time = (attempt + 1) * 30
                print(f"  [Gemini Clustering Lỗi] {e}. Chờ {wait_time}s rồi thử lại ({attempt+1}/{max_attempts})...")
                time.sleep(wait_time)
            except Exception as e:
                print(f"  [Gemini Clustering Lỗi] {e}")
                ai_clusters = None
                break
                
        if ai_clusters:
                
                # Tạo lookup từ ID sang bài viết
                article_dict = {a["id"]: a for a in sorted_articles}
                used_ids = set()
                
                for group in ai_clusters:
                    if not isinstance(group, list) or len(group) < 2:
                        continue
                    group_articles = []
                    for aid in group:
                        if aid in article_dict and aid not in used_ids:
                            group_articles.append(article_dict[aid])
                            used_ids.add(aid)
                    
                    if len(group_articles) > 0:
                        # Bài mới nhất làm lead
                        group_articles.sort(key=lambda x: x.get("published_ts", 0), reverse=True)
                        clusters.append({
                            "id": group_articles[0]["id"],
                            "lead": group_articles[0],
                            "articles": group_articles
                        })
                
                # Những bài chưa được nhóm thì tự làm thành 1 cụm riêng
                for art in sorted_articles:
                    if art["id"] not in used_ids:
                        clusters.append({
                            "id": art["id"],
                            "lead": art,
                            "articles": [art]
                        })

    if not clusters:
        # Fallback thuật toán Jaccard truyền thống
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
    trending_topics = []
            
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


def export_recent_to_json(conn, active_sources=None, api_key=None):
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
                   video_id, thumbnail, highlights, highlights_en, has_ai_summary, type
            FROM articles
            WHERE published_ts >= ? AND source IN ({placeholders})
            ORDER BY published_ts DESC
        """, query_params).fetchall()
    else:
        rows = conn.execute("""
            SELECT id, title, link, summary, content, source, region,
                   published_ts, published_is_estimated,
                   original_title, original_summary, original_content,
                   video_id, thumbnail, highlights, highlights_en, has_ai_summary, type
            FROM articles
            WHERE published_ts >= ?
            ORDER BY published_ts DESC
        """, (cutoff_ts,)).fetchall()

    articles = []
    for row in rows:
        (id_, title, link, summary, content, source, region,
         published_ts, published_is_estimated,
         original_title, original_summary, original_content,
         video_id, thumbnail, highlights_json, highlights_en_json, has_ai_summary, source_type) = row
         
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
            "glow_fill": glow_fill
        })

    # Thực hiện Topic Clustering
    trending = group_articles_into_topics(articles, api_key)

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

    return len(articles), scraped_count, estimated_count, len(trending)


def prune_old_articles(conn, keep_days=90):
    cutoff_ts = (datetime.now(timezone.utc) - timedelta(days=keep_days)).timestamp()
    cur = conn.execute("DELETE FROM articles WHERE published_ts < ?", (cutoff_ts,))
    
    # Xóa các bài viết thuộc nguồn đã bị xóa khỏi sources.json
    try:
        with open('sources.json', 'r', encoding='utf-8') as f:
            sources = json.load(f)
        valid_source_names = [s.get('name') for s in sources]
        if valid_source_names:
            placeholders = ','.join(['?'] * len(valid_source_names))
            cur = conn.execute(f"DELETE FROM articles WHERE source NOT IN ({placeholders})", valid_source_names)
    except Exception as e:
        print(f"Lỗi khi xóa bài từ nguồn đã xóa: {e}")
        
    conn.commit()
    return cur.rowcount


def main():
    if GEMINI_API_KEY:
        print("[INFO] Đã phát hiện GEMINI_API_KEY. Sẽ sử dụng Gemini AI để tóm tắt & phân tích bài viết.")
    else:
        print("[WARN] Không có GEMINI_API_KEY. Sẽ tự động tóm tắt bằng Heuristics (không AI).")
        if not HAS_TRANSLATOR:
            print("[WARN] Chưa cài đặt deep-translator. Việc dịch tin tức quốc tế sẽ bị bỏ qua.")

    sources = load_sources()
    conn = init_db()

    # Chạy di cư dịch bài viết cũ
    if HAS_TRANSLATOR:
        migrate_translate_existing_articles(conn)

    all_items = []
    seen_ids = set()

    # Bước 1: Fetch các tin tức mới từ RSS và YouTube
    for source in sources:
        print(f"Đang fetch: {source['name']} ({source['url']})")
        items = fetch_source(source)
        for item in items:
            if item["id"] not in seen_ids:
                seen_ids.add(item["id"])
                all_items.append(item)
        print(f"  -> lấy được {len(items)} bài")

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
            (content IS NULL AND type = 'rss' AND published_ts >= ?)
            OR (highlights IS NULL AND published_ts >= ?)
        )
        ORDER BY first_seen_ts DESC
    """, query_params).fetchall()

    if rows_needing_process:
        print(f"\nBắt đầu scrape nội dung & tóm tắt cho {len(rows_needing_process)} bài viết...")
        targets = []
        for r in rows_needing_process:
            targets.append({
                "id": r[0], "title": r[1], "link": r[2], "summary": r[3] or "", "content": None,
                "source": r[4], "region": r[5], "published_ts": r[6], "published_is_estimated": bool(r[7]),
                "original_title": r[8], "original_summary": r[9], "original_content": None,
                "video_id": r[10], "thumbnail": r[11], "highlights": None, "highlights_en": None, "has_ai_summary": 0, "type": r[12]
            })

        # Chạy cào dữ liệu song song (KHÔNG tóm tắt AI ở bước này)
        with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_SCRAPE_WORKERS) as executor:
            futures = [executor.submit(scrape_and_process_item, item) for item in targets]
            scraped_items = []
            for i, future in enumerate(concurrent.futures.as_completed(futures), 1):
                scraped_items.append(future.result())
                if i % 10 == 0 or i == len(targets):
                    print(f"  đã scrape dữ liệu {i}/{len(targets)}")

        # Chạy tóm tắt AI theo batch để tránh bị Rate Limit 429
        if GEMINI_API_KEY:
            batch_summarize_with_gemini(scraped_items, GEMINI_API_KEY)
            
        # Fallback Heuristics/ML cho các bài chưa có AI summary
        for item in scraped_items:
            if not item.get("has_ai_summary"):
                # Dùng ML (Sumy) nếu được cài đặt
                sum_text, hi_list = summarize_with_ml(item["title"], item.get("content"), item.get("summary"))
                item["summary"] = sum_text
                item["highlights"] = json.dumps(hi_list, ensure_ascii=False)
                
                # Heuristics cho bài tiếng Anh
                if item.get("region") != "vn":
                    orig_sum, orig_hi = summarize_with_ml(item.get("original_title") or item["title"], item.get("original_content"), item.get("original_summary"), lang="english")
                    item["original_summary"] = orig_sum
                    item["highlights_en"] = json.dumps(orig_hi, ensure_ascii=False)
                else:
                    item["highlights_en"] = json.dumps(hi_list, ensure_ascii=False)

        # Cập nhật kết quả vào DB
        for result in scraped_items:
            conn.execute("""
                UPDATE articles 
                SET content = ?, original_content = ?, summary = ?, original_summary = ?, highlights = ?, highlights_en = ?, has_ai_summary = ?
                WHERE id = ?
            """, (
                result.get("content"), result.get("original_content"), result.get("summary"), result.get("original_summary"),
                result.get("highlights"), result.get("highlights_en"), result.get("has_ai_summary"), result.get("id")
            ))
        conn.commit()

    # Bước 3: Xuất dữ liệu bản tin hoàn chỉnh ra JSON (chỉ bao gồm các nguồn đang hoạt động)
    total, scraped, estimated, topics = export_recent_to_json(conn, sources, GEMINI_API_KEY)

    # Dọn dẹp dữ liệu quá cũ để tối ưu DB
    pruned = prune_old_articles(conn, keep_days=90)
    if pruned:
        print(f"Đã dọn {pruned} bài cũ hơn 90 ngày khỏi database.")

    conn.close()

    print(f"\nHoàn tất xuất dữ liệu -> {OUTPUT_PATH}:")
    print(f"  - {total} bài viết tổng cộng")
    print(f"  - {scraped} bài viết cào được nội dung đầy đủ và tóm tắt")
    print(f"  - {estimated} bài phải ước lượng ngày đăng do nguồn thiếu pubDate")


if __name__ == "__main__":
    main()
