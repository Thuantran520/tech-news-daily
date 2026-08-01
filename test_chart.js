const fs = require('fs');
const text = fs.readFileSync('data/metrics_history.jsonl', 'utf8');
const lines = text.trim().split(/\r?\n/).filter(line => line.trim().length > 0);
const labels = [];
const datasetsMap = {};
lines.forEach(line => {
  const entry = JSON.parse(line);
  const t = new Date(entry.timestamp);
  labels.push(t.getHours() + ':' + t.getMinutes().toString().padStart(2, '0'));
  
  Object.keys(entry.algo_win_rates).forEach(algo => {
     if (!datasetsMap[algo]) datasetsMap[algo] = [];
     datasetsMap[algo].push((entry.algo_win_rates[algo] * 100).toFixed(1));
  });
});
console.log(labels);
console.log(datasetsMap);
