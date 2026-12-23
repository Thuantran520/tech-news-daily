#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
train_adaptive_engine.py — Pipeline học tự động Adaptive Bandit ML Engine.

Chức năng:
  • Adaptive Weight Learning — tự động điều chỉnh trọng số Scoring
  • Thompson Sampling Update  — cập nhật phân phối Beta(α,β) cho bandit
  • Báo cáo xu hướng phản hồi & Neural Knowledge Engine
  • Tương thích GitHub Actions (nhẹ, không cần GPU/torch/transformers)

Chế độ:
  auto   → Tự quyết định dựa trên lượng dữ liệu
  adapt  → Cập nhật trọng số + bandit (mặc định cho CI)
  stats  → Chỉ in báo cáo, không thay đổi gì
"""

import argparse
import json
import os
import random
import sqlite3
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
from smart_summarizer import (
    load_feedback, save_feedback, load_weights, save_weights,
    analyze_feedback_trends, get_algo_stats, ALGO_LIST,
    FEEDBACK_PATH, WEIGHTS_PATH, DB_PATH,
)
try:
    from neural_knowledge import load_knowledge, save_knowledge, train_from_corpus
    HAS_NEURAL = True
except ImportError:
    HAS_NEURAL = False

# ─── Cấu hình (Tối ưu cho Chế Độ 1 Người Dùng - Single User Mode) ───────────
MIN_SAMPLES_ADAPT = 3    # Chỉ cần 3 lượt đánh giá từ duy nhất bạn là kích hoạt Train & Tiến hoá ngay lập tức!
REPORT_PATH       = "data/training_report.json"


# ══════════════════════════════════════════════════════════════════════════════
#  A. ADAPTIVE WEIGHT & REASON LEARNING
# ══════════════════════════════════════════════════════════════════════════════

def adapt_weights_and_bandit_from_reasons(dry_run: bool = False) -> dict:
    """
    Đọc lý do feedback từ heuristics_feedback.json (cho tất cả thuật toán: TextRank, LSA, LexRank, Luhn, SumBasic)
    và điều chỉnh trọng số Scorer + Thompson Sampling Bandit dựa trên 4 nhóm lý do:
      1. off_topic       (⚠️ Sai lệch / Khác bài)
      2. missing_details (ℹ️ Thiếu chi tiết)
      3. too_long        (✂️ Quá dài / Lan man)
      4. incoherent     (📝 Khó hiểu / Lủng củng)
    """
    from smart_summarizer import adapt_weights_from_reason, normalize_reason
    fb = load_feedback()
    weights = load_weights()
    
    total_reason_changes = {}
    algo_penalties = {}

    for algo, data in fb.items():
        reasons_map = data.get("reasons", {})
        history_map = data.get("history", {})

        # Gộp cả 2 nguồn lý do (reasons_map và history_map)
        combined_reasons = {}
        for r_key, cnt in reasons_map.items():
            combined_reasons[r_key] = combined_reasons.get(r_key, 0) + cnt
        for r_key, cnt in history_map.items():
            norm = normalize_reason(r_key)
            combined_reasons[norm] = combined_reasons.get(norm, 0) + cnt

        if not combined_reasons:
            continue

        print(f"  [ReasonTrain] {algo} có các phản hồi: {combined_reasons}")

        for norm_reason, cnt in combined_reasons.items():
            if cnt <= 0:
                continue
            
            # Cập nhật trọng số Scorer theo lý do
            changes = adapt_weights_from_reason(norm_reason, multiplier=min(cnt, 5) * 0.5)
            for feat, delta in changes.items():
                total_reason_changes[feat] = round(total_reason_changes.get(feat, 0) + delta, 4)

            # Phạt Beta Thompson Sampling trực tiếp cho Thuật toán bị gắn cờ tiêu cực
            penalty = cnt * 1.2
            fb[algo]["beta"] = fb[algo].get("beta", 1.0) + penalty
            algo_penalties[algo] = round(algo_penalties.get(algo, 0) + penalty, 2)

    if not dry_run:
        save_feedback(fb)
        print(f"  [ReasonTrain] ✅ Đã lưu cập nhật Bandit & Trọng số từ Lý do → {FEEDBACK_PATH}")
    else:
        print(f"  [ReasonTrain DRY-RUN] Sẽ cập nhật: weight_changes={total_reason_changes}, penalties={algo_penalties}")

    return {"weight_changes": total_reason_changes, "algo_penalties": algo_penalties}


def adapt_scorer_weights_from_db(conn: sqlite3.Connection, dry_run: bool = False) -> dict:
    """
    Đọc feedback từ DB, cập nhật trọng số scoring (online gradient descent).
    - Bài được 👍 (+1) → tăng nhẹ trọng số feature góp phần
    - Bài được 👎 (-1) → giảm nhẹ trọng số feature đó
    """
    import re
    cur = conn.cursor()

    cur.execute("""
        SELECT id, title, summary, highlights, has_ai_summary, human_feedback
        FROM articles
        WHERE human_feedback != 0
        ORDER BY rowid DESC
        LIMIT 200
    """)
    rows = cur.fetchall()

    if not rows:
        print("  [Adapt] Không có dữ liệu feedback từ DB articles.")
        return {}

    weights = load_weights()
    lr = 0.015
    changes = {}

    pos_count = sum(1 for r in rows if r[5] == 1)
    neg_count = sum(1 for r in rows if r[5] == -1)
    print(f"  [Adapt DB] Đang xử lý {len(rows)} bài ({pos_count} 👍, {neg_count} 👎)")

    for row in rows:
        _, _title, summary, _hl, _ai, feedback_val = row
        if feedback_val == 0 or not summary:
            continue

        signal = 1.0 if feedback_val > 0 else -1.0

        feature_signals = {
            "numeric_signal": 1.0 if re.search(
                r'\d+%|\d+\s*(triệu|tỷ|million|billion)', summary.lower()) else 0.0,
            "security_signal": 1.0 if re.search(
                r'cve-\d+|zero-day|lỗ hổng|bảo mật', summary.lower()) else 0.0,
            "action_signal": 1.0 if re.search(
                r'ra mắt|phát hành|cập nhật|launch|release', summary.lower()) else 0.0,
            "quote_signal": 1.0 if re.search(
                r'["\u201c].*?["\u201d]|cho biết|tuyên bố', summary) else 0.0,
        }

        for feat, delta in feature_signals.items():
            if delta > 0:
                old_val = weights.get(feat, 1.0)
                weights[feat] = max(0.01, min(weights[feat] + lr * signal * delta, 25.0))
                changes[feat] = changes.get(feat, 0) + (weights[feat] - old_val)

    if not dry_run:
        save_weights(weights)
        print(f"  [Adapt DB] ✅ Đã lưu trọng số mới → {WEIGHTS_PATH}")
    else:
        print(f"  [Adapt DB DRY-RUN] Sẽ cập nhật: {changes}")

    return changes


# ══════════════════════════════════════════════════════════════════════════════
#  B. THOMPSON SAMPLING UPDATE
# ══════════════════════════════════════════════════════════════════════════════

def update_bandit_from_db(conn: sqlite3.Connection, dry_run: bool = False) -> dict:
    """
    Cập nhật Beta(α, β) distribution cho mỗi thuật toán Sumy
    dựa trên tổng feedback tích lũy trong DB.
    """
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT human_feedback, COUNT(*) as cnt
            FROM articles
            WHERE human_feedback != 0
            GROUP BY human_feedback
        """)
        stats = dict(cur.fetchall())
    except Exception as e:
        print(f"  [Bandit] Không đọc được stats từ DB: {e}")
        return {}

    positive = stats.get(1, 0)
    negative = stats.get(-1, 0)

    if positive + negative == 0:
        print("  [Bandit DB] Chưa có feedback nào trong DB.")
        return {}

    print(f"  [Bandit DB] {positive} 👍  {negative} 👎 (tổng {positive + negative})")

    fb = load_feedback()
    changes = {}

    # Tưởng thưởng đồng đều tất cả algo khi có feedback tích cực
    if positive > 0:
        boost = round(positive * 0.2, 2)
        for algo in ALGO_LIST:
            fb[algo]["alpha"] = fb[algo].get("alpha", 1.0) + boost
            changes[algo] = {"alpha": +boost}

    # Phạt algo có win_rate thấp nhất khi có feedback tiêu cực
    if negative > 0:
        algo_stats = get_algo_stats()
        worst = min(algo_stats, key=lambda a: algo_stats[a]["win_rate"])
        penalty = round(negative * 0.5, 2)
        fb[worst]["beta"] = fb[worst].get("beta", 1.0) + penalty
        changes.setdefault(worst, {})["beta"] = -penalty
        print(f"  [Bandit DB] Phạt '{worst}' (win_rate={algo_stats[worst]['win_rate']:.1%})")

    fb["last_db_sync"] = datetime.now(timezone.utc).isoformat()

    if not dry_run:
        save_feedback(fb)
        print(f"  [Bandit DB] ✅ Đã cập nhật → {FEEDBACK_PATH}")
    else:
        print(f"  [Bandit DB DRY-RUN] Sẽ cập nhật: {changes}")

    return changes

# ══════════════════════════════════════════════════════════════════════════════
#  B.5 EVOLUTIONARY GENETICS (ĐẤU TRƯỜNG TIẾN HOÁ)
# ══════════════════════════════════════════════════════════════════════════════

def evolve_genetics(dry_run: bool = False):
    """
    Khai tử thuật toán kém hiệu quả, nhưng KHÔNG copy mù quáng thuật toán khác.
    Thay vào đó, cho nó hồi sinh từ Kỷ lục cá nhân (Personal Best DNA) 
    và lai tạo (Crossover) 30% gen phổ quát từ Nhà vô địch để tránh xung đột toán học.
    """
    algo_stats = get_algo_stats()
    sorted_algos = sorted(algo_stats.items(), key=lambda x: x[1]['win_rate'], reverse=True)
    
    best_algo, best_st = sorted_algos[0]
    worst_algo, worst_st = sorted_algos[-1]
    
    if best_algo == worst_algo:
        return
        
    # Tiêu chuẩn khai tử: win_rate < 25%
    if worst_st['win_rate'] < 0.25:
        print(f"\n🧬 [Genetics v2] THUẬT TOÁN BỊ KHAI TỬ: {worst_algo} (Win-rate: {worst_st['win_rate']:.1%})")
        print(f"🧬 [Genetics v2] Bắt đầu Tái sinh Cá thể hoá: Khôi phục ADN kỷ lục cá nhân + Lai tạo 30% gen phổ quát từ {best_algo}")
        
        all_weights = load_weights()
        
        # Load Memory bank
        memory_path = "data/algo_memory.json"
        mem = {}
        if os.path.exists(memory_path):
            try:
                with open(memory_path, "r", encoding="utf-8") as f:
                    mem = json.load(f)
            except Exception:
                pass
                
        # 1. Lấy Personal Best ADN của chính nó (hoặc hiện tại nếu chưa có)
        own_best_dna = mem.get(worst_algo, {}).get("best_dna", all_weights.get(worst_algo, {})).copy()
        best_champion_dna = all_weights.get(best_algo, {}).copy()
        
        if not own_best_dna:
            return
            
        new_dna = {}
        mutation_log = []
        for feat, val in own_best_dna.items():
            if isinstance(val, (int, float)):
                # Lai tạo 70% gen bản địa + 30% gen nhà vô địch (tránh xung đột)
                champ_val = best_champion_dna.get(feat, val)
                hybrid_val = (val * 0.7) + (champ_val * 0.3)
                
                # Đột biến ngẫu nhiên ±10%
                mutation = random.uniform(-0.10, 0.10)
                final_val = max(0.05, min(20.0, round(hybrid_val * (1 + mutation), 3)))
                new_dna[feat] = final_val
                
                if abs(final_val - val) > 0.1:
                    mutation_log.append(f"{feat}: {val} ➔ {final_val}")
            else:
                new_dna[feat] = val
                
        all_weights[worst_algo] = new_dna
        all_weights["Generation"] = all_weights.get("Generation", 1) + 1
        
        if not dry_run:
            from smart_summarizer import save_weights, load_feedback, save_feedback
            save_weights(all_weights)
            
            # Reset lại điểm số Thompson Sampling cho kẻ tái sinh để trao cơ hội mới
            fb = load_feedback()
            if worst_algo in fb:
                fb[worst_algo]["alpha"] = 2.0
                fb[worst_algo]["beta"] = 1.0
                save_feedback(fb)
                
            print(f"🧬 [Genetics v2] ✅ Đã tái sinh cá thể {worst_algo} thành công ở Thế hệ thứ {all_weights['Generation']}!")
            if mutation_log:
                print(f"   Chuỗi gen lai tạo & đột biến an toàn: {', '.join(mutation_log[:4])}...")
        else:
            print(f"🧬 [Genetics v2 DRY-RUN] Sẽ tái sinh {worst_algo} qua lai tạo cá thể hoá.")

# ══════════════════════════════════════════════════════════════════════════════
#  C. REPORT
# ══════════════════════════════════════════════════════════════════════════════

def generate_report(mode: str, weight_changes: dict,
                    bandit_changes: dict, trends: dict) -> dict:
    report = {
        "generated_at":  datetime.now(timezone.utc).isoformat(),
        "mode":          mode,
        "feedback_trends": trends,
        "algo_stats":    get_algo_stats(),
        "weight_changes": weight_changes,
        "bandit_updates": bandit_changes,
    }
    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        
    # Lịch sử metrics để theo dõi sự thông minh lên của bot
    history_path = "data/metrics_history.jsonl"
    metric_entry = {
        "timestamp": report["generated_at"],
        "total_feedback": trends.get("total_feedback", 0),
        "positive": trends.get("positive", 0),
        "negative": trends.get("negative", 0),
        "overall_positive_rate": trends.get("overall_positive_rate", 0.0),
        "algo_win_rates": {algo: st["win_rate"] for algo, st in report["algo_stats"].items()}
    }
    with open(history_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(metric_entry, ensure_ascii=False) + "\n")
        
    return report


def print_report(report: dict):
    trends     = report.get("feedback_trends", {})
    algo_stats = report.get("algo_stats", {})
    pr         = trends.get("overall_positive_rate", 0)

    print("\n" + "═" * 62)
    print("  📊  Smart Summarizer — Báo cáo Học từ Phản hồi (v2)")
    print("═" * 62)
    print(f"  Chế độ  : {report['mode'].upper()}")
    print(f"  Lúc     : {report['generated_at']}")
    print()
    print("  📈  Xu hướng feedback tổng thể:")
    print(f"      Tổng phản hồi  : {trends.get('total_feedback', 0)}")
    print(f"      Tích cực 👍    : {trends.get('positive', 0)}")
    print(f"      Tiêu cực 👎    : {trends.get('negative', 0)}")
    print(f"      Tỉ lệ hài lòng: {pr:.1%}")
    print()
    print("  🎰  Thompson Sampling — Bảng Xếp Hạng Thuật Toán:")
    sorted_stats = sorted(algo_stats.items(), key=lambda x: x[1]['win_rate'], reverse=True)
    for idx, (algo, st) in enumerate(sorted_stats):
        win_rate = st["win_rate"]
        bar = "█" * int(win_rate * 20) + "░" * (20 - int(win_rate * 20))
        medal = "🥇" if idx == 0 else "🥈" if idx == 1 else "🥉" if idx == 2 else "🔹"
        print(f"      {medal} {algo:<12} [{bar}] {win_rate: >5.1%}  (n={st['confidence']})")
    print("═" * 62)


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="Smart Summarizer — Pipeline học từ feedback người dùng"
    )
    parser.add_argument(
        "--mode", choices=["auto", "adapt", "stats"],
        default="auto",
        help=(
            "auto  = Tự quyết định theo lượng data (mặc định)\n"
            "adapt = Cập nhật trọng số scorer + Thompson Sampling bandit\n"
            "stats = Chỉ in báo cáo, không thay đổi gì"
        ),
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Chạy thử, không ghi file thực sự"
    )
    args = parser.parse_args()

    dry_run = args.dry_run
    if dry_run:
        print("⚠️  [DRY-RUN] Không ghi bất kỳ file nào.")

    print("=" * 62)
    print("  🚀  Smart Summarizer Training Pipeline v2")
    print("=" * 62)

    if not os.path.exists(DB_PATH):
        print(f"❌ Không tìm thấy database: {DB_PATH}")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)

    # [1] Phân tích feedback
    print("\n[1] Phân tích xu hướng feedback...")
    trends = analyze_feedback_trends()
    total  = trends.get("total_feedback", 0)
    pos    = trends.get("positive", 0)
    neg    = trends.get("negative", 0)
    print(f"  → Tổng: {total} | 👍 {pos} | 👎 {neg}")

    # [2] Quyết định mode
    mode = args.mode
    if mode == "auto":
        if total >= MIN_SAMPLES_ADAPT:
            mode = "adapt"
            print(f"  → [auto] Đã tích lũy {total}/50 feedback → Tự động chọn ADAPT (Cập nhật mô hình ML)")
        else:
            mode = "stats"
            print(f"  → [auto] Chưa đủ 50 lượt đánh giá ({total}/50) → Chạy nhẹ STATS để tiết kiệm tài nguyên")

    print(f"\n[2] Chế độ: {mode.upper()}")

    weight_changes = {}
    bandit_changes = {}

    # [3] Adapt weights + bandit
    if mode == "adapt":
        print("\n[3] Cập nhật Adaptive Scorer Weights từ Phân loại Lý do (4 Nhóm Tags)...")
        reason_res = adapt_weights_and_bandit_from_reasons(dry_run)
        weight_changes.update(reason_res.get("weight_changes", {}))

        print("\n[3.5] Cập nhật Scorer Weights từ Database...")
        db_weight_changes = adapt_scorer_weights_from_db(conn, dry_run)
        weight_changes.update(db_weight_changes)

        print("\n[4] Cập nhật Thompson Sampling Bandit...")
        bandit_changes = update_bandit_from_db(conn, dry_run)
        
        print("\n[4.5] Vận hành Đấu trường Tiến hoá (Genetic Evolution)...")
        evolve_genetics(dry_run)

        if HAS_NEURAL:
            print("\n[4.5] Huấn luyện Neural Knowledge Engine (Batch Training)...")
            knowledge = load_knowledge()
            neural_stats = train_from_corpus(knowledge, epochs=3, batch_size=32, verbose=True)
            if not dry_run and neural_stats:
                save_knowledge(knowledge)
                print(f"  [NeuralTrain] ✅ Đã lưu → data/neural_knowledge.json")

        print("\n[4.6] Cập nhật Mô hình Học Máy Thích Ứng Độ Uy Tín Nguồn Tin (Bayesian Credibility)...")
        try:
            from precision_filter_engine import PrecisionFilterEngine
            news_json_file = os.path.join(os.path.dirname(__file__), "..", "data", "news.json")
            if os.path.exists(news_json_file):
                with open(news_json_file, "r", encoding="utf-8") as f:
                    data_obj = json.load(f)
                    news_items = data_obj.get("items", [])
                    if news_items:
                        prec_engine = PrecisionFilterEngine()
                        prec_engine.update_from_feedback_and_corpus(news_items)
                        prec_report = prec_engine.generate_precision_report(news_items)
                        print(f"  [PrecisionTrain] ✅ Đã đồng bộ Bayes Credibility cho {len(news_items)} bài viết.")
        except Exception as pe:
            print(f"  [PrecisionTrain] ⚠️ Bỏ qua: {pe}")

    conn.close()

    # [5] Tạo báo cáo
    print("\n[5] Tạo báo cáo...")
    report = generate_report(mode, weight_changes, bandit_changes, trends)
    if not dry_run:
        print(f"  → Đã lưu → {REPORT_PATH}")

    print_report(report)

    if not dry_run and mode == "adapt":
        print(f"\n✅ Các file đã cập nhật:")
        print(f"   • {FEEDBACK_PATH}  (Thompson Sampling)")
        print(f"   • {WEIGHTS_PATH}   (Adaptive Scorer Weights)")
        if HAS_NEURAL:
            print(f"   • data/neural_knowledge.json  (Neural Engine)")
        print(f"   • {REPORT_PATH}    (Báo cáo)")


if __name__ == "__main__":
    main()
