import os
import json
from datetime import datetime, timezone
from smart_summarizer import ALGO_LIST, get_algo_stats, load_weights, save_weights

COACH_REPORT_PATH = "data/coach_report.json"
ROTATION_DATA_PATH = "data/squad_rotation.json"

# ══════════════════════════════════════════════════════════════════════════════
#  1. SPECIALIZED ASSISTANT COACHES (BAN HUẤN LUYỆN CHUYÊN BIỆT)
# ══════════════════════════════════════════════════════════════════════════════

SPECIALIST_COACHES = {
    "TextRank": {
        "title": "🏋️ Trợ lý HLV Đồ thị Graph (TextRank Specialist)",
        "focus_features": ["title_sim", "kw_hit", "nlp_rank"],
        "coaching_advice": "Tập trung tối ưu liên kết đồ thị giữa các câu và độ phủ tiêu đề."
    },
    "LexRank": {
        "title": "📐 Trợ lý HLV Cosine Lexical (LexRank Specialist)",
        "focus_features": ["title_sim", "nlp_rank", "length_penalty"],
        "coaching_advice": "Kiểm soát ngưỡng tương đồng Cosine để loại bỏ trùng lặp ngữ nghĩa."
    },
    "LSA": {
        "title": "🔬 Trợ lý HLV Đại số SVD (LSA Specialist)",
        "focus_features": ["entity_bonus", "core_entity", "security_signal"],
        "coaching_advice": "Khai thác chủ đề ẩn (Latent Topics) và các thực thể cốt lõi."
    },
    "Newspaper3k": {
        "title": "📰 Trợ lý HLV Báo chí & NLP (Newspaper3k Specialist)",
        "focus_features": ["lead_align", "action_signal", "quote_signal"],
        "coaching_advice": "Ưu tiên cấu trúc kim tự tháp ngược, Sapo và các đoạn phát biểu."
    },
    "Luhn": {
        "title": "📊 Trợ lý HLV Tần số Từ (Luhn Specialist)",
        "focus_features": ["kw_hit", "numeric_signal", "lead_align"],
        "coaching_advice": "Tối ưu hóa cụm từ có mật độ thông tin cao và số liệu."
    },
    "SumBasic": {
        "title": "🎲 Trợ lý HLV Phân phối Xác suất (SumBasic Specialist)",
        "focus_features": ["kw_hit", "entity_bonus", "short_penalty"],
        "coaching_advice": "Cân bằng xác suất từ ngữ để tránh lặp từ giữa các câu."
    },
    "PyTextRank": {
        "title": "🧠 Trợ lý HLV Spacy POS (PyTextRank Specialist)",
        "focus_features": ["nlp_rank", "core_entity", "title_sim"],
        "coaching_advice": "Phân tích cú pháp chuyên sâu (POS) và thực thể tên riêng."
    },
    "KLSum": {
        "title": "⚖️ Trợ lý HLV Kullback-Leibler (KLSum Specialist)",
        "focus_features": ["kw_hit", "entity_bonus", "lead_align"],
        "coaching_advice": "Đảm bảo phân phối từ khóa sát với bài viết gốc nhất."
    },
    "Reduction": {
        "title": "✂️ Trợ lý HLV Đồ thị Cắt tỉa (Reduction Specialist)",
        "focus_features": ["nlp_rank", "title_sim", "length_penalty"],
        "coaching_advice": "Loại bỏ các cạnh đồ thị yếu để tạo ra tóm tắt gọn gàng."
    }
}

# ══════════════════════════════════════════════════════════════════════════════
#  2. SQUAD ROTATION MANAGER (QUẢN LÝ XOAY VỒNG ĐỘI HÌNH & THỂ LỰC)
# ══════════════════════════════════════════════════════════════════════════════

def load_squad_rotation() -> dict:
    """Nạp dữ liệu thể lực & xoay vòng đội hình từ file."""
    if os.path.exists(ROTATION_DATA_PATH):
        try:
            with open(ROTATION_DATA_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    # Mặc định thể lực 100% cho tất cả học viên
    return {
        algo: {
            "stamina": 100,           # Thể lực (0 - 100%)
            "consecutive_starts": 0,  # Số trận đá chính liên tiếp
            "total_matches": 0,       # Tổng số trận đã thi đấu
            "status": "READY"         # READY / TIRED / BENCHED
        } for algo in ALGO_LIST
    }

def save_squad_rotation(rotation_data: dict):
    os.makedirs(os.path.dirname(ROTATION_DATA_PATH), exist_ok=True)
    with open(ROTATION_DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(rotation_data, f, ensure_ascii=False, indent=2)

def record_algo_usage(chosen_algo: str):
    """
    Ghi nhận một trận thi đấu của thuật toán.
    Giảm thể lực thuật toán ra sân và phục hồi thể lực cho thuật toán dự bị!
    """
    rotation = load_squad_rotation()
    
    for algo in ALGO_LIST:
        if algo not in rotation:
            rotation[algo] = {"stamina": 100, "consecutive_starts": 0, "total_matches": 0, "status": "READY"}
            
        if algo == chosen_algo:
            # Ra sân: Tiêu hao 15% thể lực, tăng số trận liên tiếp
            rotation[algo]["consecutive_starts"] += 1
            rotation[algo]["total_matches"] += 1
            rotation[algo]["stamina"] = max(10, rotation[algo]["stamina"] - 15)
            
            if rotation[algo]["stamina"] < 40:
                rotation[algo]["status"] = "TIRED"
            else:
                rotation[algo]["status"] = "ACTIVE"
        else:
            # Nghỉ ngơi trên ghế dự bị: Phục hồi 25% thể lực
            rotation[algo]["consecutive_starts"] = 0
            rotation[algo]["stamina"] = min(100, rotation[algo]["stamina"] + 25)
            
            if rotation[algo]["stamina"] >= 80:
                rotation[algo]["status"] = "READY"
            elif rotation[algo]["stamina"] >= 40:
                rotation[algo]["status"] = "RESTING"

    save_squad_rotation(rotation)

# ══════════════════════════════════════════════════════════════════════════════
#  3. MAIN AI COACH CLASS (HUẤN LUYỆN VIÊN TRƯỞNG & BẢN ĐỒ CHIẾN THUẬT)
# ══════════════════════════════════════════════════════════════════════════════

class AICoach:
    """
    HUẤN LUYỆN VIÊN TRƯỞNG AI (Meta-Manager Algorithm v2)
    - Quản lý Ban trợ lý chuyên biệt cho từng thuật toán
    - Điềuhối xoay vòng đội hình (Squad Rotation System)
    - Phân bổ thể lực và ngăn ngừa Overfitting cho thuật toán top đầu
    """

    def __init__(self):
        self.algo_stats = get_algo_stats()
        self.weights = load_weights()
        self.rotation = load_squad_rotation()

    def evaluate_team(self) -> dict:
        """Đánh giá phong độ toàn đội kết hợp chỉ thị từ Ban trợ lý chuyên biệt & Thể lực xoay vòng."""
        sorted_team = sorted(
            self.algo_stats.items(),
            key=lambda x: x[1]['win_rate'],
            reverse=True
        )

        champion = sorted_team[0][0]
        struggler = sorted_team[-1][0]

        tactics = {}
        for algo, st in self.algo_stats.items():
            win_rate = st['win_rate']
            rot_info = self.rotation.get(algo, {"stamina": 100, "status": "READY"})
            spec_info = SPECIALIST_COACHES.get(algo, {})
            
            # Cân bằng giữa Win-rate và Thể lực xoay vòng
            if algo == champion and win_rate >= 0.7:
                status = "🥇 Vô địch (Cần xoay vòng nếu mệt)"
                mutation_rate = 0.05
            elif rot_info["stamina"] < 40:
                status = "🔋 Quá tải thể lực (Cần nghỉ ngơi)"
                mutation_rate = 0.08
            elif win_rate >= 0.4:
                status = "🥈 Tiềm năng (Sẵn sàng bứt phá)"
                mutation_rate = 0.12
            else:
                status = "⚠️ Cảnh báo phong độ kém"
                mutation_rate = 0.25

            tactics[algo] = {
                "status": status,
                "win_rate": round(win_rate, 3),
                "stamina": rot_info["stamina"],
                "rotation_status": rot_info["status"],
                "consecutive_starts": rot_info["consecutive_starts"],
                "specialist_coach": spec_info.get("title", "Trợ lý HLV"),
                "specialist_advice": spec_info.get("coaching_advice", ""),
                "suggested_mutation_rate": mutation_rate
            }

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "champion": champion,
            "struggler": struggler,
            "tactics": tactics
        }

    def apply_tactical_drills(self, dry_run: bool = False) -> dict:
        """HLV chỉ đạo Ban trợ lý chuyên biệt thực hiện các bài tập cá thể hoá."""
        evaluation = self.evaluate_team()
        tactics = evaluation["tactics"]
        
        updated_weights = self.weights.copy()
        
        for algo, t in tactics.items():
            algo_dna = updated_weights.get(algo, {})
            spec_info = SPECIALIST_COACHES.get(algo, {})
            focus_feats = spec_info.get("focus_features", [])
            
            # Trợ lý HLV chuyên biệt tăng cường các gen thế mạnh của thuật toán đó
            for feat in focus_feats:
                if feat in algo_dna:
                    algo_dna[feat] = max(0.1, min(25.0, round(algo_dna[feat] * 1.05, 3)))
                    
            updated_weights[algo] = algo_dna

        if not dry_run:
            save_weights(updated_weights)
            os.makedirs(os.path.dirname(COACH_REPORT_PATH), exist_ok=True)
            with open(COACH_REPORT_PATH, "w", encoding="utf-8") as f:
                json.dump(evaluation, f, ensure_ascii=False, indent=2)

        return evaluation

    def print_coach_debrief(self, evaluation: dict):
        """In báo cáo chiến thuật chuyên biệt và sơ đồ xoay vòng đội hình."""
        print("\n" + "🧢 " * 15)
        print("  👨‍🏫 BÁO CÁO BAN HUẤN LUYỆN AI CHUYÊN BIỆT & XOAY VỒNG ĐỘI HÌNH")
        print("🧢 " * 15)
        print(f"  Nhà vô địch hiện tại : 🏆 {evaluation['champion']}")
        print(f"  Học viên cần phụ đạo : ⚠️ {evaluation['struggler']}")
        print("\n  📋 CHỈ THỊ CHUYÊN BIỆT & THỂ LỰC XOAY VỒNG:")
        print("  " + "-" * 62)
        
        for algo, t in evaluation["tactics"].items():
            print(f"  • {algo:<11} | Thể lực: {t['stamina']:>3}% ({t['rotation_status']}) | Win-rate: {t['win_rate']:>5.1%}")
            print(f"    ↳ {t['specialist_coach']}")
            print(f"    ↳ Lời khuyên HLV : {t['specialist_advice']}")
            print(f"    ↳ Trạng thái     : {t['status']}\n")
        print("=" * 65)

if __name__ == "__main__":
    coach = AICoach()
    eval_res = coach.apply_tactical_drills(dry_run=False)
    coach.print_coach_debrief(eval_res)
