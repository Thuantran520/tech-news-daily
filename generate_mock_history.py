import json
import random
from datetime import datetime, timedelta, timezone
from smart_summarizer import ALGO_LIST

now = datetime.now(timezone.utc)
lines = []

win_rates = {algo: 50.0 for algo in ALGO_LIST}
win_rates["TextRank"] = 60.0

for i in range(15, -1, -1):
    t = now - timedelta(hours=i)
    
    # Random walk
    for algo in ALGO_LIST:
        if algo == "TextRank":
            win_rates[algo] += random.uniform(-2, 5)
        else:
            win_rates[algo] += random.uniform(-5, 6)
        
        win_rates[algo] = max(5.0, min(win_rates[algo], 98.0))

    entry = {
        "timestamp": t.isoformat(),
        "total_feedback": 34 + (15 - i) * 2,
        "positive": 32 + (15 - i),
        "negative": 2 + (15 - i),
        "overall_positive_rate": 0.9,
        "algo_win_rates": {algo: round(win_rates[algo]/100.0, 3) for algo in ALGO_LIST}
    }
    lines.append(json.dumps(entry))

with open("data/metrics_history.jsonl", "w") as f:
    f.write("\n".join(lines))
    
print("Mock history generated!")
