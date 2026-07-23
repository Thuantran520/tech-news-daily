import random
from smart_summarizer import ALGO_LIST, get_algo_stats, load_feedback

print("⚔️  BẮT ĐẦU ĐẤU TRƯỜNG THUẬT TOÁN (MÔ PHỎNG 100 BÀI BÁO) ⚔️\n")

stats = get_algo_stats()
for algo, st in stats.items():
    print(f"[{algo}] win-rate: {st['win_rate']:.1%} (Alpha={st['alpha']}, Beta={st['beta']})")

print("\n--- Bắt đầu bốc thăm 100 vòng (Thompson Sampling) ---")
counts = {algo: 0 for algo in ALGO_LIST}

for i in range(1, 101):
    best_algo = "TextRank"
    best_sample = -1.0
    for algo in ALGO_LIST:
        a = stats[algo]['alpha']
        b = stats[algo]['beta']
        sample = random.betavariate(max(a, 0.1), max(b, 0.1))
        if sample > best_sample:
            best_sample = sample
            best_algo = algo
    counts[best_algo] += 1

print("\n🏆 KẾT QUẢ PHÂN BỔ 100 BÀI BÁO MỚI NHẤT:")
for algo in sorted(counts.keys(), key=lambda x: counts[x], reverse=True):
    print(f" ⮑ {algo:12}: Được giao {counts[algo]} bài")

print("\n=> Các thuật toán n=0 (Beta(1,1)) vẫn có cơ hội lật đổ nếu may mắn bốc được chỉ số cao hơn TextRank!")
