#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
neural_knowledge.py — Bộ não học máy cho hệ thống tóm tắt tin tức.

Kiến trúc Neural Network nhỏ gọn (thuần numpy, không cần PyTorch):
  ┌─────────────────────────────────────────────────────────────┐
  │  Input Layer (20 features)                                  │
  │       ↓ W1 (20×16) + b1 → ReLU                              │
  │  Hidden Layer 1 (16 neurons)                                │
  │       ↓ W2 (16×8) + b2 → ReLU                               │
  │  Hidden Layer 2 (8 neurons)                                 │
  │       ↓ W3 (8×1) + b3 → Sigmoid                            │
  │  Output: P(câu này là highlight tốt)                        │
  └─────────────────────────────────────────────────────────────┘

Dữ liệu được lưu trong: data/neural_knowledge.json
Cấu trúc JSON:
  {
    "version": "2.0",
    "nn_weights": { W1, b1, W2, b2, W3, b3 },        ← Trọng số mạng
    "vocabulary": { word: importance_score },          ← Học từ vựng quan trọng
    "pattern_library": { good: [...], bad: [...] },    ← Pattern đã học
    "feedback_corpus": [ {text, label, features} ],    ← Dữ liệu huấn luyện
    "training_stats": { loss, accuracy, iterations }   ← Lịch sử training
  }
"""

import json
import os
import re
import math
import random
import string
from datetime import datetime, timezone
from typing import Optional

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# ─── Path ─────────────────────────────────────────────────────────────────────
KNOWLEDGE_PATH = "data/neural_knowledge.json"

# ─── Kiến trúc mạng ──────────────────────────────────────────────────────────
INPUT_DIM  = 20   # 20 features đầu vào
HIDDEN1    = 16   # Hidden layer 1
HIDDEN2    = 8    # Hidden layer 2
OUTPUT_DIM = 1    # Xác suất là highlight tốt

# ─── Hyperparameters ──────────────────────────────────────────────────────────
LEARNING_RATE      = 0.015
MOMENTUM           = 0.85
REGULARIZATION     = 0.001   # L2 regularization tránh overfit
MAX_CORPUS_SIZE    = 5000    # Giữ tối đa 5000 mẫu huấn luyện
VOCAB_DECAY        = 0.995   # Decay từ vựng cũ theo thời gian
MIN_VOCAB_SCORE    = 0.01
MAX_VOCAB_SIZE     = 2000


# ══════════════════════════════════════════════════════════════════════════════
#  1. NUMPY FALLBACK — Chạy được cả khi không có numpy
# ══════════════════════════════════════════════════════════════════════════════

def _dot(A, B):
    """Ma trận nhân thuần Python nếu không có numpy."""
    if HAS_NUMPY:
        return np.dot(A, B)
    # Pure Python fallback
    if isinstance(A[0], (int, float)):
        return sum(a * b for a, b in zip(A, B))
    return [[sum(A[i][k] * B[k][j]
                 for k in range(len(B)))
             for j in range(len(B[0]))]
            for i in range(len(A))]

def _relu(x):
    if HAS_NUMPY:
        return np.maximum(0, x)
    if isinstance(x, list):
        return [max(0.0, v) for v in x]
    return max(0.0, x)

def _sigmoid(x):
    if HAS_NUMPY:
        return 1.0 / (1.0 + np.exp(-np.clip(x, -500, 500)))
    if isinstance(x, list):
        return [1.0 / (1.0 + math.exp(-min(max(v, -500), 500))) for v in x]
    return 1.0 / (1.0 + math.exp(-min(max(x, -500), 500)))

def _relu_grad(x):
    """Đạo hàm của ReLU."""
    if HAS_NUMPY:
        return (x > 0).astype(float)
    if isinstance(x, list):
        return [1.0 if v > 0 else 0.0 for v in x]
    return 1.0 if x > 0 else 0.0

def _zeros(shape):
    if HAS_NUMPY:
        return np.zeros(shape)
    if len(shape) == 1:
        return [0.0] * shape[0]
    return [[0.0] * shape[1] for _ in range(shape[0])]

def _random_normal(shape, scale=0.1):
    """He initialization cho ReLU."""
    if HAS_NUMPY:
        return np.random.randn(*shape) * scale
    if len(shape) == 1:
        return [random.gauss(0, scale) for _ in range(shape[0])]
    return [[random.gauss(0, scale) for _ in range(shape[1])]
            for _ in range(shape[0])]


# ══════════════════════════════════════════════════════════════════════════════
#  2. KNOWLEDGE STORE — Load / Save / Init
# ══════════════════════════════════════════════════════════════════════════════

def _init_weights() -> dict:
    """Khởi tạo trọng số mạng bằng He initialization."""
    scale1 = math.sqrt(2.0 / INPUT_DIM)
    scale2 = math.sqrt(2.0 / HIDDEN1)
    scale3 = math.sqrt(2.0 / HIDDEN2)
    if HAS_NUMPY:
        W1 = (np.random.randn(INPUT_DIM, HIDDEN1) * scale1).tolist()
        b1 = np.zeros(HIDDEN1).tolist()
        W2 = (np.random.randn(HIDDEN1, HIDDEN2) * scale2).tolist()
        b2 = np.zeros(HIDDEN2).tolist()
        W3 = (np.random.randn(HIDDEN2, OUTPUT_DIM) * scale3).tolist()
        b3 = np.zeros(OUTPUT_DIM).tolist()
    else:
        W1 = _random_normal((INPUT_DIM, HIDDEN1), scale1)
        b1 = [0.0] * HIDDEN1
        W2 = _random_normal((HIDDEN1, HIDDEN2), scale2)
        b2 = [0.0] * HIDDEN2
        W3 = _random_normal((HIDDEN2, OUTPUT_DIM), scale3)
        b3 = [0.0] * OUTPUT_DIM
    return {"W1": W1, "b1": b1, "W2": W2, "b2": b2, "W3": W3, "b3": b3}


def _default_knowledge() -> dict:
    return {
        "version":         "2.0",
        "created_at":      datetime.now(timezone.utc).isoformat(),
        "updated_at":      datetime.now(timezone.utc).isoformat(),
        "nn_weights":      _init_weights(),
        "nn_velocity":     {          # Momentum cho SGD
            "W1": _zeros((INPUT_DIM, HIDDEN1)).tolist() if HAS_NUMPY else _zeros((INPUT_DIM, HIDDEN1)),
            "b1": _zeros((HIDDEN1,)).tolist() if HAS_NUMPY else [0.0] * HIDDEN1,
            "W2": _zeros((HIDDEN1, HIDDEN2)).tolist() if HAS_NUMPY else _zeros((HIDDEN1, HIDDEN2)),
            "b2": _zeros((HIDDEN2,)).tolist() if HAS_NUMPY else [0.0] * HIDDEN2,
            "W3": _zeros((HIDDEN2, OUTPUT_DIM)).tolist() if HAS_NUMPY else _zeros((HIDDEN2, OUTPUT_DIM)),
            "b3": _zeros((OUTPUT_DIM,)).tolist() if HAS_NUMPY else [0.0] * OUTPUT_DIM,
        },
        "vocabulary":      {},        # { word: importance_score }
        "pattern_library": {
            "good_patterns": [],      # Regex patterns của câu tốt
            "bad_patterns":  [],      # Regex patterns của câu xấu
            "good_ngrams":   {},      # Bigram/trigram tốt → tần suất
            "bad_ngrams":    {},      # Bigram/trigram xấu → tần suất
        },
        "feedback_corpus": [],        # Dữ liệu training lịch sử
        "domain_knowledge": {
            "tech_entities":    [],   # Tên công ty/sản phẩm tech đã thấy
            "important_verbs":  {},   # Động từ → số lần xuất hiện trong câu tốt
            "important_nums":   0,    # Số lượt câu tốt có số liệu
            "avg_highlight_len": 20,  # Độ dài trung bình câu highlight tốt
        },
        "training_stats": {
            "total_samples":    0,
            "positive_samples": 0,
            "negative_samples": 0,
            "current_loss":     1.0,
            "current_accuracy": 0.5,
            "training_iterations": 0,
            "last_trained_at":  None,
        }
    }


def load_knowledge() -> dict:
    """Nạp knowledge base từ file JSON."""
    if os.path.exists(KNOWLEDGE_PATH):
        try:
            with open(KNOWLEDGE_PATH, "r", encoding="utf-8") as f:
                k = json.load(f)
            # Kiểm tra version, migrate nếu cần
            if k.get("version") != "2.0":
                print("[NeuralKnowledge] Migration sang v2.0...")
                new_k = _default_knowledge()
                # Giữ lại corpus cũ nếu có
                if "feedback_corpus" in k:
                    new_k["feedback_corpus"] = k["feedback_corpus"]
                return new_k
            return k
        except Exception as e:
            print(f"[NeuralKnowledge] Lỗi đọc file: {e}. Tạo mới.")
    k = _default_knowledge()
    save_knowledge(k)
    return k


def save_knowledge(knowledge: dict):
    """Lưu knowledge base ra file (atomic write)."""
    os.makedirs(os.path.dirname(KNOWLEDGE_PATH), exist_ok=True)
    knowledge["updated_at"] = datetime.now(timezone.utc).isoformat()
    tmp = KNOWLEDGE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(knowledge, f, ensure_ascii=False, indent=2)
    os.replace(tmp, KNOWLEDGE_PATH)


# ══════════════════════════════════════════════════════════════════════════════
#  3. FEATURE EXTRACTOR — 20 features từ một câu
# ══════════════════════════════════════════════════════════════════════════════

STOP_WORDS_MINI = {
    "và","của","cho","trong","với","tại","được","là","có","thể","đã","sẽ",
    "đang","một","những","các","như","để","không","khi","đến","từ","lại",
    "a","an","in","is","it","to","be","by","or","as","at","the","and","for",
    "that","this","with","from","are","was","were","has","have","not","can",
}

def _get_words(text: str) -> list:
    return [w.lower().strip(string.punctuation) for w in text.split() if len(w) >= 2]

def _ngrams(words: list, n: int) -> list:
    return [" ".join(words[i:i+n]) for i in range(len(words)-n+1)]


def extract_features(
    sentence: str,
    title_words: set,
    top_keywords: set,
    lead_words:   set,
    core_entity:  str,
    position_ratio: float,   # idx / total (0→1)
    vocabulary:   dict,      # từ knowledge base
    domain:       dict,      # domain_knowledge từ KB
) -> list:
    """
    Trích xuất 20 features cho một câu.
    Trả về list[float] độ dài 20, đã chuẩn hóa về [0, 1].
    """
    s = sentence
    s_lower = s.lower()
    words = s.split()
    w_set = set(_get_words(s))
    n_words = len(words)

    f = [0.0] * INPUT_DIM  # 20 slots

    # ── f[0]: Title overlap ratio ──────────────────────────────────────────
    f[0] = len(w_set & title_words) / max(len(title_words), 1)

    # ── f[1]: Keyword density (TF từ khóa quan trọng) ─────────────────────
    f[1] = min(1.0, len(w_set & top_keywords) / max(len(top_keywords), 1))

    # ── f[2]: Lead paragraph alignment ────────────────────────────────────
    f[2] = min(1.0, len(w_set & lead_words) / max(len(lead_words), 1))

    # ── f[3]: Position signal (0=đầu, 1=cuối — đầu tốt hơn) ──────────────
    f[3] = 1.0 - position_ratio

    # ── f[4]: Numeric/quantitative signal ─────────────────────────────────
    num_hits = len(re.findall(
        r'\d+[\.,]?\d*\s*(%|triệu|tỷ|nghìn|đồng|usd|euro|million|billion|k\b|x\b)',
        s_lower
    ))
    f[4] = min(1.0, num_hits / 3.0)

    # ── f[5]: Security/tech signal ─────────────────────────────────────────
    sec = bool(re.search(
        r'cve-\d+|cvss|zero-day|rce|exploit|ransomware|phishing|lỗ hổng|bảo mật',
        s_lower
    ))
    f[5] = 1.0 if sec else 0.0

    # ── f[6]: Action/event signal ─────────────────────────────────────────
    act = bool(re.search(
        r'ra mắt|phát hành|cập nhật|khởi động|hợp tác|đầu tư|mua lại|'
        r'launch|release|announce|partner|invest|acquire|deploy',
        s_lower
    ))
    f[6] = 1.0 if act else 0.0

    # ── f[7]: Expert quote signal ─────────────────────────────────────────
    qte = bool(
        re.search(r'["\u201c].*?["\u201d]', s) or
        re.search(r'(chia sẻ|cho biết|nhấn mạnh|tuyên bố|cảnh báo|said|noted|stated|warned)\s*:', s_lower)
    )
    f[7] = 1.0 if qte else 0.0

    # ── f[8]: Core entity presence ────────────────────────────────────────
    f[8] = 1.0 if (core_entity and core_entity.lower() in s_lower) else 0.0

    # ── f[9]: Proper noun density (entities) ──────────────────────────────
    cap = sum(1 for wrd in words[1:] if wrd and wrd[0].isupper() and wrd[0].isalpha())
    f[9] = min(1.0, cap / 6.0)

    # ── f[10]: Sentence length score (ideal 15-30 từ) ─────────────────────
    if 15 <= n_words <= 30:
        f[10] = 1.0
    elif 10 <= n_words < 15 or 30 < n_words <= 40:
        f[10] = 0.6
    elif n_words < 10 or n_words > 50:
        f[10] = 0.0
    else:
        f[10] = 0.3

    # ── f[11]: Vocabulary importance (từ KB đã học) ───────────────────────
    vocab_scores = [vocabulary.get(w, 0.0) for w in _get_words(s)]
    f[11] = min(1.0, sum(vocab_scores) / max(n_words, 1))

    # ── f[12]: Known-good bigrams ─────────────────────────────────────────
    good_ng = domain.get("good_ngrams", {})
    bigrams = _ngrams(_get_words(s), 2)
    ng_score = sum(good_ng.get(bg, 0.0) for bg in bigrams)
    f[12] = min(1.0, ng_score / max(len(bigrams), 1))

    # ── f[13]: Known-bad bigrams (penalty) ───────────────────────────────
    bad_ng = domain.get("bad_ngrams", {})
    bad_score = sum(bad_ng.get(bg, 0.0) for bg in bigrams)
    f[13] = min(1.0, bad_score / max(len(bigrams), 1))  # Cao = xấu

    # ── f[14]: Information density (ratio non-stopword) ──────────────────
    meaningful = sum(1 for w in _get_words(s) if w not in STOP_WORDS_MINI)
    f[14] = meaningful / max(n_words, 1)

    # ── f[15]: Specificity (có số liệu cụ thể vs mơ hồ) ─────────────────
    vague = len(re.findall(r'\b(nhiều|một số|một vài|some|many|various|several|certain)\b', s_lower))
    specific = len(re.findall(r'\b\d+[\.,]?\d*\b', s))
    f[15] = min(1.0, max(0.0, (specific - vague * 0.5) / max(specific + vague, 1)))

    # ── f[16]: Recency signal (năm, quý, tháng cụ thể) ──────────────────
    rec = bool(re.search(r'\b(202[4-9]|203\d|Q[1-4]|tháng \d+|quý [1-4])\b', s, re.IGNORECASE))
    f[16] = 1.0 if rec else 0.0

    # ── f[17]: Causality signal (vì, do, bởi vì, because) ────────────────
    caus = bool(re.search(r'\b(vì|do|bởi|bởi vì|nhờ|dẫn đến|kết quả|because|due to|as a result|leads to)\b', s_lower))
    f[17] = 1.0 if caus else 0.0

    # ── f[18]: Comparative/superlative signal (nhất, hơn, tốt nhất) ──────
    comp = bool(re.search(r'\b(nhất|hơn|kém|tốt nhất|lớn nhất|fastest|largest|best|most|highest|lowest)\b', s_lower))
    f[18] = 1.0 if comp else 0.0

    # ── f[19]: Avg highlight length match ─────────────────────────────────
    avg_len = domain.get("avg_highlight_len", 20)
    f[19] = max(0.0, 1.0 - abs(n_words - avg_len) / max(avg_len, 1))

    return f


# ══════════════════════════════════════════════════════════════════════════════
#  4. NEURAL NETWORK FORWARD PASS
# ══════════════════════════════════════════════════════════════════════════════

def nn_forward(features: list, weights: dict) -> tuple:
    """
    Forward pass qua 2-hidden-layer neural network.
    Trả về (output_prob, cache) để dùng cho backprop.
    """
    if HAS_NUMPY:
        x  = np.array(features, dtype=float)
        W1 = np.array(weights["W1"])
        b1 = np.array(weights["b1"])
        W2 = np.array(weights["W2"])
        b2 = np.array(weights["b2"])
        W3 = np.array(weights["W3"])
        b3 = np.array(weights["b3"])

        z1 = x @ W1 + b1
        a1 = _relu(z1)

        z2 = a1 @ W2 + b2
        a2 = _relu(z2)

        z3 = a2 @ W3 + b3
        output = float(_sigmoid(z3)[0])

        cache = {"x": x, "z1": z1, "a1": a1, "z2": z2, "a2": a2, "z3": z3}
    else:
        # Pure Python forward pass
        def vec_add(v, b):
            return [vi + bi for vi, bi in zip(v, b)]

        def mat_vec(M, v):
            return [sum(M[i][j] * v[j] for j in range(len(v))) for i in range(len(M))]

        W1, b1 = weights["W1"], weights["b1"]
        W2, b2 = weights["W2"], weights["b2"]
        W3, b3 = weights["W3"], weights["b3"]

        z1 = vec_add(mat_vec([[W1[i][j] for j in range(HIDDEN1)] for i in range(INPUT_DIM)], features), b1)
        a1 = _relu(z1)
        z2 = vec_add([sum(W2[i][j] * a1[j] for j in range(HIDDEN1)) for i in range(HIDDEN2)], b2)
        a2 = _relu(z2)
        z3 = vec_add([sum(W3[i][j] * a2[j] for j in range(HIDDEN2)) for i in range(OUTPUT_DIM)], b3)
        output = _sigmoid(z3)[0]

        cache = {"x": features, "z1": z1, "a1": a1, "z2": z2, "a2": a2, "z3": z3}

    return output, cache


def nn_predict_quality(features: list, knowledge: dict) -> float:
    """Trả về xác suất (0→1) câu là highlight tốt."""
    prob, _ = nn_forward(features, knowledge["nn_weights"])
    return prob


# ══════════════════════════════════════════════════════════════════════════════
#  5. BACKPROPAGATION — Online learning từng mẫu
# ══════════════════════════════════════════════════════════════════════════════

def nn_backprop(
    features:  list,
    label:     float,   # 1.0 = tốt, 0.0 = xấu
    knowledge: dict,
    lr:        float = LEARNING_RATE,
) -> float:
    """
    Chạy một bước backprop online (stochastic gradient descent with momentum).
    Cập nhật trực tiếp knowledge["nn_weights"] và knowledge["nn_velocity"].
    Trả về loss của mẫu này.
    """
    if not HAS_NUMPY:
        return _backprop_pure_python(features, label, knowledge, lr)

    w  = knowledge["nn_weights"]
    vel = knowledge.get("nn_velocity", {})

    W1 = np.array(w["W1"]); b1 = np.array(w["b1"])
    W2 = np.array(w["W2"]); b2 = np.array(w["b2"])
    W3 = np.array(w["W3"]); b3 = np.array(w["b3"])

    # Velocity (momentum)
    vW1 = np.array(vel.get("W1", np.zeros_like(W1).tolist()))
    vb1 = np.array(vel.get("b1", np.zeros_like(b1).tolist()))
    vW2 = np.array(vel.get("W2", np.zeros_like(W2).tolist()))
    vb2 = np.array(vel.get("b2", np.zeros_like(b2).tolist()))
    vW3 = np.array(vel.get("W3", np.zeros_like(W3).tolist()))
    vb3 = np.array(vel.get("b3", np.zeros_like(b3).tolist()))

    # Forward
    x  = np.array(features, dtype=float)
    z1 = x @ W1 + b1;  a1 = _relu(z1)
    z2 = a1 @ W2 + b2; a2 = _relu(z2)
    z3 = a2 @ W3 + b3
    output = float(_sigmoid(z3)[0])

    # Binary cross-entropy loss
    eps = 1e-9
    loss = -(label * math.log(output + eps) + (1 - label) * math.log(1 - output + eps))

    # Backward
    dL_dz3 = np.array([output - label])                       # dL/dz3
    dL_dW3 = np.outer(a2, dL_dz3) + REGULARIZATION * W3      # dL/dW3
    dL_db3 = dL_dz3

    dL_da2 = W3 @ dL_dz3                                      # dL/da2
    dL_dz2 = dL_da2 * _relu_grad(z2)                          # dL/dz2
    dL_dW2 = np.outer(a1, dL_dz2) + REGULARIZATION * W2
    dL_db2 = dL_dz2

    dL_da1 = W2 @ dL_dz2
    dL_dz1 = dL_da1 * _relu_grad(z1)
    dL_dW1 = np.outer(x, dL_dz1) + REGULARIZATION * W1
    dL_db1 = dL_dz1

    # SGD with momentum
    vW1 = MOMENTUM * vW1 - lr * dL_dW1
    vb1 = MOMENTUM * vb1 - lr * dL_db1
    vW2 = MOMENTUM * vW2 - lr * dL_dW2
    vb2 = MOMENTUM * vb2 - lr * dL_db2
    vW3 = MOMENTUM * vW3 - lr * dL_dW3
    vb3 = MOMENTUM * vb3 - lr * dL_db3

    W1 += vW1; b1 += vb1
    W2 += vW2; b2 += vb2
    W3 += vW3; b3 += vb3

    # Cập nhật lại knowledge
    knowledge["nn_weights"] = {
        "W1": W1.tolist(), "b1": b1.tolist(),
        "W2": W2.tolist(), "b2": b2.tolist(),
        "W3": W3.tolist(), "b3": b3.tolist(),
    }
    knowledge["nn_velocity"] = {
        "W1": vW1.tolist(), "b1": vb1.tolist(),
        "W2": vW2.tolist(), "b2": vb2.tolist(),
        "W3": vW3.tolist(), "b3": vb3.tolist(),
    }
    return loss


def _backprop_pure_python(features, label, knowledge, lr):
    """Pure Python backprop (chậm hơn nhưng không cần numpy)."""
    w = knowledge["nn_weights"]

    def sigmoid(x): return 1.0 / (1.0 + math.exp(-min(max(x, -500), 500)))
    def relu(x): return max(0.0, x)
    def relu_d(x): return 1.0 if x > 0 else 0.0

    W1 = [row[:] for row in w["W1"]]
    b1 = w["b1"][:]
    W2 = [row[:] for row in w["W2"]]
    b2 = w["b2"][:]
    W3 = [row[:] for row in w["W3"]]
    b3 = w["b3"][:]

    # Forward
    z1 = [sum(W1[i][j] * features[i] for i in range(INPUT_DIM)) + b1[j] for j in range(HIDDEN1)]
    a1 = [relu(v) for v in z1]
    z2 = [sum(W2[i][j] * a1[i] for i in range(HIDDEN1)) + b2[j] for j in range(HIDDEN2)]
    a2 = [relu(v) for v in z2]
    z3 = [sum(W3[i][0] * a2[i] for i in range(HIDDEN2)) + b3[0]]
    output = sigmoid(z3[0])

    eps = 1e-9
    loss = -(label * math.log(output + eps) + (1-label) * math.log(1-output+eps))

    # Backward (simplified — skip full momentum for pure Python)
    dz3 = [output - label]
    for i in range(HIDDEN2):
        W3[i][0] -= lr * dz3[0] * a2[i]
    b3[0] -= lr * dz3[0]

    da2 = [W3[i][0] * dz3[0] for i in range(HIDDEN2)]
    dz2 = [da2[j] * relu_d(z2[j]) for j in range(HIDDEN2)]
    for i in range(HIDDEN1):
        for j in range(HIDDEN2):
            W2[i][j] -= lr * dz2[j] * a1[i]
    for j in range(HIDDEN2):
        b2[j] -= lr * dz2[j]

    da1 = [sum(W2[i][j] * dz2[j] for j in range(HIDDEN2)) for i in range(HIDDEN1)]
    dz1 = [da1[i] * relu_d(z1[i]) for i in range(HIDDEN1)]
    for i in range(INPUT_DIM):
        for j in range(HIDDEN1):
            W1[i][j] -= lr * dz1[j] * features[i]
    for j in range(HIDDEN1):
        b1[j] -= lr * dz1[j]

    knowledge["nn_weights"] = {"W1": W1, "b1": b1, "W2": W2, "b2": b2, "W3": W3, "b3": b3}
    return loss


# ══════════════════════════════════════════════════════════════════════════════
#  6. VOCABULARY LEARNING — Học từ vựng quan trọng qua thời gian
# ══════════════════════════════════════════════════════════════════════════════

def update_vocabulary(knowledge: dict, sentence: str, is_positive: bool, weight: float = 1.0):
    """
    Cập nhật tầm quan trọng từ vựng từ câu feedback.
    - Câu tốt → tăng score các từ có trong câu
    - Câu xấu → giảm nhẹ
    """
    vocab = knowledge.setdefault("vocabulary", {})
    words = [w.lower().strip(string.punctuation) for w in sentence.split()
             if len(w) >= 3 and w.lower() not in STOP_WORDS_MINI]

    signal = weight if is_positive else -weight * 0.3
    lr_v = 0.05

    for w in words:
        current = vocab.get(w, 0.0)
        vocab[w] = max(MIN_VOCAB_SCORE, min(1.0, current + lr_v * signal))

    # Decay từ ít dùng để quên dần
    if random.random() < 0.1:  # 10% xác suất decay mỗi lần update
        for w in list(vocab.keys()):
            vocab[w] *= VOCAB_DECAY
            if vocab[w] < MIN_VOCAB_SCORE:
                del vocab[w]

    # Giới hạn kích thước vocab
    if len(vocab) > MAX_VOCAB_SIZE:
        sorted_vocab = sorted(vocab.items(), key=lambda x: x[1])
        for w, _ in sorted_vocab[:len(vocab) - MAX_VOCAB_SIZE]:
            del vocab[w]

    knowledge["vocabulary"] = vocab


def update_ngrams(knowledge: dict, sentence: str, is_positive: bool):
    """Học pattern bigram/trigram tốt và xấu."""
    domain = knowledge.setdefault("pattern_library", {
        "good_ngrams": {}, "bad_ngrams": {}
    })
    words = [w.lower().strip(string.punctuation) for w in sentence.split()
             if len(w) >= 2 and w.lower() not in STOP_WORDS_MINI]

    target = "good_ngrams" if is_positive else "bad_ngrams"
    ng_store = domain.setdefault(target, {})

    for n in (2, 3):
        for ng in _ngrams(words, n):
            ng_store[ng] = ng_store.get(ng, 0.0) + 0.1

    # Giới hạn kích thước
    for key in ("good_ngrams", "bad_ngrams"):
        ng = domain.get(key, {})
        if len(ng) > 5000:
            sorted_ng = sorted(ng.items(), key=lambda x: x[1])
            for k, _ in sorted_ng[:len(ng) - 5000]:
                del ng[k]


def update_domain_knowledge(knowledge: dict, sentence: str, is_positive: bool):
    """Cập nhật domain knowledge: độ dài trung bình, động từ quan trọng."""
    dom = knowledge.setdefault("domain_knowledge", {
        "tech_entities": [], "important_verbs": {},
        "important_nums": 0, "avg_highlight_len": 20
    })

    words = sentence.split()
    n_words = len(words)

    if is_positive:
        # Cập nhật độ dài trung bình (exponential moving average)
        avg = dom.get("avg_highlight_len", 20)
        dom["avg_highlight_len"] = round(0.9 * avg + 0.1 * n_words, 1)

        # Đếm câu có số liệu
        if re.search(r'\d', sentence):
            dom["important_nums"] = dom.get("important_nums", 0) + 1

        # Trích xuất entities (từ viết hoa)
        entities = [w.strip(string.punctuation) for w in words[1:]
                    if w and w[0].isupper() and len(w) > 2]
        tech_list = dom.setdefault("tech_entities", [])
        for ent in entities:
            if ent not in tech_list:
                tech_list.append(ent)
        dom["tech_entities"] = tech_list[-500:]  # Giữ 500 entities mới nhất


# ══════════════════════════════════════════════════════════════════════════════
#  7. CORPUS MANAGEMENT — Lưu trữ & quản lý dữ liệu training
# ══════════════════════════════════════════════════════════════════════════════

def add_to_corpus(knowledge: dict, sentence: str, label: float,
                  features: list, article_id: str = "", algo: str = ""):
    """Thêm một mẫu vào corpus training, quản lý kích thước."""
    corpus = knowledge.setdefault("feedback_corpus", [])

    sample = {
        "text":       sentence,
        "label":      label,         # 1.0 = tốt, 0.0 = xấu
        "features":   features,
        "article_id": article_id,
        "algo":       algo,
        "added_at":   datetime.now(timezone.utc).isoformat(),
    }
    corpus.append(sample)

    # Giữ corpus cân bằng (không quá 5000 mẫu, đảm bảo pos/neg gần đều)
    if len(corpus) > MAX_CORPUS_SIZE:
        # Lấy nửa mới nhất
        corpus = corpus[-MAX_CORPUS_SIZE // 2:]
        # Đảm bảo đa dạng: giữ cả positive lẫn negative
        pos = [s for s in corpus if s["label"] >= 0.5]
        neg = [s for s in corpus if s["label"] < 0.5]
        min_size = min(len(pos), len(neg), MAX_CORPUS_SIZE // 2)
        corpus = pos[:min_size] + neg[:min_size]
        random.shuffle(corpus)

    knowledge["feedback_corpus"] = corpus

    # Cập nhật stats
    stats = knowledge.setdefault("training_stats", {})
    stats["total_samples"] = stats.get("total_samples", 0) + 1
    if label >= 0.5:
        stats["positive_samples"] = stats.get("positive_samples", 0) + 1
    else:
        stats["negative_samples"] = stats.get("negative_samples", 0) + 1


# ══════════════════════════════════════════════════════════════════════════════
#  8. TRAINING ENGINE — Batch training từ corpus
# ══════════════════════════════════════════════════════════════════════════════

def train_from_corpus(knowledge: dict, epochs: int = 3, batch_size: int = 32,
                      verbose: bool = True) -> dict:
    """
    Huấn luyện mạng nơ-ron từ toàn bộ corpus.
    Chạy nhiều epoch, mỗi epoch shuffle dữ liệu.
    Trả về dict stats.
    """
    corpus = knowledge.get("feedback_corpus", [])
    if not corpus:
        if verbose:
            print("  [NeuralTrain] Corpus rỗng, bỏ qua.")
        return {}

    n = len(corpus)
    total_loss = 0.0
    correct = 0
    iterations = 0

    for epoch in range(epochs):
        random.shuffle(corpus)
        epoch_loss = 0.0

        for i in range(0, n, batch_size):
            batch = corpus[i:i + batch_size]
            for sample in batch:
                feats = sample.get("features", [0.0] * INPUT_DIM)
                if len(feats) != INPUT_DIM:
                    feats = feats[:INPUT_DIM] + [0.0] * max(0, INPUT_DIM - len(feats))
                label = float(sample.get("label", 0.0))
                loss = nn_backprop(feats, label, knowledge, lr=LEARNING_RATE)
                epoch_loss += loss
                iterations += 1

                # Đánh giá accuracy
                pred, _ = nn_forward(feats, knowledge["nn_weights"])
                if (pred >= 0.5) == (label >= 0.5):
                    correct += 1

        if verbose:
            avg_loss = epoch_loss / max(n, 1)
            print(f"  [NeuralTrain] Epoch {epoch+1}/{epochs} | Loss: {avg_loss:.4f}")

    total_loss = epoch_loss / max(n, 1)
    accuracy = correct / max(iterations, 1)

    # Cập nhật stats
    stats = knowledge.setdefault("training_stats", {})
    stats["current_loss"]        = round(total_loss, 6)
    stats["current_accuracy"]    = round(accuracy, 4)
    stats["training_iterations"] = stats.get("training_iterations", 0) + iterations
    stats["last_trained_at"]     = datetime.now(timezone.utc).isoformat()

    if verbose:
        print(f"  [NeuralTrain] ✅ Loss={total_loss:.4f}, Accuracy={accuracy:.2%}, Samples={n}")

    return stats


# ══════════════════════════════════════════════════════════════════════════════
#  9. ONLINE FEEDBACK — Học ngay lập tức từ một vote
# ══════════════════════════════════════════════════════════════════════════════

def learn_from_vote(
    article_id:  str,
    is_positive: bool,
    algo:        str,
    highlights:  list,   # List[str] các câu highlight đã dùng
    title_words: set  = None,
    top_keywords: set = None,
    lead_words:  set  = None,
    core_entity: str  = "",
    save:        bool = True,
) -> dict:
    """
    Học ngay từ một lần vote của người dùng.
    - Cập nhật mạng nơ-ron (backprop online)
    - Cập nhật vocabulary
    - Cập nhật ngram patterns
    - Thêm vào corpus cho future batch training
    - Lưu knowledge base

    Trả về summary stats.
    """
    knowledge = load_knowledge()
    label = 1.0 if is_positive else 0.0
    losses = []

    title_words  = title_words  or set()
    top_keywords = top_keywords or set()
    lead_words   = lead_words   or set()

    for sent in highlights:
        if not sent or len(sent) < 10:
            continue

        # Trích xuất features
        feats = extract_features(
            sentence       = sent,
            title_words    = title_words,
            top_keywords   = top_keywords,
            lead_words     = lead_words,
            core_entity    = core_entity,
            position_ratio = 0.5,  # Unknown khi learn từ vote
            vocabulary     = knowledge.get("vocabulary", {}),
            domain         = knowledge.get("domain_knowledge", {}),
        )

        # Online backprop
        loss = nn_backprop(feats, label, knowledge)
        losses.append(loss)

        # Học vocabulary
        update_vocabulary(knowledge, sent, is_positive)

        # Học ngrams
        update_ngrams(knowledge, sent, is_positive)

        # Học domain knowledge
        update_domain_knowledge(knowledge, sent, is_positive)

        # Lưu vào corpus
        add_to_corpus(knowledge, sent, label, feats, article_id, algo)

    # Cập nhật stats
    avg_loss = sum(losses) / len(losses) if losses else 0.0
    stats = knowledge.setdefault("training_stats", {})
    stats["current_loss"] = round(avg_loss, 6)

    if save:
        save_knowledge(knowledge)

    return {
        "samples_learned": len(losses),
        "avg_loss":        round(avg_loss, 6),
        "vocab_size":      len(knowledge.get("vocabulary", {})),
        "corpus_size":     len(knowledge.get("feedback_corpus", [])),
        "is_positive":     is_positive,
    }


# ══════════════════════════════════════════════════════════════════════════════
#  10. NEURAL SCORE — Điểm cuối cùng từ mạng + ensemble
# ══════════════════════════════════════════════════════════════════════════════

def neural_score_sentence(
    sent:         str,
    title_words:  set,
    top_keywords: set,
    lead_words:   set,
    core_entity:  str,
    position_ratio: float,
    knowledge:    dict,
) -> tuple:
    """
    Trả về (neural_prob, features) cho một câu.
    neural_prob: 0→1, càng cao càng tốt làm highlight.
    """
    vocab  = knowledge.get("vocabulary", {})
    domain = knowledge.get("domain_knowledge", {})

    feats = extract_features(
        sent, title_words, top_keywords, lead_words,
        core_entity, position_ratio, vocab, domain
    )

    prob = nn_predict_quality(feats, knowledge)
    return prob, feats


# ══════════════════════════════════════════════════════════════════════════════
#  11. KNOWLEDGE STATS — Báo cáo tình trạng tri thức
# ══════════════════════════════════════════════════════════════════════════════

def get_knowledge_stats() -> dict:
    """Trả về tóm tắt tình trạng knowledge base."""
    k = load_knowledge()
    stats = k.get("training_stats", {})
    vocab_size = len(k.get("vocabulary", {}))
    corpus_size = len(k.get("feedback_corpus", []))
    good_ng = len(k.get("pattern_library", {}).get("good_ngrams", {}))
    bad_ng  = len(k.get("pattern_library", {}).get("bad_ngrams", {}))

    return {
        "corpus_size":        corpus_size,
        "vocab_size":         vocab_size,
        "good_ngrams":        good_ng,
        "bad_ngrams":         bad_ng,
        "current_loss":       stats.get("current_loss", 1.0),
        "current_accuracy":   stats.get("current_accuracy", 0.5),
        "training_iterations": stats.get("training_iterations", 0),
        "positive_samples":   stats.get("positive_samples", 0),
        "negative_samples":   stats.get("negative_samples", 0),
        "last_trained_at":    stats.get("last_trained_at"),
        "avg_highlight_len":  k.get("domain_knowledge", {}).get("avg_highlight_len", 20),
        "numpy_available":    HAS_NUMPY,
    }


# ══════════════════════════════════════════════════════════════════════════════
#  SELF-TEST
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("=" * 62)
    print("  🧠 Neural Knowledge Base — Self Test")
    print("=" * 62)
    print(f"  NumPy: {'✅' if HAS_NUMPY else '⚠️  Pure Python mode'}")

    k = load_knowledge()
    print(f"  Knowledge loaded: corpus={len(k['feedback_corpus'])}")

    # Test feature extraction
    test_sent = "Google ra mắt Gemini 2.0 Ultra với khả năng xử lý 1 triệu token, vượt trội GPT-4."
    feats = extract_features(
        test_sent, {"google", "gemini", "ultra"}, {"google", "gemini", "token"},
        {"google", "ra", "mắt"}, "google", 0.1,
        k.get("vocabulary", {}), k.get("domain_knowledge", {})
    )
    print(f"  Features (20): {[round(f, 2) for f in feats]}")

    # Test neural forward pass
    prob, _ = nn_forward(feats, k["nn_weights"])
    print(f"  Neural score: {prob:.4f}")

    # Test online learning
    result = learn_from_vote(
        article_id="test_001", is_positive=True, algo="TextRank",
        highlights=[test_sent],
        title_words={"google", "gemini"}, save=True
    )
    print(f"  Learned: {result}")

    # Stats
    stats = get_knowledge_stats()
    print(f"\n  📊 Stats:")
    for k_name, v in stats.items():
        print(f"     {k_name:<25}: {v}")
    print("=" * 62)
    print("✅ Neural Knowledge Base hoạt động bình thường!")
