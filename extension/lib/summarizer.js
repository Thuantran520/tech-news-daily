/**
 * summarizer.js — Client-side extractive summarizer (Zero-API, MV3 CSP safe)
 * Combines term frequency, title overlap, numeric/unit metrics, security/CVE signals,
 * and sentence diversity filtering (similar to TextRank/MMR intuition).
 */
(function (global) {
  'use strict';

  const STOP_WORDS = new Set([
    'và', 'của', 'cho', 'trong', 'với', 'tại', 'nhà', 'người', 'ngày', 'được', 'là', 'các', 'những',
    'một', 'nhiều', 'này', 'đó', 'khi', 'từ', 'đã', 'sẽ', 'đang', 'có', 'thể', 'về', 'theo', 'sau',
    'qua', 'như', 'nhưng', 'hoặc', 'nếu', 'cũng', 'rằng', 'nên', 'vào', 'ra', 'lên', 'xuống', 'nhất',
    'the', 'and', 'for', 'with', 'that', 'this', 'from', 'have', 'has', 'had', 'were', 'was', 'are',
    'will', 'would', 'could', 'should', 'into', 'over', 'after', 'before', 'about', 'their', 'there',
    'they', 'them', 'more', 'most', 'also', 'than', 'then', 'when', 'where', 'which', 'while', 'been',
    'your', 'our', 'its', 'not', 'but', 'can', 'all', 'one', 'two', 'new', 'said', 'says'
  ]);

  const SECURITY_TERMS = /\b(cve-\d{4}-\d+|cvss|rce|xss|sql\s*injection|zero-?day|exploit|ransomware|malware|phishing|patch|vulnerability|breach|backdoor|botnet|auth\s*bypass)\b/i;
  const METRIC_TERMS = /(\d+(?:[.,]\d+)?\s*(?:%|usd|\$|gb|tb|mb|ghz|mhz|ms|nm|x|lần|triệu|tỷ|million|billion|thousand)|\bcvss\s*\d+(?:\.\d+)?)/i;

  function tokenize(text) {
    if (!text) return [];
    return text
      .toLowerCase()
      .replace(/[^\p{L}\p{N}-]+/gu, ' ')
      .split(/\s+/)
      .filter(w => w.length >= 2 && !STOP_WORDS.has(w));
  }

  function splitSentences(text) {
    if (!text) return [];
    const cleaned = text.replace(/\s+/g, ' ').trim();
    if (!cleaned) return [];
    const raw = cleaned.split(/(?<=[.!?])\s+(?=[\p{Lu}"'“‘(\d])/u);
    return raw
      .map(s => s.trim())
      .filter(s => s.length >= 30 && s.length <= 480 && s.split(/\s+/).length >= 6);
  }

  function jaccard(setA, setB) {
    if (!setA.size || !setB.size) return 0;
    let inter = 0;
    for (const item of setA) {
      if (setB.has(item)) inter++;
    }
    return inter / (setA.size + setB.size - inter);
  }

  function extractCves(text) {
    if (!text) return [];
    const matches = text.match(/CVE-\d{4}-\d{4,7}/gi) || [];
    return [...new Set(matches.map(m => m.toUpperCase()))].slice(0, 6);
  }

  function summarize(title, bodyText, fallbackSummary, maxInsights = 4) {
    const sourceText = (bodyText && bodyText.trim().length >= 120) ? bodyText : (fallbackSummary || '');
    const sentences = splitSentences(sourceText);

    const cves = extractCves(`${title || ''} ${sourceText}`);
    const wordCount = (sourceText.match(/\S+/g) || []).length;
    const readingTimeMins = Math.max(1, Math.round(wordCount / 220));

    if (sentences.length === 0) {
      return {
        coreTakeaway: (fallbackSummary || title || '').trim(),
        highlights: [],
        cves,
        readingTimeMins,
        wordCount
      };
    }

    const freq = new Map();
    const sentTokens = sentences.map(s => {
      const toks = tokenize(s);
      for (const t of toks) {
        freq.set(t, (freq.get(t) || 0) + 1);
      }
      return new Set(toks);
    });

    const maxFreq = Math.max(1, ...freq.values());
    const titleSet = new Set(tokenize(title || ''));

    const scored = sentences.map((text, idx) => {
      const tokSet = sentTokens[idx];
      let tfScore = 0;
      for (const t of tokSet) {
        tfScore += (freq.get(t) || 0) / maxFreq;
      }
      tfScore = tokSet.size ? tfScore / Math.sqrt(tokSet.size) : 0;

      const titleOverlap = jaccard(tokSet, titleSet);
      const posBonus = idx === 0 ? 1.2 : (idx < 3 ? 0.65 : (idx < 6 ? 0.25 : 0));
      const metricBonus = METRIC_TERMS.test(text) ? 0.9 : 0;
      const secBonus = SECURITY_TERMS.test(text) ? 1.1 : 0;
      const lenPenalty = text.length > 320 ? -0.35 : 0;

      return {
        idx,
        text,
        tokSet,
        score: tfScore * 2.2 + titleOverlap * 3.0 + posBonus + metricBonus + secBonus + lenPenalty
      };
    });

    scored.sort((a, b) => b.score - a.score);

    const selected = [];
    for (const cand of scored) {
      if (selected.length >= maxInsights) break;
      const tooSimilar = selected.some(s => jaccard(s.tokSet, cand.tokSet) > 0.52);
      if (!tooSimilar) {
        selected.push(cand);
      }
    }

    const coreTakeaway = selected[0]?.text || sentences[0];
    const orderedHighlights = [...selected].sort((a, b) => a.idx - b.idx).map(s => s.text);

    return {
      coreTakeaway,
      highlights: orderedHighlights,
      cves,
      readingTimeMins,
      wordCount
    };
  }

  global.TNSummarizer = {
    summarize,
    extractCves
  };
})(typeof window !== 'undefined' ? window : self);
