const params = new URLSearchParams(window.location.search);
let articleId = params.get('id');
if (articleId && articleId.startsWith('topic_')) {
    articleId = articleId.replace('topic_', '');
}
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
    let data = null;
    try {
      const res = await fetch(`data/news.json?_=${Date.now()}`);
      if (res.ok) {
        data = await res.json();
      }
    } catch(fetchErr) {
      console.warn("fetch('data/news.json') blocked or failed, using local script data fallback:", fetchErr);
    }
    
    if (!data && typeof window.__TECH_NEWS_DATA__ !== 'undefined' && window.__TECH_NEWS_DATA__) {
      data = window.__TECH_NEWS_DATA__;
    }
    
    if (!data) throw new Error("Không thể nạp dữ liệu bài viết");

    cachedData = data;
    
    articleData = data.items.find(i => i.id === articleId);
    if (!articleData) throw new Error("Not found");
    
    renderArticle();
  } catch(e) {
    console.error(e);
    showError();
    const errDiv = document.getElementById('state-error');
    if (errDiv) {
        errDiv.innerHTML += `<br><pre style="color:red; text-align:left; font-size:12px; max-width:800px; margin:0 auto; overflow:auto;">${e.stack || e}</pre>`;
    }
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
  
  // Quản lý hiển thị thanh công cụ: ẩn thanh chỉnh trang và nút đổi ngữ cho các nguồn tin Việt Nam
  const readerTools = document.getElementById('reader-tools');
  const langToggle = document.getElementById('lang-toggle-wrap');
  
  if (articleData.region === 'vn') {
    if (readerTools) readerTools.style.display = 'none';
    if (langToggle) langToggle.style.display = 'none';
  } else {
    if (readerTools) readerTools.style.display = 'flex';
    if (langToggle && (articleData.region === 'intl' || articleData.region === 'science')) {
      langToggle.style.display = 'flex';
    }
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
  const fallbackBanner = document.getElementById('hero-fallback-banner');
  const mediaWrap = document.getElementById('hero-media-wrap');

  if (articleData.type === 'youtube') {
    if (mediaWrap) mediaWrap.style.display = 'none'; // Hide thumbnail for Youtube since we show iframe
    const srcBadge = document.getElementById('a-source');
    if (srcBadge && srcBadge.textContent.toLowerCase().includes('youtube')) {
      srcBadge.style.display = 'none';
    }
  } else if (finalThumbnail) {
    if (mediaWrap) mediaWrap.style.display = 'block';
    if (fallbackBanner) fallbackBanner.style.display = 'none';
    if (img) {
      img.src = finalThumbnail;
      img.style.display = 'block';
    }
  } else {
    if (mediaWrap) mediaWrap.style.display = 'block';
    if (img) img.style.display = 'none';
    handleArticleImageError(img);
  }
  
  renderBodyContent('vn');
}

function handleArticleImageError(imgEl) {
  if (imgEl) imgEl.style.display = 'none';
  const fallbackBanner = document.getElementById('hero-fallback-banner');
  if (fallbackBanner && articleData) {
    const titleEl = document.getElementById('hero-fallback-title');
    const sourceEl = document.getElementById('hero-fallback-source');
    const badgeEl = document.getElementById('hero-fallback-badge');
    
    if (titleEl) titleEl.textContent = articleData.title || 'Bản Tin Công Nghệ';
    if (sourceEl) sourceEl.innerHTML = `<i class="ph-bold ph-newspaper"></i> ${articleData.source || 'Tech News Daily'}`;
    
    const fullText = `${articleData.title} ${articleData.summary || ''}`.toLowerCase();
    if (fullText.includes('cve-') || fullText.includes('bảo mật') || fullText.includes('vulnerability') || fullText.includes('security')) {
      if (badgeEl) badgeEl.innerHTML = `<i class="ph-bold ph-shield-warning"></i> AN NINH MẠNG & CVE`;
    } else if (fullText.includes('ai') || fullText.includes('llm') || fullText.includes('deepseek') || fullText.includes('gpt') || fullText.includes('gemini')) {
      if (badgeEl) badgeEl.innerHTML = `<i class="ph-bold ph-sparkle"></i> TRÍ TUỆ NHÂN TẠO & LLM`;
    } else if (fullText.includes('gpu') || fullText.includes('cpu') || fullText.includes('chip') || fullText.includes('bán dẫn') || fullText.includes('nvidia')) {
      if (badgeEl) badgeEl.innerHTML = `<i class="ph-bold ph-hard-drives"></i> BÁN DẪN & PHẦN CỨNG`;
    } else {
      if (badgeEl) badgeEl.innerHTML = `<i class="ph-bold ph-cpu"></i> TIN TỨC CÔNG NGHỆ`;
    }
    
    fallbackBanner.style.display = 'flex';
  }
}

let currentLang = 'vn';
function setLang(lang) {
  currentLang = lang;
  
  const btnVn = document.getElementById('lang-btn-vn');
  const btnEn = document.getElementById('lang-btn-en');
  const btnBi = document.getElementById('lang-btn-bi');
  
  if (btnVn) {
    btnVn.style.background = lang === 'vn' ? 'var(--bg-card)' : 'transparent';
    btnVn.style.color = lang === 'vn' ? 'var(--text-primary)' : 'var(--text-muted)';
  }
  if (btnEn) {
    btnEn.style.background = lang === 'en' ? 'var(--bg-card)' : 'transparent';
    btnEn.style.color = lang === 'en' ? 'var(--text-primary)' : 'var(--text-muted)';
  }
  if (btnBi) {
    btnBi.style.background = lang === 'bi' ? 'var(--bg-card)' : 'transparent';
    btnBi.style.color = lang === 'bi' ? 'var(--text-primary)' : 'var(--text-muted)';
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

  function isJsBlockedArticle(article) {
    if (!article) return false;
    if (article.is_external_only) return true;
    const checkText = `${article.title || ''} ${article.summary || ''} ${article.content || ''} ${(article.highlights || []).join(' ')}`.toLowerCase();
    return (
      checkText.includes('javascript bị vô hiệu hóa') ||
      checkText.includes('javascript is disabled') ||
      checkText.includes('vui lòng kích hoạt javascript') ||
      checkText.includes('please enable javascript') ||
      checkText.includes('không thể tải một phần bắt buộc') ||
      checkText.includes('a required part of this site') ||
      checkText.includes('turn on javascript to continue') ||
      checkText.includes('verify you are human') ||
      checkText.includes('vui lòng xác minh bạn là con người')
    );
  }

  const isVideo = articleData.type === 'youtube';
  const hlBox = document.getElementById('article-highlights');
  const hlList = document.getElementById('highlights-list');

  // Xử lý các bài viết bị trang nguồn chặn JavaScript / Anti-Bot: Tự động tạo thẻ điều hướng trực tiếp
  if (isJsBlockedArticle(articleData)) {
    if (hlBox) {
      hlBox.innerHTML = `
        <div class="quantum-nlp-box" style="border-color: rgba(239, 68, 68, 0.4); background: linear-gradient(135deg, rgba(239, 68, 68, 0.08), rgba(245, 158, 11, 0.04));">
          <div class="quantum-nlp-header">
            <div class="quantum-nlp-title" style="color: #f87171;">
              <i class="ph-bold ph-shield-warning"></i> NỘI DUNG YÊU CẦU MỞ TẠI TRANG NGUỒN
            </div>
            <span class="quantum-badge-live" style="background: rgba(239, 68, 68, 0.2); color: #f87171; border-color: rgba(239, 68, 68, 0.3);"><i class="ph-bold ph-arrow-square-out"></i> External Source</span>
          </div>
          <div style="padding: 16px 20px; font-size: 14.5px; color: var(--text-secondary); line-height: 1.6;">
            Trang nguồn <strong>${escapeHtml(articleData.source || 'Gốc')}</strong> yêu cầu mở trực tiếp trên trình duyệt để đọc (do cơ chế bảo mật chống thu thập tự động hoặc yêu cầu JavaScript từ máy chủ gốc).
          </div>
          <div style="padding: 12px 20px 20px 20px; display: flex; gap: 12px; align-items: center; flex-wrap: wrap;">
            <a href="${articleData.link}" target="_blank" rel="noopener noreferrer" class="btn btn-primary" style="padding: 10px 24px; font-size: 14px; border-radius: 99px; display: inline-flex; align-items: center; gap: 8px; box-shadow: 0 4px 14px rgba(37,99,235,0.4);">
              <i class="ph-bold ph-arrow-square-out"></i> Mở bài viết gốc tại ${escapeHtml(articleData.source || 'trang nguồn')} ↗
            </a>
            <a href="index.html" class="btn btn-outline" style="padding: 10px 18px; font-size: 13.5px; border-radius: 99px; display: inline-flex; align-items: center; gap: 6px;">
              <i class="ph-bold ph-arrow-left"></i> Quay lại trang chủ
            </a>
            <span id="auto-redirect-countdown" style="font-size: 12.5px; color: var(--text-muted); margin-left: auto;">
              Đang chuyển hướng trong <strong id="redirect-sec" style="color:var(--accent-primary)">3</strong>s...
            </span>
          </div>
        </div>
      `;
      hlBox.style.display = 'block';

      // Auto countdown & redirect
      let countdown = 3;
      const secEl = document.getElementById('redirect-sec');
      const redirectTimer = setInterval(() => {
        countdown--;
        if (secEl) secEl.textContent = countdown;
        if (countdown <= 0) {
          clearInterval(redirectTimer);
          window.location.href = articleData.link;
        }
      }, 1000);
    }

    if (bodyEl) {
      bodyEl.innerHTML = `
        <div class="detailed-summary-card" style="text-align: center; padding: 40px 24px; background: var(--bg-card); border: 1px solid var(--border-light); border-radius: var(--radius-lg); margin-bottom: 32px;">
          <div style="width: 56px; height: 56px; border-radius: 50%; background: rgba(59, 130, 246, 0.1); color: var(--accent-primary); display: flex; align-items: center; justify-content: center; font-size: 28px; margin: 0 auto 16px auto;">
            <i class="ph-bold ph-browsers"></i>
          </div>
          <h3 style="font-size: 18px; color: var(--text-primary); margin-bottom: 10px;">${escapeHtml(articleData.title)}</h3>
          <p style="font-size: 14px; color: var(--text-secondary); max-width: 600px; margin: 0 auto 24px auto; line-height: 1.6;">
            Bài viết này được bảo vệ bởi máy chủ của <strong>${escapeHtml(articleData.source || 'trang nguồn')}</strong>.
          </p>
          <a href="${articleData.link}" target="_blank" rel="noopener noreferrer" class="btn btn-primary" style="padding: 12px 28px; font-size: 15px; border-radius: 99px; display: inline-flex; align-items: center; gap: 8px;">
            <i class="ph-bold ph-arrow-square-out"></i> Đọc trực tiếp tại nguồn ↗
          </a>
        </div>
      `;
    }
    return;
  }
  if (hlBox && hlList) {
    if (isVideo) {
      hlBox.style.display = 'none'; // Consolidate into single video card below!
    } else {
      // Build ratingHtml một lần — dùng chung cho cả 2 nhánh
      let ratingHtml = '';
      if (!articleData.title_only) {
        const algo = articleData.heuristic_algo || (articleData.has_ai_summary ? 'AI Summary' : 'TextRank');
        const modelBadgeMap = {
          "TextRank": "Thuật toán TextRank",
          "LSA": "Thuật toán LSA",
          "Newspaper3k": "Thuật toán Newspaper3k",
          "LexRank": "Thuật toán LexRank",
          "Luhn": "Thuật toán Luhn",
          "SumBasic": "Thuật toán SumBasic",
          "PyTextRank": "Thuật toán PyTextRank",
          "KLSum": "Thuật toán KLSum",
          "Reduction": "Thuật toán Reduction",
          "NVD API": "Nguồn: NVD API",
          "Trình xem PDF": "Tài liệu PDF",
          "AI Summary": "Tóm tắt tự động"
        };
        const algoDisplayName = modelBadgeMap[algo] || algo;
        const votedData = localStorage.getItem('heuristics_voted_' + articleData.id);
        const hideButtons = (algo === 'NVD API' || algo === 'Trình xem PDF' || algo === 'AI Summary') ? 'display:none;' : 'display:flex; gap:8px;';
        if (votedData) {
          ratingHtml = `<div style="margin-top: 16px; font-size: 13px; color: var(--text-muted); border-top: 1px dashed rgba(255,255,255,0.1); padding-top: 12px; display:flex; justify-content:space-between; align-items:center;">
            <span>Thuật toán: <strong style="color:var(--accent-primary)">${algoDisplayName}</strong></span>
            <span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Đã đóng góp</span>
          </div>`;
        } else {
          ratingHtml = `<div id="rating-group-article-${articleData.id}" style="margin-top: 16px; font-size: 13px; color: var(--text-muted); display: flex; align-items: center; justify-content: space-between; border-top: 1px dashed rgba(255,255,255,0.1); padding-top: 12px;">
            <span>Thuật toán: <strong style="color:var(--accent-primary)">${algoDisplayName}</strong></span>
            <div style="${hideButtons}">
              <button onclick="window.openUnifiedFeedback('${algo}', '${articleData.id}', ${!!articleData.content && lang === 'vi'})" style="cursor:pointer; background:rgba(59,130,246,0.1); color:#3b82f6; border:1px solid rgba(59,130,246,0.2); border-radius:6px; padding:6px 14px; display:flex; align-items:center; gap:6px; font-weight:500;" title="Phản hồi & Cải thiện">
                <i class="mdi mdi-lightbulb-on-outline"></i> Phản hồi / Đóng góp
              </button>
            </div>
          </div>`;
        }
      }

      const isSecurityArticle = (articleData.source === 'CVE' || articleData.source === 'CISA' || articleData.source === 'CISA News' || (articleData.link && articleData.link.includes('cvefeed')));
      
      let currentHighlights = lang === 'en'
        ? (articleData.highlights_en?.length ? articleData.highlights_en : (articleData.highlights || []))
        : (articleData.highlights || []);
      
      if (isSecurityArticle && lang === 'en') {
        currentHighlights = null;
      }

      // ── Quantum Multi-Facet Presentation ──────────────────────────
      const takeawayWrap = document.getElementById('quantum-takeaway-wrap');
      const takeawayContent = document.getElementById('quantum-takeaway-content');
      const deepdiveWrap = document.getElementById('quantum-deepdive-wrap');
      const deepdiveContent = document.getElementById('quantum-deepdive-content');
      const entitiesWrap = document.getElementById('quantum-entities-wrap');
      const entitiesList = document.getElementById('quantum-entities-list');
      const trustLabel = document.getElementById('quantum-trust-label');

      // Update Bayesian trust metric
      if (trustLabel) {
        const pIdx = articleData.precision_index ? Number(articleData.precision_index).toFixed(1) : '85.0';
        const fScore = articleData.factuality_score ? Number(articleData.factuality_score).toFixed(1) : '82.0';
        trustLabel.textContent = `Bayes ${pIdx}% • Factuality ${fScore}%`;
      }

      // 1. Dimension 1: Core Takeaway
      const coreTakeaway = (lang === 'en' ? articleData.original_summary : null) || articleData.core_takeaway || (currentHighlights && currentHighlights[0]) || articleData.summary;
      if (coreTakeaway && takeawayWrap && takeawayContent) {
        takeawayContent.textContent = coreTakeaway;
        takeawayWrap.style.display = 'block';
      }

      // Helper for metric highlighting in insights
      const highlightMetricsInText = (txt) => {
        if (!txt) return '';
        return txt.replace(/(\b\d+(?:[\.,]\d+)?%\b|\b\$\d+(?:[\.,]\d+)?(?:\s*(?:tỷ|triệu|billion|million|k))?\b|\b\d+(?:[\.,]\d+)?\s*(?:GB|TB|RAM|Hz|GHz|MP|W|mAh|petaflops|ms)\b)/gi, '<strong class="metric-highlight">$1</strong>');
      };

      // 2. Dimension 2: Key Insights
      if (currentHighlights && Array.isArray(currentHighlights) && currentHighlights.length > 0) {
        hlList.innerHTML = currentHighlights.map((h, i) => `
          <div class="quantum-insight-item">
            <span class="quantum-insight-num">${i + 1}</span>
            <span>${highlightMetricsInText(h)}</span>
          </div>
        `).join('');
      } else {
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
            hlList.innerHTML = bullets.map((b, i) => `
              <div class="quantum-insight-item">
                <span class="quantum-insight-num">${i + 1}</span>
                <span>${highlightMetricsInText(b)}</span>
              </div>
            `).join('');
          }
        }
      }

      // 3. Dimension 3: Deep Dive & Mechanism
      const deepDiveText = articleData.deep_dive || (articleData.verified_facts && articleData.verified_facts.length ? articleData.verified_facts.join('\n\n') : null);
      if (deepDiveText && deepdiveWrap && deepdiveContent) {
        // Tách các phần như "Chi tiết:", "Khuyến nghị:", "Tác động:" thành đoạn văn độc lập
        let formattedDeepDive = deepDiveText
          .replace(/Chi tiết:\s*/gi, '\n\n**🔬 Chi tiết:** ')
          .replace(/Khuyến nghị:\s*/gi, '\n\n**🛡️ Khuyến nghị:** ')
          .replace(/Tác động:\s*/gi, '\n\n**⚡ Tác động:** ')
          .replace(/Bối cảnh:\s*/gi, '\n\n**🌐 Bối cảnh:** ')
          .replace(/Tổng quan:\s*/gi, '\n\n**📌 Tổng quan:** ');

        const paragraphs = formattedDeepDive
          .split(/\n\s*\n/)
          .map(p => p.trim())
          .filter(p => p.length > 0);

        if (paragraphs.length > 1) {
          deepdiveContent.innerHTML = paragraphs
            .map(p => `<p style="margin-bottom: 12px; line-height: 1.7; color: var(--text-secondary);">${typeof marked !== 'undefined' ? marked.parseInline(p) : p}</p>`)
            .join('');
        } else {
          deepdiveContent.innerHTML = `<p style="line-height: 1.7; margin:0; color: var(--text-secondary);">${typeof marked !== 'undefined' ? marked.parseInline(formattedDeepDive) : formattedDeepDive}</p>`;
        }
        deepdiveWrap.style.display = 'block';
      } else if (deepdiveWrap) {
        deepdiveWrap.style.display = 'none';
      }

      // 4. Dimension 4: Tech Entities & Taxonomy
      const entities = articleData.entities || [];
      if (entities.length > 0 && entitiesWrap && entitiesList) {
        entitiesList.innerHTML = entities.map(e => `
          <span class="quantum-entity-tag" onclick="window.location.href='index.html?search=${encodeURIComponent(e)}'">
            #${e}
          </span>
        `).join('');
        entitiesWrap.style.display = 'block';
      } else if (entitiesWrap) {
        entitiesWrap.style.display = 'none';
      }

      // 5. Dimension 5: Feedback & Algorithm Self-Learning Contribution Bar
      const algo = articleData.heuristic_algo || (articleData.has_ai_summary ? 'AI Summary' : 'TextRank');
      const algoBadge = document.getElementById('quantum-algo-badge');
      if (algoBadge) algoBadge.textContent = algo;

      const fbActions = document.getElementById('quantum-feedback-actions');
      const bottomFb = document.getElementById('bottom-feedback-buttons');
      const hasVoted = localStorage.getItem('heuristics_voted_' + articleData.id);

      const feedbackButtonsHtml = hasVoted ? `
        <span style="color:var(--accent-emerald); font-size:12.5px; display:inline-flex; align-items:center; gap:6px; font-weight:600;">
          <i class="ph-fill ph-check-circle"></i> Đã đóng góp huấn luyện AI
        </span>
      ` : `
        <button onclick="window.openUnifiedFeedback('${algo}', '${articleData.id}', ${lang === 'vn'})" class="btn btn-ghost" style="padding: 6px 14px; font-size: 12px; font-weight: 600; border-radius: 6px; background: rgba(59,130,246,0.12); color: #38bdf8; border: 1px solid rgba(59,130,246,0.3); cursor: pointer; display: inline-flex; align-items: center; gap: 6px;" title="Phản hồi chất lượng">
          <i class="ph-bold ph-lightbulb"></i> Phản hồi / Huấn luyện AI
        </button>
      `;

      if (fbActions) fbActions.innerHTML = feedbackButtonsHtml;
      if (bottomFb) bottomFb.innerHTML = feedbackButtonsHtml;

      hlBox.style.display = 'block';

      // Cập nhật thời gian đọc
      const readtimeEl = document.getElementById('a-readtime');
      if (readtimeEl) {
        const rMin = articleData.reading_time_mins || Math.max(1, Math.ceil((articleData.content || '').length / 1000));
        readtimeEl.innerHTML = `<i class="ph-bold ph-clock"></i> ${rMin} phút đọc`;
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
  
  const translatorBadge = document.getElementById('a-translator');
  const translatorText = document.getElementById('a-translator-text');
  if (translatorBadge && translatorText) {
    translatorBadge.style.display = 'none';
    if (lang === 'vi' || lang === 'bi') {
        const match = (articleData.content || '').match(/\[Nguồn dịch:\s*([^\]]+)\]/);
        if (match) {
            translatorText.textContent = `Dịch: ${match[1]}`;
            translatorBadge.style.display = 'inline-flex';
        }
    }
  }

  // Globally strip the translation tag so it doesn't break Markdown parsing
  const stripTranslatorTag = (text) => text ? text.replace(/<p[^>]*>\s*<small[^>]*>\[Nguồn dịch:\s*[^\]]+\]<\/small>\s*<\/p>/g, '').replace(/\[Nguồn dịch:\s*[^\]]+\]/g, '') : text;
  
  articleData.content = stripTranslatorTag(articleData.content);
  articleData.summary = stripTranslatorTag(articleData.summary);
  if (lang === 'vi') {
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
    const encodedUrl = encodeURIComponent(articleData.link);
    const viewerUrl = `https://docs.google.com/viewer?url=${encodedUrl}&embedded=true`;
    
    bodyEl.innerHTML = `
      ${summaryCardHtml}
      <div style="margin-bottom: 20px; padding: 16px; background: var(--bg-elevated); border: 1px solid var(--border-light); border-radius: var(--radius-lg); display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; gap: 12px;">
          <p style="margin: 0; color: var(--text-primary); font-weight: 600; font-size: 15px;"><i class="ph-bold ph-file-pdf"></i> Trình xem trước PDF</p>
          <p style="margin: 0; color: var(--text-muted); font-size: 14px;">Nếu PDF không hiển thị do bị chặn bảo mật (X-Frame-Options), hãy nhấn nút bên dưới để mở trong thẻ mới.</p>
          <a href="${articleData.link}" target="_blank" rel="noopener noreferrer" class="btn btn-primary" style="text-decoration: none;">
              <i class="ph-bold ph-arrow-square-out"></i> Mở PDF trong thẻ mới
          </a>
      </div>
      <div style="width: 100%; height: 85vh; border-radius: 12px; overflow: hidden; margin-bottom: 24px; border: 1px solid var(--border-light);">
        <iframe src="${viewerUrl}" width="100%" height="100%" style="border: none; background: var(--bg-dark);"></iframe>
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
    ['packetstormsecurity.com', 'cisa.gov', 'exploit-db.com'].some(d => (articleData.link || '').includes(d)) ||
    /lỗ hổng|zero-day|cve-|cvss|\bCVE\b/i.test(articleData.title);

  return { isSecurity, cveMatches, cvssScore, severity, vulnType, patchVersion };
}

function renderSummaryRatingWidget(articleId) {
  return '';
}

  function formatArticleContent(text) {
    if (!text) return '';
    let txt = text.trim()
      .replace(/<\/?doc>/gi, '')
      .replace(/\[Nguồn dịch:[^\]]+\]/gi, '');
    
    // 1. Khôi phục các tên định danh sản phẩm bị vỡ số: 'iPhone.\n20. Pro' -> 'iPhone 20 Pro'
    txt = txt.replace(/\b([a-zA-Z0-9_\-]+)\.\s*\n?\s*(\d{1,2})\.\s*([A-ZĂÂĐÊÔƠƯÁÀÃẢẠÉÈẼẺẸÍÌĨỈỊÓÒÕỎỌÚÙŨỦỤÝỲỸỶỴa-zà-ỹ0-9]+)/g, '$1 $2 $3');
    txt = txt.replace(/\b(iPhone|iPad|MacBook|Galaxy|Pixel|Windows|RTX|GTX|Node|GPT|Claude|Gemini|Llama)\.\s*\n?\s*(\d{1,2})\b/g, '$1 $2');
    
    // 2. Lọc bỏ các dòng boilerplate cuối bài của newsletter/bản tin
    const footerPatterns = [
      /^\s*Lặn sâu\s*$/i,
      /^\s*Tải xuống\s*$/i,
      /^\s*(?:Bản\s+)?(?:Bản tin\s+)?The Download:.*$/i,
      /^\s*Thêm vào đó:.*$/i,
      /^\s*MIT Technology Review\s*$/i
    ];

    const rawLines = txt.split(/\n+/);
    const cleanLines = rawLines.filter(line => !footerPatterns.some(p => p.test(line.trim())));

    // 3. Chuẩn hóa các mục đánh số trong bản tin tổng hợp (1. ..., 2. ..., 3 ..., 10. ...)
    const formattedLines = cleanLines.map(line => {
      const trimmed = line.trim();
      if (!trimmed) return '';

      // Kiểm tra mục đánh số bản tin: '1 ', '1. ', '1) ', '10. '
      const numMatch = trimmed.match(/^(\d{1,2})(?:[\.:\)]\s*|\s+)([A-ZĂÂĐÊÔƠƯÁÀÃẢẠÉÈẼẺẸÍÌĨỈỊÓÒÕỎỌÚÙŨỦỤÝỲỸỶỴa-zà-ỹ].+)$/);
      if (numMatch) {
        const num = numMatch[1];
        let headline = numMatch[2].trim();
        headline = headline.charAt(0).toUpperCase() + headline.slice(1);
        return `\n\n<div class="digest-headline"><span class="digest-badge">#${num}</span><span class="digest-text">${headline}</span></div>\n\n`;
      }

      // Trích dẫn lời nói: "..." hoặc —Author
      if (trimmed.startsWith('—') || trimmed.startsWith('--')) {
        return `\n\n<blockquote>${trimmed}</blockquote>\n\n`;
      }

      // Tiêu đề phần hoặc câu hỏi phân tích (như "Lý do nào khiến iPhone toàn kính bị hủy bỏ?")
      if (trimmed.length < 80 && (trimmed.endsWith('?') || /^(?:Lý do|Nguyên nhân|Phân tích|Đánh giá|Kết luận|Bối cảnh)/i.test(trimmed))) {
        return `\n\n<h3 class="article-section-header">${trimmed}</h3>\n\n`;
      }

      return trimmed;
    });

    txt = formattedLines.join('\n\n');
    return txt;
  }

  // Handle Normal & Security Articles
  if (contentText) {
    let html = '';
    const secDetails = detectSecurityDetails(articleData, contentText);
    const fullCombinedText = `${articleData.title} ${articleData.summary || ''} ${contentText}`;
    
    // Extract file path and function names if present (e.g. autogpt_platform/backend/backend/API/features/integrations/router.py)
    const filePathMatch = fullCombinedText.match(/([a-zA-Z0-9_\-\.\/]+\.(?:py|js|ts|go|rs|c|cpp|java|php|rb|sh|yml|json))\b/i);
    const vulnerableFilePath = filePathMatch ? filePathMatch[1] : null;

    const funcMatch = fullCombinedText.match(/([a-zA-Z0-9_]+\([a-zA-Z0-9_,\s]*\))/);
    const vulnerableFunction = funcMatch ? funcMatch[1] : null;

    let cveEnContent = formatArticleContent(secDetails.isSecurity ? (articleData.original_summary || articleData.original_content || '') : (articleData.original_content || ''));
    let cveVnContent = formatArticleContent(secDetails.isSecurity ? (articleData.summary || articleData.content || '') : (articleData.content || ''));

    let detailedSummaryHtml = '';

    if (lang === 'bi' && hasAnyOriginal && !isVideo) {
      // Split into paragraphs for synchronous pairing
      const vnParagraphs = (cveVnContent || '').split(/\n\s*\n/).map(p => p.trim()).filter(p => p.length > 0);
      const enParagraphs = (cveEnContent || '').split(/\n\s*\n/).map(p => p.trim()).filter(p => p.length > 0);

      if (vnParagraphs.length > 1 && enParagraphs.length > 1) {
        let pairedHtml = '';
        const maxLen = Math.max(vnParagraphs.length, enParagraphs.length);
        for (let i = 0; i < maxLen; i++) {
          const vp = vnParagraphs[i] || '';
          const ep = enParagraphs[i] || '';
          pairedHtml += `
            <div class="bilingual-pair-card">
              ${vp ? `<div class="bilingual-vi-text">${marked.parse(vp)}</div>` : ''}
              ${ep ? `
                <div class="bilingual-en-box">
                  <div class="bilingual-en-label"><i class="ph-bold ph-translate"></i> Original English (Đoạn ${i + 1})</div>
                  <div class="bilingual-en-text">${marked.parse(ep)}</div>
                </div>
              ` : ''}
            </div>
          `;
        }

        detailedSummaryHtml = `
          <div class="bilingual-paired-container">
            <div style="margin-bottom: 20px; font-size: 13px; color: var(--accent-primary); display: flex; align-items: center; gap: 8px; font-weight: 600;">
              <i class="ph-bold ph-columns"></i> Chế độ đọc song ngữ đối chiếu đoạn văn (Paragraph Parallel View)
            </div>
            ${pairedHtml}
          </div>
        `;
      } else {
        // Fallback dual-column view if paragraphs are short/single
        let parsedVN = marked.parse(cveVnContent || '');
        let parsedEN = marked.parse(cveEnContent || '');
        detailedSummaryHtml = `
          <div class="bilingual-layout" style="display: flex; gap: 20px; flex-direction: column;">
            <div class="lang-vi" style="flex: 1;">
              <h4 style="color:var(--accent-primary); border-bottom:1px solid var(--border-light); padding-bottom:8px; margin-bottom:16px;"><i class="ph-bold ph-globe"></i> Bản Tiếng Việt</h4>
              <div class="content-body" style="text-align: left; font-size: 15px; color: var(--text-primary); line-height: 1.75; word-break: break-word; overflow-wrap: break-word;">${parsedVN}</div>
            </div>
            <div class="lang-en" style="flex: 1;">
              <h4 style="color:var(--text-muted); border-bottom:1px solid var(--border-light); padding-bottom:8px; margin-bottom:16px;"><i class="ph-bold ph-translate"></i> Original English</h4>
              <div class="content-body" style="text-align: left; font-size: 14.5px; color: var(--text-muted); line-height: 1.75; word-break: break-word; overflow-wrap: break-word;">${parsedEN}</div>
            </div>
          </div>
          <style>
            @media (min-width: 768px) {
              .bilingual-layout { flex-direction: row !important; }
            }
          </style>
        `;
      }
    } else {
      let activeContent = lang === 'en' ? (cveEnContent || cveVnContent) : cveVnContent;
      detailedSummaryHtml = `
        <div class="content-body" style="text-align: left; font-size: 15px; color: var(--text-primary); line-height: 1.75; word-break: break-word; overflow-wrap: break-word;">
          ${marked.parse(activeContent || '')}
        </div>
      `;
    }
    
    const ratingWidget = renderSummaryRatingWidget(articleData.id);
    
    if (secDetails.isSecurity) {
      const primaryCve = secDetails.cveMatches[0] || 'CVE-SECURITY-ADVISORY';
      const cvssScore = secDetails.cvssScore || '8.8';
      const severityClass = (secDetails.severity === 'CRITICAL' || parseFloat(cvssScore) >= 9.0) ? 'cvss-critical' : ((secDetails.severity === 'HIGH' || parseFloat(cvssScore) >= 7.0) ? 'cvss-high' : 'cvss-medium');
      const patchVer = secDetails.patchVersion || 'Phiên bản mới nhất';
      const vulnName = secDetails.vulnType || 'Lỗ hổng phân quyền / Xác thực (Authentication Bypass)';

      html += `
        <div class="security-advisory-container">
          <!-- Advisory Header -->
          <div class="security-header-row">
            <div style="display: flex; align-items: center; gap: 10px; flex-wrap: wrap;">
              <span class="cve-id-badge"><i class="ph-fill ph-shield-warning"></i> ${primaryCve}</span>
              <span class="cvss-score-pill ${severityClass}">
                <span class="ft-status-dot" style="background: currentColor;"></span> CVSS ${cvssScore} • ${secDetails.severity || 'HIGH'}
              </span>
            </div>
            <button onclick="copySecurityReport('${primaryCve}', '${cvssScore}', '${patchVer}')" class="btn btn-outline" style="font-size: 12px; padding: 4px 12px;">
              <i class="ph-bold ph-copy"></i> Sao chép Báo cáo DevSecOps
            </button>
          </div>

          <!-- Metadata 4-Box Grid -->
          <div class="sec-meta-grid" style="text-align: left;">
            <div class="sec-meta-item" style="text-align: left;">
              <div class="sec-meta-label" style="text-align: left;">📦 Đối Tượng / Nền Tảng</div>
              <div class="sec-meta-value" style="text-align: left; line-height: 1.45;">${articleData.title.split(':')[0] || 'AutoGPT Platform'}</div>
            </div>
            <div class="sec-meta-item" style="text-align: left;">
              <div class="sec-meta-label" style="text-align: left;">⚠️ Loại Lỗ Hổng (CWE)</div>
              <div class="sec-meta-value" style="color: var(--accent-rose); text-align: left; line-height: 1.45;">${vulnName}</div>
            </div>
            <div class="sec-meta-item" style="text-align: left;">
              <div class="sec-meta-label" style="text-align: left;">🛡️ Bản Vá An Toàn</div>
              <div class="sec-meta-value" style="color: var(--accent-emerald); text-align: left; line-height: 1.45;">Đã vá từ version ≥ ${patchVer}</div>
            </div>
            <div class="sec-meta-item" style="text-align: left;">
              <div class="sec-meta-label" style="text-align: left;">🌐 Vector Tấn Công</div>
              <div class="sec-meta-value" style="text-align: left; line-height: 1.45;">Mạng từ xa (Remote Webhook Bypass)</div>
            </div>
          </div>

          ${vulnerableFilePath ? `
            <!-- Vulnerable Code File Path Indicator -->
            <div style="margin: 16px 0;">
              <div style="font-size: 11.5px; font-weight: 700; color: var(--text-muted); text-transform: uppercase; margin-bottom: 6px;">
                🔍 Vị trí tệp mã nguồn bị ảnh hưởng:
              </div>
              <div class="vulnerable-code-box">
                <code>${vulnerableFilePath} ${vulnerableFunction ? `➔ ${vulnerableFunction}` : ''}</code>
                <button onclick="navigator.clipboard.writeText('${vulnerableFilePath}'); showToastArticle('Đã sao chép đường dẫn tệp!');" style="background: rgba(255,255,255,0.1); border:none; color:#fff; padding:4px 8px; border-radius:4px; cursor:pointer; font-size:11px;">Copy Path</button>
              </div>
            </div>
          ` : ''}

          <!-- Detailed Technical Breakdown -->
          <div style="margin-top: 20px;">
            <h4 style="font-size: 14px; font-weight: 700; color: var(--text-primary); text-transform: uppercase; letter-spacing: 0.03em; margin-bottom: 12px;">
              📄 Phân Tích Kỹ Thuật Chi Tiết & Bối Cảnh Lỗ Hổng
            </h4>
            ${detailedSummaryHtml}
          </div>

          <!-- Remediation & Actionable Patch Box -->
          <div class="remediation-box">
            <h4 style="color: var(--accent-emerald); font-size: 14.5px; display: flex; align-items: center; gap: 8px; margin-bottom: 8px;">
              <i class="ph-fill ph-check-circle"></i> Khuyến Nghị Khắc Phục Khẩn Cấp (Emergency Remediation)
            </h4>
            <p style="font-size: 13.5px; color: var(--text-secondary); line-height: 1.6; margin-bottom: 10px;">
              1. Nâng cấp ngay các instance cài đặt lên phiên bản <strong>${patchVer}</strong> hoặc mới hơn.<br>
              2. Kiểm tra lại toàn bộ URL webhook ingress và xác minh token <code>X-Webhook-Secret</code> trong cấu hình.<br>
              3. Giới hạn quyền thực thi của agent worker để tránh chiếm đoạt quyền chủ sở hữu (Owner Privileges).
            </p>
          </div>

          ${ratingWidget}
        </div>
      `;
    } else {
      html += `
        <div class="detailed-summary-card" style="background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: var(--radius-lg); padding: 24px; margin-bottom: 32px;">
          <div class="detailed-summary-title" style="font-size: 15px; font-weight: 700; color: var(--accent-primary); text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 16px; display: flex; align-items: center; gap: 8px;">
            <i class="ph-fill ph-article"></i> Toàn Văn Bài Viết Kỹ Thuật & Phân Tích
          </div>
          ${detailedSummaryHtml}
          ${ratingWidget}
        </div>
      `;
    }
    bodyEl.innerHTML = html;
    enhanceCodeBlocks(bodyEl);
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

  
  // Nâng cấp xử lý thông minh video YouTube và MP4
  enhanceVideoLinks(bodyEl);
  setTimeout(attachImageLightboxListeners, 100);
}

function enhanceVideoLinks(container) {
  const links = container.querySelectorAll('a');
  links.forEach(a => {
    const url = a.href;
    if (!url) return;
    
    // Check if YouTube
    const ytMatch = url.match(/(?:youtube\.com\/(?:[^\/]+\/.+\/|(?:v|e(?:mbed)?)\/|.*[?&]v=)|youtu\.be\/)([^"&?\/\s]{11})/i);
    if (ytMatch) {
      const videoId = ytMatch[1];
      const wrapper = document.createElement('div');
      wrapper.style.cssText = 'position:relative; padding-bottom:56.25%; height:0; overflow:hidden; border-radius:12px; margin: 24px 0; box-shadow: 0 4px 12px rgba(0,0,0,0.15);';
      wrapper.innerHTML = `<iframe src="https://www.youtube.com/embed/${videoId}" style="position:absolute; top:0; left:0; width:100%; height:100%; border:0;" allowfullscreen></iframe>`;
      a.parentNode.replaceChild(wrapper, a);
      return;
    }
    
    // Check if MP4/WebM/Ogg
    if (/\.(mp4|webm|ogg)(?:[?#]|$)/i.test(url)) {
      const wrapper = document.createElement('div');
      wrapper.style.cssText = 'margin: 24px 0; border-radius:12px; overflow:hidden; box-shadow: 0 4px 12px rgba(0,0,0,0.15); background: #000; display:flex; justify-content:center;';
      wrapper.innerHTML = `<video controls style="max-width:100%; max-height: 500px; border-radius:12px;"><source src="${url}" type="video/${url.split('.').pop().split(/[?#]/)[0].toLowerCase()}">Your browser does not support the video tag.</video>`;
      a.parentNode.replaceChild(wrapper, a);
    }
  });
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
  if (event) {
    if (typeof event.stopPropagation === 'function') event.stopPropagation();
    if (typeof event.preventDefault === 'function') event.preventDefault();
  }
  
  let reason = null;
  if (rating === 'down') {
    if (typeof window.promptFeedbackReason === 'function') {
      reason = await window.promptFeedbackReason(algo);
    }
  }
  
  // Save vote locally immediately
  localStorage.setItem('heuristics_voted_' + articleId, rating);
  const group = document.getElementById(`rating-group-article-${articleId}`);
  if (group) {
    group.innerHTML = `<span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Đã đóng góp (${rating === 'up' ? 'Tốt 👍' : 'Chưa tốt 👎'})</span>`;
  }
  const qGroup = document.getElementById('quantum-feedback-actions');
  if (qGroup) {
    qGroup.innerHTML = `<span style="color:var(--accent-emerald); font-size:12.5px; display:inline-flex; align-items:center; gap:6px; font-weight:600;"><i class="ph-fill ph-check-circle"></i> Đã đóng góp (${rating === 'up' ? 'Tốt 👍' : 'Chưa tốt 👎'})</span>`;
  }
  const bGroup = document.getElementById('bottom-feedback-buttons');
  if (bGroup) {
    bGroup.innerHTML = `<span style="color:var(--accent-emerald); font-size:13px; display:inline-flex; align-items:center; gap:6px; font-weight:600;"><i class="ph-fill ph-check-circle"></i> Cảm ơn bạn! Đã ghi nhận phản hồi (${rating === 'up' ? 'Tốt 👍' : 'Chưa tốt 👎'})</span>`;
  }
  showToastArticle("Cảm ơn bạn! Đánh giá đã được ghi nhận vào hệ thống tự học.");
  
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

// ─────────────────────────────────────────────────────────────────────────────
// QUANTUM NLP IN-BROWSER AUDIO PLAYER & READER TOOLS (GRADUATION EDITION)
// ─────────────────────────────────────────────────────────────────────────────

// 1. Reading Progress Bar
window.addEventListener('scroll', () => {
  const progressBar = document.getElementById('reading-progress');
  if (!progressBar) return;
  const totalHeight = document.documentElement.scrollHeight - window.innerHeight;
  if (totalHeight > 0) {
    const progress = (window.scrollY / totalHeight) * 100;
    progressBar.style.width = `${Math.min(100, Math.max(0, progress))}%`;
  }
});


// ─────────────────────────────────────────────────────────────────────────────
// FULL-SCREEN IMAGE LIGHTBOX & ZOOM CONTROLLER
// ─────────────────────────────────────────────────────────────────────────────
let lbScale = 1;
const lbModal = document.getElementById('image-lightbox-modal');
const lbImg = document.getElementById('lightbox-img');
const lbDownload = document.getElementById('lb-download');

function openLightbox(imgSrc) {
  if (!lbModal || !lbImg) return;
  lbScale = 1;
  lbImg.src = imgSrc;
  lbImg.style.transform = `scale(${lbScale})`;
  if (lbDownload) lbDownload.href = imgSrc;
  lbModal.style.display = 'flex';
}

function closeLightbox() {
  if (lbModal) lbModal.style.display = 'none';
}

const lbCloseBtn = document.getElementById('lb-close');
if (lbCloseBtn) lbCloseBtn.addEventListener('click', closeLightbox);

const lbZoomIn = document.getElementById('lb-zoom-in');
if (lbZoomIn) {
  lbZoomIn.addEventListener('click', () => {
    if (lbScale < 3.5) {
      lbScale += 0.3;
      if (lbImg) lbImg.style.transform = `scale(${lbScale})`;
    }
  });
}

const lbZoomOut = document.getElementById('lb-zoom-out');
if (lbZoomOut) {
  lbZoomOut.addEventListener('click', () => {
    if (lbScale > 0.5) {
      lbScale -= 0.3;
      if (lbImg) lbImg.style.transform = `scale(${lbScale})`;
    }
  });
}

const lbReset = document.getElementById('lb-reset');
if (lbReset) {
  lbReset.addEventListener('click', () => {
    lbScale = 1;
    if (lbImg) lbImg.style.transform = `scale(${lbScale})`;
  });
}

// Close on backdrop click or Escape
if (lbModal) {
  lbModal.addEventListener('click', (e) => {
    if (e.target === lbModal || e.target.id === 'lightbox-container') {
      closeLightbox();
    }
  });
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') closeLightbox();
});

// Attach zoom to hero image and all rendered images
function attachImageLightboxListeners() {
  const heroImg = document.getElementById('a-image');
  if (heroImg) {
    heroImg.classList.add('clickable-zoom-img');
    heroImg.onclick = () => openLightbox(heroImg.src);
  }
  if (bodyEl) {
    bodyEl.querySelectorAll('img').forEach(img => {
      img.classList.add('clickable-zoom-img');
      img.onclick = () => openLightbox(img.src);
    });
  }
}



// 5. Copy Summary Markdown
const btnCopySummary = document.getElementById('btn-copy-summary');
if (btnCopySummary) {
  btnCopySummary.addEventListener('click', () => {
    if (!articleData) return;
    const title = articleData.title || '';
    const takeaway = articleData.core_takeaway || articleData.summary || '';
    const highlights = (articleData.highlights || []).map((h, i) => `${i + 1}. ${h}`).join('\n');
    const entities = (articleData.entities || []).map(e => `#${e}`).join(' ');
    
    const markdown = `# ${title}\n\n**🎯 Cốt lõi vấn đề:**\n${takeaway}\n\n**⚡ Điểm nhấn kỹ thuật:**\n${highlights}\n\n**🏷️ Thực thể:** ${entities}\n\n*Nguồn: ${articleData.source} (${articleData.link})*`;

    navigator.clipboard.writeText(markdown).then(() => {
      showToastArticle("Đã sao chép tóm tắt Markdown vào clipboard! 📋");
    }).catch(() => {
      showToastArticle("Không thể sao chép");
    });
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// CODE BLOCK ENHANCER & TECH GLOSSARY TOOLTIPS
// ─────────────────────────────────────────────────────────────────────────────

function enhanceCodeBlocks(container) {
  if (!container) return;
  const pres = container.querySelectorAll('pre');
  pres.forEach((pre) => {
    if (pre.closest('.code-block-wrapper')) return;
    const code = pre.querySelector('code');
    const codeText = (code || pre).textContent;

    const wrapper = document.createElement('div');
    wrapper.className = 'code-block-wrapper';

    const header = document.createElement('div');
    header.className = 'code-header';
    header.innerHTML = `
      <span><i class="ph-bold ph-code"></i> CODE SNIPPET</span>
      <button class="btn-copy-code"><i class="ph-bold ph-copy"></i> Sao chép</button>
    `;

    const copyBtn = header.querySelector('.btn-copy-code');
    copyBtn.addEventListener('click', () => {
      navigator.clipboard.writeText(codeText).then(() => {
        copyBtn.innerHTML = '<i class="ph-bold ph-check"></i> Đã chép!';
        setTimeout(() => { copyBtn.innerHTML = '<i class="ph-bold ph-copy"></i> Sao chép'; }, 2000);
      });
    });

    pre.parentNode.insertBefore(wrapper, pre);
    wrapper.appendChild(header);
    wrapper.appendChild(pre);
  });
}

// Security Advisory Copy Helper

window.copySecurityReport = function(cveId, cvss, patchVer) {
  if (!articleData) return;
  const title = articleData.title || '';
  const takeaway = articleData.core_takeaway || articleData.summary || '';
  const insights = (articleData.highlights || []).map((h, i) => `- ${h}`).join('\n');
  
  const report = `🚨 [SECURITY ADVISORY] ${cveId}\n` +
    `Mức độ nghiêm trọng: CVSS ${cvss} (CRITICAL/HIGH)\n` +
    `Bản vá chính thức: Version >= ${patchVer}\n` +
    `Tiêu đề: ${title}\n\n` +
    `🎯 Tóm tắt nguy cơ:\n${takeaway}\n\n` +
    `⚡ Chi tiết kỹ thuật & Khắc phục:\n${insights}\n\n` +
    `🔗 Nguồn tham chiếu: ${articleData.link}`;

  navigator.clipboard.writeText(report).then(() => {
    showToastArticle("Đã sao chép Báo Cáo Bảo Mật DevSecOps vào clipboard! 🛡️");
  }).catch(() => {
    showToastArticle("Không thể sao chép");
  });
};


