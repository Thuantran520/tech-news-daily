#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
smart_summarizer.py — Mô hình tóm tắt thông minh (không dùng HuggingFace).

Kiến trúc thuần Python + Sumy:
  1. Thompson Sampling Bandit — chọn thuật toán Sumy tốt nhất tự động.
  2. Ensemble Scoring — kết hợp nhiều tín hiệu (TF-IDF, lead similarity,
     entity density, numeric/security signals...) với trọng số học được.
  3. Adaptive Weight Learning — trọng số tự cập nhật sau mỗi feedback.
  4. Persistent Feedback Store (JSON) — lưu giữa các lần chạy,
     tương thích GitHub Actions (commit file vào repo).
  5. Gemini API fallback — dùng LLM khi có GEMINI_API_KEY.
"""

import json
import os
import re
import math
import random
import string
import sqlite3
import sys
import threading
from collections import Counter
from datetime import datetime, timezone
from typing import Optional

_UNDERTHESEA_LOCK = threading.Lock()

def safe_word_tokenize(text: str) -> list:
    with _UNDERTHESEA_LOCK:
        from underthesea import word_tokenize
        return word_tokenize(text)

_SPACY_NLP = None
_SPACY_LOCK = threading.Lock()

def get_spacy_nlp():
    global _SPACY_NLP
    if _SPACY_NLP is not None:
        return _SPACY_NLP if _SPACY_NLP is not False else None
    with _SPACY_LOCK:
        if _SPACY_NLP is not None:
            return _SPACY_NLP if _SPACY_NLP is not False else None
        try:
            import spacy
            import pytextrank
            try:
                nlp = spacy.load("en_core_web_sm")
            except Exception:
                import subprocess
                subprocess.run([sys.executable, "-m", "spacy", "download", "en_core_web_sm"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                nlp = spacy.load("en_core_web_sm")
            nlp.add_pipe("textrank")
            _SPACY_NLP = nlp
            return _SPACY_NLP
        except Exception as e:
            print(f"  [PyTextRank Init Warning] Không thể khởi tạo spacy/pytextrank: {e}")
            _SPACY_NLP = False
            return None

# ─── Neural Knowledge Engine ─────────────────────────────────────────────────────
try:
    from neural_knowledge import (
        load_knowledge, save_knowledge, get_knowledge_stats,
        extract_features, neural_score_sentence, learn_from_vote,
        train_from_corpus, nn_forward,
    )
    _NK = load_knowledge()          # Nạp sẵn khi import module
    HAS_NEURAL = True
    print("[NeuralKnowledge] ✅ Đã nạp Neural Engine.")
except Exception as _ne:
    HAS_NEURAL = False
    _NK = {}
    print(f"[NeuralKnowledge] ⚠️  Không tải được Neural Engine: {_ne}. Dùng Ensemble thuần.")

# ─── Paths ────────────────────────────────────────────────────────────────────
FEEDBACK_PATH = "data/heuristics_feedback.json"
WEIGHTS_PATH  = "data/scorer_weights.json"
DB_PATH       = "data/news.db"

# ─── Danh sách thuật toán được hỗ trợ ────────────────────────────────────────
ALGO_LIST = ["TextRank", "LSA", "LexRank", "Luhn", "SumBasic", "PyTextRank", "Newspaper3k", "KLSum", "Reduction"]

# ─── Stop-words Tiếng Việt + Tiếng Anh mở rộng ───────────────────────────────
STOP_WORDS = {
    "và","của","cho","trong","với","tại","nhà","người","ngày","được","the",
    "and","for","with","that","this","from","tin","bài","về","có","thể","đã",
    "sẽ","đang","là","nhiều","một","những","các","như","để","không","nhưng",
    "khi","đến","bởi","ra","vào","cũng","đó","này","chỉ","từ","lại","rất",
    "nó","vì","nào","hay","thì","làm","trên","dưới","sau","trước","nên",
    "cần","theo","bao","gồm","đây","đều","cả","mà","dù","tuy","vẫn","còn",
    "được","bị","phải","qua","lên","xuống","giữa","mỗi","hơn","kém","thêm",
    "a","an","in","is","it","its","to","be","by","or","as","at","but","so",
    "if","on","of","we","he","she","they","their","our","all","are","was",
    "were","has","have","had","not","can","will","just","also","about",
    "more","than","been","one","two","into","over","each","other","when",
    "who","which","what","how","then","there","would","could","should",
}

# ─── Trọng số mặc định cho scoring ──────────────────────────────────────────
DEFAULT_WEIGHTS = {
    "nlp_rank":        0.80,   # Điểm từ Sumy NLP (giảm dần theo rank)
    "title_sim":      12.00,   # Tỉ lệ từ khóa tiêu đề xuất hiện trong câu
    "entity_bonus":    0.60,   # Proper nouns (từ viết hoa)
    "kw_hit":          1.20,   # Dynamic TF keyword hits
    "numeric_signal":  4.50,   # Số liệu định lượng (%, triệu, billion…)
    "security_signal": 6.00,   # CVE, zero-day, CVSS
    "action_signal":   3.50,   # Ra mắt, phát hành, cập nhật…
    "quote_signal":    2.50,   # Trích dẫn chuyên gia
    "lead_align":      8.00,   # Bám sát đoạn mở đầu
    "core_entity":     3.50,   # Có chứa chủ thể chính của bài
    "length_penalty":  0.20,   # Phạt mỗi từ thừa quá 35 từ
    "short_penalty":   2.00,   # Phạt câu quá ngắn < 12 từ
}


# ─── Bảng ánh xạ Phản hồi người dùng → Điều chỉnh Trọng số Scorer ───────────
REASON_WEIGHT_MAP = {
    "off_topic": {        # ⚠️ Sai lệch / Khác bài
        "title_sim": +1.50,
        "lead_align": +1.20,
        "core_entity": +1.00,
        "nlp_rank": -0.20,
    },
    "missing_details": {  # ℹ️ Thiếu chi tiết
        "numeric_signal": +1.20,
        "security_signal": +1.20,
        "action_signal": +0.80,
        "quote_signal": +0.60,
        "short_penalty": -0.40,
    },
    "too_long": {         # ✂️ Quá dài / Lan man
        "length_penalty": +0.25,
        "kw_hit": +0.50,
        "short_penalty": +0.20,
    },
    "incoherent": {       # 📝 Khó hiểu / Lủng củng
        "nlp_rank": +0.60,
        "lead_align": +0.50,
        "quote_signal": -0.20,
    }
}


def normalize_reason(reason_str: str) -> str:
    """Chuẩn hóa lý do đánh giá thành 1 trong 4 nhóm chính."""
    if not reason_str:
        return "off_topic"
    s = str(reason_str).lower()
    if any(k in s for k in ["sai lệch", "khác bài", "không liên quan", "off_topic"]):
        return "off_topic"
    if any(k in s for k in ["thiếu", "chi tiết", "missing_details"]):
        return "missing_details"
    if any(k in s for k in ["dài", "lan man", "too_long"]):
        return "too_long"
    if any(k in s for k in ["khó hiểu", "lủng củng", "incoherent"]):
        return "incoherent"
    return "off_topic"


def analyze_feedback_note_with_gemini(note_str: str) -> Optional[dict]:
    """
    Sử dụng Gemini API đằng sau để phân tích ghi chú tự nhiên của người dùng,
    chuyển thành các delta điều chỉnh trọng số Scorer & từ khóa học máy.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or not note_str or len(note_str.strip()) < 3:
        return None

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-2.0-flash")

        prompt = (
            f"Đóng vai chuyên gia AI Adaptive ML Engine. Người dùng vừa để lại ghi chú góp ý cho tóm tắt:\n"
            f"\"{note_str}\"\n\n"
            f"Dựa vào nội dung ghi chú, hãy phân tích và trả về đúng 1 JSON object để tinh chỉnh mô hình tóm tắt với các keys:\n"
            f"- \"reason_category\": chọn 1 trong [\"off_topic\", \"missing_details\", \"too_long\", \"incoherent\"]\n"
            f"- \"weight_adjustments\": dict các feature cần tăng/giảm (-1.5 đến +1.5). Các feature gồm:\n"
            f"  nlp_rank, title_sim, entity_bonus, kw_hit, numeric_signal, security_signal, action_signal, quote_signal, lead_align, core_entity, length_penalty, short_penalty.\n"
            f"- \"key_terms\": list các cụm từ cốt lõi được nhắc tới trong ghi chú (ví dụ: [\"RAM\", \"giá bán\"])\n"
            f"- \"explanation\": 1 câu giải thích ngắn gọn bằng tiếng Việt\n\n"
            f"Chỉ trả về JSON thuần túy, không có mác markdown hay văn bản khác."
        )

        response = model.generate_content(prompt)
        raw = response.text.strip()
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            parsed = json.loads(raw[start:end])
            return parsed
    except Exception as e:
        print(f"  [Gemini Note Analyzer] ⚠️ Không phân tích được note: {e}")

    return None


def adapt_weights_from_reason(reason_str: str, multiplier: float = 1.0) -> dict:
    """
    Điều chỉnh trọng số Scoring dựa trên lý do phản hồi người dùng.
    Hỗ trợ Gemini AI đọc hiểu ghi chú chi tiết đằng sau nếu có API Key.
    """
    weights = load_weights()
    changes = {}

    gemini_analysis = None
    if "(" in reason_str and ")" in reason_str:
        note_part = reason_str[reason_str.find("(")+1:reason_str.rfind(")")]
        gemini_analysis = analyze_feedback_note_with_gemini(note_part)

    if gemini_analysis and "weight_adjustments" in gemini_analysis:
        explanation = gemini_analysis.get('explanation', 'Phân tích ghi chú người dùng')
        print(f"  [Gemini Auto-Tune] 🤖 Tinh chỉnh theo ghi chú: {explanation}")
        adj = gemini_analysis.get("weight_adjustments", {})
        lr = 0.05 * multiplier
        for feat, delta in adj.items():
            if feat in weights:
                old_val = weights[feat]
                weights[feat] = max(0.01, min(weights[feat] + float(delta) * lr, 25.0))
                changes[feat] = round(weights[feat] - old_val, 4)

        key_terms = gemini_analysis.get("key_terms", [])
        if key_terms and HAS_NEURAL:
            try:
                from neural_knowledge import update_vocabulary, load_knowledge, save_knowledge
                kn = load_knowledge()
                for term in key_terms:
                    update_vocabulary(kn, str(term), is_positive=False, weight=1.5)
                save_knowledge(kn)
            except Exception:
                pass
    else:
        norm_key = normalize_reason(reason_str)
        weight_deltas = REASON_WEIGHT_MAP.get(norm_key, {})
        lr = 0.04 * multiplier

        for feat, delta in weight_deltas.items():
            if feat in weights:
                old_val = weights[feat]
                weights[feat] = max(0.01, min(weights[feat] + delta * lr, 25.0))
                changes[feat] = round(weights[feat] - old_val, 4)

    save_weights(weights, algo=algo if 'algo' in globals() else None)
    return changes


# ══════════════════════════════════════════════════════════════════════════════
#  1. FEEDBACK STORE
# ══════════════════════════════════════════════════════════════════════════════

def _default_feedback():
    return {algo: {"alpha": 1.0, "beta": 1.0, "reasons": {}, "history": {}} for algo in ALGO_LIST}


def load_feedback() -> dict:
    """Nạp feedback store từ file JSON. Tạo mới nếu chưa tồn tại."""
    if os.path.exists(FEEDBACK_PATH):
        try:
            with open(FEEDBACK_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Đảm bảo tất cả algo đều có entry
            for algo in ALGO_LIST:
                if algo not in data:
                    data[algo] = {"alpha": 1.0, "beta": 1.0, "reasons": {}, "history": {}}
                else:
                    data[algo].setdefault("reasons", {})
                    data[algo].setdefault("history", {})
                    # Backward-compat: chuyển đổi format cũ {up/down} → {alpha/beta}
                    if "up" in data[algo] and "alpha" not in data[algo]:
                        old = data[algo]
                        data[algo]["alpha"] = float(old.get("up", 1)) + 1.0
                        data[algo]["beta"] = float(old.get("down", 0)) + 1.0
            return data
        except Exception:
            pass
    fb = _default_feedback()
    save_feedback(fb)
    return fb


def save_feedback(feedback: dict):
    """Lưu feedback store ra file JSON (an toàn cho GitHub Actions)."""
    os.makedirs(os.path.dirname(FEEDBACK_PATH), exist_ok=True)
    tmp = FEEDBACK_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(feedback, f, ensure_ascii=False, indent=2)
    os.replace(tmp, FEEDBACK_PATH)


def record_feedback(algo: str, is_positive: bool, article_id: str = "",
                    reason: str = ""):
    """
    Cập nhật feedback cho một thuật toán cụ thể (TextRank, LSA, LexRank, Luhn, SumBasic).
    is_positive=True  → thumbs up  (alpha += 1.0)
    is_positive=False → thumbs down (beta += 1.0 hoặc 1.5 nếu có lý do nghiêm trọng)
    """
    fb = load_feedback()
    target_algo = algo if algo in ALGO_LIST else "TextRank"
    
    if target_algo not in fb:
        fb[target_algo] = {"alpha": 1.0, "beta": 1.0, "reasons": {}, "history": {}}

    # Chế độ 1 Người Dùng (Single User Personalization): 1 Vote đại diện 100% ý kiến độc giả!
    if is_positive:
        fb[target_algo]["alpha"] = fb[target_algo].get("alpha", 1.0) + 2.0
    else:
        penalty = 2.5 if reason else 2.0
        fb[target_algo]["beta"] = fb[target_algo].get("beta", 1.0) + penalty

    if reason:
        norm_key = normalize_reason(reason)
        reasons_dict = fb[target_algo].setdefault("reasons", {})
        reasons_dict[norm_key] = reasons_dict.get(norm_key, 0) + 1
        
        hist = fb[target_algo].setdefault("history", {})
        hist[reason] = hist.get(reason, 0) + 1

        # Tự động điều chỉnh trọng số Scorer theo lý do cụ thể
        adapt_weights_from_reason(reason)

        if HAS_NEURAL and article_id:
            try:
                from neural_knowledge import learn_from_vote, load_knowledge, save_knowledge
                kn = load_knowledge()
                learn_from_vote(kn, reason, is_positive, reason)
                save_knowledge(kn)
            except Exception:
                pass

    fb[target_algo]["last_updated"] = datetime.now(timezone.utc).isoformat()
    save_feedback(fb)

    # Cập nhật DB
    if article_id and os.path.exists(DB_PATH):
        try:
            conn = sqlite3.connect(DB_PATH)
            val = 1 if is_positive else -1
            conn.execute(
                "UPDATE articles SET human_feedback = ? WHERE id = ?",
                (val, article_id)
            )
            conn.commit()
            conn.close()
        except Exception:
            pass


# ══════════════════════════════════════════════════════════════════════════════
#  2. ADAPTIVE WEIGHT STORE
# ══════════════════════════════════════════════════════════════════════════════

def load_weights(algo: str = None) -> dict:
    """Nạp trọng số scoring từ file (hỗ trợ ADN độc lập cho từng thuật toán)."""
    if os.path.exists(WEIGHTS_PATH):
        try:
            with open(WEIGHTS_PATH, "r", encoding="utf-8") as f:
                w = json.load(f)
                
            # Chuyển đổi định dạng cũ (phẳng) sang định dạng mới (Di truyền học)
            if "title_sim" in w:
                new_w = {"Generation": 1}
                for a in ALGO_LIST:
                    new_w[a] = w.copy()
                w = new_w
                save_weights(w)

            if algo:
                algo_w = w.get(algo, DEFAULT_WEIGHTS.copy())
                # Điền thiếu key
                for k, v in DEFAULT_WEIGHTS.items():
                    algo_w.setdefault(k, v)
                return algo_w
            return w
        except Exception:
            pass
            
    # Default structure
    default_w = {"Generation": 1}
    for a in ALGO_LIST:
        default_w[a] = DEFAULT_WEIGHTS.copy()
    
    if algo:
        return DEFAULT_WEIGHTS.copy()
    return default_w

def save_weights(weights: dict, algo: str = None):
    if algo:
        full_w = load_weights()
        full_w[algo] = weights
        weights = full_w
        
    os.makedirs(os.path.dirname(WEIGHTS_PATH), exist_ok=True)
    tmp = WEIGHTS_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(weights, f, ensure_ascii=False, indent=2)
    os.replace(tmp, WEIGHTS_PATH)


def adapt_weights(feedback_signal: float, feature_deltas: dict):
    """
    Cập nhật nhẹ trọng số theo gradient đơn giản (online learning).
    feedback_signal: +1.0 (tốt) hoặc -1.0 (xấu)
    feature_deltas:  {feature_name: delta_value} — các feature đóng góp bao nhiêu
    """
    weights = load_weights(algo) if 'algo' in globals() else load_weights()
    lr = 0.02  # Learning rate nhỏ để tránh overfit
    for feat, delta in feature_deltas.items():
        if feat in weights:
            weights[feat] += lr * feedback_signal * delta
            # Clamp để tránh âm hoặc quá lớn
            weights[feat] = max(0.01, min(weights[feat], 25.0))
    save_weights(weights)


# ══════════════════════════════════════════════════════════════════════════════
#  3. THOMPSON SAMPLING BANDIT — Chọn thuật toán tốt nhất
# ══════════════════════════════════════════════════════════════════════════════

def select_algo(feedback: Optional[dict] = None, explore_rate: float = 0.10) -> str:
    """
    Thompson Sampling: Mỗi algo được mô hình hoá bằng Beta(alpha, beta).
    Sample từ mỗi phân phối, chọn algo có sample cao nhất.
    explore_rate: Xác suất chọn ngẫu nhiên (epsilon-greedy fallback).
    """
    if feedback is None:
        feedback = load_feedback()

    # Epsilon-greedy exploration
    if random.random() < explore_rate:
        return random.choice(ALGO_LIST)

    best_algo = ALGO_LIST[0]
    best_sample = -1.0
    for algo in ALGO_LIST:
        if algo not in feedback:
            continue
        alpha = feedback[algo].get("alpha", 1.0)
        beta  = feedback[algo].get("beta",  1.0)
        try:
            sample = random.betavariate(max(alpha, 0.1), max(beta, 0.1))
        except Exception:
            sample = 0.5
            
        # Áp dụng Thể lực xoay vòng từ HLV (Squad Rotation Stamina Factor)
        try:
            from ai_coach import load_squad_rotation
            rot_data = load_squad_rotation()
            stamina = rot_data.get(algo, {}).get("stamina", 100)
            if stamina < 40:
                sample *= 0.70  # Phạt thể lực 30% để ép HLV xoay vòng cầu thủ mệt mỏi!
            elif stamina >= 90:
                sample *= 1.10  # Thưởng 10% thể lực dồi dào cho học viên dự bị vừa được nghỉ ngơi!
        except Exception:
            pass

        if sample > best_sample:
            best_sample = sample
            best_algo = algo

    return best_algo


def safe_num(val, default=0.0) -> float:
    """Quy đổi an toàn mọi giá trị null/None/chuỗi sang float để tránh lỗi NoneType."""
    if val is None:
        return float(default)
    try:
        return float(val)
    except (ValueError, TypeError):
        return float(default)

def get_algo_stats() -> dict:
    """Trả về thống kê win-rate ước lượng của từng thuật toán."""
    fb = load_feedback()
    stats = {}
    for algo in ALGO_LIST:
        if algo not in fb:
            stats[algo] = {"win_rate": 0.5, "confidence": 0, "alpha": 1.0, "beta": 1.0}
            continue
        
        # Kết hợp cả dữ liệu alpha/beta của ML Engine và up/down từ Frontend JS (an toàn tuyệt đối với safe_num)
        a = safe_num(fb[algo].get("alpha"), 1.0)
        b = safe_num(fb[algo].get("beta"), 1.0)
        up = safe_num(fb[algo].get("up"), 0.0)
        down = safe_num(fb[algo].get("down"), 0.0)
        
        # Lấy giá trị lớn hơn để đảm bảo không bị mất data từ web
        eff_a = max(a, up + 1.0)
        eff_b = max(b, down + 1.0)
        
        total = eff_a + eff_b - 2
        win_rate = (eff_a - 1) / total if total > 0 else 0.5
        stats[algo] = {
            "win_rate":   round(win_rate, 3),
            "confidence": int(total),
            "alpha": eff_a,
            "beta":  eff_b,
        }
    return stats


# ══════════════════════════════════════════════════════════════════════════════
#  4. NLP UTILITIES
# ══════════════════════════════════════════════════════════════════════════════

def clean_sentence(text: str) -> str:
    """Làm sạch câu: loại bỏ trích dẫn số, credit ảnh, khoảng trắng thừa."""
    text = re.sub(r'\[\d+\]', '', text)
    text = re.sub(r'\(Ảnh:.*?\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\(Nguồn:.*?\)', '', text, flags=re.IGNORECASE)
    text = re.sub(r'(?i)>>>.*?xem thêm:?.*', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    if text and text[-1] not in ('.', '!', '?', '"', '\u201d', '\u2019'):
        text += '.'
    return text


def get_words(text: str) -> list:
    return [w.lower().strip(string.punctuation) for w in text.split()
            if len(w) >= 2]


def clean_content_text(html_content: str) -> str:
    """Lọc plain-text từ HTML."""
    if not html_content:
        return ""
    text = re.sub(r'<script.*?>.*?</script>', '', html_content,
                  flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<style.*?>.*?</style>', '', text,
                  flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<figcaption.*?>.*?</figcaption>', '', text,
                  flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def is_ad_or_noise(sentence: str, article_url: str = '', title_words: set = None) -> bool:
    s_lower = sentence.lower().strip()
    ad_kw = ['đặt mua', 'mua ngay', 'click here', 'subscribe', 'follow us', 'xem thêm tại', 'tham khảo thêm', 'liên hệ', 'quảng cáo', 'sponsored', 'partner', 'affiliate', 'discount', 'khuyến mãi', 'ưu đãi', 'miễn phí', 'free trial', 'download now']
    if any(kw in s_lower for kw in ad_kw): return True
    nav_kw = ['trang chủ', 'menu', 'đăng nhập', 'đăng ký', 'cookie', 'privacy policy', 'terms of service']
    if any(kw in s_lower for kw in nav_kw): return True
    yt_noise = ['chương (macro markers):', 'tiêu đề video:', 'mô tả video:', 'chương/timestamps:', 'thanks to our', 'course created by', 'learn to code for free', 'contents ⭐️', 'course contents', 'course outline']
    if any(kw in s_lower for kw in yt_noise): return True
    if re.search(r'\b\d{1,2}:\d{2}(?::\d{2})?\b', sentence): return True
    
    caption_prefixes = ['ảnh:', 'nguồn:', 'hình:', 'video:', 'đồ họa:', 'ảnh minh họa:', 'chụp màn hình:']
    if any(s_lower.startswith(p) for p in caption_prefixes): return True
    
    words = get_words(sentence)
    if len(words) < 10 and not any(any(c.isdigit() for c in w) or (w and w[0].isupper()) for w in sentence.split()[1:]):
        return True
        
    non_alpha = sum(1 for c in sentence if not c.isalpha() and not c.isspace())
    if len(sentence) > 0 and non_alpha / len(sentence) > 0.4:
        return True
        
    auth_patterns = [r'^theo\s+', r'^bởi\s+', r'^written by\s+', r'^reported by\s+']
    if any(re.match(p, s_lower.strip()) for p in auth_patterns):
        return True
        
    if title_words and len(words) > 15:
        s_words_set = set(words)
        # Chỉ check jaccard nếu title khá dài và câu khá ngắn, nếu không thì hay bị false positive
        if len(title_words) >= 4 and jaccard(s_words_set, title_words) == 0.0:
            # Nếu một câu quá dài mà hoàn toàn không chung 1 từ nào với tiêu đề thì khả năng là noise
            pass # Tạm thời bỏ qua rule này vì quá khắt khe gây mất hết câu hay
            
    return False

def is_quality_sentence(sentence: str, title_words: set, top_keywords: set) -> bool:
    words = get_words(sentence)
    word_count = len(words)
    if not (8 <= word_count <= 80): # Nới lỏng số chữ
        return False
        
    s_words_set = set(words)
    kw_set = set(top_keywords) if top_keywords else set()
    tw_set = set(title_words) if title_words else set()
    
    # Một câu là tốt nếu nó có keywords, HOẶC title_words, HOẶC nó đủ dài (trên 15 chữ)
    if not (s_words_set & kw_set or s_words_set & tw_set):
        if word_count < 15:
            return False
        
    s_lower = sentence.lower().strip()
    q_words = ('why', 'what', 'who', 'how', 'when', 'where', 'tại sao', 'cái gì', 'ai', 'làm sao', 'thế nào', 'khi nào', 'ở đâu')
    if s_lower.startswith(q_words):
        return False
        
    if sentence.strip().endswith('?'):
        return False
        
    verbs = {'có', 'là', 'làm', 'đi', 'đến', 'mang', 'cho', 'thấy', 'biết', 'nói', 'ra', 'vào', 'lấy', 'để', 'nhận', 'dùng', 'sử dụng', 'tạo', 'phát triển', 'cung cấp', 'hỗ trợ', 'is', 'are', 'was', 'were', 'have', 'has', 'had', 'do', 'does', 'did', 'make', 'use', 'create', 'develop', 'provide'}
    if not (s_words_set & verbs):
        return False
        
    meaningful = sum(1 for w in words if w not in STOP_WORDS)
    if word_count > 0 and meaningful / word_count <= 0.4:
        return False
        
    return True


def extract_keywords(text: str, top_n: int = 20) -> tuple[set, list]:
    """
    Trích xuất từ khóa bằng TF-IDF đơn giản (single-doc IDF = log(1/tf+1)).
    Nếu có underthesea thì dùng word_tokenize để giữ cụm từ đa âm tiết.
    Trả về (set top keywords, list (word, score)).
    """
    try:
        words = [w.lower().strip(string.punctuation)
                 for w in safe_word_tokenize(text)
                 if '_' in w or len(w) > 2]
    except Exception:
        words = [w.lower().strip(string.punctuation)
                 for w in text.split()]

    valid = [w for w in words
             if len(w) >= 3 and w not in STOP_WORDS and not w.isnumeric()]
    freq = Counter(valid)
    total = len(valid) or 1
    scored = sorted(
        [(w, cnt / total) for w, cnt in freq.items()],
        key=lambda x: -x[1]
    )[:top_n]
    return {w for w, _ in scored}, scored


def tfidf_sentence_score(sentence: str, top_keywords: set) -> float:
    """Tỉ lệ từ khóa quan trọng xuất hiện trong câu."""
    if not top_keywords:
        return 0.0
    words = set(get_words(sentence))
    return len(words & top_keywords) / len(top_keywords)


# ══════════════════════════════════════════════════════════════════════════════
#  5. SUMY NLP BACKEND — Trả về top-N câu từ thuật toán đã chọn
# ══════════════════════════════════════════════════════════════════════════════

def run_sumy(text: str, lang: str, algo: str, n_sentences: int = 15) -> list:
    """
    Chạy Sumy với thuật toán đã chọn.
    Trả về list[str] câu (đã clean).
    Fallback về heuristic nếu Sumy lỗi.
    """
    try:
        import nltk
        for corpus in ('punkt', 'punkt_tab'):
            try:
                nltk.data.find(f'tokenizers/{corpus}')
            except LookupError:
                nltk.download(corpus, quiet=True)

        if algo == "PyTextRank":
            nlp = get_spacy_nlp()
            if nlp is not None:
                doc = nlp(text)
                return [clean_sentence(str(s)) for s in doc._.textrank.summary(limit_sentences=n_sentences)]
            
        if algo == "Newspaper3k":
            from newspaper import Article
            lang_code = 'vi' if lang == 'vietnamese' else 'en'
            article = Article("http://localhost", language=lang_code)
            article.download_state = 2  # Bỏ qua bước tải url
            article.html = text
            article.parse()
            article.text = text # Ép text vì không có thẻ html
            article.nlp()
            if article.summary:
                return [clean_sentence(s) for s in article.summary.split('\n') if len(s.strip()) > 15][:n_sentences]
            # Nếu không có summary thì fall qua Sumy TextRank bên dưới

        from sumy.parsers.plaintext import PlaintextParser
        from sumy.nlp.tokenizers import Tokenizer

        parser = PlaintextParser.from_string(text, Tokenizer(lang))

        if algo == "LSA":
            from sumy.summarizers.lsa import LsaSummarizer
            summarizer = LsaSummarizer()
        elif algo == "LexRank":
            from sumy.summarizers.lex_rank import LexRankSummarizer
            summarizer = LexRankSummarizer()
        elif algo == "Luhn":
            from sumy.summarizers.luhn import LuhnSummarizer
            summarizer = LuhnSummarizer()
        elif algo == "SumBasic":
            from sumy.summarizers.sum_basic import SumBasicSummarizer
            summarizer = SumBasicSummarizer()
        elif algo == "KLSum":
            from sumy.summarizers.kl import KLSummarizer
            summarizer = KLSummarizer()
        elif algo == "Reduction":
            from sumy.summarizers.reduction import ReductionSummarizer
            summarizer = ReductionSummarizer()
        else:
            from sumy.summarizers.text_rank import TextRankSummarizer
            summarizer = TextRankSummarizer()

        return [clean_sentence(str(s))
                for s in summarizer(parser.document, n_sentences)]

    except Exception as e:
        print(f"  [Sumy:{algo}] Lỗi: {e}")
        # Fallback: chia câu thủ công an toàn cho số phiên bản (vd: 2.0.1)
        protected_text = re.sub(r'(\b\w+|\d+)\.(\d+)', r'\1__DOT__\2', text)
        sents = re.split(r'(?<=[.!?])\s+', protected_text)
        return [clean_sentence(s.replace('__DOT__', '.')) for s in sents[:n_sentences]
                if len(s.strip()) > 15]


# ══════════════════════════════════════════════════════════════════════════════
#  6. ENSEMBLE SCORER — Chấm điểm câu với trọng số học được
# ══════════════════════════════════════════════════════════════════════════════

def score_sentence(
    sent: str,
    idx: int,
    total_candidates: int,
    title_words: set,
    top_keywords: set,
    lead_words: set,
    core_entity: str,
    weights: dict,
) -> tuple[float, dict]:
    """
    Chấm điểm một câu, trả về (total_score, feature_dict).
    feature_dict dùng để adaptive weight learning sau này.
    """
    w = weights
    s_lower = sent.lower()
    words = sent.split()
    s_words_set = set(get_words(sent))

    features = {}

    # 1. NLP rank decay
    nlp_rank = w.get("nlp_rank", DEFAULT_WEIGHTS["nlp_rank"]) * (total_candidates / (idx + 1)) * 0.8
    features["nlp_rank"] = nlp_rank

    # 2. Title similarity ratio
    shared = sum(1 for t in title_words if t in s_words_set)
    title_sim = (shared / len(title_words)) * w.get("title_sim", DEFAULT_WEIGHTS["title_sim"]) if title_words else 0
    features["title_sim"] = title_sim

    # 3. Entity density (proper nouns giữa câu)
    cap_words = sum(1 for wrd in words[1:]
                    if wrd and wrd[0].isupper() and wrd[0].isalpha())
    if cap_words > 8:
        entity_bonus = -2.0
    else:
        entity_bonus = cap_words * w.get("entity_bonus", DEFAULT_WEIGHTS["entity_bonus"])
    features["entity_bonus"] = entity_bonus

    # 4. Dynamic TF keyword hits
    kw_hit = sum(1 for kw in top_keywords if kw in s_words_set) * w.get("kw_hit", DEFAULT_WEIGHTS["kw_hit"])
    features["kw_hit"] = kw_hit

    # 5. Numeric / quantitative signal
    num_match = re.search(
        r'\d+%|\d+\s*(triệu|tỷ|nghìn|đồng|usd|euro|cải thiện|nhân viên|'
        r'thiết bị|million|billion|thousand|k\b)', s_lower)
    numeric_signal = w.get("numeric_signal", DEFAULT_WEIGHTS["numeric_signal"]) if num_match else 0
    features["numeric_signal"] = numeric_signal

    # 6. Security signal
    sec_match = re.search(
        r'cve-\d+-\d+|cvss\s*\d+(\.\d+)?|cwss|cisa|zero-day|rce|'
        r'exploit|ransomware|phishing|malware', s_lower)
    security_signal = w.get("security_signal", DEFAULT_WEIGHTS["security_signal"]) if sec_match else 0
    features["security_signal"] = security_signal

    # 7. Action signal (events, releases)
    action_match = re.search(
        r'tính năng|phiên bản|cập nhật|ra mắt|phát hành|lỗ hổng|'
        r'khắc phục|vá lỗi|ra mắt|announce|release|launch|update|'
        r'feature|fix|patch', s_lower)
    action_signal = w.get("action_signal", DEFAULT_WEIGHTS["action_signal"]) if action_match else 0
    features["action_signal"] = action_signal

    # 8. Expert quote
    quote_match = (re.search(r'["\u201c].*?["\u201d]', sent) or
                   re.search(r'(chia sẻ|cho biết|nhấn mạnh|tuyên bố|'
                              r'cảnh báo|said|noted|stated|warned)\s*:', s_lower))
    quote_signal = w.get("quote_signal", DEFAULT_WEIGHTS["quote_signal"]) if quote_match else 0
    features["quote_signal"] = quote_signal

    # 9. Lead paragraph alignment
    lead_hits = sum(1 for wrd in s_words_set if wrd in lead_words)
    lead_align = (lead_hits / len(lead_words)) * w.get("lead_align", DEFAULT_WEIGHTS["lead_align"]) if lead_words else 0
    features["lead_align"] = lead_align

    # 10. Core entity presence
    core_signal = w.get("core_entity", DEFAULT_WEIGHTS["core_entity"]) if (core_entity and core_entity in s_words_set) else 0
    features["core_entity"] = core_signal

    # 11. Length penalty
    n_words = len(words)
    if n_words > 35:
        length_pen = -(n_words - 35) * w.get("length_penalty", DEFAULT_WEIGHTS["length_penalty"])
    else:
        length_pen = 0
    if n_words < 12:
        length_pen -= w.get("short_penalty", DEFAULT_WEIGHTS["short_penalty"])
    features["length_penalty"] = length_pen

    # 12. Position bonus
    ratio = idx / total_candidates if total_candidates > 0 else 0
    if ratio <= 0.3:
        features["position_bonus"] = 2.5
    elif ratio >= 0.9:
        features["position_bonus"] = 1.5
    else:
        features["position_bonus"] = 0.0

    # 13. Fact density
    num_count = sum(1 for w in words if any(c.isdigit() for c in w))
    date_count = len(re.findall(r'\b\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?\b', sent))
    proper_nouns = sum(1 for w in words[1:] if w and w[0].isupper() and w[0].isalpha())
    features["fact_density"] = (num_count + date_count + proper_nouns) * 1.8

    # 14. Specificity penalty
    vague_words = {'nhiều', 'một số', 'các', 'some', 'many', 'various', 'several'}
    vague_count = sum(1 for w in s_words_set if w in vague_words)
    features["specificity_penalty"] = max(-2.0, vague_count * -0.5)

    total = sum(features.values())
    return total, features


# ══════════════════════════════════════════════════════════════════════════════
#  7. MMR DE-DUPLICATION
# ══════════════════════════════════════════════════════════════════════════════

def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def mmr_select(
    candidates: list[tuple[str, float, dict]],  # (sent, score, features)
    max_items: int,
    diversity_threshold: float = 0.35,
) -> list[tuple[str, float, dict]]:
    """
    Maximal Marginal Relevance: Chọn câu vừa có điểm cao vừa đa dạng.
    """
    selected = []
    seen_prefixes = set()

    for sent, score, feats in candidates:
        if len(selected) >= max_items:
            break

        s_words = set(get_words(sent))

        # Kiểm tra trùng ý với đã chọn
        is_dup = any(
            jaccard(s_words, set(get_words(h))) > diversity_threshold
            for h, _, _ in selected
        )
        if is_dup:
            continue

        # Tránh câu bắt đầu giống nhau
        prefix = sent[:30].lower()
        if prefix in seen_prefixes:
            continue
        seen_prefixes.add(prefix)

        selected.append((sent, score, feats))

    return selected


# ══════════════════════════════════════════════════════════════════════════════
#  8. MAIN SUMMARIZATION API
# ══════════════════════════════════════════════════════════════════════════════

def summarize(
    title: str,
    content: str,
    rss_summary: str = "",
    lang: str = "vietnamese",
    algo: Optional[str] = None,
    feedback: Optional[dict] = None,
    weights: Optional[dict] = None,
    article_url: str = "",
) -> tuple[str, list[str], str]:
    """
    Tóm tắt nội dung bài báo theo pipeline thông minh.

    Args:
        title:       Tiêu đề bài báo
        content:     Nội dung HTML/text đầy đủ
        rss_summary: Tóm tắt từ RSS (fallback)
        lang:        Ngôn ngữ cho Sumy tokenizer ('vietnamese' / 'english')
        algo:        Thuật toán NLP (None = tự chọn bằng Thompson Sampling)
        feedback:    Feedback store (None = load từ file)
        weights:     Scorer weights (None = load từ file)

    Returns:
        (summary, highlights, chosen_algo)
    """
    if feedback is None:
        feedback = load_feedback()
    
    # Chọn thuật toán trước
    chosen_algo = algo if algo else select_algo(feedback)
    
    # Lấy trọng số đặc thù của thuật toán được chọn (ADN riêng)
    if weights is None:
        weights = load_weights(chosen_algo)

    clean_text = clean_content_text(content or "")

    # ── Fallback về RSS summary nếu nội dung quá ngắn ──
    if not clean_text or len(clean_text) < 150:
        rss_clean = re.sub(r'<[^>]+>', ' ', rss_summary or '').strip()
        rss_clean = re.sub(r'\s*(\.\.\.|\u2026)\s*$', '', rss_clean)
        return clean_sentence(rss_clean), [], chosen_algo

    # ── Phân tách câu ──
    raw_sentences = re.split(r'(?<=[.!?])\s+', clean_text)
    sentences = [clean_sentence(s) for s in raw_sentences if len(s.strip()) > 15]
    if not sentences:
        return clean_sentence(re.sub(r'<[^>]+>', ' ', rss_summary or '')), [], chosen_algo

    # ── Phân tích từ khoá & lead ──
    title_words = {w.lower().strip(string.punctuation)
                   for w in title.split() if len(w) > 3}
    top_keywords, _ = extract_keywords(clean_text, top_n=20)
    core_word_list = Counter(
        [w for w in clean_text.lower().split()
         if len(w) >= 3 and w not in STOP_WORDS]
    ).most_common(1)
    core_entity = core_word_list[0][0] if core_word_list else ""

    lead_sentences = sentences[:3]
    lead_words = set()
    for ls in lead_sentences:
        lead_words.update(
            [w.lower().strip(string.punctuation)
             for w in ls.split() if len(w) >= 3 and w not in STOP_WORDS]
        )

    # ── Chạy Sumy NLP ──
    nlp_lang = "english" if lang == "english" else "english"  # Sumy tokenizer
    nlp_sentences = run_sumy(clean_text, nlp_lang, chosen_algo, n_sentences=15)

    candidates = []
    for idx, sent in enumerate(nlp_sentences):
            
        # Filter ads and noise
        if is_ad_or_noise(sent, article_url=article_url, title_words=title_words):
            continue
            
        # Filter quality
        if not is_quality_sentence(sent, title_words, top_keywords):
            continue
            
        words = sent.split()
        if len(words) < 8 or len(words) > 45:
            continue
        score, feats = score_sentence(
            sent, idx, len(nlp_sentences),
            title_words, top_keywords, lead_words, core_entity, weights
        )
        candidates.append((sent, score, feats))

    # Sắp xếp theo điểm
    candidates.sort(key=lambda x: -x[1])

    # Tính số highlight tối đa (3–5 tùy độ dài)
    total_words = len(clean_text.split())
    max_highlights = min(5, max(3, total_words // 200))

    # ── Neural re-scoring: kết hợp điểm Neural Network với Ensemble ────────
    if HAS_NEURAL and candidates:
        neural_knowledge = _NK  # Dùng knowledge đã nạp sẵn
        enhanced = []
        for sent, ens_score, feats in candidates:
            n_cands = len(candidates)
            pos_ratio = candidates.index((sent, ens_score, feats)) / max(n_cands, 1)
            neural_prob, _ = neural_score_sentence(
                sent, title_words, top_keywords, lead_words,
                core_entity, pos_ratio, neural_knowledge
            )
            # Hựu hợp: 60% ensemble + 40% neural (tăng dần tỷ lệ neural khi có nhiều data)
            corpus_size = len(neural_knowledge.get("feedback_corpus", []))
            neural_weight = min(0.6, 0.1 + corpus_size / 500.0)  # 10%→60% khi có đủ data
            ens_weight = 1.0 - neural_weight
            # Normalize ensemble score sang [0,1]
            max_ens = max((s for _, s, _ in candidates), default=1.0)
            ens_norm = ens_score / max(max_ens, 0.001)
            hybrid_score = ens_weight * ens_norm + neural_weight * neural_prob
            enhanced.append((sent, hybrid_score, feats))
        candidates = sorted(enhanced, key=lambda x: -x[1])

    # ── MMR dedup ──
    selected = mmr_select(candidates, max_highlights)

    # Làm sạch lần cuối (loại từ nối rác đầu câu)
    connector_prefix = re.compile(
        r'^(Theo đó|Tuy nhiên|Ngoài ra|Mặc dù vậy|Mặt khác|Bên cạnh đó|'
        r'Đồng thời|Trong khi đó|Đáng chú ý|Nhìn chung|Thực tế|Ví dụ|Tương tự),\s*',
        flags=re.IGNORECASE
    )
    
    final_sentences = []
    for sent, _, _ in selected:
        cleaned = connector_prefix.sub('', sent)
        if cleaned:
            cleaned = cleaned[0].upper() + cleaned[1:]
            final_sentences.append(cleaned)
            
    # Lấy câu xuất sắc nhất (đứng đầu) làm Summary chính
    if final_sentences:
        summary = final_sentences[0]
        highlights = final_sentences[1:]
    else:
        # Fallback
        summary = sentences[0] if sentences else (title or "")
        if len(summary) < 100 and len(sentences) > 1:
            summary += " " + sentences[1]
        highlights = [s for s in nlp_sentences if s not in summary][:3]

    # ── ĐẢM BẢO TẤT CẢ MÔ HÌNH LUÔN CÓ ĐỦ 3 - 5 ĐIỂM TIN NHANH (HIGHLIGHTS) ──
    if len(highlights) < 3 and sentences:
        for s in sentences:
            if s and s != summary and s not in highlights and len(s.split()) >= 6:
                highlights.append(s)
                if len(highlights) >= 4:
                    break

    # Lọc tiền tố toà soạn cho summary
    summary = re.sub(
        r'^(VietNamNet|VTV\.vn|Dân trí|Tuổi Trẻ|Thanh Niên|GenK|Zingnews|'
        r'VnExpress|ICTNews|Cafef)\s*[-–:]\s*',
        '', summary, flags=re.IGNORECASE
    )

    return summary, highlights, chosen_algo


# ══════════════════════════════════════════════════════════════════════════════
#  9. GEMINI API (optional — dùng khi có GEMINI_API_KEY)
# ══════════════════════════════════════════════════════════════════════════════

def gemini_summarize(text: str, is_international: bool = False) -> Optional[dict]:
    """
    Gọi Gemini API để tóm tắt nâng cao.
    Trả về dict {'summary': str, 'highlights': list[str]} hoặc None.
    Chỉ kích hoạt khi ENABLE_GEMINI_API=True và GEMINI_API_KEY tồn tại.
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    if not text or len(text.strip()) < 50:
        return None

    safe_text = text[:12000]
    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)

        safety_settings = [
            {"category": "HARM_CATEGORY_HARASSMENT",        "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_HATE_SPEECH",       "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
            {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"},
        ]

        model = genai.GenerativeModel(
            "gemini-2.0-flash", safety_settings=safety_settings
        )

        lang_note = "(tiếng Việt)" if not is_international else ""
        prompt = (
            f"Đóng vai biên tập viên công nghệ. Phân tích bài báo sau và trả về "
            f"JSON với 2 key:\n"
            f"- \"summary\": 1-2 câu tóm tắt cốt lõi {lang_note}\n"
            f"- \"highlights\": list 3-5 điểm nổi bật quan trọng nhất {lang_note}\n"
            f"Không giải thích thêm. Chỉ trả về JSON.\n\n"
            f"Nội dung:\n{safe_text}"
        )

        response = model.generate_content(prompt)
        raw = response.text.strip()

        # Parse JSON
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start != -1 and end > start:
            data = json.loads(raw[start:end])
            return {
                "summary":    data.get("summary", ""),
                "highlights": data.get("highlights", []),
            }
    except Exception as e:
        print(f"  [Gemini Enhanced] Lỗi: {e}")

    return None


# ══════════════════════════════════════════════════════════════════════════════
#  10. BATCH LEARNING FROM DB — Dùng trong train_adaptive_engine.py
# ══════════════════════════════════════════════════════════════════════════════

def analyze_feedback_trends() -> dict:
    """
    Đọc DB và tổng kết xu hướng feedback.
    Trả về dict thống kê để train_adaptive_engine.py dùng.
    Tự động migrate DB cũ thiếu cột.
    """
    if not os.path.exists(DB_PATH):
        return {}
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()

        # Đảm bảo các cột feedback tồn tại (migrate DB cũ)
        for col, col_type in [("human_feedback", "INTEGER DEFAULT 0"),
                               ("is_trained",    "INTEGER DEFAULT 0"),
                               ("has_ai_summary","INTEGER NOT NULL DEFAULT 0")]:
            try:
                conn.execute(f"ALTER TABLE articles ADD COLUMN {col} {col_type}")
                conn.commit()
            except sqlite3.OperationalError:
                pass  # Cột đã tồn tại

        cur.execute("""
            SELECT
                SUM(CASE WHEN has_ai_summary = 1  THEN 1 ELSE 0 END) as ai_count
            FROM articles
        """)
        row = cur.fetchone()
        ai = row[0] if row and row[0] else 0
        conn.close()
    except Exception:
        pass
        
    # Tính tổng feedback trực tiếp từ heuristics_feedback.json (an toàn tuyệt đối với safe_num)
    fb = load_feedback()
    pos = 0.0
    neg = 0.0
    for algo, data in fb.items():
        if not isinstance(data, dict):
            continue
        up = safe_num(data.get("up"), 0.0)
        down = safe_num(data.get("down"), 0.0)
        alpha = safe_num(data.get("alpha"), 1.0)
        beta = safe_num(data.get("beta"), 1.0)
        pos += up + max(0.0, alpha - 1.0)
        neg += down + max(0.0, beta - 1.0)
        
    total = pos + neg
    return {
        "total_feedback": int(total),
        "positive": int(pos),
        "negative": int(neg),
        "ai_summarized": ai,
        "overall_positive_rate": round(pos / total, 3) if total > 0 else 0.0,
    }


def auto_adapt_from_vote(
    article_id:   str,
    vote,                       # 'up'/'down' hoặc 1/-1
    algo:         str,
    summary_text: str,
    highlights:   list,
    title_words:  set = None,
    top_keywords: set = None,
    lead_words:   set = None,
    core_entity:  str = "",
) -> dict:
    """
    Học tự động ngay sau khi người dùng vote.
    Cập nhật 3 tầng tri thức đồng thời:
      [1] Thompson Sampling (alpha/beta) → heuristics_feedback.json
      [2] Adaptive Scorer Weights        → scorer_weights.json
      [3] Neural Knowledge Engine        → neural_knowledge.json
    """
    # Chuẩn hoá vote input
    is_positive = vote in (1, "up", True)

    # ── [1] Thompson Sampling update ──────────────────────────────────────────
    record_feedback(algo, is_positive, article_id, reason="auto_vote")

    # ── [2] Adaptive Scorer Weights ──────────────────────────────────────────
    combined_text = " ".join([summary_text or ""] + (highlights or []))
    feature_deltas = {}
    if combined_text:
        cl = combined_text.lower()
        if re.search(r'\d+%|\d+\s*(triệu|tỷ|million|billion|k\b)', cl):
            feature_deltas["numeric_signal"] = 1.0
        if re.search(r'cve-\d+|zero-day|lỗ hổng|bảo mật|exploit|ransomware', cl):
            feature_deltas["security_signal"] = 1.0
        if re.search(r'ra mắt|phát hành|launch|release|announce|cập nhật', cl):
            feature_deltas["action_signal"] = 1.0
        if re.search(r'["\u201c].*?["\u201d]|cho biết|tuyên bố|nhấn mạnh|said|stated', combined_text):
            feature_deltas["quote_signal"] = 1.0
        if re.search(r'nhất|lớn nhất|fastest|largest|best|highest|lowest', cl):
            feature_deltas["lead_align"] = 0.5   # Superlative → hay là lead
    if feature_deltas:
        adapt_weights(1.0 if is_positive else -1.0, feature_deltas)

    # ── [3] Neural Engine online learning ────────────────────────────────────
    neural_stats = {}
    if HAS_NEURAL and highlights:
        try:
            neural_stats = learn_from_vote(
                article_id   = article_id,
                is_positive  = is_positive,
                algo         = algo,
                highlights   = [h for h in highlights if h and len(h) > 10],
                title_words  = title_words  or set(),
                top_keywords = top_keywords or set(),
                lead_words   = lead_words   or set(),
                core_entity  = core_entity,
                save         = True,
            )
            # Reload module-level cache để lần tóm tắt tiếp theo dùng ngay
            global _NK
            _NK = load_knowledge()
            print(f"  [NeuralLearn] ✅ Loss={neural_stats.get('avg_loss', '?'):.4f} | "
                  f"Corpus={neural_stats.get('corpus_size', '?')}")
        except Exception as _err:
            print(f"  [NeuralLearn] Lỗi: {_err}")

    return {
        "algo":           algo,
        "vote":           "up" if is_positive else "down",
        "is_positive":    is_positive,
        "feature_deltas": feature_deltas,
        "neural_stats":   neural_stats,
        "algo_stats":     get_algo_stats(),
    }


if __name__ == "__main__":
    # ── Quick sanity test ──
    test_title = "Google ra mắt mô hình AI Gemini 2.0 Ultra với khả năng lập trình cực mạnh"
    test_content = """
    Google hôm nay chính thức công bố Gemini 2.0 Ultra, thế hệ mô hình AI mạnh nhất
    từ trước tới nay của hãng. Mô hình mới đạt điểm benchmark vượt trội so với GPT-4
    và Claude 3 Opus trên hầu hết bài kiểm tra lập trình, toán học và lý luận phức tạp.
    Theo Google, Gemini 2.0 Ultra được huấn luyện trên hơn 100 ngôn ngữ lập trình và
    có thể viết code production-quality với ít lỗi hơn 40% so với phiên bản trước.
    Sundar Pichai cho biết: "Đây là bước ngoặt quan trọng nhất trong lịch sử AI của Google."
    Mô hình sẽ được tích hợp vào Google Workspace và Android trong quý 1 năm 2026.
    Các nhà phát triển có thể truy cập API thông qua Google AI Studio ngay hôm nay.
    Giá mỗi 1 triệu token đầu vào là 3.5 USD và 10.5 USD cho token đầu ra.
    """
    summary, highlights, algo = summarize(test_title, test_content)
    print(f"\n[Algo: {algo}]")
    print(f"Summary: {summary}")
    print(f"Highlights ({len(highlights)}):")
    for h in highlights:
        print(f"  • {h}")

    print("\n[Algo Stats]")
    for algo_name, stat in get_algo_stats().items():
        print(f"  {algo_name}: win_rate={stat['win_rate']}, confidence={stat['confidence']}")

    if HAS_NEURAL:
        print("\n[Neural Knowledge Stats]")
        for k, v in get_knowledge_stats().items():
            print(f"  {k}: {v}")
