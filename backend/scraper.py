import os
import sys
import json
import html
import time
import sqlite3
import uuid
import random
import unicodedata
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from urllib.parse import urlparse
import threading
import feedparser
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
from readability import Document
from deep_translator import GoogleTranslator
from dateutil import parser as date_parser
import re

# Cho phép import module dùng chung http_client từ thư mục gốc dự án
_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)

try:
    from http_client import fetch_rss_feed, is_bot_blocked_html, smart_get
    HAS_HTTP_CLIENT = True
except ImportError:
    HAS_HTTP_CLIENT = False
    def is_bot_blocked_html(text, status_code=200):
        return status_code in (403, 429)
    def smart_get(url, **kwargs):
        return None
    def fetch_rss_feed(url, timeout=18):
        return feedparser.parse(url)

# ============================================================
# CẤU HÌNH
# ============================================================
DB_PATH = os.path.join(os.path.dirname(__file__), 'articles.db')
OUTPUT_JSON_PATH = os.path.join(os.path.dirname(__file__), '../data/news.json')
MAX_ARTICLES_PER_FEED = 15
MAX_WORKERS_FETCH = 3    # Giới hạn 3 luồng để không bị ban
MAX_WORKERS_FEED = 4
MIN_WORD_COUNT = 30
REQUEST_TIMEOUT = 12
MIN_DELAY = 1.5          # Delay tối thiểu giữa 2 request cùng domain (giây)
MAX_DELAY = 4.0          # Delay tối đa

# Rotate User-Agent để giảm khả năng bị phát hiện
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
]

# ============================================================
# SOURCES
# ============================================================
def load_sources():
    sources_path = os.path.join(os.path.dirname(__file__), '../sources.json')
    with open(sources_path, 'r', encoding='utf-8') as f:
        sources = json.load(f)
    
    def resolve_yt(url):
        if not url.startswith('https://www.youtube.com/feeds/'):
            import re
            m = re.search(r'youtube\.com/channel/(UC[\w-]+)', url)
            if m:
                return f'https://www.youtube.com/feeds/videos.xml?channel_id={m.group(1)}'
            else:
                try:
                    r = requests.get(url, timeout=10, headers={'User-Agent': 'Mozilla/5.0'})
                    m2 = re.search(r'channel_id=([^"&]+)', r.text)
                    if m2:
                        return f'https://www.youtube.com/feeds/videos.xml?channel_id={m2.group(1)}'
                except:
                    pass
        return url

    feeds = []
    for s in sources:
        if s.get('type') == 'youtube':
            s['url'] = resolve_yt(s['url'])
        
        feeds.append({
            'url': s['url'],
            'source': s['name'],
            'region': s['region'],
            'type': s.get('type', 'rss'),
            'lang': 'en' if s['region'] == 'intl' else 'vi',
            'is_hot': 1 if s.get('url_is_hot') else 0
        })

        if s.get('url_hot'):
            url_hot = s['url_hot']
            if s.get('type') == 'youtube':
                url_hot = resolve_yt(url_hot)
            feeds.append({
                'url': url_hot,
                'source': s['name'],
                'region': s['region'],
                'type': s.get('type', 'rss'),
                'lang': 'en' if s['region'] == 'intl' else 'vi',
                'is_hot': 1 if s.get('url_hot_is_hot', True) else 0
            })
    return feeds

RSS_FEEDS = load_sources()

# ============================================================
# RATE LIMITER THEO DOMAIN (tránh bị ban IP)
# ============================================================
_domain_locks = defaultdict(threading.Lock)
_domain_last_request = defaultdict(float)

def polite_wait(url):
    """Chờ đủ thời gian giữa 2 request cùng domain"""
    domain = urlparse(url).netloc
    with _domain_locks[domain]:
        last = _domain_last_request[domain]
        elapsed = time.time() - last
        wait = random.uniform(MIN_DELAY, MAX_DELAY)
        if elapsed < wait:
            time.sleep(wait - elapsed)
        _domain_last_request[domain] = time.time()

# ============================================================
# HTTP SESSION với retry tự động
# ============================================================
def make_session():
    session = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=1.0,
        status_forcelist=[500, 502, 503, 504],  # KHÔNG retry 429 tự động
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=20)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session

_session = make_session()

def get_with_ua(url, session=None):
    """GET với User-Agent ngẫu nhiên + rate limit theo domain"""
    polite_wait(url)
    s = session or _session
    headers = {
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.7,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
    }
    resp = s.get(url, headers=headers, timeout=REQUEST_TIMEOUT, allow_redirects=True)
    return resp

# ============================================================
# DATABASE
# ============================================================
def init_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY,
            title TEXT,
            link TEXT UNIQUE,
            summary TEXT,
            content TEXT,
            original_title TEXT,
            original_summary TEXT,
            original_content TEXT,
            published TEXT,
            source TEXT,
            region TEXT,
            type TEXT DEFAULT 'rss',
            video_id TEXT,
            thumbnail TEXT,
            is_hot INTEGER DEFAULT 0,
            views INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # Migrate: thêm cột mới nếu chưa có
    for col, definition in [('type', "TEXT DEFAULT 'rss'"), ('video_id', 'TEXT'), ('thumbnail', 'TEXT'), ('original_title', 'TEXT'), ('original_summary', 'TEXT'), ('original_content', 'TEXT'), ('is_hot', 'INTEGER DEFAULT 0'), ('views', 'INTEGER DEFAULT 0')]:
        try:
            cursor.execute(f'ALTER TABLE articles ADD COLUMN {col} {definition}')
        except Exception:
            pass
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_link ON articles(link)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_published ON articles(published DESC)")
    
    # Xoá bài báo quá 3 ngày
    cursor.execute("DELETE FROM articles WHERE datetime(published) < datetime('now', '-3 days')")
    
    conn.commit()
    return conn

def get_existing_links(conn):
    """Lấy toàn bộ link đã có trong DB để kiểm tra nhanh (set lookup O(1))"""
    cursor = conn.cursor()
    cursor.execute("SELECT link FROM articles")
    return set(row[0] for row in cursor.fetchall())

# ============================================================
# CÀO NỘI DUNG BÀI BÁO (song song)
# ============================================================
def extract_article_content(url, session=None):
    """Cào full text từ URL dùng readability"""
    # Bỏ qua cào nội dung chi tiết đối với link GitHub, GitLab để tránh cào rác
    is_code_repo = any(domain in url.lower() for domain in ("github.com", "gist.github.com", "gitlab.com"))
    if is_code_repo:
        return None, None
        
    try:
        if HAS_HTTP_CLIENT:
            resp = smart_get(url, timeout=REQUEST_TIMEOUT, max_retries=2, allow_cloudscraper=True)
        else:
            resp = get_with_ua(url, session)
        if resp is None:
            return None, None
        if resp.status_code == 429:
            print(f"  [!] Bị rate-limit (429) từ {urlparse(url).netloc} - bỏ qua")
            return None, None
        if resp.status_code != 200:
            return None, None
        if is_bot_blocked_html(resp.text, resp.status_code):
            print(f"  [!] Bị chặn bot (Cloudflare/WAF) từ {urlparse(url).netloc} - bỏ qua nội dung")
            return None, None

        soup_full = BeautifulSoup(resp.text, 'html.parser')
        og_image = None
        meta_og = soup_full.find('meta', property='og:image') or soup_full.find('meta', attrs={'name': 'twitter:image'})
        if meta_og and meta_og.get('content'):
            og_image = meta_og.get('content')

        import re
        safe_html = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]', '', resp.text) if resp.text else ""
        doc = Document(safe_html)
        soup = BeautifulSoup(doc.summary(), 'html.parser')

        # Xóa tag rác
        for tag in soup(['script', 'style', 'nav', 'header', 'footer', 'aside', 'noscript', 'figure', 'figcaption']):
            tag.decompose()

        text = soup.get_text(separator=' ', strip=True)
        if len(text.split()) < MIN_WORD_COUNT:
            return None, og_image

        return str(soup), og_image
    except Exception as e:
        print(f"  [!] Lỗi cào {url}: {type(e).__name__}")
        return None, None

# ============================================================
# DỊCH THUẬT (có retry + chunking thông minh)
# ============================================================
def translate_chunk(text, translator, retries=2):
    """Dịch 1 đoạn văn, có retry khi lỗi mạng"""
    for attempt in range(retries + 1):
        try:
            res = translator.translate(text[:4900])
            if res and "500 (Server Error)" in res:
                raise Exception("Google Translate 500 Server Error")
            return res
        except Exception as e:
            if attempt < retries:
                time.sleep(1)
            else:
                try:
                    from deep_translator import MyMemoryTranslator
                    res = MyMemoryTranslator(source='en', target='vi').translate(text[:4900])
                    if res and "500 (Server Error)" not in res:
                        return res
                except Exception:
                    pass
                print(f"      [!] Bỏ qua đoạn do lỗi dịch: {type(e).__name__}")
                return None
    return None

def translate_to_vietnamese(html_content):
    """Dịch HTML sang tiếng Việt, giữ lại bản gốc song song"""
    if not html_content:
        return ""
    try:
        import bs4
        soup = BeautifulSoup(html_content, 'html.parser')
        translator = GoogleTranslator(source='en', target='vi')

        # Bọc NavigableString vào <p> để không bỏ sót
        for tag in soup.find_all(['div', 'article', 'section', 'main', 'body']):
            for child in list(tag.contents):
                if isinstance(child, bs4.NavigableString):
                    text = child.strip()
                    if len(text) > 15:
                        new_p = soup.new_tag('p')
                        new_p.string = child.string
                        child.replace_with(new_p)

        tags_to_translate = soup.find_all(['p', 'h1', 'h2', 'h3', 'h4', 'li', 'blockquote'])

        for tag in tags_to_translate:
            # Dùng \n\n làm separator để giữ các đoạn văn bị chia bởi <br>
            raw_text = tag.get_text(separator='\n\n', strip=True)
            if len(raw_text) < 15:
                continue

            # Gắn class gốc
            tag['class'] = tag.get('class', []) + ['lang-en', 'original-text']
            tag['style'] = "color: #6B7280; font-size: 0.9em; margin-bottom: 12px; border-left: 2px solid #374151; padding-left: 10px;"
            original_classes = [c for c in tag.get('class', []) if c not in ['lang-en', 'original-text']]

            # Tách và dịch từng chunk
            chunks = [c.strip() for c in raw_text.split('\n\n') if len(c.strip()) > 10]
            translated_chunks = []
            for c in chunks:
                tr = translate_chunk(c, translator)
                if tr:
                    translated_chunks.append(tr)
                else:
                    translated_chunks.append(c)
            
            if translated_chunks:
                translated_html = "<br><br>".join(translated_chunks)
                translated_tag = soup.new_tag(tag.name)
                translated_tag['class'] = original_classes + ['lang-vi', 'translated-text']
                # Parse HTML để giữ thẻ <br>
                temp_soup = BeautifulSoup(translated_html, 'html.parser')
                for child in temp_soup.contents:
                    translated_tag.append(child)
                
                tag.insert_before(translated_tag)

        return str(soup)
    except Exception as e:
        print(f"  [!] Lỗi dịch: {e}")
        return html_content

# ============================================================
# XỬ LÝ 1 ENTRY (chạy song song)
# ============================================================
def process_entry(entry, feed, existing_links, translator):
    """Xử lý 1 entry RSS/YouTube. Trả về dict article hoặc None"""
    link = getattr(entry, 'link', None)
    if not link or link in existing_links:
        return None

    title = html.unescape(getattr(entry, 'title', '').strip())
    if not title:
        return None

    # Parse ngày đăng
    raw_published = entry.get('published', entry.get('updated', ''))
    try:
        published = date_parser.parse(raw_published).isoformat() if raw_published else datetime.now().isoformat()
    except Exception:
        published = datetime.now().isoformat()

    summary = html.unescape(entry.get('summary', '') or '')
    video_id = None
    thumbnail = None
    content = ''
    views = 0

    # Lấy lượt xem từ RSS / YouTube
    if feed.get('type') == 'youtube':
        try:
            views = int(entry.get('media_statistics', {}).get('views', 0) or 0)
        except Exception:
            pass
    else:
        for key in entry.keys():
            if any(w in key.lower() for w in ['views', 'click', 'hit', 'counter']):
                try:
                    val = entry.get(key)
                    if isinstance(val, (int, float)):
                        views = int(val)
                    elif isinstance(val, str) and val.isdigit():
                        views = int(val)
                    break
                except Exception:
                    pass

    if feed.get('type') == 'youtube':
        # Xử lý YouTube: lấy video_id và thumbnail
        import re
        vid_match = re.search(r'(?:v=|youtu\.be/|/embed/|watch\?v=)([\w-]{11})', link)
        if not vid_match:
            vid_match = re.search(r'[?&]v=([\w-]{11})', link)
        if not vid_match:
            # Lấy từ yt:videoId tag
            vid_field = entry.get('yt_videoid', entry.get('id', ''))
            vid_match2 = re.search(r'([\w-]{11})$', vid_field)
            if vid_match2:
                video_id = vid_match2.group(1)
        else:
            video_id = vid_match.group(1)

        if video_id:
            # Bỏ qua YouTube Shorts bằng cách kiểm tra HTTP status code của đường dẫn /shorts/
            try:
                import requests
                headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'}
                r_short = requests.head(f'https://www.youtube.com/shorts/{video_id}', headers=headers, allow_redirects=False, timeout=5)
                if r_short.status_code == 200:
                    print(f"  [Skip] Bỏ qua YouTube Short: {title[:60]}")
                    return None
            except Exception:
                pass

            thumbnail = f'https://i.ytimg.com/vi/{video_id}/hqdefault.jpg'
            
            # Lấy nội dung video (transcript)
            try:
                from youtube_transcript_api import YouTubeTranscriptApi
                t_list = YouTubeTranscriptApi.list_transcripts(video_id)
                transcript = None
                
                # 1. Thử lấy Tiếng Việt gốc
                try:
                    transcript = t_list.find_transcript(['vi', 'vi-VN'])
                except Exception:
                    try:
                        transcript = t_list.find_generated_transcript(['vi', 'vi-VN'])
                    except Exception:
                        pass

                # 2. Thử dịch sang Tiếng Việt
                if transcript and transcript.language_code != 'vi' and transcript.is_translatable:
                    try:
                        translated = transcript.translate('vi')
                        if translated:
                            transcript = translated
                    except Exception:
                        pass

                # 3. Thử lấy Tiếng Anh
                if not transcript:
                    try:
                        transcript = t_list.find_transcript(['en', 'en-US', 'en-GB'])
                    except Exception:
                        try:
                            transcript = t_list.find_generated_transcript(['en', 'en-US', 'en-GB'])
                        except Exception:
                            pass

                # 4. Fallback lấy bất kỳ transcript nào khả dụng
                if not transcript:
                    try:
                        transcript = next(iter(t_list))
                    except Exception:
                        transcript = None

                if transcript:
                    res = transcript.fetch()
                    content_html = ""
                    for t in res:
                        t_text = t.text if hasattr(t, 'text') else (t.get('text', '') if isinstance(t, dict) else '')
                        t_start = t.start if hasattr(t, 'start') else (t.get('start', 0) if isinstance(t, dict) else 0)
                        t_dur = t.duration if hasattr(t, 'duration') else (t.get('duration', 0) if isinstance(t, dict) else 0)
                        text_clean = str(t_text).replace('"', '&quot;').replace('<', '&lt;')
                        content_html += f"<p data-start='{t_start}' data-dur='{t_dur}'>{text_clean}</p>"
                    content = content_html[:8000]
            except Exception as e:
                print(f"  [!] Không lấy được transcript cho video {video_id}: {e}")

        # LLM Summary từ Transcript
        ai_summary = None
        gemini_api_key = os.environ.get('GEMINI_API_KEY')
        if gemini_api_key and content:
            print("      -> Dùng LLM (Gemini API) tóm tắt transcript...")
            try:
                import requests
                import time
                raw_text = BeautifulSoup(content, 'html.parser').get_text(separator=' ', strip=True)
                prompt = f"Tóm tắt ngắn gọn thành đúng 4 gạch đầu dòng (bullet points) những thông tin quan trọng nhất bằng TIẾNG VIỆT dựa vào phụ đề video sau:\n\n{raw_text[:8000]}"
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_api_key}"
                payload = {"contents": [{"parts": [{"text": prompt}]}]}
                
                # Cơ chế Retry phòng hờ Rate Limit
                for attempt in range(3):
                    time.sleep(4) # Giãn cách cơ bản
                    res_ai = requests.post(url, json=payload, headers={'Content-Type': 'application/json'}, timeout=15)
                    
                    if res_ai.status_code == 200:
                        ai_text = res_ai.json()['candidates'][0]['content']['parts'][0]['text']
                        ai_summary = "✨ AI:\n" + ai_text
                        break # Thành công thì thoát vòng lặp
                    elif res_ai.status_code == 429:
                        print(f"      -> [!] Gemini API quá tải (429). Đang thử lại (lần {attempt+1}/3)...")
                        time.sleep(15) # Nghỉ lâu hơn nếu bị phạt
                    else:
                        print(f"      -> [!] Lỗi Gemini API: {res_ai.text}")
                        break # Lỗi khác thì bỏ qua luôn, để Frontend tự lo
            except Exception as e:
                print(f"      -> Lỗi gọi Gemini: {e}")

        # Nếu AI tóm tắt thành công thì lưu lại. 
        # Nếu AI thất bại (sau 3 lần thử) -> ai_summary = None -> Frontend sẽ tự động kích hoạt thuật toán Offline (Cách 2)
        if ai_summary:
            summary = ai_summary
        elif summary:
            soup_sum = BeautifulSoup(summary, 'html.parser')
            summary = soup_sum.get_text(separator=' ', strip=True)[:500]

        original_title = title
        original_summary = summary
        original_content = ""

        print(f"  [YT] {feed['source']}: {title[:60]}")

        # Dịch tiêu đề nếu INTL
        if feed['lang'] == 'en':
            try:
                title = translator.translate(title[:4900]) or title
                if summary:
                    summary = translator.translate(summary[:4900]) or summary
            except Exception:
                pass

    else:
        # Xử lý RSS thường
        
        # Tìm thumbnail
        import re
        if summary:
            m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', summary)
            if m: thumbnail = m.group(1)

        if summary:
            soup_sum = BeautifulSoup(summary, 'html.parser')
            summary = soup_sum.get_text(separator=' ', strip=True)[:500]

        print(f"  [+] {feed['source']}: {title[:60]}")

        # Cào full text và og_image
        extracted_content, og_image = extract_article_content(link, _session) if not link.lower().startswith("https://github.com") else (None, None)
        content = extracted_content or ''
        
        # Cải thiện cào thumbnail: Ưu tiên og:image từ trang gốc, sau đó đến hình trong rss summary, rồi đến hình trong content
        if og_image:
            thumbnail = og_image
        elif not thumbnail and content:
            m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', content)
            if m: thumbnail = m.group(1)

        original_title = title
        original_summary = summary
        original_content = content

        # Dịch nếu là bài INTL
        if feed['lang'] == 'en':
            try:
                title = translator.translate(title[:4900]) or title
                if summary:
                    summary = translator.translate(summary[:4900]) or summary
                if content:
                    print(f"      -> Đang dịch nội dung...")
                    content = translate_to_vietnamese(content)
            except Exception as e:
                print(f"      -> Bỏ qua dịch: {type(e).__name__}")

    return {
        'id': str(uuid.uuid4()),
        'title': title,
        'link': link,
        'summary': summary,
        'content': content,
        'original_title': original_title,
        'original_summary': original_summary,
        'original_content': original_content,
        'published': published,
        'source': feed['source'],
        'region': feed['region'],
        'type': feed.get('type', 'rss'),
        'video_id': video_id,
        'thumbnail': thumbnail,
        'is_hot': 1 if feed.get('is_hot') else 0,
        'views': views,
    }

# ============================================================
# ĐỌC RSS (song song)
# ============================================================
def fetch_feed_entries(feed, existing_links):
    """Đọc RSS (có browser headers + anti-bot) và trả về danh sách entry mới"""
    try:
        parsed = fetch_rss_feed(feed['url'])
        new_entries = []
        for entry in parsed.entries[:MAX_ARTICLES_PER_FEED]:
            link = getattr(entry, 'link', None)
            if link and link not in existing_links:
                new_entries.append(entry)
        print(f"\n[RSS] {feed['source']}: {len(new_entries)} bài mới / {len(parsed.entries[:MAX_ARTICLES_PER_FEED])} entries")
        return feed, new_entries
    except Exception as e:
        print(f"\n[!] Lỗi đọc RSS {feed['source']}: {e}")
        return feed, []

# ============================================================
# MAIN: CÀO SONG SONG
# ============================================================
def fetch_and_process_feeds(conn):
    existing_links = get_existing_links(conn)
    print(f"[DB] Đã có {len(existing_links)} bài trong DB")

    translator = GoogleTranslator(source='en', target='vi')

    # BƯỚC 1: Đọc tất cả RSS song song
    all_tasks = []  # list of (entry, feed)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_FEED) as executor:
        futures = {executor.submit(fetch_feed_entries, feed, existing_links): feed for feed in RSS_FEEDS}
        for future in as_completed(futures):
            feed, new_entries = future.result()
            for entry in new_entries:
                all_tasks.append((entry, feed))

    print(f"\n[*] Tổng cộng {len(all_tasks)} bài mới cần xử lý\n")
    if not all_tasks:
        print("[*] Không có bài mới, thoát.")
        return

    # BƯỚC 2: Cào + Dịch song song (chú ý: dịch gọi Google API nên giới hạn workers)
    processed = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS_FETCH) as executor:
        futures = {
            executor.submit(process_entry, entry, feed, existing_links, translator): (entry, feed)
            for entry, feed in all_tasks
        }
        for future in as_completed(futures):
            result = future.result()
            if result:
                processed.append(result)

    # BƯỚC 3: Lưu vào DB theo batch (thread-safe)
    if processed:
        cursor = conn.cursor()
        saved = 0
        for article in processed:
            try:
                cursor.execute('''
                    INSERT OR IGNORE INTO articles
                    (id, title, link, summary, content, original_title, original_summary, original_content, published, source, region, type, video_id, thumbnail, is_hot, views)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    article['id'], article['title'], article['link'],
                    article['summary'], article['content'],
                    article.get('original_title'), article.get('original_summary'), article.get('original_content'),
                    article['published'], article['source'], article['region'],
                    article.get('type', 'rss'), article.get('video_id'), article.get('thumbnail'),
                    article.get('is_hot', 0), article.get('views', 0)
                ))
                saved += 1
            except Exception as e:
                print(f"  [!] Lỗi lưu DB: {e}")
        conn.commit()
        print(f"\n[DB] Đã lưu {saved}/{len(processed)} bài mới vào DB")

# ============================================================
# PHÂN CỤM TIN TỨC (TRENDING)
# ============================================================
def get_words(title):
    """Trích xuất đặc trưng (Từ đơn + Cụm từ đôi) để so khớp tương đồng tiêu đề báo."""
    if not title:
        return set()
        
    # 1. Chuẩn hóa Unicode (NFC) để đồng nhất cách gõ dấu tiếng Việt
    title = unicodedata.normalize("NFC", title.lower())
    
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
        
    # Trả về tập hợp gồm cả từ đơn chất lượng, cụm từ đôi
    return set(filtered_words + bigrams)

def title_similarity(words1, words2):
    """Tính độ tương đồng Jaccard giữa hai tiêu đề."""
    if not words1 or not words2:
        return 0.0
    intersection = words1.intersection(words2)
    union = words1.union(words2)
    return len(intersection) / len(union)

def group_articles_into_topics(articles):
    """Phân cụm các bài viết liên quan (Topic Clustering) cùng một sự kiện."""
    clusters = []
    
    for art in articles:
        try:
            art['published_ts'] = date_parser.parse(art['published']).timestamp()
        except:
            art['published_ts'] = 0

    # Sắp xếp theo ngày mới nhất lên trước
    sorted_articles = sorted(articles, key=lambda x: x.get("published_ts", 0), reverse=True)
    
    for art in sorted_articles:
        art_words = get_words(art["title"])
        best_cluster = None
        best_sim = 0.0
        
        for cluster in clusters:
            lead_art = cluster["lead"]
            lead_words = get_words(lead_art["title"])
            sim = title_similarity(art_words, lead_words)
            if sim > best_sim:
                best_sim = sim
                best_cluster = cluster
                
        # Ngưỡng tương đồng tiêu đề (0.22 là khoảng 3-4 từ trùng nhau)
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
                domain = urlparse(a["link"]).netloc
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
            
        # Một tin là Tin Nóng (is_hot) nếu được đăng bởi >= 2 nguồn khác nhau hoặc có bài viết thuộc luồng tin hot (is_hot = 1)
        is_hot = len(seen_sources) >= 2 or any(a.get("is_hot", 0) == 1 for a in arts)
        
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
        
    # Sắp xếp tin nóng lên đầu, sau đó sắp xếp theo thời gian mới nhất
    trending_topics.sort(key=lambda x: (x["is_hot"], x["published_ts"]), reverse=True)
    return trending_topics

# ============================================================
# XUẤT JSON
# ============================================================
def export_to_json(conn):
    # Chỉ xuất các bài viết thuộc các nguồn hiện có trong sources.json
    active_sources = load_sources()
    active_source_names = [s['source'] for s in active_sources]
    
    cursor = conn.cursor()
    if active_source_names:
        placeholders = ",".join("?" for _ in active_source_names)
        cursor.execute(f'''
            SELECT id, title, link, summary, content, published, source, region, type, video_id, thumbnail, original_title, original_summary, original_content, is_hot, views
            FROM articles
            WHERE source IN ({placeholders})
            ORDER BY datetime(published) DESC
            LIMIT 120
        ''', active_source_names)
    else:
        cursor.execute('''
            SELECT id, title, link, summary, content, published, source, region, type, video_id, thumbnail, original_title, original_summary, original_content, is_hot, views
            FROM articles
            ORDER BY datetime(published) DESC
            LIMIT 120
        ''')

    articles = []
    for row in cursor.fetchall():
        articles.append({
            'id': row[0], 'title': row[1], 'link': row[2],
            'summary': row[3], 'content': row[4] if row[4] else None,
            'published': row[5], 'source': row[6], 'region': row[7],
            'type': row[8] or 'rss', 'video_id': row[9], 'thumbnail': row[10],
            'original_title': row[11], 'original_summary': row[12], 'original_content': row[13] if row[13] else None,
            'is_hot': row[14] or 0,
            'views': row[15] or 0
        })

    trending = group_articles_into_topics(articles)

    data = {
        'items': articles,
        'trending': trending,
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'total': len(articles),
    }

    os.makedirs(os.path.dirname(OUTPUT_JSON_PATH), exist_ok=True)
    with open(OUTPUT_JSON_PATH, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"\n[✓] Đã xuất {len(articles)} bài ra {OUTPUT_JSON_PATH}")

# ============================================================
if __name__ == '__main__':
    start = time.time()
    print("=" * 50)
    print("  BẮT ĐẦU CÀO DỮ LIỆU BÁO CHÍ (SONG SONG)")
    print("=" * 50)

    conn = init_db()
    fetch_and_process_feeds(conn)
    export_to_json(conn)
    conn.close()

    elapsed = time.time() - start
    print(f"\n[✓] HOÀN TẤT trong {elapsed:.1f} giây")
    print("=" * 50)
