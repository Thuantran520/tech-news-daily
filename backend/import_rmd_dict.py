#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
import_rmd_dict.py
==================
Nạp bộ từ điển EN→VI tuyển chọn từ dự án RMD (`data/rmd_dict.json`)
vào bảng SQLite `rmd_dictionary` trong `data/news.db`.

Chạy độc lập:
    python import_rmd_dict.py

Tự động gọi khi `fetch_news.py` khởi tạo DB (nếu bảng chưa tồn tại hoặc rỗng).
"""

from __future__ import annotations

import json
import os
import sqlite3

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "data", "news.db")
DEFAULT_JSON_PATH = os.path.join(BASE_DIR, "data", "rmd_dict.json")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS rmd_dictionary (
    source_text TEXT NOT NULL,
    vi_translation TEXT NOT NULL,
    src_lang TEXT NOT NULL DEFAULT 'en',
    category TEXT NOT NULL DEFAULT 'general',
    note TEXT DEFAULT '',
    PRIMARY KEY (source_text, src_lang)
);
CREATE INDEX IF NOT EXISTS idx_rmd_dict_cat ON rmd_dictionary(category);
"""


def ensure_rmd_dictionary_table(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_SQL)


def seed_rmd_dictionary(
    db_path: str = DEFAULT_DB_PATH,
    json_path: str = DEFAULT_JSON_PATH,
    force: bool = False,
) -> int:
    """Nạp toàn bộ mục từ từ `data/rmd_dict.json` vào bảng `rmd_dictionary`."""
    if not os.path.exists(json_path):
        print(f"[RMD Dict] Không tìm thấy {json_path}")
        return 0

    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        ensure_rmd_dictionary_table(conn)
        cur = conn.execute("SELECT COUNT(*) FROM rmd_dictionary")
        existing_count = cur.fetchone()[0]
        if existing_count > 0 and not force:
            return existing_count

        with open(json_path, "r", encoding="utf-8") as f:
            payload = json.load(f)

        entries = payload.get("entries", [])
        rows = []
        for e in entries:
            en = (e.get("en") or "").strip().lower()
            vi = (e.get("vi") or "").strip()
            if not en or not vi:
                continue
            rows.append((
                en,
                vi,
                (e.get("lang") or "en").strip().lower(),
                (e.get("category") or "general").strip().lower(),
                (e.get("note") or "").strip(),
            ))

        conn.executemany(
            """
            INSERT OR REPLACE INTO rmd_dictionary
                (source_text, vi_translation, src_lang, category, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
        print(f"[RMD Dict] ✅ Đã nạp {len(rows)} mục từ EN→VI vào bảng rmd_dictionary ({db_path}).")
        return len(rows)
    finally:
        conn.close()


def load_rmd_glossary_from_db(
    db_path: str = DEFAULT_DB_PATH,
    json_path: str = DEFAULT_JSON_PATH,
    categories: tuple[str, ...] = ("professional", "diplomatic", "idiom_bi", "proverb"),
) -> dict[str, str]:
    """
    Trả về dict `{en_phrase: vi_translation}` từ SQLite `rmd_dictionary`
    (tự fallback sang `data/rmd_dict.json` nếu DB chưa có bảng).
    Mặc định chỉ lấy các nhóm chuyên ngành/ngoại giao/thành ngữ để giữ
    ngữ pháp câu tự nhiên khi khóa thuật ngữ trong dịch máy.
    """
    result: dict[str, str] = {}

    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            try:
                ensure_rmd_dictionary_table(conn)
                if categories:
                    placeholders = ",".join("?" for _ in categories)
                    rows = conn.execute(
                        f"""
                        SELECT source_text, vi_translation
                        FROM rmd_dictionary
                        WHERE src_lang = 'en' AND category IN ({placeholders})
                        """,
                        categories,
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT source_text, vi_translation FROM rmd_dictionary WHERE src_lang = 'en'"
                    ).fetchall()
                for en, vi in rows:
                    if en and vi:
                        result[en] = vi
            finally:
                conn.close()
        except Exception:
            pass

    if not result and os.path.exists(json_path):
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            cat_set = set(categories) if categories else None
            for e in payload.get("entries", []):
                if e.get("lang", "en") != "en":
                    continue
                if cat_set and e.get("category") not in cat_set:
                    continue
                en = (e.get("en") or "").strip().lower()
                vi = (e.get("vi") or "").strip()
                if en and vi:
                    # Nếu nghĩa có "/" (nhiều lựa chọn), chỉ lấy nghĩa đầu tiên để ghép câu mượt hơn
                    result[en] = vi.split("/")[0].strip() if "/" in vi else vi
        except Exception:
            pass

    return result


if __name__ == "__main__":
    seed_rmd_dictionary(force=True)
