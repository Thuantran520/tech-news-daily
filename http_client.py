#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
http_client.py
==============
Bộ HTTP Client chống chặn bot dùng chung cho fetch_news.py và backend/scraper.py.

Tính năng:
  - Xoay vòng User-Agent trình duyệt hiện đại (Chrome/Edge/Firefox/Safari) kèm headers chuẩn.
  - Rate limiting theo từng domain (thread-safe) để tránh bị 429 / ban IP.
  - Retry có exponential backoff + tôn trọng header Retry-After cho 429 / 500 / 502 / 503 / 504.
  - Fallback đa tầng khi gặp 403 / 406 / 503 / bot-block:
      1) `requests.Session` với browser headers xoay vòng
      2) `curl_cffi` giả lập TLS/JA3/HTTP2 của Chrome thật (impersonate="chrome")
      3) `cloudscraper`
      4) `browser_fetcher.py` (Playwright Chromium thật, tùy chọn nạp extension/proxy)
  - Phát hiện trang HTML bị chặn bot (Cloudflare, CAPTCHA, Access Denied...) để tránh cào rác.
  - Helper `fetch_rss_feed(url)` tải RSS/Atom XML bằng browser headers trước khi truyền vào feedparser.
"""

from __future__ import annotations

import os
import random
import re
import threading
import time
from collections import defaultdict
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

try:
    from curl_cffi import requests as cffi_requests
    HAS_CURL_CFFI = True
except ImportError:
    cffi_requests = None
    HAS_CURL_CFFI = False

try:
    import cloudscraper
    HAS_CLOUDSCRAPER = True
except ImportError:
    cloudscraper = None
    HAS_CLOUDSCRAPER = False

try:
    import feedparser
    HAS_FEEDPARSER = True
except ImportError:
    feedparser = None
    HAS_FEEDPARSER = False

try:
    from browser_fetcher import fetch_html_with_playwright, HAS_PLAYWRIGHT
except ImportError:
    HAS_PLAYWRIGHT = False
    def fetch_html_with_playwright(url: str, timeout_ms: int = 20000) -> str | None:
        return None


# Danh sách User-Agent thực tế (desktop hiện đại)
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36 Edg/130.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:132.0) Gecko/20100101 Firefox/132.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]

# Một số domain nhạy cảm cần giãn cách lâu hơn để tránh 429/ban
DOMAIN_MIN_DELAY = {
    "services.nvd.nist.gov": 6.5,  # NVD API không key: tối đa 5 req / 30s
    "www.reddit.com": 3.5,
    "reddit.com": 3.5,
    "www.bleepingcomputer.com": 2.5,
    "cvefeed.io": 2.0,
    "www.cisa.gov": 1.8,
    "www.technologyreview.com": 2.0,
    "www.darkreading.com": 2.0,
    "www.theverge.com": 1.5,
}
DEFAULT_MIN_DELAY = 0.4
DEFAULT_MAX_JITTER = 0.35

# Dấu hiệu nhận biết trang HTML bị chặn bot / Cloudflare / Paywall-wall
_BOT_BLOCK_PATTERNS = [
    r"just a moment\.\.\.",
    r"checking your browser before accessing",
    r"attention required!\s*\|\s*cloudflare",
    r"cf-browser-verification",
    r"cf-chl-bypass",
    r"__cf_chl_opt",
    r"enable javascript and cookies to continue",
    r"access denied",
    r"you have been blocked",
    r"sorry, you have been blocked",
    r"please verify you are a human",
    r"verify you are human",
    r"are you a robot",
    r"perimeterx",
    r"px-captcha",
    r"datadome",
    r"incapsula incident id",
    r"request unsuccessful\.\s*incapsula",
    r"403 forbidden",
    r"error 1020",
]
_BOT_BLOCK_RE = re.compile("|".join(_BOT_BLOCK_PATTERNS), re.IGNORECASE)

# Thread-safe rate limiting theo domain
_domain_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
_domain_last_request: dict[str, float] = defaultdict(float)
_thread_local = threading.local()


def get_browser_headers(url: str | None = None, is_rss: bool = False, extra: dict | None = None) -> dict:
    """Sinh HTTP headers giống trình duyệt thật."""
    ua = random.choice(USER_AGENTS)
    is_chrome_like = "Chrome/" in ua and "Edg/" not in ua
    is_edge = "Edg/" in ua

    if is_rss:
        accept = "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.8, */*;q=0.7"
    else:
        accept = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"

    headers = {
        "User-Agent": ua,
        "Accept": accept,
        "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Cache-Control": "max-age=0",
    }

    if not is_rss:
        headers["Sec-Fetch-Dest"] = "document"
        headers["Sec-Fetch-Mode"] = "navigate"
        headers["Sec-Fetch-Site"] = "cross-site"
        headers["Sec-Fetch-User"] = "?1"
        headers["Referer"] = "https://www.google.com/"

    if is_chrome_like:
        headers["sec-ch-ua"] = '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"'
        headers["sec-ch-ua-mobile"] = "?0"
        headers["sec-ch-ua-platform"] = '"Windows"' if "Windows" in ua else ('"macOS"' if "Macintosh" in ua else '"Linux"')
    elif is_edge:
        headers["sec-ch-ua"] = '"Microsoft Edge";v="130", "Chromium";v="130", "Not_A Brand";v="24"'
        headers["sec-ch-ua-mobile"] = "?0"
        headers["sec-ch-ua-platform"] = '"Windows"'

    if url:
        domain = urlparse(url).netloc.lower()
        if "reddit.com" in domain:
            # Reddit RSS thích User-Agent dạng ứng dụng rõ ràng hơn UA giả bị flag
            headers["User-Agent"] = "TechNewsDailyReader/1.0 (RSS Aggregator; +https://github.com)"
            headers.pop("sec-ch-ua", None)
            headers.pop("sec-ch-ua-mobile", None)
            headers.pop("sec-ch-ua-platform", None)
            headers.pop("Sec-Fetch-Dest", None)
            headers.pop("Sec-Fetch-Mode", None)
            headers.pop("Sec-Fetch-Site", None)
            headers.pop("Sec-Fetch-User", None)

    if extra:
        headers.update(extra)
    return headers


def polite_wait(url: str, min_delay: float | None = None) -> None:
    """Chờ lịch sự giữa các request tới cùng 1 domain để tránh rate-limit / ban IP."""
    domain = urlparse(url).netloc.lower()
    base_delay = min_delay if min_delay is not None else DOMAIN_MIN_DELAY.get(domain, DEFAULT_MIN_DELAY)
    with _domain_locks[domain]:
        last = _domain_last_request[domain]
        now = time.monotonic()
        target_wait = base_delay + random.uniform(0.05, DEFAULT_MAX_JITTER)
        elapsed = now - last
        if last > 0 and elapsed < target_wait:
            time.sleep(target_wait - elapsed)
        _domain_last_request[domain] = time.monotonic()


def _get_session() -> requests.Session:
    """Trả về requests.Session riêng cho từng thread (thread-safe, tái sử dụng kết nối)."""
    if not hasattr(_thread_local, "session"):
        session = requests.Session()
        retry = Retry(
            total=1,
            backoff_factor=0.6,
            status_forcelist=[500, 502, 504],
            allowed_methods=["GET", "HEAD"],
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=20)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        proxy_url = os.environ.get("PROXY_URL")
        if proxy_url:
            session.proxies.update({"http": proxy_url, "https": proxy_url})
        _thread_local.session = session
    return _thread_local.session


def _get_cffi_session():
    """Trả về session curl_cffi giả lập TLS/JA3/HTTP2 Chrome thật (riêng cho từng thread)."""
    if not HAS_CURL_CFFI:
        return None
    if not hasattr(_thread_local, "cffi_session"):
        session = cffi_requests.Session(impersonate="chrome")
        proxy_url = os.environ.get("PROXY_URL")
        if proxy_url:
            session.proxies = {"http": proxy_url, "https": proxy_url}
        _thread_local.cffi_session = session
    return _thread_local.cffi_session


def _get_cloudscraper():
    """Trả về instance cloudscraper riêng cho từng thread nếu thư viện khả dụng."""
    if not HAS_CLOUDSCRAPER:
        return None
    if not hasattr(_thread_local, "scraper"):
        scraper = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows", "desktop": True}
        )
        proxy_url = os.environ.get("PROXY_URL")
        if proxy_url:
            scraper.proxies.update({"http": proxy_url, "https": proxy_url})
        _thread_local.scraper = scraper
    return _thread_local.scraper


def is_bot_blocked_html(text: str | None, status_code: int = 200) -> bool:
    """
    Kiểm tra phản hồi có phải là trang chặn bot / Cloudflare / CAPTCHA không.
    """
    if status_code in (401, 403, 406, 429, 503):
        if not text:
            return True
        if _BOT_BLOCK_RE.search(text[:6000]):
            return True
        if status_code in (403, 429) and len(text.strip()) < 2500:
            return True

    if not text:
        return False

    sample = text[:5000]
    stripped_len = len(text.strip())
    # Chỉ coi là trang block khi nội dung ngắn/vừa và chứa chữ ký bot-wall
    # (tránh false positive với bài báo dài nói về Cloudflare/CAPTCHA/403).
    if stripped_len < 15000 and _BOT_BLOCK_RE.search(sample):
        return True

    # Tiêu đề trang đặc trưng của Cloudflare
    title_m = re.search(r"<title[^>]*>(.*?)</title>", sample, re.IGNORECASE | re.DOTALL)
    if title_m:
        title_txt = title_m.group(1).strip().lower()
        if any(k in title_txt for k in ("just a moment", "attention required", "access denied", "security check", "verify you are human")):
            return True

    return False


def smart_get(
    url: str,
    timeout: int = 12,
    max_retries: int = 1,
    is_rss: bool = False,
    allow_cloudscraper: bool = True,
    extra_headers: dict | None = None,
    min_delay: float | None = None,
    use_proxy: bool = True,
) -> requests.Response | None:
    """
    Tải URL an toàn với rate-limit, retry/backoff cho 429/5xx và fallback cloudscraper khi gặp bot-block.
    """
    session = _get_session()
    proxies = None
    if not use_proxy:
        proxies = {"http": None, "https": None}

    last_resp = None
    for attempt in range(max_retries + 1):
        polite_wait(url, min_delay=min_delay)
        headers = get_browser_headers(url, is_rss=is_rss, extra=extra_headers)
        try:
            resp = session.get(
                url,
                headers=headers,
                timeout=timeout,
                allow_redirects=True,
                proxies=proxies,
            )
            last_resp = resp

            # Thành công và không phải trang chặn bot
            if resp.status_code == 200 and not is_bot_blocked_html(resp.text, 200):
                return resp

            # Rate-limit (429): tôn trọng Retry-After hoặc backoff
            if resp.status_code == 429:
                if attempt < max_retries:
                    retry_after = resp.headers.get("Retry-After")
                    try:
                        wait_s = min(float(retry_after), 20.0) if retry_after else (2.5 * (attempt + 1) + random.uniform(0.5, 1.5))
                    except (TypeError, ValueError):
                        wait_s = 2.5 * (attempt + 1) + random.uniform(0.5, 1.5)
                    time.sleep(wait_s)
                    continue
                return resp

            # Bị chặn 403 / 503 / 406 hoặc bot-block -> thử curl_cffi (TLS Chrome thật) trước
            needs_escalation = (
                resp.status_code in (403, 503, 406) or is_bot_blocked_html(resp.text, resp.status_code)
            )
            if needs_escalation and HAS_CURL_CFFI:
                cffi_sess = _get_cffi_session()
                if cffi_sess is not None:
                    polite_wait(url, min_delay=max(min_delay or 0, 1.2))
                    cffi_headers = get_browser_headers(url, is_rss=is_rss, extra=extra_headers)
                    cffi_proxies = None if use_proxy else {"http": None, "https": None}
                    try:
                        cffi_resp = cffi_sess.get(
                            url,
                            headers=cffi_headers,
                            timeout=timeout,
                            allow_redirects=True,
                            proxies=cffi_proxies,
                        )
                        if cffi_resp.status_code == 200 and not is_bot_blocked_html(cffi_resp.text, 200):
                            return cffi_resp
                        last_resp = cffi_resp
                    except Exception:
                        pass

            # Tiếp tục thử cloudscraper nếu vẫn bị chặn
            if allow_cloudscraper and HAS_CLOUDSCRAPER and needs_escalation:
                cs = _get_cloudscraper()
                if cs is not None:
                    polite_wait(url, min_delay=max(min_delay or 0, 1.5))
                    cs_headers = get_browser_headers(url, is_rss=is_rss, extra=extra_headers)
                    cs_resp = cs.get(url, headers=cs_headers, timeout=timeout, allow_redirects=True)
                    if cs_resp.status_code == 200 and not is_bot_blocked_html(cs_resp.text, 200):
                        return cs_resp
                    last_resp = cs_resp

            # Không retry tiếp đối với 404/410
            if resp.status_code in (404, 410):
                return resp

            if attempt < max_retries and resp.status_code in (500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue

            return last_resp
        except requests.RequestException:
            if attempt < max_retries:
                time.sleep(1.2 * (attempt + 1))
                continue
            return last_resp

    return last_resp


def fetch_text(
    url: str,
    timeout: int = 15,
    is_rss: bool = False,
    extra_headers: dict | None = None,
    allow_playwright: bool = True,
) -> str | None:
    """Trả về nội dung HTML/XML sạch (None nếu lỗi hoặc bị chặn bot)."""
    resp = smart_get(url, timeout=timeout, is_rss=is_rss, extra_headers=extra_headers)
    if resp is not None and resp.status_code == 200 and not is_bot_blocked_html(resp.text, resp.status_code):
        return resp.text

    # Ghi rõ nguyên nhân thực tế (HTTP status / bot-block / timeout) để dễ debug log
    if resp is None:
        print(f"  [HTTP] Không kết nối được (timeout/network): {url}")
    elif is_bot_blocked_html(getattr(resp, "text", ""), resp.status_code):
        print(f"  [HTTP] Bị chặn bot/WAF (HTTP {resp.status_code}): {url}")
    else:
        print(f"  [HTTP] Trả về HTTP {resp.status_code}: {url}")

    # Tầng cuối: Playwright Chromium thật (hỗ trợ JS-rendered & nạp unpacked extension)
    use_pw = os.environ.get("ENABLE_PLAYWRIGHT_FALLBACK", "false").lower() in ("1", "true", "yes")
    if allow_playwright and not is_rss and use_pw and HAS_PLAYWRIGHT:
        pw_html = fetch_html_with_playwright(url, timeout_ms=max(15000, timeout * 1000))
        if pw_html and not is_bot_blocked_html(pw_html, 200):
            return pw_html

    return None


def fetch_rss_feed(url: str, timeout: int = 18):
    """
    Tải và parse RSS/Atom feed với browser headers + anti-bot fallback.
    Trả về object giống feedparser.FeedParserDict.
    """
    if not HAS_FEEDPARSER:
        raise RuntimeError("Thiếu thư viện feedparser.")

    resp = smart_get(url, timeout=timeout, is_rss=True, max_retries=2, allow_cloudscraper=True)
    if resp is not None and resp.status_code == 200 and resp.content:
        if not is_bot_blocked_html(resp.text, resp.status_code):
            parsed = feedparser.parse(resp.content)
            if parsed.entries:
                return parsed

    # Fallback: gọi feedparser trực tiếp với User-Agent trình duyệt
    ua = get_browser_headers(url, is_rss=True)["User-Agent"]
    return feedparser.parse(url, agent=ua)
