import os
import json
from datetime import datetime, timezone
from smart_summarizer import ALGO_LIST, get_algo_stats, load_weights, save_weights

COACH_REPORT_PATH = "data/coach_report.json"

class AICoach:
    """
    HUẤN LUYỆN VIÊN TRƯỞNG AI (Meta-Manager Algorithm)
    - Quản lý 7 thuật toán tóm tắt (Học viên)
    - Đưa ra chiến thuật tập luyện cá thể hoá
    - Điều chỉnh nhịp độ đột biến (Dynamic Mutation Rate) theo phong độ thực tế
    """

    def __init__(self):
        self.algo_stats = get_algo_stats()
        self.weights = load_weights()

    def evaluate_team(self) -> dict:
        """Đánh giá phong độ toàn đội và phân loại cấp độ học viên."""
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
            
            # Phân loại phong độ & đưa ra chế độ tập luyện
            if algo == champion and win_rate >= 0.7:
                status = "🥇 Vô địch (Phong độ đỉnh cao)"
                mutation_rate = 0.05  # Tập luyện duy trì (Đột biến nhỏ để giữ sự ổn định)
                tactical_order = "Duy trì bộ gen ổn định, giảm nhiễu đột biến."
            elif win_rate >= 0.5:
                status = "🥈 Tiềm năng (Phong độ tốt)"
                mutation_rate = 0.10  # Đột biến vừa phải
                tactical_order = "Tăng cường tập luyện bám sát tiêu đề và từ khoá."
            elif win_rate >= 0.3:
                status = "⚠️ Cảnh báo (Phong độ sụt giảm)"
                mutation_rate = 0.18  # Đẩy mạnh đột biến để tìm hướng đi mới
                tactical_order = "Tăng cường độ đột biến gen, cải thiện xử lý câu ngắn."
            else:
                status = "❌ Báo động nguy cơ khai tử"
                mutation_rate = 0.28  # Ép ép đột biến mạnh mẽ (Cường độ cao)
                tactical_order = "Tái cấu trúc ADN khẩn cấp, lai tạo với gen vô địch."

            tactics[algo] = {
                "status": status,
                "win_rate": round(win_rate, 3),
                "confidence": st.get("confidence", 0),
                "suggested_mutation_rate": mutation_rate,
                "tactical_order": tactical_order
            }

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "champion": champion,
            "struggler": struggler,
            "tactics": tactics
        }

    def apply_tactical_drills(self, dry_run: bool = False) -> dict:
        """HLV trực tiếp can thiệp điều chỉnh thông số tập luyện cho từng thuật toán."""
        evaluation = self.evaluate_team()
        tactics = evaluation["tactics"]
        
        updated_weights = self.weights.copy()
        
        for algo, t in tactics.items():
            algo_dna = updated_weights.get(algo, {})
            mutation_rate = t["suggested_mutation_rate"]
            
            # HLV điều chỉnh trực tiếp các chỉ số phạt theo chiến thuật
            if t["win_rate"] < 0.4:
                # Nếu phong độ thấp, HLV ép giảm phạt ngắn để bài học dễ thở hơn
                algo_dna["short_penalty"] = max(0.1, round(algo_dna.get("short_penalty", 1.0) * 0.9, 2))
                algo_dna["length_penalty"] = max(0.1, round(algo_dna.get("length_penalty", 1.0) * 0.9, 2))
            elif t["win_rate"] >= 0.7:
                # Nếu là nhà vô địch, HLV xiết chặt kỷ luật độ dài
                algo_dna["length_penalty"] = min(5.0, round(algo_dna.get("length_penalty", 1.0) * 1.05, 2))
                
            updated_weights[algo] = algo_dna

        if not dry_run:
            save_weights(updated_weights)
            os.makedirs(os.path.dirname(COACH_REPORT_PATH), exist_ok=True)
            with open(COACH_REPORT_PATH, "w", encoding="utf-8") as f:
                json.dump(evaluation, f, ensure_ascii=False, indent=2)

        return evaluation

    def print_coach_debrief(self, evaluation: dict):
        """In chỉ thị chiến thuật của Huấn luyện viên trưởng ra màn hình."""
        print("\n" + "🧢 " * 15)
        print("  👨‍🏫 BÁO CÁO & CHỈ THỊ CỦA HUẤN LUYỆN VIÊN TRƯỞNG AI")
        print("🧢 " * 15)
        print(f"  Nhà vô địch hiện tại : 🏆 {evaluation['champion']}")
        print(f"  Học viên cần phụ đạo : ⚠️ {evaluation['struggler']}")
        print("\n  📋 CHỈ THỊ CHIẾN THUẬT CHO TỪNG HỌC VIÊN:")
        print("  " + "-" * 56)
        
        for algo, t in evaluation["tactics"].items():
            print(f"  • {algo:<12} | Win-rate: {t['win_rate']:>5.1%} | {t['status']}")
            print(f"    ↳ Chỉ thị HLV : {t['tactical_order']}")
            print(f"    ↳ Cường độ gen : Đột biến {t['suggested_mutation_rate']:.0%}\n")
        print("=" * 60)

if __name__ == "__main__":
    coach = AICoach()
    eval_res = coach.apply_tactical_drills(dry_run=False)
    coach.print_coach_debrief(eval_res)
