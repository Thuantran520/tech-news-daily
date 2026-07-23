import os
import json
import random
import time
from smart_summarizer import ALGO_LIST, load_weights, save_weights
from ai_coach import AICoach

MEMORY_PATH = "data/algo_memory.json"

def load_memory() -> dict:
    """Nạp bộ nhớ lịch sử ADN xuất sắc nhất của TỪNG mô hình độc lập."""
    if os.path.exists(MEMORY_PATH):
        try:
            with open(MEMORY_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_memory(memory: dict):
    os.makedirs(os.path.dirname(MEMORY_PATH), exist_ok=True)
    with open(MEMORY_PATH, "w", encoding="utf-8") as f:
        json.dump(memory, f, ensure_ascii=False, indent=2)

def evaluate_algo_fitness(algo: str, dna: dict) -> float:
    """
    Đánh giá độ thích nghi của ADN dựa trên đặc thù thuật toán (Không gây xung đột):
    - TextRank / LexRank: Thích hợp với title_sim & kw_hit (Graph Centrality)
    - LSA: Thích hợp với entity_bonus & security_signal (Semantic SVD)
    - Newspaper3k: Thích hợp với lead_align & quote_signal (NLP Journalism)
    """
    score = 0.0
    
    # 1. Trọng số chung
    score += dna.get("title_sim", 1.0) * 1.2
    score += dna.get("kw_hit", 1.0) * 1.0
    score -= abs(dna.get("length_penalty", 0.5)) * 1.8
    score -= abs(dna.get("short_penalty", 0.5)) * 1.5

    # 2. Trọng số đặc thù từng nhóm thuật toán (Độ tương thích toán học)
    if algo in ["TextRank", "LexRank", "PyTextRank"]:
        score += dna.get("nlp_rank", 1.0) * 1.5
    elif algo in ["LSA", "SumBasic"]:
        score += dna.get("entity_bonus", 1.0) * 1.6
        score += dna.get("core_entity", 1.0) * 1.4
    elif algo in ["Newspaper3k", "Luhn"]:
        score += dna.get("lead_align", 1.0) * 1.5
        score += dna.get("action_signal", 1.0) * 1.3

    # Phạt dị hợm nếu biến động quá lớn
    for k, v in dna.items():
        if isinstance(v, (int, float)) and (v < 0.01 or v > 25.0):
            score -= 10.0

    return round(score, 3)

def run_classroom_session():
    print("🎓 CHÀO MỪNG ĐẾN VỚI HỌC VIỆN AI CHUYÊN SÂU (AUTONOMOUS BOOTCAMP v3) 🎓\n")
    print("Mô hình quản lý: Meta-Agent AICoach (Huấn luyện viên trưởng AI)")
    print("Mục tiêu: Quản lý và đưa ra chiến thuật tập luyện cá thể hoá cho từng thuật toán.\n")

    coach = AICoach()
    coach_eval = coach.evaluate_team()
    coach.print_coach_debrief(coach_eval)

    all_weights = load_weights()
    memory = load_memory()

    # Cập nhật Memory bank từ dữ liệu hiện tại nếu chưa có
    for algo in ALGO_LIST:
        current_dna = all_weights.get(algo, {})
        if algo not in memory:
            memory[algo] = {
                "best_dna": current_dna.copy(),
                "best_score": evaluate_algo_fitness(algo, current_dna)
            }

    for generation in range(1, 6):
        print(f"--------------------------------------------------")
        print(f"📖 HỌC KỲ {generation}: Kiểm tra & Tự tinh chỉnh nội tại...")
        time.sleep(0.5)

        # 1. Đánh giá độ thích nghi cá thể
        current_scores = {}
        for algo in ALGO_LIST:
            dna = all_weights.get(algo, {})
            fit_score = evaluate_algo_fitness(algo, dna)
            current_scores[algo] = fit_score
            
            # Cập nhật kỷ lục cá nhân
            if fit_score > memory[algo]["best_score"]:
                memory[algo]["best_score"] = fit_score
                memory[algo]["best_dna"] = dna.copy()
                print(f"  🌟 [{algo}] Đã lập kỷ lục cá nhân mới! (Điểm: {fit_score})")

        # 2. Xếp hạng cá thể
        ranked = sorted(current_scores.items(), key=lambda x: x[1], reverse=True)
        best_algo, top_score = ranked[0]
        worst_algo, low_score = ranked[-1]

        print(f"🏆 Dẫn đầu học kỳ: {best_algo} ({top_score}đ) | ⚠️ Cần cải thiện: {worst_algo} ({low_score}đ)")

        # 3. Tự học & Đột biến an toàn theo Cường độ do HLV chỉ định
        for algo in ALGO_LIST:
            tactics = coach_eval["tactics"].get(algo, {})
            mutation_intensity = tactics.get("suggested_mutation_rate", 0.10)
            
            # Nếu điểm số thấp hơn kỷ lục cá nhân, quay về Kỷ lục + Đột biến
            if current_scores[algo] < memory[algo]["best_score"]:
                base_dna = memory[algo]["best_dna"].copy()
                print(f"  🔄 [{algo}] HLV chỉ thị: Khôi phục Kỷ lục cá nhân & Đột biến (Cường độ {mutation_intensity:.0%})...")
            else:
                base_dna = all_weights[algo].copy()

            # Đột biến cá thể hoá dựa theo chỉ thị HLV
            new_dna = {}
            for feat, val in base_dna.items():
                if isinstance(val, (int, float)):
                    mutation = random.uniform(-mutation_intensity, mutation_intensity * 1.2)
                    new_dna[feat] = max(0.05, min(20.0, round(val * (1 + mutation), 3)))
                else:
                    new_dna[feat] = val

            all_weights[algo] = new_dna

        all_weights["Generation"] = all_weights.get("Generation", 1) + 1

    save_weights(all_weights)
    save_memory(memory)
    print("\n🎓 TỐT NGHIỆP HỌC VIỆN v2: Tất cả 7 thuật toán đã hoàn thiện bộ ADN cá thể hoá!")

if __name__ == "__main__":
    run_classroom_session()
