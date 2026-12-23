#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
topic_synthesizer.py
====================
Bộ gom cụm chủ đề & tổng hợp tóm tắt ĐA NGUỒN (100% Local, Zero LLM API).

Giải quyết 2 vấn đề thực tế:
  1. Khi 1 trang báo bị chặn bot / nội dung cụt, bản tóm tắt đơn lẻ sẽ dỏm.
     Module này gom tất cả bài viết cùng sự kiện/chủ đề từ nhiều nguồn lại,
     bù đắp thông tin chéo giữa các nguồn.
  2. Thay vì copy summary của 1 bài đại diện, module trích xuất câu/dữ kiện
     độc lập trên toàn bộ cụm (khử trùng lặp kiểu MMR + ưu tiên đồng thuận
     giữa nhiều nguồn + giữ số liệu/CVE/CVSS/thực thể).
"""

from __future__ import annotations

import html
import math
import re
import unicodedata
import urllib.parse
from collections import Counter, defaultdict
from typing import Any


STOP_WORDS = {
    # Tiếng Việt
    "và", "của", "cho", "trong", "với", "tại", "nhà", "người", "ngày", "được", "là", "các", "những",
    "một", "nhiều", "này", "đó", "khi", "từ", "đã", "sẽ", "đang", "có", "thể", "về", "theo", "sau",
    "qua", "như", "nhưng", "hoặc", "nếu", "cũng", "rằng", "nên", "vào", "ra", "lên", "xuống", "nhất",
    "lại", "đến", "cùng", "bị", "vì", "do", "chỉ", "hơn", "rất", "đều", "vẫn", "đây", "nào", "nó",
    "họ", "chúng", "tôi", "bạn", "tin", "bài", "mới", "công", "nghệ", "thế", "giới", "việt", "nam",
    "cơ", "sự", "việc", "năm", "tháng", "tuần", "hôm", "nay", "sáng", "trưa", "chiều", "tối",
    # Tiếng Anh
    "the", "and", "for", "with", "that", "this", "from", "have", "has", "had", "were", "was", "are",
    "will", "would", "could", "should", "into", "over", "after", "before", "about", "their", "there",
    "they", "them", "more", "most", "also", "than", "then", "when", "where", "which", "while", "been",
    "your", "our", "its", "not", "but", "can", "all", "one", "two", "new", "said", "says", "how",
    "why", "what", "who", "you", "now", "out", "just", "like", "make", "made", "using", "used",
    "via", "into", "here", "report", "news", "update", "today", "week", "year",
}

SYNONYMS = {
    r"\bhoãn\b": "hủy",
    r"\bdời\b": "hủy",
    r"\bngừng\b": "hủy",
    r"\btrình làng\b": "ra_mắt",
    r"\bcông bố\b": "ra_mắt",
    r"\bgiới thiệu\b": "ra_mắt",
    r"\bphát hành\b": "ra_mắt",
    r"\blỗ hổng\b": "lỗ_hổng",
    r"\bbảo mật\b": "bảo_mật",
    r"\bmã độc\b": "mã_độc",
    r"\btrí tuệ nhân tạo\b": "ai",
    r"\bmô hình ngôn ngữ lớn\b": "llm",
    r"\bđiện thoại thông minh\b": "smartphone",
    r"\bdoanh thu\b": "tài_chính",
    r"\blợi nhuận\b": "tài_chính",
    r"\bcổ phiếu\b": "tài_chính",
    r"\bz fold\b": "galaxy_z_fold",
    r"\bz flip\b": "galaxy_z_flip",
}

KEY_ENTITIES = {
    "openai", "anthropic", "claude", "google", "gemini", "deepmind", "apple", "ios", "iphone",
    "microsoft", "windows", "azure", "copilot", "nvidia", "blackwell", "cuda", "amd", "intel",
    "tsmc", "qualcomm", "snapdragon", "samsung", "meta", "llama", "amazon", "aws", "tesla",
    "spacex", "starship", "deepseek", "qwen", "mistral", "hugging", "github", "linux", "ubuntu",
    "android", "chrome", "firefox", "cloudflare", "crowdstrike", "cisa", "nist", "kaspersky",
    "ransomware", "zero-day", "zeroday", "kubernetes", "docker", "python", "rust", "cursor",
}

BOILERPLATE_RE = re.compile(
    r"(read more|subscribe to|sign up for|all rights reserved|we use cookies|"
    r"cookie policy|privacy policy|terms of service|click here|follow us on|"
    r"share this article|đăng ký nhận bản tin|xem thêm:|nguồn:|theo dõi chúng tôi|"
    r"bản quyền thuộc|copyright ©|advertisement|sponsored content)",
    re.IGNORECASE,
)

CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE)
CVSS_RE = re.compile(r"\bCVSS(?:\s*v?\d(?:\.\d)?)?\s*:?\s*(\d{1,2}(?:\.\d)?)\b", re.IGNORECASE)
METRIC_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s*(?:%|usd|\$|tỷ|triệu|billion|million|thousand|gb|tb|mb|ghz|mhz|nm|ms|x|lần)\b",
    re.IGNORECASE,
)


def _strip_markup(raw: str | None) -> str:
    if not raw:
        return ""
    text = html.unescape(str(raw))
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _normalize_text(raw: str) -> str:
    text = unicodedata.normalize("NFC", raw.lower())
    for pat, repl in SYNONYMS.items():
        text = re.sub(pat, repl, text)
    return text


def extract_cves(text: str) -> set[str]:
    if not text:
        return set()
    return {m.upper() for m in CVE_RE.findall(text)}


def extract_tokens(text: str, include_bigrams: bool = False) -> list[str]:
    if not text:
        return []
    norm = _normalize_text(text)
    cves = [m.lower() for m in CVE_RE.findall(norm)]
    cleaned = re.sub(r"[^\w\s-]", " ", norm)
    words = []
    for w in cleaned.split():
        w = w.strip("-_")
        if len(w) < 2 or w in STOP_WORDS or w.isdigit():
            continue
        words.append(w)

    tokens = words + cves
    if include_bigrams and len(words) >= 2:
        for i in range(min(len(words) - 1, 24)):
            tokens.append(f"{words[i]}_{words[i + 1]}")
    return tokens


def _build_idf_map(docs_tokens: list[set[str]]) -> dict[str, float]:
    n = max(1, len(docs_tokens))
    df: Counter[str] = Counter()
    for tset in docs_tokens:
        for t in tset:
            df[t] += 1
    return {t: math.log((n + 1.0) / (freq + 0.5)) + 1.0 for t, freq in df.items()}


def _weighted_cosine(counter_a: Counter[str], counter_b: Counter[str], idf: dict[str, float]) -> float:
    if not counter_a or not counter_b:
        return 0.0
    common = set(counter_a.keys()) & set(counter_b.keys())
    if not common:
        return 0.0
    dot = sum((counter_a[t] * idf.get(t, 1.0)) * (counter_b[t] * idf.get(t, 1.0)) for t in common)
    norm_a = math.sqrt(sum((v * idf.get(t, 1.0)) ** 2 for t, v in counter_a.items()))
    norm_b = math.sqrt(sum((v * idf.get(t, 1.0)) ** 2 for t, v in counter_b.items()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _jaccard(set_a: set[str], set_b: set[str]) -> float:
    if not set_a or not set_b:
        return 0.0
    inter = len(set_a & set_b)
    if inter == 0:
        return 0.0
    return inter / len(set_a | set_b)


def _article_feature_bundle(article: dict[str, Any]) -> dict[str, Any]:
    title = _strip_markup(article.get("title") or "")
    orig_title = _strip_markup(article.get("original_title") or "")
    summary = _strip_markup(article.get("core_takeaway") or article.get("summary") or "")
    raw_entities = article.get("entities") or []
    entity_text = " ".join(str(e) for e in raw_entities if e)

    title_tokens = extract_tokens(f"{title} {orig_title}", include_bigrams=True)
    body_tokens = extract_tokens(f"{summary} {entity_text}", include_bigrams=False)

    vec: Counter[str] = Counter()
    for t in title_tokens:
        vec[t] += 2.2
    for t in body_tokens[:40]:
        vec[t] += 0.9

    token_set = set(title_tokens) | set(body_tokens[:30])
    cves = extract_cves(f"{title} {orig_title} {summary}")
    entities = {t for t in token_set if t in KEY_ENTITIES}
    for e in raw_entities:
        if isinstance(e, str) and len(e.strip()) >= 2:
            entities.add(e.strip().lower())

    return {
        "vec": vec,
        "title_set": set(extract_tokens(f"{title} {orig_title}", include_bigrams=False)),
        "token_set": token_set,
        "cves": cves,
        "entities": entities,
    }


def _split_clean_sentences(text: str) -> list[str]:
    clean = _strip_markup(text)
    if not clean:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[\w\"'“‘(\dÀ-ỹ])", clean)
    result = []
    for p in parts:
        s = re.sub(r"\s+", " ", p).strip()
        if len(s) < 35 or len(s) > 420:
            continue
        if len(s.split()) < 7:
            continue
        if BOILERPLATE_RE.search(s):
            continue
        result.append(s)
    return result


def _article_text_quality(article: dict[str, Any]) -> int:
    content = _strip_markup(article.get("content") or "")
    summary = _strip_markup(article.get("core_takeaway") or article.get("summary") or "")
    score = min(len(content), 4000) + min(len(summary), 600) * 2
    if article.get("thumbnail"):
        score += 200
    return score


def _synthesize_cluster(articles: list[dict[str, Any]], idf: dict[str, float]) -> dict[str, Any]:
    # Lead article: ưu tiên bài có nội dung đầy đủ nhất, mới nhất
    sorted_by_time = sorted(articles, key=lambda x: x.get("published_ts", 0), reverse=True)
    lead = max(sorted_by_time, key=_article_text_quality)

    # Thống kê nguồn độc lập
    sources = []
    seen_sources = set()
    for a in sorted_by_time:
        src_name = a.get("source") or "Unknown"
        if src_name not in seen_sources:
            seen_sources.add(src_name)
            link = a.get("link") or ""
            domain = ""
            try:
                domain = urllib.parse.urlparse(link).netloc
            except Exception:
                pass
            favicon = f"https://www.google.com/s2/favicons?domain={domain}&sz=64" if domain else ""
            sources.append({
                "name": src_name,
                "link": link,
                "favicon": favicon,
            })

    # Gom toàn bộ câu ứng viên từ mọi nguồn trong cụm
    candidates: list[dict[str, Any]] = []
    all_cves: set[str] = set()
    all_numbers: list[str] = []
    all_entities: Counter[str] = Counter()
    term_source_map: dict[str, set[str]] = defaultdict(set)

    for art in sorted_by_time:
        src_name = art.get("source") or "Unknown"
        title = _strip_markup(art.get("title") or "")
        all_cves.update(extract_cves(title))

        raw_chunks = []
        if art.get("highlights"):
            for hi in art.get("highlights"):
                if isinstance(hi, str):
                    raw_chunks.append(hi)
        if art.get("core_takeaway"):
            raw_chunks.append(art.get("core_takeaway"))
        if art.get("summary"):
            raw_chunks.append(art.get("summary"))
        if art.get("content"):
            raw_chunks.append(_strip_markup(art.get("content"))[:2200])

        seen_in_art = set()
        for chunk in raw_chunks:
            if not chunk:
                continue
            all_cves.update(extract_cves(chunk))
            for m in METRIC_RE.findall(chunk):
                if m not in all_numbers:
                    all_numbers.append(m)
            for s in _split_clean_sentences(chunk):
                key = s.lower()
                if key in seen_in_art:
                    continue
                seen_in_art.add(key)
                toks = set(extract_tokens(s, include_bigrams=False))
                if len(toks) < 4:
                    continue
                for t in toks:
                    term_source_map[t].add(src_name)
                    if t in KEY_ENTITIES:
                        all_entities[t] += 1
                candidates.append({
                    "text": s,
                    "source": src_name,
                    "tokens": toks,
                    "has_cve": bool(CVE_RE.search(s) or CVSS_RE.search(s)),
                    "has_metric": bool(METRIC_RE.search(s)),
                })

        for ent in art.get("entities") or []:
            if isinstance(ent, str) and ent.strip():
                all_entities[ent.strip()] += 1

    # Chấm điểm từng câu dựa trên: đồng thuận đa nguồn + dữ kiện + IDF
    num_sources = max(1, len(seen_sources))
    title_toks = set(extract_tokens(lead.get("title") or "", include_bigrams=False))

    for cand in candidates:
        toks = cand["tokens"]
        # Điểm đồng thuận: số nguồn khác nhau cùng nhắc tới các từ khóa trong câu
        consensus_hits = sum(1 for t in toks if len(term_source_map.get(t, ())) >= 2)
        consensus_ratio = consensus_hits / max(1, len(toks))
        idf_score = sum(idf.get(t, 1.0) for t in toks) / math.sqrt(len(toks))
        title_sim = _jaccard(toks, title_toks)
        fact_bonus = (1.3 if cand["has_cve"] else 0.0) + (0.85 if cand["has_metric"] else 0.0)
        corroborating = max((len(term_source_map.get(t, ())) for t in toks), default=1)

        cand["corroborating_count"] = min(corroborating, num_sources)
        cand["is_consensus"] = num_sources >= 2 and consensus_ratio >= 0.25
        cand["score"] = (
            consensus_ratio * 3.8
            + idf_score * 0.85
            + title_sim * 1.8
            + fact_bonus
        )

    candidates.sort(key=lambda c: c["score"], reverse=True)

    # Chọn tối đa 5 ý chính khử trùng lặp & ưu tiên đa dạng nguồn (MMR)
    selected: list[dict[str, Any]] = []
    source_used: Counter[str] = Counter()
    max_points = 5 if num_sources >= 2 else 4

    for _ in range(max_points):
        best_cand = None
        best_mmr = -1e9
        for cand in candidates:
            if cand in selected:
                continue
            max_dup = max((_jaccard(cand["tokens"], s["tokens"]) for s in selected), default=0.0)
            if max_dup >= 0.55:
                continue
            diversity_penalty = 0.65 * source_used[cand["source"]]
            mmr = cand["score"] - (max_dup * 2.5) - diversity_penalty
            if mmr > best_mmr:
                best_mmr = mmr
                best_cand = cand
        if best_cand is None:
            break
        selected.append(best_cand)
        source_used[best_cand["source"]] += 1

    highlights = [c["text"] for c in selected]
    synthesis_points = [
        {
            "text": c["text"],
            "source": c["source"],
            "is_consensus": c["is_consensus"],
            "corroborating_count": c["corroborating_count"],
        }
        for c in selected
    ]

    if highlights:
        # Bản tóm tắt tổng hợp: ghép 2 câu tốt nhất để đọc lướt nhanh
        synthesized_summary = " ".join(highlights[:2])
    else:
        synthesized_summary = _strip_markup(lead.get("summary") or lead.get("title") or "")

    # Tính điểm đồng thuận / độ tin cậy (0-100)
    consensus_score = 45.0
    consensus_score += min(32.0, (num_sources - 1) * 16.0)
    if all_cves:
        consensus_score += 8.0
    if all_numbers:
        consensus_score += min(10.0, len(all_numbers) * 2.5)
    if any(p["is_consensus"] for p in synthesis_points):
        consensus_score += 5.0
    consensus_score = round(min(99.0, consensus_score), 1)

    return {
        "id": lead.get("id"),
        "title": lead.get("title", ""),
        "summary": synthesized_summary,
        "highlights": highlights,
        "synthesis_points": synthesis_points,
        "key_facts": {
            "cves": sorted(all_cves)[:6],
            "numbers": all_numbers[:8],
            "entities": [e for e, _ in all_entities.most_common(8)],
        },
        "consensus_score": consensus_score,
        "source_count": len(seen_sources),
        "article_count": len(articles),
        "published": lead.get("published"),
        "published_ts": max((a.get("published_ts", 0) for a in articles), default=0),
        "lead_article": lead,
        "articles": sorted_by_time,
        "sources": sources,
        "is_hot": len(seen_sources) >= 2,
    }


def synthesize_trending_topics(articles: list[dict[str, Any]], sim_threshold: float = 0.24) -> list[dict[str, Any]]:
    """
    Gom cụm bài viết cùng chủ đề/sự kiện dựa trên IDF-weighted Title+Summary+Entity+CVE
    và tổng hợp bản tóm tắt đa nguồn cho từng cụm.
    """
    if not articles:
        return []

    sorted_articles = sorted(articles, key=lambda x: x.get("published_ts", 0), reverse=True)
    bundles = [_article_feature_bundle(a) for a in sorted_articles]
    idf = _build_idf_map([b["token_set"] for b in bundles])

    clusters: list[dict[str, Any]] = []
    for art, bundle in zip(sorted_articles, bundles):
        best_cluster = None
        best_sim = 0.0

        for cluster in clusters:
            # 1. Trùng mã CVE -> chắc chắn cùng 1 chủ đề bảo mật
            if bundle["cves"] and cluster["cves"] and (bundle["cves"] & cluster["cves"]):
                best_cluster = cluster
                best_sim = 1.0
                break

            cos_sim = _weighted_cosine(bundle["vec"], cluster["centroid"], idf)
            title_jac = _jaccard(bundle["title_set"], cluster["title_union"])
            shared_entities = bundle["entities"] & cluster["entities"]
            entity_bonus = min(0.18, 0.07 * len(shared_entities)) if shared_entities else 0.0

            sim = cos_sim * 0.65 + title_jac * 0.35 + entity_bonus
            if sim > best_sim:
                best_sim = sim
                best_cluster = cluster

        if best_cluster is not None and best_sim >= sim_threshold:
            best_cluster["articles"].append(art)
            for k, v in bundle["vec"].items():
                best_cluster["centroid"][k] += v
            best_cluster["title_union"].update(bundle["title_set"])
            best_cluster["cves"].update(bundle["cves"])
            best_cluster["entities"].update(bundle["entities"])
        else:
            clusters.append({
                "articles": [art],
                "centroid": Counter(bundle["vec"]),
                "title_union": set(bundle["title_set"]),
                "cves": set(bundle["cves"]),
                "entities": set(bundle["entities"]),
            })

    topics = [_synthesize_cluster(c["articles"], idf) for c in clusters]
    # Ưu tiên cụm nóng đa nguồn lên trước, sau đó theo điểm đồng thuận & thời gian mới nhất
    topics.sort(
        key=lambda t: (t["is_hot"], t["source_count"], t["consensus_score"], t["published_ts"]),
        reverse=True,
    )
    return topics
