#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
browser_fetcher.py
==================
Tầng fallback dùng Chromium thật qua Playwright (hỗ trợ JS-rendered SPA,
tùy chọn PROXY_URL và nạp trực tiếp unpacked Chrome Extension `extension/`).

Biến môi trường hỗ trợ:
  - ENABLE_PLAYWRIGHT_FALLBACK=true   Bật fallback tự động trong http_client.py
  - PLAYWRIGHT_LOAD_EXTENSION=true    Nạp thư mục extension/ vào Chromium (dùng --headless=new)
  - PLAYWRIGHT_HEADFUL=true           Chạy có giao diện (khi chạy trên máy nhà/desktop)
  - PROXY_URL=http://...              Proxy tùy chọn cho Chromium

Lưu ý: Module này chỉ render trang web bình thường. Nếu trang đích bật
CAPTCHA hoặc cổng xác minh con người, module trả về None để bỏ qua an toàn.
"""

from __future__ import annotations

import os
import re
import tempfile
import threading

try:
    from playwright.sync_api import sync_playwright
    HAS_PLAYWRIGHT = True
except ImportError:
    sync_playwright = None
    HAS_PLAYWRIGHT = False


_PW_LOCK = threading.Lock()
_DEFAULT_EXT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "extension"))

_CHALLENGE_RE = re.compile(
    r"(just a moment\.\.\.|verify you are human|please verify you are a human|are you a robot|"
    r"cf-browser-verification|__cf_chl_opt|px-captcha|datadome|access denied|"
    r"attention required!\s*\|\s*cloudflare|error 1020)",
    re.IGNORECASE,
)


def _is_gated_html(html_text: str) -> bool:
    if not html_text:
        return True
    sample = html_text[:5000]
    if len(html_text.strip()) < 15000 and _CHALLENGE_RE.search(sample):
        return True
    return False


def _build_proxy_config() -> dict | None:
    proxy_url = os.environ.get("PROXY_URL", "").strip()
    if not proxy_url:
        return None
    return {"server": proxy_url}


def fetch_html_with_playwright(
    url: str,
    timeout_ms: int = 20000,
    load_extension: bool | None = None,
    extension_dir: str = _DEFAULT_EXT_DIR,
) -> str | None:
    """
    Mở URL bằng Chromium (Playwright) và trả về HTML đã render xong DOM.
    Trả về None nếu chưa cài Playwright, gặp lỗi mạng, hoặc trang bị chặn CAPTCHA/WAF.
    """
    if not HAS_PLAYWRIGHT or not url:
        return None

    use_ext = (
        load_extension
        if load_extension is not None
        else os.environ.get("PLAYWRIGHT_LOAD_EXTENSION", "false").lower() in ("1", "true", "yes")
    )
    use_ext = use_ext and os.path.isdir(extension_dir)
    headful = os.environ.get("PLAYWRIGHT_HEADFUL", "false").lower() in ("1", "true", "yes")
    proxy_cfg = _build_proxy_config()

    # Dùng khóa để tránh nhiều thread scraper cùng spawn Chromium một lúc
    with _PW_LOCK:
        try:
            with sync_playwright() as p:
                args = [
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-blink-features=AutomationControlled",
                ]

                if use_ext:
                    args.extend([
                        f"--disable-extensions-except={extension_dir}",
                        f"--load-extension={extension_dir}",
                    ])
                    if not headful:
                        args.append("--headless=new")

                    with tempfile.TemporaryDirectory() as user_data_dir:
                        context = p.chromium.launch_persistent_context(
                            user_data_dir=user_data_dir,
                            headless=False if headful else True,
                            args=args,
                            proxy=proxy_cfg,
                            locale="vi-VN",
                            viewport={"width": 1366, "height": 840},
                        )
                        try:
                            page = context.pages[0] if context.pages else context.new_page()
                            resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                            if resp is not None and resp.status >= 400:
                                return None
                            page.wait_for_timeout(1200)
                            html_text = page.content()
                            return None if _is_gated_html(html_text) else html_text
                        finally:
                            context.close()
                else:
                    browser = p.chromium.launch(headless=not headful, args=args, proxy=proxy_cfg)
                    try:
                        context = browser.new_context(
                            locale="vi-VN",
                            viewport={"width": 1366, "height": 840},
                            user_agent=(
                                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                                "AppleWebKit/537.36 (KHTML, like Gecko) "
                                "Chrome/131.0.0.0 Safari/537.36"
                            ),
                        )
                        page = context.new_page()
                        resp = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                        if resp is not None and resp.status >= 400:
                            return None
                        page.wait_for_timeout(1200)
                        html_text = page.content()
                        return None if _is_gated_html(html_text) else html_text
                    finally:
                        browser.close()
        except Exception as e:
            print(f"  [Playwright] Không tải được {url[:60]}: {e}")
            return None


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Cách dùng: python browser_fetcher.py <url>")
        raise SystemExit(1)
    if not HAS_PLAYWRIGHT:
        print("Chưa cài Playwright. Chạy: pip install playwright && playwright install chromium")
        raise SystemExit(1)
    html_out = fetch_html_with_playwright(sys.argv[1])
    if html_out:
        print(f"OK - Độ dài HTML: {len(html_out)} ký tự")
    else:
        print("Không lấy được HTML (lỗi hoặc trang bị chặn CAPTCHA/WAF).")
