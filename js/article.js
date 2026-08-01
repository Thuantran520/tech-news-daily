const params = new URLSearchParams(window.location.search);
const articleId = params.get('id');
let articleData = null;
let cachedData = null;

const stateLoading = document.getElementById('state-loading');
const stateError = document.getElementById('state-error');
const articleContent = document.getElementById('article-content');

async function loadArticle() {
  if (!articleId) {
    showError();
    return;
  }
  
  try {
    const res = await fetch(`data/news.json?_=${Date.now()}`);
    const data = await res.json();
    cachedData = data;
    
    articleData = data.items.find(i => i.id === articleId);
    if (!articleData) throw new Error("Not found");
    
    renderArticle();
  } catch(e) {
    showError();
  }
}

function showError() {
  stateLoading.style.display = 'none';
  stateError.style.display = 'block';
}

function renderArticle() {
  stateLoading.style.display = 'none';
  articleContent.style.display = 'block';
  
  document.title = articleData.title + " - Tech News Daily";
  
  document.getElementById('a-source').textContent = articleData.source;
  document.getElementById('a-source').className = `tag ${articleData.region === 'vn' ? 'tag-vn' : (articleData.region === 'science' ? 'tag-science' : 'tag-intl')}`;
  
  const d = new Date(articleData.published_ts * 1000);
  document.getElementById('a-date').textContent = d.toLocaleString('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    day: 'numeric',
    month: 'numeric',
    year: 'numeric',
    hour12: false
  });
  
  let displayTitle = articleData.title;
  if (articleData.link.includes('cvefeed.io') || displayTitle.match(/^CVE-\d+-\d+\s*[-:]\s*/i)) {
      displayTitle = displayTitle.replace(/^CVE-\d+-\d+\s*[-:]\s*/i, '');
  }
  document.getElementById('a-title').textContent = displayTitle;
  document.getElementById('btn-original-bottom').href = articleData.link;
  
  // Update bookmark button status
  updateSaveButtonUI();
  
  // Hide AI box for MXH or title_only articles
  const domain = getDomain(articleData.link);
  const isMXH = ['facebook.com','twitter.com','x.com','reddit.com','t.me','tiktok.com'].some(d => domain.includes(d));
  const isDirect = articleData.title_only || isMXH;
  const aiBox = document.querySelector('.ai-glass-box');
  if (aiBox) {
    aiBox.style.display = isDirect ? 'none' : 'block';
  }
  
  // Hiển thị nút dịch cho tất cả bài quốc tế và khoa học (kể cả khi chưa có original_content)
  if (articleData.region === 'intl' || articleData.region === 'science') {
    document.getElementById('lang-toggle-wrap').style.display = 'flex';
  }
  
  // Helper function to extract first image from markdown content
  function getFirstImageFromContent(content) {
    if (!content) return null;
    const imgMatch = content.match(/!\[.*?\]\((.*?)\)/);
    if (imgMatch && imgMatch[1]) return imgMatch[1];
    
    // Also try to find raw img tags if any
    const htmlImgMatch = content.match(/<img[^>]+src=["']([^"']+)["']/i);
    if (htmlImgMatch && htmlImgMatch[1]) return htmlImgMatch[1];
    
    return null;
  }

  // Determine the best thumbnail
  let finalThumbnail = articleData.thumbnail;
  if (!finalThumbnail) {
    finalThumbnail = getFirstImageFromContent(articleData.content) || getFirstImageFromContent(articleData.original_content);
  }

  const img = document.getElementById('a-image');
  if (articleData.type === 'youtube') {
    img.style.display = 'none'; // Hide thumbnail for Youtube since we show iframe
    
    // Hide 'Youtube' source badge if requested
    const srcBadge = document.getElementById('a-source');
    if (srcBadge && srcBadge.textContent.toLowerCase().includes('youtube')) {
      srcBadge.style.display = 'none';
    }
  } else if (finalThumbnail) {
    img.src = finalThumbnail;
    img.style.display = 'block';
  } else {
    img.style.display = 'none';
  }
  
  renderBodyContent('vn');
}

let currentLang = 'vn';
function setLang(lang) {
  if (lang === currentLang) return;
  currentLang = lang;
  
  const btnVn = document.getElementById('lang-btn-vn');
  const btnEn = document.getElementById('lang-btn-en');
  const btnBi = document.getElementById('lang-btn-bi');
  
  if (btnVn) {
    btnVn.style.background = lang === 'vn' ? 'var(--bg-card)' : 'transparent';
    btnVn.style.color = lang === 'vn' ? 'var(--text-primary)' : 'var(--text-secondary)';
  }
  if (btnEn) {
    btnEn.style.background = lang === 'en' ? 'var(--bg-card)' : 'transparent';
    btnEn.style.color = lang === 'en' ? 'var(--text-primary)' : 'var(--text-secondary)';
  }
  if (btnBi) {
    btnBi.style.background = lang === 'bi' ? 'var(--bg-card)' : 'transparent';
    btnBi.style.color = lang === 'bi' ? 'var(--text-primary)' : 'var(--text-secondary)';
  }
  
  renderBodyContent(lang);
}

function smartSentenceSplit(text) {
  if (!text) return [];
  
  // Protect version numbers, decimals, code identifiers (e.g. blog_langs.content, v0.31.9.0, 2.0.1)
  let protectedText = text.replace(/(\b[a-zA-Z0-9_\-$]+\b)\.([a-zA-Z0-9_\-$]+\b)/g, '$1__DOT__$2');
  protectedText = protectedText.replace(/(\b[a-zA-Z0-9_\-$]+\b)\.([a-zA-Z0-9_\-$]+\b)__DOT__/g, '$1__DOT__$2__DOT__');
  
  const abbreviations = ['phiên bản', 'ver', 'version', 'dr', 'mr', 'mrs', 'ms', 'prof', 'inc', 'ltd', 'vs', 'no', 'v.v', 'tp', 'co', 'corp'];
  abbreviations.forEach(abbr => {
    const reg = new RegExp(`\\b${abbr}\\.`, 'gi');
    protectedText = protectedText.replace(reg, `${abbr}__DOT__`);
  });

  let rawSentences = protectedText.match(/[^.!?\n]+[.!?\n]+/g) || [protectedText];
  
  let resultSentences = [];
  let currentAccumulator = "";

  for (let raw of rawSentences) {
    let s = raw.replace(/__DOT__/g, '.').trim();
    if (!s) continue;
    
    if (currentAccumulator) {
      s = currentAccumulator + " " + s;
      currentAccumulator = "";
    }
    
    const openParen = (s.match(/\(/g) || []).length;
    const closeParen = (s.match(/\)/g) || []).length;
    const openBracket = (s.match(/\[/g) || []).length;
    const closeBracket = (s.match(/\]/g) || []).length;
    
    const isUnclosed = (openParen > closeParen) || (openBracket > closeBracket);
    const isTrailingPreposition = /\b(phiên bản|ver|version|với|là|và|hoặc|cho|trong|tại|theo|do|bởi)\s*\.?$/i.test(s);

    if ((isUnclosed || isTrailingPreposition) && s.length < 250) {
      currentAccumulator = s;
    } else {
      resultSentences.push(s);
    }
  }

  if (currentAccumulator) {
    resultSentences.push(currentAccumulator);
  }

  return resultSentences;
}

function generateExtractiveSummary(text, lang, numSentences = 5, title = "", returnRaw = false) {
  if (!text) return returnRaw ? [] : "";
  
  // 1. Clean HTML tags
  const parser = new DOMParser();
  const doc = parser.parseFromString(text, 'text/html');
  
  if (lang === 'en') {
    doc.querySelectorAll('.lang-vi, .translated-text').forEach(el => el.remove());
  } else {
    doc.querySelectorAll('.lang-en, .original-text').forEach(el => el.remove());
  }
  
  let cleanText = doc.body.textContent || "";
  
  // 2. Extract Title Keywords for Topic Focus
  const titleWords = (title || "").toLowerCase().match(/\b[\wđĐáàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵ]+\b/g) || [];
  const titleKeyWords = new Set(titleWords.filter(w => w.length > 2));
  
  // 3. Smart Sentence Tokenization & Junk Filtering
  let sentences = smartSentenceSplit(cleanText);
  
  const junkPatterns = [
    /http/i, /www\./i, /\.com\//i, /youtu\.be/i, /subscribe/i,
    /xem thêm/i, /đọc thêm/i, /bản quyền/i, /theo dõi/i, /chia sẻ/i,
    /bấm vào/i, /quảng cáo/i, /liên hệ/i, /mọi quyền/i, /tác giả/i,
    /copyright/i, /all rights reserved/i, /follow us/i, /click here/i,
    /nguồn:/i, /ảnh:/i, /video:/i,
    /báo cáo lỗ hổng/i, /báo cáo bảo mật/i, /cve id\s*:/i, /published\s*:/i,
    /severity\s*:/i, /visit the link/i, /chi tiết kỹ thuật/i, /cisa alert/i
  ];
  
  sentences = sentences.map(s => s.trim()).filter(s => {
    if (s.length < 22 || s.length > 350) return false;
    for (let pattern of junkPatterns) {
      if (pattern.test(s)) return false;
    }
    return true;
  });

  if (sentences.length === 0) {
    return returnRaw ? [] : `<p style="color: var(--text-muted); font-style: italic; margin: 0;">Chưa có nội dung tóm tắt chi tiết.</p>`;
  }

  if (sentences.length <= numSentences) {
    return returnRaw ? sentences.map((s,i) => ({sentence: s, index: i})) : formatSummaryList(sentences);
  }
  
  // 4. Extended Stop Words List
  const stopWords = new Set([
    "và", "của", "cho", "trong", "với", "tại", "nhà", "người", "ngày", "được", "the", "and", "for", "with", "that", "this", "from", "tin", "bài", "về", "có", "thể", "đã", "sẽ", "đang", "là", "nhiều", "một", "những", "các", "như", "để", "không", "nhưng", "khi", "đến", "này", "theo", "sau", "qua", "ra", "vào", "cũng", "được", "bởi", "hơn", "cho biết", "nói rằng", "theo đó", "cho hay", "tại đây", "ngoài ra", "tuy nhiên", "mới đây", "tháng", "năm", "bên cạnh đó", "also", "however", "said", "reported", "according", "more", "been", "have", "were", "which", "will", "would", "about", "into", "their", "than", "other", "some", "them"
  ]);

  // 5. Build Sentence Token Sets for TextRank Graph
  const sentenceTokens = sentences.map(sentence => {
    const words = sentence.toLowerCase().match(/\b[\wđĐáàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵ]+\b/g) || [];
    return words.filter(w => !stopWords.has(w) && w.length > 2);
  });

  const N = sentences.length;
  // Initialize similarity matrix
  const simMatrix = Array.from({ length: N }, () => Array(N).fill(0));
  
  for (let i = 0; i < N; i++) {
    for (let j = i + 1; j < N; j++) {
      const setA = new Set(sentenceTokens[i]);
      const tokensB = sentenceTokens[j];
      if (setA.size === 0 || tokensB.length === 0) continue;
      
      let common = 0;
      for (let w of tokensB) {
        if (setA.has(w)) common++;
      }
      
      if (common > 0) {
        const sim = common / (Math.log(setA.size + 1) + Math.log(tokensB.length + 1));
        simMatrix[i][j] = sim;
        simMatrix[j][i] = sim;
      }
    }
  }

  // 6. TextRank PageRank Iteration (dampening d = 0.85, 20 iterations)
  const d = 0.85;
  let rankScores = Array(N).fill(1.0);
  
  for (let iter = 0; iter < 20; iter++) {
    const nextScores = Array(N).fill(1.0 - d);
    for (let i = 0; i < N; i++) {
      let sumSim = 0;
      for (let k = 0; k < N; k++) sumSim += simMatrix[i][k];
      
      if (sumSim > 0) {
        for (let j = 0; j < N; j++) {
          if (i !== j && simMatrix[i][j] > 0) {
            nextScores[j] += d * (simMatrix[i][j] / sumSim) * rankScores[i];
          }
        }
      }
    }
    rankScores = nextScores;
  }

  // 7. Combine TextRank Graph Scores with Feature Signals
  const titleMultiplier = parseFloat(localStorage.getItem('pref_title_multiplier') || '1.8');
  
  let scoredSentences = sentences.map((sentence, index) => {
    let score = rankScores[index];
    const tokens = sentenceTokens[index];
    let titleMatches = 0;
    
    for (let token of tokens) {
      if (titleKeyWords.has(token)) titleMatches++;
    }
    
    // Title similarity multiplier
    if (titleMatches > 0) {
      score *= (1 + (titleMultiplier - 1) * titleMatches);
    }
    
    // Penalize generic intro/definition sentences
    if (/^[\w\s\-$]+ (là|is|are|was|were) (khung|hệ thống|mô hình|phần mềm|a framework|an application|a tool)/i.test(sentence)) {
      score *= 0.35;
    }
    
    // Metrics, percentages, numbers, security CVE signals boost
    if (/\d+/.test(sentence)) score *= 1.25;
    if (/%|\$|USD|VND|GB|TB|AI|CVE|XSS|RCE|SQLi/i.test(sentence)) score *= 1.40;
    if (/["'””]/.test(sentence)) score *= 1.15;
    
    // Lead position bonus
    if (index < 2) score *= 1.35;
    else if (index < 5) score *= 1.15;
    
    return { sentence, score, index };
  });
  
  scoredSentences.sort((a, b) => b.score - a.score);
  
  // 8. Redundancy Filtering (Diversity Check)
  let selected = [];
  for (let cand of scoredSentences) {
    if (selected.length >= numSentences) break;
    let isDuplicate = selected.some(s => {
      let wordsA = new Set(s.sentence.toLowerCase().split(/\s+/));
      let wordsB = cand.sentence.toLowerCase().split(/\s+/);
      let matchCount = wordsB.filter(w => w.length > 3 && wordsA.has(w)).length;
      return matchCount > Math.min(wordsA.size, wordsB.length) * 0.50;
    });
    if (!isDuplicate) {
      selected.push(cand);
    }
  }
  
  selected.sort((a, b) => a.index - b.index);
  
  if (returnRaw) return selected;
  return formatSummaryList(selected.map(s => s.sentence));
}

function formatSummaryList(sentences) {
  const formattedItems = sentences.map((sentence) => {
    let cleanS = sentence.replace(/^[*-]\s*/, '').trim();
    // Highlight metrics, numbers, currency, and specs
    cleanS = cleanS.replace(/(\b\d+(?:[\.,]\d+)?%\b|\b\$\d+(?:[\.,]\d+)?(?:\s*(?:tỷ|triệu|billion|million|k))?\b|\b\d+(?:[\.,]\d+)?\s*(?:GB|TB|RAM|Hz|GHz|MP|W|mAh)\b)/gi, '<strong class="metric-highlight">$1</strong>');
    
    return `
      <li class="detailed-summary-item">
        <span class="summary-bullet">✦</span>
        <span class="summary-item-text">${cleanS}</span>
      </li>
    `;
  }).join('');
  
  return `<ul class="detailed-summary-list">${formattedItems}</ul>`;
}

function renderBodyContent(lang) {
  const bodyEl = document.getElementById('a-body');
  const titleEl = document.getElementById('a-title');
  
  let displayTitle = lang === 'en' ? (articleData.original_title || articleData.title) : articleData.title;
  if (articleData.link.includes('cvefeed.io') || displayTitle.match(/^CVE-\d+-\d+\s*[-:]\s*/i)) {
      displayTitle = displayTitle.replace(/^CVE-\d+-\d+\s*[-:]\s*/i, '');
  }
  titleEl.textContent = displayTitle;  
  
  const isVideo = articleData.type === 'youtube';

  // Render highlights block ONLY for normal articles (Hide standalone highlights box for YouTube videos to ensure EXACTLY 1 CARD!)
  const hlBox = document.getElementById('article-highlights');
  const hlList = document.getElementById('highlights-list');
  if (hlBox && hlList) {
    if (isVideo) {
      hlBox.style.display = 'none'; // Consolidate into single video card below!
    } else {
      // Build ratingHtml một lần — dùng chung cho cả 2 nhánh
      let ratingHtml = '';
      if (!articleData.has_ai_summary && !articleData.title_only) {
        const algo = articleData.heuristic_algo || 'TextRank';
        const modelBadgeMap = {
          "TextRank": "Thuật toán TextRank",
          "LSA": "Thuật toán LSA",
          "Newspaper3k": "Thuật toán Newspaper3k",
          "LexRank": "Thuật toán LexRank",
          "Luhn": "Thuật toán Luhn",
          "SumBasic": "Thuật toán SumBasic",
          "PyTextRank": "Thuật toán PyTextRank",
          "KLSum": "Thuật toán KLSum",
          "Reduction": "Thuật toán Reduction"
        };
        const algoDisplayName = articleData.has_ai_summary ? '✨ Gemini 2.0 AI' : (modelBadgeMap[algo] || algo || 'Thuật toán TextRank');
        const votedData = localStorage.getItem('heuristics_voted_' + articleData.id);
        if (votedData) {
          ratingHtml = `<div style="margin-top: 16px; font-size: 13px; color: var(--text-muted); border-top: 1px dashed rgba(255,255,255,0.1); padding-top: 12px; display:flex; justify-content:space-between; align-items:center;">
            <span>Thuật toán: <strong style="color:var(--accent-primary)">${algoDisplayName}</strong></span>
            <span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Đã đóng góp</span>
          </div>`;
        } else {
          ratingHtml = `<div id="rating-group-article-${articleData.id}" style="margin-top: 16px; font-size: 13px; color: var(--text-muted); display: flex; align-items: center; justify-content: space-between; border-top: 1px dashed rgba(255,255,255,0.1); padding-top: 12px;">
            <span>Thuật toán: <strong style="color:var(--accent-primary)">${algoDisplayName}</strong></span>
            <div style="display:flex; gap:8px;">
              <button onclick="rateHeuristicArticle('${algo}', 'up', event, '${articleData.id}')" style="cursor:pointer; background:rgba(16,185,129,0.1); color:var(--accent-emerald); border:1px solid rgba(16,185,129,0.2); border-radius:4px; padding:4px 12px;" title="Tốt">👍 Tốt</button>
              <button onclick="rateHeuristicArticle('${algo}', 'down', event, '${articleData.id}')" style="cursor:pointer; background:rgba(239,68,68,0.1); color:var(--accent-rose); border:1px solid rgba(239,68,68,0.2); border-radius:4px; padding:4px 12px;" title="Tệ">👎 Tệ</button>
            </div>
          </div>`;
        }
      }

      const isSecurityArticle = (articleData.source === 'CVE' || articleData.source === 'CISA' || articleData.source === 'CISA News' || (articleData.link && articleData.link.includes('cvefeed')));
      // Dùng highlights_en nếu có, fallback về highlights tiếng Việt
      let currentHighlights = lang === 'en'
        ? (articleData.highlights_en?.length ? articleData.highlights_en : (articleData.highlights || []))
        : (articleData.highlights || []);
      
      // Fix broken English highlights for CVEs
      if (isSecurityArticle && lang === 'en') {
        currentHighlights = null;
      }

      if (currentHighlights && Array.isArray(currentHighlights) && currentHighlights.length > 0) {
        hlList.innerHTML = currentHighlights.map(h => `<li style="margin-bottom: 8px; font-size: 15px; line-height: 1.5;">${h}</li>`).join('');

        const titleElHeader = hlBox.querySelector('h3');
        if (titleElHeader) {
          titleElHeader.innerHTML = lang === 'en'
            ? `<i class="ph-fill ph-sparkle"></i> Key Highlights`
            : `<i class="ph-fill ph-sparkle"></i> Điểm tin nhanh`;
        }

        hlBox.innerHTML = titleElHeader.outerHTML +
          `<ul id="highlights-list" style="margin: 0; padding-left: 20px;">${hlList.innerHTML}</ul>` +
          ratingHtml;
        hlBox.style.display = 'block';
      } else {
        // Fallback: tự tạo highlights từ summary nếu highlights rỗng
        const fallbackText = lang === 'en'
          ? (articleData.original_summary || articleData.summary || '')
          : (articleData.summary || '');

        if (fallbackText && fallbackText.trim().length > 20) {
          const sentences = fallbackText
            .replace(/\.\.\./g, '…')
            .split(/(?<=[.!?…])\s+/)
            .map(s => s.trim())
            .filter(s => s.length > 20 && s.length < 300);
          const bullets = sentences.slice(0, 3);

          if (bullets.length > 0) {
            const titleElHeader2 = hlBox.querySelector('h3');
            if (titleElHeader2) {
              titleElHeader2.innerHTML = lang === 'en'
                ? `<i class="ph-fill ph-sparkle"></i> Key Highlights`
                : `<i class="ph-fill ph-sparkle"></i> Điểm tin nhanh`;
            }
            const bulletHtml = bullets.map(b => `<li style="margin-bottom: 8px; font-size: 15px; line-height: 1.5;">${b}</li>`).join('');
            hlBox.innerHTML = (titleElHeader2 ? titleElHeader2.outerHTML : '<h3><i class="ph-fill ph-sparkle"></i> Điểm tin nhanh</h3>') +
              `<ul id="highlights-list" style="margin: 0; padding-left: 20px;">${bulletHtml}</ul>` +
              ratingHtml;
            hlBox.style.display = 'block';
          } else {
            hlBox.style.display = 'none';
          }
        } else {
          hlBox.style.display = 'none';
        }
      }

    }
  }
  
  // Lấy nội dung thích hợp theo ngôn ngữ
  const hasOriginalContent = !!(articleData.original_content && articleData.original_content.trim());
  const hasOriginalSummary = !!(articleData.original_summary && articleData.original_summary.trim());
  const hasAnyOriginal = hasOriginalContent || hasOriginalSummary;

  let contentText, summaryText;
  if (lang === 'en') {
    contentText = articleData.original_content || '';
    summaryText = articleData.original_summary || '';
    // Nếu không có bản gốc — hiển thị fallback
    if (!hasAnyOriginal) {
      contentText = '';
      summaryText = '\u26a0\ufe0f Nội dung tiếng Anh gốc chưa có sẵn. Bài viết này chỉ được cào tiêu đề hoặc là video YouTube. Nhấn vào “Xem bài gốc\u201d để đọc tiếng Anh trực tiếp.';
    }
  } else {
    contentText = articleData.content || '';
    summaryText = articleData.summary || '';
  }
  
  let summaryCardHtml = '';
  if (summaryText || contentText || isVideo) {
    const cardIcon = isVideo ? '<i class="ph-fill ph-film-strip"></i>' : '<i class="ph-fill ph-book-open"></i>';
    const cardTitle = isVideo ? 'Ý chính video' : 'Ý chính đáng đọc';
    
    let mainSummary;
    let detailedSummary = '';
    
    if (isVideo) {
      const currentHighlights = lang === 'en' ? (articleData.highlights_en || []) : (articleData.highlights || []);
      if (currentHighlights && Array.isArray(currentHighlights) && currentHighlights.length > 0) {
        mainSummary = `<ul class="detailed-summary-list">` + currentHighlights.map(h => {
          let cleanH = h.replace(/^[-*]\s*/, '').replace(/YouTube Video mô tả:\s*/i, 'Mô tả video: ').replace(/Mô tả video:\s*/i, '');
          return `
          <li class="detailed-summary-item">
            <span class="summary-bullet" style="color:var(--accent-primary)">✦</span>
            <span class="summary-item-text">${cleanH}</span>
          </li>
        `;
        }).join('') + `</ul>`;
      } else if (summaryText && summaryText.includes('✨ AI:')) {
        mainSummary = marked.parse(summaryText.replace('✨ AI:\n', '').replace('✨ AI:', '')) + '<br><small style="color:var(--text-muted);"><i class="ph-fill ph-sparkle"></i> Tóm tắt bằng AI từ phụ đề video</small>';
      } else {
        const textToSummarize = contentText ? contentText : summaryText;
        mainSummary = generateExtractiveSummary(textToSummarize, lang, 4, displayTitle);
      }
    } else {
      let vnSummary = articleData.summary ? articleData.summary.replace(/\n/g, '<br>') : 'Chưa có ý chính từ nguồn.';
      if (lang === 'bi' && hasAnyOriginal) {
        let enSummary = articleData.original_summary ? articleData.original_summary.replace(/\n/g, '<br>') : '';
        mainSummary = `<div class="lang-vi" style="margin-bottom:8px">${vnSummary}</div><div class="lang-en" style="color:var(--text-muted); padding-left:8px; border-left:2px solid rgba(255,255,255,0.1);">${enSummary}</div>`;
      } else {
        mainSummary = summaryText ? summaryText.replace(/\n/g, '<br>') : 'Chưa có ý chính từ nguồn.';
      }
    }
    
    summaryCardHtml = `
      <div class="summary-card">
        <h3 style="font-size:16px; color:var(--accent-emerald); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px; display: flex; align-items: center; gap: 8px;">${cardIcon} ${cardTitle}</h3>
        <div style="font-size: 16px; font-weight: 500; color: var(--text-secondary); line-height: 1.6;">${mainSummary}</div>
      </div>
    `;
  }
  
  // Estimate read time and sources count for normal articles
  if (articleData.type !== 'youtube' && !((articleData.link || "").toLowerCase().endsWith('.pdf'))) {
    const mins = Math.max(1, Math.ceil(contentText.length / 1000));
    document.getElementById('a-readtime').textContent = `~${mins} phút đọc`;

    let sourceCount = 1;
    if (cachedData.trending) {
      const topic = cachedData.trending.find(t => t.id === articleData.id || t.sources.some(s => s.id === articleData.id));
      if (topic) sourceCount = topic.sources.length;
    }
    
    const metaContainer = document.getElementById('meta-info-group');
    if (metaContainer && !document.getElementById('source-count-badge')) {
      const badge = document.createElement('span');
      badge.id = 'source-count-badge';
      badge.className = 'tag';
      badge.style.background = 'var(--bg-elevated)';
      badge.style.color = 'var(--text-muted)';
      badge.textContent = `NGUỒN ĐƯA TIN · ${sourceCount} nguồn`;
      metaContainer.insertBefore(badge, metaContainer.firstChild);
    }
  }

  // Handle PDF
  const linkLower = (articleData.link || "").toLowerCase();
  if (linkLower.endsWith('.pdf')) {
    bodyEl.innerHTML = `
      ${summaryCardHtml}
      <div style="width: 100%; height: 85vh; border-radius: 12px; overflow: hidden; margin-bottom: 24px;">
        <iframe src="${articleData.link}" width="100%" height="100%" style="border: none;"></iframe>
      </div>
    `;
    return;
  }
  
  // Handle YouTube
  if (articleData.type === 'youtube' && articleData.video_id) {
    const hasListening = articleData.listening_lines && articleData.listening_lines.length > 0;
    
    let transcriptHtml = '';
    if (hasListening) {
      const linesHtml = articleData.listening_lines.map(line => {
        return `<p class="yt-line" data-start="${line.time}" data-dur="${line.duration}">${line.text}</p>`;
      }).join('');
      
      transcriptHtml = `
      <div id="yt-transcript-box" style="margin-top: 24px;">
        <h3 style="font-size:16px; color:var(--text-primary); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px; border-bottom:1px solid var(--border-strong); padding-bottom:8px;">
          <i class="ph-fill ph-headphones"></i> Luyện nghe (Listening Mode)
        </h3>
        <div id="yt-transcript-content" style="max-height: 300px; overflow-y: auto; padding: 16px; background: rgba(0,0,0,0.15); border-radius: 12px; font-size: 15px; color: var(--text-secondary); line-height: 1.8; border: 1px solid var(--border-light);">
          <style>
            .yt-line { padding: 4px 8px; border-radius: 6px; transition: all 0.3s; cursor: pointer; margin: 4px 0; }
            .yt-line:hover { background: rgba(255,255,255,0.05); }
            .yt-line.active { background: rgba(59, 130, 246, 0.2); color: #fff; font-weight: 500; border-left: 3px solid var(--accent-primary); }
          </style>
          ${linesHtml}
        </div>
      </div>
      `;
    } else if (contentText) {
      const formattedContent = contentText.split('\\n').filter(p => p.trim()).map(p => `<p style="margin-bottom: 16px;">${p}</p>`).join('');
      transcriptHtml = `
      <div id="yt-description-box" style="margin-top: 24px; padding: 20px; background: var(--bg-card); border-radius: 12px; border: 1px solid var(--border-light);">
        <h3 style="font-size:16px; color:var(--text-primary); margin-bottom:16px; border-bottom:1px solid var(--border-strong); padding-bottom:8px;">
          <i class="ph-fill ph-file-text"></i> Nội dung / Phụ đề
        </h3>
        <div style="font-size: 15px; color: var(--text-secondary); line-height: 1.8;">
          ${formattedContent}
        </div>
      </div>
      `;
    }

    bodyEl.innerHTML = `
      <div style="position:relative; padding-bottom:56.25%; height:0; overflow:hidden; border-radius:16px; margin-bottom:24px; box-shadow: 0 8px 24px rgba(0,0,0,0.4);">
        <iframe id="yt-player" src="https://www.youtube.com/embed/${articleData.video_id}?enablejsapi=1" style="position:absolute; top:0; left:0; width:100%; height:100%; border:0" allowfullscreen></iframe>
      </div>
      ${summaryCardHtml}
      ${transcriptHtml}
    `;
    
    // Tích hợp YouTube IFrame API để theo dõi thời gian
    if (hasListening) {
      if (!window.YT) {
        const tag = document.createElement('script');
        tag.src = "https://www.youtube.com/iframe_api";
        const firstScriptTag = document.getElementsByTagName('script')[0];
        firstScriptTag.parentNode.insertBefore(tag, firstScriptTag);
      }
      
      const checkYtReady = setInterval(() => {
        if (window.YT && window.YT.Player) {
          clearInterval(checkYtReady);
          let player;
          player = new YT.Player('yt-player', {
            events: {
              'onStateChange': function(event) {
                if (event.data == YT.PlayerState.PLAYING) {
                  if (!window.ytInterval) {
                    window.ytInterval = setInterval(() => {
                      const time = player.getCurrentTime();
                      const lines = document.querySelectorAll('.yt-line');
                      let activeLine = null;
                      lines.forEach(line => {
                        const start = parseFloat(line.getAttribute('data-start'));
                        const dur = parseFloat(line.getAttribute('data-dur'));
                        if (time >= start && time <= start + dur + 0.5) {
                          activeLine = line;
                        }
                      });
                      if (activeLine && !activeLine.classList.contains('active')) {
                        lines.forEach(l => l.classList.remove('active'));
                        activeLine.classList.add('active');
                        activeLine.scrollIntoView({ behavior: 'smooth', block: 'center' });
                      }
                    }, 500);
                  }
                } else {
                  clearInterval(window.ytInterval);
                  window.ytInterval = null;
                }
              }
            }
          });
          
          // Click to seek
          document.getElementById('yt-transcript-content').addEventListener('click', (e) => {
            const line = e.target.closest('.yt-line');
            if (line && player && typeof player.seekTo === 'function') {
              const start = parseFloat(line.getAttribute('data-start'));
              player.seekTo(start, true);
              player.playVideo();
            }
          });
        }
      }, 100);
    }
    return;
  }
  
function detectSecurityDetails(articleData, contentText) {
  const fullText = `${articleData.title} ${articleData.summary || ''} ${contentText}`;
  const upperText = fullText.toUpperCase();
  
  // CVE regex match
  const cveMatches = [...new Set(fullText.match(/CVE-\d{4}-\d{4,7}/gi) || [])].map(c => c.toUpperCase());
  
  // CVSS score / severity match
  const cvssMatch = upperText.match(/CVSS(?:\s*v?\d(?:\.\d)?)?[\s:]*([0-9]\.[0-9])/i) || upperText.match(/SCORE[\s:]*([0-9]\.[0-9])/i) || upperText.match(/(?:CRITICAL|HIGH|MEDIUM|LOW)\s*\(([0-9]\.[0-9])\)/i);
  const cvssScore = cvssMatch ? cvssMatch[1] : null;
  
  let severity = null;
  if (cvssScore) {
    const scoreNum = parseFloat(cvssScore);
    if (scoreNum >= 9.0) severity = 'CRITICAL';
    else if (scoreNum >= 7.0) severity = 'HIGH';
    else if (scoreNum >= 4.0) severity = 'MEDIUM';
    else severity = 'LOW';
  } else {
    if (upperText.includes('CRITICAL') || upperText.includes('NGHIÊM TRỌNG')) severity = 'CRITICAL';
    else if (upperText.includes('HIGH') || upperText.includes('MỨC ĐỘ CAO')) severity = 'HIGH';
  }
  
  // Extract Vulnerability Type Badge
  let vulnType = null;
  if (/Stored XSS|XSS|Cross-Site Scripting/i.test(fullText)) vulnType = 'Stored XSS / Cross-Site Scripting';
  else if (/RCE|Remote Code Execution|thực thi mã từ xa/i.test(fullText)) vulnType = 'RCE (Remote Code Execution)';
  else if (/SQL Injection|SQLi/i.test(fullText)) vulnType = 'SQL Injection';
  else if (/Command Injection|thực thi lệnh/i.test(fullText)) vulnType = 'Command Injection';
  else if (/Supply Chain|chuỗi cung ứng/i.test(fullText)) vulnType = 'Supply Chain Attack';
  else if (/Bypass|vượt qua xác thực/i.test(fullText)) vulnType = 'Auth Bypass';

  // Extract Patched Version Badge
  const patchMatch = fullText.match(/(?:vá|fixed in|patched in|phiên bản|version)\s*(v?[\d\.]+)/i);
  const patchVersion = (patchMatch && patchMatch[1] && patchMatch[1].length > 2) ? patchMatch[1] : null;

  const isSecurity = cveMatches.length > 0 || 
    (articleData.link || '').includes('cvefeed.io') || 
    ['bleepingcomputer.com', 'securityweek.com', 'thehackernews.com', 'packetstormsecurity.com', 'cisa.gov', 'exploit-db.com'].some(d => (articleData.link || '').includes(d)) ||
    /lỗ hổng|bảo mật|vulnerability|exploit|zero-day|cve-|cvss/i.test(articleData.title);

  return { isSecurity, cveMatches, cvssScore, severity, vulnType, patchVersion };
}

function renderSummaryRatingWidget(articleId) {
  const voted = localStorage.getItem('summary_voted_' + articleId);
  if (voted) {
    const isUp = (voted === 'up');
    return `
      <div id="summary-rating-group-${articleId}" style="margin-top: 18px; padding-top: 12px; border-top: 1px dashed rgba(255,255,255,0.08); display: flex; align-items: center; justify-content: space-between; font-size: 13px; color: var(--text-muted);">
        <span style="color: ${isUp ? 'var(--accent-emerald)' : 'var(--accent-rose)'}; font-weight: 500; display: flex; align-items: center; gap: 6px;">
          <i class="ph-fill ph-check-circle"></i> Đã đóng góp đánh giá (${isUp ? 'Hữu ích 👍' : 'Chưa tốt 👎'})
        </span>
        <button onclick="retrySummaryWithAdjustment('${articleId}')" class="btn btn-ghost" style="padding: 4px 10px; font-size: 12px; color: var(--accent-primary); border: 1px solid rgba(59,130,246,0.25); border-radius: 6px; display: flex; align-items: center; gap: 4px;">
          <i class="ph-bold ph-arrow-clockwise"></i> Tóm tắt lại
        </button>
      </div>
    `;
  }
  
  return `
    <div id="summary-rating-group-${articleId}" style="margin-top: 18px; padding-top: 12px; border-top: 1px dashed rgba(255,255,255,0.08); display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; font-size: 13px; color: var(--text-muted);">
      <span>Tóm tắt này có hữu ích không?</span>
      <div style="display: flex; gap: 8px; align-items: center;">
        <button onclick="rateDetailedSummary('up', event, '${articleId}')" style="cursor:pointer; background:rgba(16,185,129,0.1); color:var(--accent-emerald); border:1px solid rgba(16,185,129,0.25); border-radius:6px; padding:4px 12px; font-size:12px; font-weight:600; display:flex; align-items:center; gap:4px;" title="Hữu ích">👍 Hữu ích</button>
        <button onclick="rateDetailedSummary('down', event, '${articleId}')" style="cursor:pointer; background:rgba(239,68,68,0.1); color:var(--accent-rose); border:1px solid rgba(239,68,68,0.25); border-radius:6px; padding:4px 12px; font-size:12px; font-weight:600; display:flex; align-items:center; gap:4px;" title="Chưa tốt">👎 Chưa tốt</button>
      </div>
    </div>
  `;
}

  // Handle Normal & Security Articles
  if (contentText) {
    let html = '';
    
    if (lang === 'en') {
      html += `<style>.lang-vi, .translated-text { display: none !important; }</style>`;
    } else if (lang === 'vn') {
      html += `<style>.lang-en, .original-text { display: none !important; }</style>`;
    }
    // For 'bi' (bilingual), we don't hide either, so both show up together in a synchronized way.
    
    const secDetails = detectSecurityDetails(articleData, contentText);
    const targetCount = parseInt(localStorage.getItem('pref_num_sentences') || '5');
    let detailedSummaryHtml = '';
    
    // Fix broken original_content for CVEs
    let cveEnContent = secDetails.isSecurity ? (articleData.original_summary || '') : (articleData.original_content || '');
    let cveVnContent = secDetails.isSecurity ? (articleData.summary || articleData.content || '') : (articleData.content || '');

    if (lang === 'bi' && hasAnyOriginal && !isVideo) {
      if (secDetails.isSecurity) {
        let cleanVN = cveVnContent.replace(/<[^>]*>?/gm, '').replace(/^(BÁO CÁO LỖ HỔNG BẢO MẬT.*?\))/i, '').trim();
        let cleanEN = cveEnContent.replace(/<[^>]*>?/gm, '').trim();
        
        detailedSummaryHtml = `
          <div style="background: rgba(0,0,0,0.2); border: 1px solid var(--border-light); padding: 18px; border-radius: 8px; margin-bottom: 16px;">
            <div class="lang-vi" style="font-size: 15px; color: var(--text-primary); line-height: 1.6; margin-bottom: 12px;">${cleanVN.replace(/\n/g, '<br>')}</div>
            <div class="lang-en" style="font-size: 14.5px; color: var(--text-muted); line-height: 1.6; padding-left: 12px; border-left: 2px solid rgba(255,255,255,0.1);">${cleanEN.replace(/\n/g, '<br>')}</div>
          </div>`;
      } else {
        let pVN = (cveVnContent || '').split('\n').filter(p => p.trim());
        let pEN = (cveEnContent || '').split('\n').filter(p => p.trim());
        
        if (pVN.length === pEN.length && pVN.length > 0) {
          let selectedVN = generateExtractiveSummary(cveVnContent, 'vn', targetCount, displayTitle, true);
          if (selectedVN && selectedVN.length > 0) {
            let formattedItems = selectedVN.map(sel => {
              let cleanVN = sel.sentence.replace(/^[*-]\s*/, '').trim();
              cleanVN = cleanVN.replace(/(\b\d+(?:[\.,]\d+)?%\b|\b\$\d+(?:[\.,]\d+)?(?:\s*(?:tỷ|triệu|billion|million|k))?\b|\b\d+(?:[\.,]\d+)?\s*(?:GB|TB|RAM|Hz|GHz|MP|W|mAh)\b)/gi, '<strong class="metric-highlight">$1</strong>');
              
              let bestMatchIndex = 0;
              let searchStr = sel.sentence.substring(0, 35).replace(/\s+/g, '').toLowerCase();
              for (let i = 0; i < pVN.length; i++) {
                if (pVN[i].replace(/\s+/g, '').toLowerCase().includes(searchStr)) {
                  bestMatchIndex = i;
                  break;
                }
              }
              
              let matchEN = pEN[bestMatchIndex] || '';
              let cleanEN = matchEN.replace(/^[*-]\s*/, '').replace(/<[^>]*>?/gm, '').trim();
              cleanEN = cleanEN.replace(/(\b\d+(?:[\.,]\d+)?%\b|\b\$\d+(?:[\.,]\d+)?(?:\s*(?:tỷ|triệu|billion|million|k))?\b|\b\d+(?:[\.,]\d+)?\s*(?:GB|TB|RAM|Hz|GHz|MP|W|mAh)\b)/gi, '<strong class="metric-highlight">$1</strong>');
              
              return `
                <li class="detailed-summary-item" style="margin-bottom: 18px;">
                  <div class="lang-vi" style="margin-bottom: 8px;"><span class="summary-bullet">✦</span><span class="summary-item-text">${cleanVN}</span></div>
                  <div class="lang-en" style="color:var(--text-muted); padding-left:24px; border-left:2px solid rgba(255,255,255,0.1);"><span class="summary-item-text" style="font-size:14.5px;">${cleanEN}</span></div>
                </li>
              `;
            }).join('');
            detailedSummaryHtml = `<ul class="detailed-summary-list">${formattedItems}</ul>`;
          } else {
            detailedSummaryHtml = `<p style="color: var(--text-muted); font-style: italic; margin: 0;">Chưa có nội dung tóm tắt chi tiết.</p>`;
          }
        } else {
          // fallback if paragraph length mismatch
          let vnDet = generateExtractiveSummary(cveVnContent, 'vn', targetCount, displayTitle);
          let enDet = generateExtractiveSummary(cveEnContent, 'en', targetCount, displayTitle);
          detailedSummaryHtml = `<div class="lang-vi">${vnDet}</div><div class="lang-en" style="margin-top:12px; color:var(--text-muted); padding-left:8px; border-left:2px solid rgba(255,255,255,0.1);">${enDet}</div>`;
        }
      }
    } else if (lang === 'en' && secDetails.isSecurity) {
      let cleanEN = cveEnContent.replace(/<[^>]*>?/gm, '').trim();
      detailedSummaryHtml = `
        <div style="background: rgba(0,0,0,0.2); border: 1px solid var(--border-light); padding: 18px; border-radius: 8px; margin-bottom: 16px;">
          <div style="font-size: 15px; color: var(--text-primary); line-height: 1.6;">${cleanEN.replace(/\n/g, '<br>')}</div>
        </div>`;
    } else if (secDetails.isSecurity) {
      let cleanVN = cveVnContent.replace(/<[^>]*>?/gm, '').replace(/^(BÁO CÁO LỖ HỔNG BẢO MẬT.*?\))/i, '').trim();
      detailedSummaryHtml = `
        <div style="background: rgba(0,0,0,0.2); border: 1px solid var(--border-light); padding: 18px; border-radius: 8px; margin-bottom: 16px;">
          <div style="font-size: 15px; color: var(--text-primary); line-height: 1.6;">${cleanVN.replace(/\n/g, '<br>')}</div>
        </div>`;
    } else {
      detailedSummaryHtml = generateExtractiveSummary(contentText, lang, targetCount, displayTitle);
    }
    const ratingWidget = renderSummaryRatingWidget(articleData.id);
    
    if (secDetails.isSecurity) {
      // Specialized Security / CVE Card
      let badgesHtml = '';
      if (secDetails.cveMatches.length > 0) {
        badgesHtml += secDetails.cveMatches.slice(0, 3).map(cve => `
          <span class="cve-badge"><i class="ph-bold ph-shield-warning"></i> ${cve}</span>
        `).join('');
      }
      if (secDetails.cvssScore || secDetails.severity) {
        badgesHtml += `<span class="cvss-badge"><i class="ph-bold ph-warning-circle"></i> CVSS: ${secDetails.cvssScore ? secDetails.cvssScore : ''} ${secDetails.severity ? `(${secDetails.severity})` : ''}</span>`;
      }
      if (secDetails.vulnType) {
        badgesHtml += `<span class="cve-badge" style="background:rgba(59,130,246,0.15); color:#60a5fa; border-color:rgba(59,130,246,0.35);"><i class="ph-bold ph-bug"></i> ${secDetails.vulnType}</span>`;
      }
      if (secDetails.patchVersion) {
        badgesHtml += `<span class="cve-badge" style="background:rgba(16,185,129,0.15); color:#34d399; border-color:rgba(16,185,129,0.35);"><i class="ph-bold ph-check-circle"></i> Bản vá: ${secDetails.patchVersion}</span>`;
      }

      // Clean noisy prefix and metadata headers from security summary text
      let cleanSecSummary = (summaryText || '').replace(/<[^>]+>/g, ' ');

      // Unescape HTML entities
      cleanSecSummary = cleanSecSummary
        .replace(/&amp;#47;/g, '/')
        .replace(/&#47;/g, '/')
        .replace(/&amp;/g, '&')
        .replace(/&lt;/g, '<')
        .replace(/&gt;/g, '>');

      const descMatch = cleanSecSummary.match(/Description\s*:\s*([\s\S]+?)(?:Severity:|Visit the link|$)/i);
      if (descMatch) {
        cleanSecSummary = descMatch[1];
      }

      cleanSecSummary = cleanSecSummary
        .replace(/CVE ID\s*:\s*CVE-[\d-]+/ig, '')
        .replace(/Published\s*:[^|]+\|\s*[^A-Z]+/ig, '')
        .replace(/Severity:\s*[\d.]+\s*\|\s*[A-Z]+/ig, '')
        .replace(/Visit the link for more details.*/ig, '')
        .replace(/^(BÁO CÁO LỖ HỔNG BẢO MẬT|BÁO CÁO BẢO MẬT|SECURITY ADVISORY|VULNERABILITY REPORT|CẢNH BÁO:?)\s*/gi, '')
        .trim();
      
      const cveMainTitle = lang === 'en' ? "Security Advisory & Vulnerability (CVE)" : (lang === 'bi' ? "Báo cáo bảo mật & Lỗ hổng (CVE) / Security Advisory" : "Báo cáo bảo mật & Lỗ hổng (CVE)");
      const cveSubTitle = lang === 'en' ? "Security Advisory Summary" : (lang === 'bi' ? "Tóm tắt cảnh báo bảo mật / Summary" : "Tóm tắt cảnh báo bảo mật");
      const cveDetailsTitle = lang === 'en' ? "Technical Details & Impact:" : (lang === 'bi' ? "Chi tiết kỹ thuật & Tác động / Details:" : "Chi tiết kỹ thuật & Tác động:");
      
      const secOverviewBox = (cleanSecSummary && cleanSecSummary.length > 0 && !cleanSecSummary.includes('Chưa có ý chính')) ? `
        <div style="background: rgba(244, 63, 94, 0.08); border-left: 4px solid var(--accent-rose); padding: 14px 18px; border-radius: 0 var(--radius-md) var(--radius-md) 0; margin-bottom: 20px; font-size: 15px; font-weight: 500; color: #f8fafc; line-height: 1.6;">
          <div style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--accent-rose); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; letter-spacing: 0.5px;">
            <i class="ph-fill ph-shield-checkered"></i> ${cveSubTitle}
          </div>
          ${cleanSecSummary.replace(/\n/g, '<br>')}
        </div>
      ` : '';
      
      html += `
        <div class="security-summary-card">
          <div class="security-summary-title">
            <i class="ph-fill ph-shield-warning"></i> ${cveMainTitle}
          </div>
          ${badgesHtml ? `<div class="security-badge-group">${badgesHtml}</div>` : ''}
          ${secOverviewBox}
          <div style="font-size: 13px; font-weight: 700; color: var(--accent-rose); text-transform: uppercase; margin-bottom: 12px; letter-spacing: 0.5px; display: flex; align-items: center; gap: 6px;">
            <i class="ph-bold ph-list-dashes"></i> ${cveDetailsTitle}
          </div>
          ${detailedSummaryHtml.replace(/summary-bullet/g, 'security-bullet')}
          ${ratingWidget}
        </div>
      `;
    } else {
      // Standard Tech News Card
      const overviewBox = (summaryText && summaryText.trim().length > 0 && !summaryText.includes('Chưa có ý chính')) ? `
        <div style="background: rgba(16, 185, 129, 0.08); border-left: 4px solid var(--accent-emerald); padding: 14px 18px; border-radius: 0 var(--radius-md) var(--radius-md) 0; margin-bottom: 20px; font-size: 15px; font-weight: 500; color: #f8fafc; line-height: 1.6;">
          <div style="font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--accent-emerald); margin-bottom: 6px; display: flex; align-items: center; gap: 6px; letter-spacing: 0.5px;">
            <i class="ph-fill ph-lightbulb"></i> Tổng quan ngắn
          </div>
          ${summaryText.replace(/\n/g, '<br>')}
        </div>
      ` : '';
      
      html += `
        <div class="detailed-summary-card">
          ${overviewBox}
          <div class="detailed-summary-title">
            <i class="ph-fill ph-sparkle"></i> Các điểm tin chi tiết
          </div>
          ${detailedSummaryHtml}
          ${ratingWidget}
        </div>
      `;
    }
    bodyEl.innerHTML = html;
  } else {
    bodyEl.innerHTML = `
      <div class="detailed-summary-card">
        <div class="detailed-summary-title">
          <i class="ph-fill ph-sparkle"></i> Tóm tắt bài viết
        </div>
        <div style="font-size: 15px; color: var(--text-secondary); line-height: 1.6;">
          ${summaryText ? summaryText.replace(/\n/g, '<br>') : 'Chưa có tóm tắt cho bài viết này.'}
        </div>
        ${renderSummaryRatingWidget(articleData.id)}
      </div>
    `;
  }
}

document.getElementById('lang-btn-vn').addEventListener('click', () => setLang('vn'));
document.getElementById('lang-btn-en').addEventListener('click', () => setLang('en'));
const btnBi = document.getElementById('lang-btn-bi');
if (btnBi) btnBi.addEventListener('click', () => setLang('bi'));


// Bookmark (Save) management for article page
function updateSaveButtonUI() {
  const savedArticles = JSON.parse(localStorage.getItem('saved_news') || '[]');
  const isSaved = savedArticles.includes(articleId);
  const btnSave = document.getElementById('btn-save');
  if (btnSave) {
    if (isSaved) {
      btnSave.innerHTML = `<i class="ph-fill ph-bookmark" style="color:var(--accent-primary)"></i> <span id="save-text">Đã lưu</span>`;
      btnSave.classList.add('active');
    } else {
      btnSave.innerHTML = `<i class="ph-bold ph-bookmark"></i> <span id="save-text">Lưu tin</span>`;
      btnSave.classList.remove('active');
    }
  }
}

window.toggleSave = function() {
  if (!articleId) return;
  const savedArticles = JSON.parse(localStorage.getItem('saved_news') || '[]');
  const idx = savedArticles.indexOf(articleId);
  if (idx > -1) {
    savedArticles.splice(idx, 1);
  } else {
    savedArticles.push(articleId);
  }
  localStorage.setItem('saved_news', JSON.stringify(savedArticles));
  updateSaveButtonUI();
};

loadArticle();

window.rateHeuristicArticle = async function rateHeuristicArticle(algo, rating, event, articleId) {
  event.stopPropagation();
  event.preventDefault();
  
  const btn = event.currentTarget;
  
  let reason = null;
  if (rating === 'down') {
    reason = await window.promptFeedbackReason(algo);
    if (!reason) return; // cancelled
  }
  
  // Save vote locally immediately
  localStorage.setItem('heuristics_voted_' + articleId, rating);
  const group = document.getElementById(`rating-group-article-${articleId}`);
  if (group) {
    group.innerHTML = `<span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Đã đóng góp (${rating === 'up' ? 'Tốt 👍' : 'Chưa tốt 👎'})</span>`;
  }
  showToastArticle("Cảm ơn bạn! Đánh giá đã được ghi nhận.");
  
  // Optionally sync to GitHub if PAT is available
  try {
    const creds = JSON.parse(localStorage.getItem('gh_creds') || '{}');
    if (creds.token) {
      const owner = creds.owner || 'Thuantran520';
      const repo = creds.repo || 'tech-news-daily';
      const res = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/data/heuristics_feedback.json`, {
        headers: { 'Authorization': `token ${creds.token}` }
      });
      
      let feedbackData = { "TextRank": {"up":0,"down":0}, "LSA": {"up":0,"down":0}, "LexRank": {"up":0,"down":0} };
      let sha = null;
      if (res.ok) {
        const data = await res.json();
        sha = data.sha;
        try {
          const rawDecoded = new TextDecoder('utf-8').decode(Uint8Array.from(atob(data.content.replace(/\s/g, '')), c => c.charCodeAt(0)));
          feedbackData = safeJsonParse(rawDecoded, feedbackData);
        } catch (e) {
          feedbackData = safeJsonParse(decodeURIComponent(escape(window.atob(data.content.replace(/\s/g, '')))), feedbackData);
        }
      }
      
      const ALL_ALGOS = ['TextRank', 'LSA', 'LexRank', 'Luhn', 'SumBasic', 'PyTextRank', 'Newspaper3k', 'KLSum', 'Reduction'];
      ALL_ALGOS.forEach(a => {
        if (!feedbackData[a]) feedbackData[a] = { alpha: 1.0, beta: 1.0 };
        if ('up' in feedbackData[a] && !('alpha' in feedbackData[a])) {
          feedbackData[a] = {
            alpha: (feedbackData[a].up || 0) + 1.0,
            beta: (feedbackData[a].down || 0) + 1.0
          };
        }
      });
      
      if (!feedbackData[algo]) feedbackData[algo] = { alpha: 1.0, beta: 1.0 };
      if (rating === 'up') {
        feedbackData[algo].alpha = (feedbackData[algo].alpha || 1.0) + 1.0;
      } else {
        feedbackData[algo].beta = (feedbackData[algo].beta || 1.0) + 1.0;
        if (reason) {
          feedbackData[algo].history = feedbackData[algo].history || {};
          feedbackData[algo].history[reason] = (feedbackData[algo].history[reason] || 0) + 1;
        }
      }
      feedbackData[algo].last_updated = new Date().toISOString();
      feedbackData._last_vote = { articleId, algo, rating, ts: new Date().toISOString() };
      
      const contentStr = JSON.stringify(feedbackData, null, 2);
      const encodedContent = window.btoa(unescape(encodeURIComponent(contentStr)));
      
      await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/data/heuristics_feedback.json`, {
        method: 'PUT',
        headers: {
          'Accept': 'application/vnd.github.v3+json',
          'Authorization': `token ${creds.token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          message: `Đánh giá Heuristics từ Bài viết: ${algo} ${rating}${reason ? ' - ' + reason : ''}`,
          content: encodedContent,
          ...(sha ? { sha } : {})
        })
      });
    }
  } catch (e) {
    console.error("Local feedback saved. GitHub sync skipped:", e);
  }
};

function showToastArticle(message) {
    let toast = document.getElementById('toast-notification-article');
    if (!toast) {
        toast = document.createElement('div');
        toast.id = 'toast-notification-article';
        toast.style.cssText = `
            position: fixed; bottom: 80px; left: 50%; transform: translateX(-50%);
            background: rgba(16, 185, 129, 0.9); color: white; padding: 10px 20px;
            border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            font-size: 14px; font-weight: 600; z-index: 10000;
            opacity: 0; transition: opacity 0.3s; pointer-events: none;
        `;
        document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.style.opacity = 1;
    setTimeout(() => {
        toast.style.opacity = 0;
    }, 3000);
}

window.rateDetailedSummary = async function(rating, event, articleId) {
  event.stopPropagation();
  event.preventDefault();
  
  const targetAlgo = (typeof articleData !== 'undefined' && articleData && articleData.heuristic_algo) ? articleData.heuristic_algo : 'TextRank';

  let reason = null;
  if (rating === 'down') {
    reason = await window.promptFeedbackReason(targetAlgo);
    if (!reason) return; // cancelled
    
    // Auto-adjust local heuristics based on feedback reason
    if (reason.includes("Không đúng trọng tâm") || reason.includes("sai lệch")) {
      localStorage.setItem('pref_title_multiplier', '2.5'); // Boost title weight
    } else if (reason.includes("Khó hiểu") || reason.includes("quá dài")) {
      localStorage.setItem('pref_num_sentences', '4'); // Shorter summary
    } else if (reason.includes("Thiếu thông tin")) {
      localStorage.setItem('pref_num_sentences', '6'); // Longer summary
    }
  } else {
    localStorage.setItem('pref_title_multiplier', '1.5');
  }

  localStorage.setItem('summary_voted_' + articleId, rating);
  
  const group = document.getElementById(`summary-rating-group-${articleId}`);
  if (group) {
    const isUp = (rating === 'up');
    group.innerHTML = `
      <span style="color: ${isUp ? 'var(--accent-emerald)' : 'var(--accent-rose)'}; font-weight: 500; display: flex; align-items: center; gap: 6px;">
        <i class="ph-fill ph-check-circle"></i> Đã đóng góp đánh giá (${isUp ? 'Hữu ích 👍' : 'Chưa tốt 👎'})
      </span>
      <button onclick="retrySummaryWithAdjustment('${articleId}')" class="btn btn-ghost" style="padding: 4px 10px; font-size: 12px; color: var(--accent-primary); border: 1px solid rgba(59,130,246,0.25); border-radius: 6px; display: flex; align-items: center; gap: 4px;">
        <i class="ph-bold ph-arrow-clockwise"></i> Tóm tắt lại theo gợi ý
      </button>
    `;
  }

  showToastArticle(rating === 'up' ? "Cảm ơn bạn! Đánh giá đã được ghi nhận." : "Đã ghi nhận góp ý. Nhấn 'Tóm tắt lại' để xem kết quả đã điều chỉnh!");
  
  // Optionally sync feedback to GitHub
  try {
    const creds = JSON.parse(localStorage.getItem('gh_creds') || '{}');
    if (creds.token) {
      const owner = creds.owner || 'Thuantran520';
      const repo = creds.repo || 'tech-news-daily';
      const res = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/data/heuristics_feedback.json`, {
        headers: { 'Authorization': `token ${creds.token}` }
      });
      let feedbackData = { "TextRank": {"up":0,"down":0}, "LSA": {"up":0,"down":0}, "LexRank": {"up":0,"down":0} };
      let sha = null;
      if (res.ok) {
        const data = await res.json();
        sha = data.sha;
        try {
          const rawDecoded = new TextDecoder('utf-8').decode(Uint8Array.from(atob(data.content.replace(/\s/g, '')), c => c.charCodeAt(0)));
          feedbackData = safeJsonParse(rawDecoded, feedbackData);
        } catch (e) {
          feedbackData = safeJsonParse(decodeURIComponent(escape(window.atob(data.content.replace(/\s/g, '')))), feedbackData);
        }
      }
      const algo = (articleData && articleData.heuristic_algo) ? articleData.heuristic_algo : 'TextRank';
      
      const ALL_ALGOS = ['TextRank', 'LSA', 'LexRank', 'Luhn', 'SumBasic', 'PyTextRank', 'Newspaper3k', 'KLSum', 'Reduction'];
      ALL_ALGOS.forEach(a => {
        if (!feedbackData[a]) feedbackData[a] = { alpha: 1.0, beta: 1.0 };
        if ('up' in feedbackData[a] && !('alpha' in feedbackData[a])) {
          feedbackData[a] = {
            alpha: (feedbackData[a].up || 0) + 1.0,
            beta: (feedbackData[a].down || 0) + 1.0
          };
        }
      });
      
      if (!feedbackData[algo]) feedbackData[algo] = { alpha: 1.0, beta: 1.0 };
      if (rating === 'up') {
        feedbackData[algo].alpha = (feedbackData[algo].alpha || 1.0) + 1.0;
      } else {
        feedbackData[algo].beta = (feedbackData[algo].beta || 1.0) + 1.0;
        if (reason) {
          feedbackData[algo].history = feedbackData[algo].history || {};
          feedbackData[algo].history[reason] = (feedbackData[algo].history[reason] || 0) + 1;
        }
      }
      feedbackData[algo].last_updated = new Date().toISOString();
      feedbackData._last_vote = { articleId, algo, rating, ts: new Date().toISOString() };
      
      const contentStr = JSON.stringify(feedbackData, null, 2);
      const encodedContent = window.btoa(unescape(encodeURIComponent(contentStr)));
      await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/data/heuristics_feedback.json`, {
        method: 'PUT',
        headers: { 'Accept': 'application/vnd.github.v3+json', 'Authorization': `token ${creds.token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: `Summary Rating: ${algo} ${rating}${reason ? ' - ' + reason : ''}`, content: encodedContent, ...(sha ? {sha} : {}) })
      });
    }
  } catch(e) {}
};

window.retrySummaryWithAdjustment = function(articleId) {
  if (typeof renderBodyContent === 'function') {
    renderBodyContent(currentLang);
    showToastArticle("Đã tóm tắt lại với thuật toán điều chỉnh!");
  }
};
