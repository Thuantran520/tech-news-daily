import os
import json
from datetime import datetime, timezone, timedelta
from smart_summarizer import ALGO_LIST, load_feedback, get_algo_stats

LEAGUE_DATA_PATH = "data/ai_league.json"

# Tên các CLB bóng đá đại diện cho 7 thuật toán nội địa
CLUB_NAMES = {
    "TextRank": "FC TextRank",
    "LSA": "Real LSA",
    "Newspaper3k": "Newspaper3k United",
    "LexRank": "LexRank City",
    "Luhn": "Luhn Hotspur",
    "SumBasic": "SumBasic Munich",
    "PyTextRank": "PyTextRank PSG"
}

# Các CLB Siêu Sao Quốc Tế (Chỉ tham gia cúp Quốc Tế 3 tháng / lần)
INTL_CLUBS = {
    "GeminiFlash": "Gemini 2.0 Flash FC",
    "ClaudeSonnet": "Claude 3.5 Sonnet Athletic",
    "DeepSeekV3": "DeepSeek V3 Dynamo",
    "QwenMax": "Qwen 2.5 Max Real"
}

def load_league_data() -> dict:
    if os.path.exists(LEAGUE_DATA_PATH):
        try:
            with open(LEAGUE_DATA_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
            
    # Mặc định tạo mùa giải VĐQG mới
    now = datetime.now(timezone.utc)
    next_champions_league = (now + timedelta(days=90)).isoformat() # 3 tháng sau
    
    table = {}
    for algo in ALGO_LIST:
        table[algo] = {
            "club_name": CLUB_NAMES.get(algo, algo),
            "mp": 0,    # Matches Played
            "w": 0,     # Wins
            "d": 0,     # Draws
            "l": 0,     # Losses
            "gf": 0,    # Goals For (Số vote tốt)
            "ga": 0,    # Goals Against (Số vote xấu)
            "gd": 0,    # Goal Difference
            "pts": 0    # Points (Thắng 3đ, Hòa 1đ)
        }

    return {
        "season_name": "AI Super League 2026",
        "season_start": now.isoformat(),
        "next_champions_league": next_champions_league,
        "is_champions_league_active": False,
        "table": table,
        "intl_champions_league_table": {}
    }

def save_league_data(league_data: dict):
    os.makedirs(os.path.dirname(LEAGUE_DATA_PATH), exist_ok=True)
    with open(LEAGUE_DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(league_data, f, ensure_ascii=False, indent=2)

def update_league_match_results():
    """Cập nhật kết quả thi đấu giải VĐQG từ lượt Vote thực tế của người dùng."""
    league = load_league_data()
    fb = load_feedback()
    
    for algo in ALGO_LIST:
        if algo not in fb:
            continue
        alpha = fb[algo].get("alpha", 1.0)
        beta  = fb[algo].get("beta",  1.0)
        
        wins = int(alpha - 1.0)
        losses = int(beta - 1.0)
        total_mp = wins + losses
        
        club = league["table"][algo]
        club["mp"] = total_mp
        club["w"] = wins
        club["l"] = losses
        club["gf"] = wins * 3  # Mỗi vote tốt tính 3 bàn thắng
        club["ga"] = losses * 2 # Mỗi vote xấu tính 2 bàn thua
        club["gd"] = club["gf"] - club["ga"]
        club["pts"] = (wins * 3) # 3 điểm / trận thắng
        
    # Kiểm tra điều kiện mở Cúp Quốc Tế (Sau 3 tháng hoặc khi mùa giải đủ chín)
    now = datetime.now(timezone.utc)
    next_cl_date = datetime.fromisoformat(league["next_champions_league"])
    
    if now >= next_cl_date or not league.get("intl_champions_league_table"):
        league["is_champions_league_active"] = True
        # Top 3 CLB nội địa giành vé tham gia cúp Quốc Tế với các gã khổng lồ AI
        sorted_domestic = sorted(league["table"].items(), key=lambda x: x[1]['pts'], reverse=True)
        top3_domestic = [x[0] for x in sorted_domestic[:3]]
        
        cl_table = {}
        for algo in top3_domestic:
            cl_table[CLUB_NAMES[algo]] = {"pts": league["table"][algo]["pts"] + 5, "origin": "Nội Địa (V-League AI)"}
            
        for key, name in INTL_CLUBS.items():
            cl_table[name] = {"pts": 15, "origin": "Siêu AI Quốc Tế"}
            
        league["intl_champions_league_table"] = cl_table

    save_league_data(league)
    return league

def print_league_table():
    league = update_league_match_results()
    print("\n" + "⚽ " * 15)
    print(f"  🏆 BẢNG XẾP HẠNG GIẢI BÓNG ĐÁ VĐQG — {league['season_name'].upper()}")
    print("⚽ " * 15)
    print(f"  {'Hạng':<5} | {'Câu Lạc Bộ':<20} | {'ST':<4} | {'T':<3} | {'H':<3} | {'B':<3} | {'BT/BB':<7} | {'Điểm':<5}")
    print("  " + "-" * 62)

    sorted_table = sorted(league["table"].values(), key=lambda x: (x['pts'], x['gd']), reverse=True)
    for rank, club in enumerate(sorted_table, 1):
        medal = "🥇" if rank == 1 else "🥈" if rank == 2 else "🥉" if rank == 3 else f"{rank:<2}"
        print(f"  {medal:<5} | {club['club_name']:<20} | {club['mp']:<4} | {club['w']:<3} | {club['d']:<3} | {club['l']:<3} | {club['gf']}/{club['ga']:<4} | {club['pts']:<5}")
    
    print("  " + "-" * 62)
    if league["is_champions_league_active"]:
        print("\n🌍 🌍 🌍 CÚP QUỐC TẾ AI CHAMPIONS LEAGUE (3 THÁNG / LẦN) ĐÃ MỞ! 🌍 🌍 🌍")
        print("Top 3 CLB đại diện nước nhà tham gia nghênh chiến Siêu AI thế giới:")
        for club, info in league["intl_champions_league_table"].items():
            print(f"  • {club:<28} | Nguồn: {info['origin']:<20} | Điểm Cúp: {info['pts']} pts")
    print("=" * 65)

if __name__ == "__main__":
    print_league_table()
