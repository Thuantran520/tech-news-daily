const fs = require('fs');
let code = fs.readFileSync('/mnt/c/Tools/tech-news-daily/js/article.js', 'utf-8');

// Replace the if condition to always build ratingHtml if heuristic_algo is present or if we want to show it
code = code.replace(
    /if \(!articleData\.has_ai_summary && !articleData\.title_only\) \{/,
    'if (!articleData.title_only) {'
);
code = code.replace(
    /const algoDisplayName = articleData\.has_ai_summary \? '✨ Gemini 2\.0 AI' : \(modelBadgeMap\[algo\] \|\| algo \|\| 'Thuật toán TextRank'\);/,
    'const algoDisplayName = articleData.heuristic_algo ? (modelBadgeMap[algo] || algo) : (articleData.has_ai_summary ? "✨ Gemini 2.0 AI" : "Thuật toán TextRank");'
);

// For CVE and PDF, maybe we don't want the up/down vote buttons?
// The user might just want to see the badge.
// We can hide buttons if it's NVD API or PDF.
code = code.replace(
    /<div style="display:flex; gap:8px;">/,
    `<div style="display:flex; gap:8px; ${(algo === 'NVD API' || algo === 'Trình xem PDF' || articleData.has_ai_summary) ? 'display:none;' : ''}">`
);

fs.writeFileSync('/mnt/c/Tools/tech-news-daily/js/article.js', code, 'utf-8');
