let currentArticle = null;
let ytEmbedded = false;
let ytPlayer = null; 
let currentLang = 'vn';

// ── Helpers ──────────────────────────────────────────────────
function timeAgo(iso) {
  if (!iso) return '';
  const d = new Date(iso);
  if (isNaN(d)) return '';
  const diff = Date.now() - d;
  if (diff < 0) return 'vừa xong';
  const m = Math.floor(diff / 60000);
  if (m < 1) return 'vừa xong';
  if (m < 60) return `${m} phút trước`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h} giờ trước`;
  return `${Math.floor(h / 24)} ngày trước`;
}

function esc(s) {
  if (!s) return '';
  const d = document.createElement('div'); d.textContent = s; return d.innerHTML;
}

function getYtId(url) {
  if (!url) return null;
  const m = url.match(/(?:v=|youtu\.be\/|\/embed\/|\/shorts\/)([a-zA-Z0-9_-]{11})/);
  return m ? m[1] : null;
}

// ── Load ─────────────────────────────────────────────────────
async function loadArticle() {
  const id = new URLSearchParams(location.search).get('id');
  if (!id) { showError(); return; }
  try {
    const res = await fetch('data/news.json?_=' + Date.now());
    if (!res.ok) throw new Error();
    const data = await res.json();
    currentArticle = (data.items || []).find(x => x.id === id);
    if (!currentArticle) {
      // Nếu không có trong news.json, tìm trong tin đã lưu
      let saved = [];
      try { saved = JSON.parse(localStorage.getItem('saved_articles') || '[]'); } catch(e){}
      currentArticle = saved.find(x => x.id === id);
    }
    if (!currentArticle) { showError(); return; }
    renderArticle();
  } catch(e) { showError(); }
}

function showError() {
  document.getElementById('loading-panel').style.display = 'none';
  document.getElementById('error-panel').style.display = 'flex';
}

// ── Main Render ───────────────────────────────────────────────
function renderArticle() {
  document.getElementById('loading-panel').style.display = 'none';
  document.getElementById('article-view').style.display = 'block';

  const a = currentArticle;
  const videoId = a.video_id || getYtId(a.link);
  const isYT = a.type === 'youtube' || !!videoId;
  const isPDF = !isYT && a.link && a.link.toLowerCase().endsWith('.pdf');

  // Header meta
  const badge = document.getElementById('reader-badge');
  badge.className = 'badge ' + (isYT ? 'yt' : (a.region || 'intl'));
  badge.textContent = isYT ? '▶ YT' : (a.region === 'vn' ? 'VN' : 'INTL');
  document.getElementById('reader-source-name').textContent = a.source || '';
  document.getElementById('header-origin-link').href = a.link || '#';

  // Date
  const d = new Date(a.published);
  const dateStr = isNaN(d) ? '' : d.toLocaleString('vi-VN', {hour:'2-digit',minute:'2-digit',day:'2-digit',month:'2-digit',year:'numeric'});
  const ago = timeAgo(a.published);
  document.getElementById('article-date').textContent = (dateStr ? dateStr + ' · ' : '') + ago;
  document.getElementById('article-source').textContent = a.source || '';
  document.getElementById('article-title').textContent = a.title || '';
  document.title = (a.title || 'Bài viết') + ' - Tech News Daily';

  // Toggle button setup
  currentLang = 'vn';
  document.getElementById('lang-btn-vn').classList.add('active');
  document.getElementById('lang-btn-en').classList.remove('active');
  
  const langToggle = document.getElementById('lang-toggle-wrap');
  if (a.region === 'intl' && (a.original_content || a.original_summary)) {
    langToggle.style.display = 'flex';
  } else {
    langToggle.style.display = 'none';
  }

  if (isYT) renderYouTube(a, videoId);
  else if (isPDF) renderPDF(a);
  else renderRSS(a);
  
  updateBookmarkButtons();
}

// ── YouTube ───────────────────────────────────────────────────
function renderYouTube(a, videoId) {
  document.getElementById('yt-card').style.display = 'block';
  document.getElementById('rss-card').style.display = 'none';

  const thumb = a.thumbnail || (videoId ? `https://i.ytimg.com/vi/${videoId}/maxresdefault.jpg` : '');

  // Player area: thumbnail → click to embed
  const playerArea = document.getElementById('yt-player-area');
  if (videoId && thumb) {
    playerArea.innerHTML = `
      <div class="yt-thumb-wrap" onclick="embedYouTube('${videoId}')">
        <img src="${esc(thumb)}" alt="Thumbnail"
          onerror="this.src='https://i.ytimg.com/vi/${videoId}/hqdefault.jpg'">
        <div class="yt-play-overlay">
          <div class="yt-play-btn">
            <svg width="30" height="30" viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg>
          </div>
        </div>
      </div>`;
  } else if (videoId) {
    embedYouTube(videoId); 
  }

  // Channel avatar
  const initials = (a.source || 'YT').slice(0,2).toUpperCase();
  document.getElementById('yt-avatar').textContent = initials;
  document.getElementById('yt-channel-name').textContent = a.source || 'YouTube';

  // Description
  const descRaw = currentLang === 'en' && a.original_summary ? a.original_summary : (a.summary || '');
  const desc = descRaw.trim();
  const descEl = document.getElementById('yt-description');

  const { cleanDesc, chapters } = parseYouTubeDescription(desc);
  descEl.textContent = cleanDesc || '(Không có mô tả)';

  // Chapters
  if (chapters.length >= 2) {
    document.getElementById('yt-chapters-section').style.display = 'block';
    const list = document.getElementById('chapters-list');
    list.innerHTML = chapters.map((ch, i) => `
      <div class="chapter-item" onclick="seekToChapter('${videoId}', ${ch.seconds}, this)" data-seconds="${ch.seconds}">
        <span class="chapter-time">${ch.time}</span>
        <span class="chapter-title">${esc(ch.title)}</span>
      </div>`).join('');
  } else {
    document.getElementById('yt-chapters-section').style.display = 'none';
  }

  // AI Summary for YouTube (transcripts)
  const localSummary = localStorage.getItem(`gemini_summary_${a.id}`);
  const ytAiSection = document.getElementById('yt-ai-summary-section');
  const ytAiTextEl = document.getElementById('yt-ai-article-summary');
  if (localSummary) {
    ytAiSection.style.display = 'block';
    ytAiTextEl.textContent = localSummary;
  } else {
    ytAiSection.style.display = 'none';
  }

  if (desc) {
    const wordCount = desc.split(/\s+/).length;
    showStat(`${wordCount} từ mô tả`);
  }

  document.getElementById('yt-open-btn').href = a.link || '#';
}

window.embedYouTube = function(videoId, startSeconds = 0) {
  ytEmbedded = true;
  const playerArea = document.getElementById('yt-player-area');
  const startParam = startSeconds > 0 ? `&start=${startSeconds}` : '';
  playerArea.innerHTML = `
    <div class="yt-embed-wrap">
      <iframe id="yt-iframe"
        src="https://www.youtube.com/embed/${videoId}?autoplay=1&rel=0&modestbranding=1${startParam}"
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen"
        allowfullscreen></iframe>
    </div>`;
};

window.seekToChapter = function(videoId, seconds, el) {
  document.querySelectorAll('.chapter-item').forEach(c => c.classList.remove('active-chapter'));
  el.classList.add('active-chapter');
  document.getElementById('yt-player-area').scrollIntoView({behavior:'smooth', block:'start'});

  if (ytEmbedded) {
    const playerArea = document.getElementById('yt-player-area');
    playerArea.innerHTML = `
      <div class="yt-embed-wrap">
        <iframe id="yt-iframe"
          src="https://www.youtube.com/embed/${videoId}?autoplay=1&start=${seconds}&rel=0&modestbranding=1"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; fullscreen"
          allowfullscreen></iframe>
      </div>`;
  } else {
    embedYouTube(videoId, seconds);
  }
};

function parseYouTubeDescription(desc) {
  if (!desc) return { cleanDesc: '', chapters: [] };

  const chapterRegex = /^(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–—]?\s*(.+)$/gm;
  const chapters = [];
  let m;
  while ((m = chapterRegex.exec(desc)) !== null) {
    const timeStr = m[1].trim();
    const title = m[2].trim();
    if (title.length > 0 && title.length < 80) {
      const parts = timeStr.split(':').map(Number);
      let seconds = 0;
      if (parts.length === 3) seconds = parts[0]*3600 + parts[1]*60 + parts[2];
      else if (parts.length === 2) seconds = parts[0]*60 + parts[1];
      chapters.push({ time: timeStr, title, seconds });
    }
  }

  let cleanDesc = desc;
  if (chapters.length >= 2) {
    cleanDesc = desc.replace(/^(\d{1,2}:\d{2}(?::\d{2})?)\s*[-–—]?\s*.+$/gm, '').replace(/\n{3,}/g, '\n\n').trim();
  }

  return { cleanDesc, chapters };
}

// ── RSS Article ───────────────────────────────────────────────
function renderRSS(a) {
  document.getElementById('rss-card').style.display = 'block';
  document.getElementById('yt-card').style.display = 'none';

  // Banner
  // Handle media/video banners
  const mediaArea = document.getElementById('rss-media-area');
  let hasVideoBanner = false;

  if (mediaArea) {
    mediaArea.style.display = 'none';
    mediaArea.innerHTML = '';
  }

  // 1. Check if direct video link
  const directVideoPatterns = ['.mp4', '.webm', '.ogg', '/video/'];
  const isDirectVideo = a.link && directVideoPatterns.some(pat => a.link.includes(pat));
  
  if (isDirectVideo && mediaArea) {
    hasVideoBanner = true;
    mediaArea.style.display = 'block';
    mediaArea.innerHTML = `
      <div class="rss-video-wrap">
        <video src="${esc(a.link)}" controls style="width:100%; aspect-ratio:16/9; background:#000;"></video>
      </div>`;
  } else if (a.content && mediaArea) {
    // 2. Search for video or iframe elements inside content
    const tempDiv = document.createElement('div');
    tempDiv.innerHTML = a.content;
    const videoEl = tempDiv.querySelector('video, iframe[src*="video"], iframe[src*="player"], iframe[src*="embed"]');
    
    if (videoEl) {
      hasVideoBanner = true;
      mediaArea.style.display = 'block';
      
      const wrap = document.createElement('div');
      wrap.className = 'rss-video-wrap';
      
      if (videoEl.tagName.toLowerCase() === 'video') {
        videoEl.setAttribute('controls', 'true');
        videoEl.style.width = '100%';
        videoEl.style.aspectRatio = '16/9';
        videoEl.style.background = '#000';
      } else if (videoEl.tagName.toLowerCase() === 'iframe') {
        videoEl.style.width = '100%';
        videoEl.style.aspectRatio = '16/9';
        videoEl.style.border = 'none';
      }
      
      wrap.appendChild(videoEl.cloneNode(true));
      mediaArea.appendChild(wrap);
      
      // Clean duplicate elements
      videoEl.parentNode.replaceChild(document.createComment('Video moved to banner'), videoEl);
      if (currentLang === 'en' && a.original_content) {
        const tempDivEn = document.createElement('div');
        tempDivEn.innerHTML = a.original_content;
        const videoElEn = tempDivEn.querySelector('video, iframe[src*="video"], iframe[src*="player"], iframe[src*="embed"]');
        if (videoElEn) {
          videoElEn.parentNode.removeChild(videoElEn);
          a.original_content = tempDivEn.innerHTML;
        }
      }
      a.content = tempDiv.innerHTML;
    }
  }

  // Adjust thumbnail visibility if there is a video banner
  const bannerWrapper = document.getElementById('article-banner');
  const bannerImg = document.getElementById('article-banner-img');
  if (a.thumbnail && !hasVideoBanner) {
    bannerImg.src = a.thumbnail;
    bannerWrapper.style.display = 'block';
  } else {
    bannerWrapper.style.display = 'none';
  }

  // RSS Summary
  const rssSummaryText = (currentLang === 'en' && a.original_summary ? a.original_summary : (a.summary || '')).trim();
  
  // AI Summary
  const localSummary = localStorage.getItem(`gemini_summary_${a.id}`);
  const hasAILocal = !!localSummary;
  const isAIActive = a.has_ai_summary === 1 || hasAILocal;
  const aiSummaryText = localSummary || (a.has_ai_summary === 1 ? a.summary : '');

  const aiSection = document.getElementById('ai-summary-section');
  const aiTextEl = document.getElementById('ai-article-summary');
  const rssSection = document.getElementById('summary-section');
  const rssTextEl = document.getElementById('article-summary');

  if (isAIActive && aiSummaryText.trim()) {
    aiSection.style.display = 'block';
    aiTextEl.textContent = aiSummaryText.trim();
    rssSection.style.display = 'none'; // Hide raw RSS description to avoid duplicates
  } else {
    aiSection.style.display = 'none';
    if (rssSummaryText) {
      rssSection.style.display = 'block';
      rssTextEl.textContent = rssSummaryText;
    } else {
      rssSection.style.display = 'none';
    }
  }

  // Highlights
  const localHighlightsJson = localStorage.getItem(`gemini_highlights_${a.id}`);
  let highlightsList = [];
  if (localHighlightsJson) {
    try { highlightsList = JSON.parse(localHighlightsJson); } catch(e){}
  } else if (a.highlights) {
    try {
      highlightsList = typeof a.highlights === 'string' ? JSON.parse(a.highlights) : a.highlights;
    } catch(e) {
      highlightsList = a.highlights;
    }
  }

  let outlineList = [];
  let wordCount = 0;

  const contentToAnalyze = (currentLang === 'en' && a.original_content) ? a.original_content : a.content;
  if (contentToAnalyze && contentToAnalyze.trim().length > 100) {
    const analysis = analyzeContent(contentToAnalyze);
    outlineList = analysis.outline;
    wordCount = analysis.wordCount;
    if (highlightsList.length === 0) {
      highlightsList = analysis.highlights.map(h => h.text);
    }
  }

  // Render Highlights
  if (highlightsList && highlightsList.length > 0) {
    document.getElementById('highlights-section').style.display = 'block';
    const HIGHLIGHT_ICONS = ['💡', '🔑', '📌', '⚡', '🎯', '🔥'];
    document.getElementById('highlights-container').innerHTML =
      highlightsList.map((h, i) => `
        <div class="highlight-item">
          <span class="hi-icon">${HIGHLIGHT_ICONS[i % HIGHLIGHT_ICONS.length]}</span>
          <span class="hi-text">${esc(h)}</span>
        </div>`).join('');
  } else {
    document.getElementById('highlights-section').style.display = 'none';
  }

  // Render Outline
  if (outlineList && outlineList.length >= 2) {
    document.getElementById('outline-section').style.display = 'block';
    document.getElementById('outline-list').innerHTML =
      outlineList.map((item, i) => `
        <div class="outline-item">
          <span class="outline-num">${i+1}</span>
          <span>${esc(item)}</span>
        </div>`).join('');
  } else {
    document.getElementById('outline-section').style.display = 'none';
  }

  // Render content with CLIFFHANGER TRUNCATION
  const fullContentElement = document.getElementById('article-content');
  const dividerElement = document.getElementById('content-divider');
  
  if (contentToAnalyze && contentToAnalyze.trim().length > 100) {
    document.getElementById('content-section').style.display = 'block';
    if (dividerElement) dividerElement.style.display = 'block';
    
    // Clean XML/HTML markup from trafilatura
    let cleanedHtml = contentToAnalyze
      .replace(/<doc[^>]*>/gi, '')
      .replace(/<\/doc>/gi, '')
      .replace(/<main>/gi, '')
      .replace(/<\/main>/gi, '')
      .replace(/<comments[^>]*>[\s\S]*?<\/comments>/gi, '')
      .replace(/<lb\s*\/?>/gi, '<br/>');
      
    // CLIFFHANGER TRUNCATION:
    // We only display the first 2-3 paragraphs (or ~700 characters) to create suspense.
    const tempDiv = document.createElement('div');
    tempDiv.innerHTML = cleanedHtml;
    
    const paragraphs = tempDiv.querySelectorAll('p, blockquote, ul, ol');
    let needsTruncation = false;
    let finalHtml = cleanedHtml;

    if (paragraphs.length >= 2) {
      needsTruncation = true;
      tempDiv.innerHTML = '';
      // Clone first 2 paragraphs/blocks
      tempDiv.appendChild(paragraphs[0].cloneNode(true));
      tempDiv.appendChild(paragraphs[1].cloneNode(true));
      finalHtml = tempDiv.innerHTML;
    } else if (tempDiv.textContent.length > 500) {
      needsTruncation = true;
      const safeText = tempDiv.textContent.slice(0, 500) + '...';
      finalHtml = `<p>${esc(safeText)}</p>`;
    }

    const actionsRow = document.querySelector('#rss-card .actions-row');
    if (needsTruncation) {
      if (actionsRow) actionsRow.style.display = 'none';
      fullContentElement.innerHTML = `
        <div class="cliffhanger-wrap">
          ${finalHtml}
          <div class="cliffhanger-overlay"></div>
        </div>
        <div class="cliffhanger-box">
          <div class="cliffhanger-emoji">🍿</div>
          <h3>Nội dung kịch tính đang tiếp diễn...</h3>
          <p>Để tôn trọng bản quyền tác giả và đọc trọn vẹn phần còn lại cùng các hình ảnh, biểu đồ gốc, hãy nhấn nút bên dưới để chuyển hướng sang trang web nguồn.</p>
          <a href="${a.link}" target="_blank" rel="noopener" class="cliffhanger-btn">
            Đọc tiếp trên ${a.source || 'Trang gốc'} 🔗
          </a>
        </div>
      `;
    } else {
      if (actionsRow) actionsRow.style.display = 'flex';
      fullContentElement.innerHTML = cleanedHtml;
    }
  } else {
    document.getElementById('content-section').style.display = 'none';
    if (dividerElement) dividerElement.style.display = 'none';
  }

  // No content fallback
  if (contentToAnalyze || summaryText) {
    document.getElementById('no-content-note').style.display = 'none';
  } else {
    document.getElementById('no-content-note').style.display = 'block';
  }

  // Reading stats
  if (wordCount > 0) {
    const mins = Math.max(1, Math.ceil(wordCount / 220));
    showStat(`🕒 ${mins} phút đọc · ${wordCount} từ`);
  } else if (summaryText) {
    showStat('📄 Tóm tắt tin tức');
  }

  document.getElementById('btn-open-tab').href = a.link || '#';
}

function analyzeContent(html) {
  const div = document.createElement('div');
  div.innerHTML = html;

  div.querySelectorAll('script,style,nav,footer,aside,.ads,.advertisement').forEach(el => el.remove());

  const fullText = (div.textContent || '').trim();
  const wordCount = fullText.split(/\s+/).filter(w => w.length > 0).length;

  const outline = [];
  div.querySelectorAll('h2, h3').forEach(h => {
    const t = h.textContent.trim();
    if (t.length > 5 && t.length < 150 && outline.length < 6) outline.push(t);
  });

  const highlights = [];
  const HIGHLIGHT_ICONS = ['💡', '🔑', '📌', '⚡', '🎯', '🔥'];

  const importantKeywords = [
    'theo', 'phát hiện', 'nghiên cứu', 'cho biết', 'kết quả',
    'đầu tiên', 'mới nhất', 'quan trọng', 'đặc biệt', 'chính thức',
    'announced', 'found', 'revealed', 'showed', 'according', 'discovered',
    'new', 'first', 'latest', 'confirmed', 'reported', 'breakthrough'
  ];

  const paragraphs = [];
  div.querySelectorAll('p, li').forEach(el => {
    const t = el.textContent.trim();
    if (t.length >= 60 && t.length <= 400) paragraphs.push(t);
  });

  const scored = paragraphs.map(p => {
    let score = 0;
    const lower = p.toLowerCase();
    importantKeywords.forEach(kw => { if (lower.includes(kw)) score += 2; });
    if (/\d+%|\d+\s*(triệu|tỷ|nghìn|billion|million|thousand)/.test(p)) score += 3;
    if (/\d{4}/.test(p)) score += 1;
    if (p.includes('"') || p.includes('"') || p.includes('"')) score += 2;
    return { text: p, score };
  });

  const summaryLower = (currentArticle?.summary || '').toLowerCase();
  scored.sort((a, b) => b.score - a.score);
  const seen = new Set();
  for (const item of scored) {
    if (highlights.length >= 4) break;
    const key = item.text.slice(0, 40).toLowerCase();
    if (seen.has(key)) continue;
    const overlap = summaryLower && item.text.toLowerCase().includes(summaryLower.slice(0, 30));
    if (!overlap || highlights.length === 0) {
      seen.add(key);
      highlights.push({
        text: item.text,
        icon: HIGHLIGHT_ICONS[highlights.length] || '•'
      });
    }
  }

  if (highlights.length === 0) {
    for (const p of paragraphs.slice(0, 6)) {
      if (highlights.length >= 3) break;
      highlights.push({ text: p, icon: HIGHLIGHT_ICONS[highlights.length] || '•' });
    }
  }

  return { highlights, outline, wordCount };
}

window.setLang = function(lang) {
  if (!currentArticle) return;
  currentLang = lang;
  document.getElementById('lang-btn-vn').classList.toggle('active', lang === 'vn');
  document.getElementById('lang-btn-en').classList.toggle('active', lang === 'en');
  
  const a = currentArticle;
  const videoId = a.video_id || getYtId(a.link);
  const isYT = a.type === 'youtube' || !!videoId;
  const isEn = lang === 'en';
  
  if (isEn && a.original_title) {
    document.getElementById('article-title').textContent = a.original_title;
  } else {
    document.getElementById('article-title').textContent = a.title || '';
  }

  // Translating static UI elements
  document.getElementById('header-origin-link').textContent = isEn ? '🔗 Source' : '🔗 Trang gốc';
  
  const ytDescLabel = document.getElementById('yt-desc-label');
  if (ytDescLabel) ytDescLabel.innerHTML = `<div class="section-dot yt-dot"></div>${isEn ? 'Video Description' : 'Mô tả video'}`;
  
  const ytChaptersLabel = document.getElementById('yt-chapters-label');
  if (ytChaptersLabel) ytChaptersLabel.innerHTML = `<div class="section-dot yt-dot"></div>${isEn ? 'Key Video Moments' : 'Nội dung đáng chú ý trong video'}`;
  
  const ytOpenBtn = document.getElementById('yt-open-btn');
  if (ytOpenBtn) ytOpenBtn.textContent = isEn ? '▶ Watch on YouTube' : '▶ Xem trên YouTube';
  
  const aiSummaryLabel = document.getElementById('ai-summary-label');
  if (aiSummaryLabel) aiSummaryLabel.innerHTML = `<div class="section-dot ai-glow-dot"></div>${isEn ? '✨ AI Smart Summary' : '✨ Tóm tắt thông minh bằng AI'}`;

  const summaryLabel = document.getElementById('summary-label');
  if (summaryLabel) summaryLabel.innerHTML = `<div class="section-dot"></div>${isEn ? 'News Description (RSS)' : 'Mô tả tin tức (RSS)'}`;
  
  const highlightsLabel = document.getElementById('highlights-label');
  if (highlightsLabel) highlightsLabel.innerHTML = `<div class="section-dot"></div>${isEn ? 'Key Takeaways' : 'Nội dung đáng chú ý'}`;
  
  const outlineLabel = document.getElementById('outline-label');
  if (outlineLabel) outlineLabel.innerHTML = `<div class="section-dot"></div>${isEn ? 'Article Structure' : 'Cấu trúc bài viết'}`;
  
  const contentLabel = document.getElementById('content-label');
  if (contentLabel) contentLabel.innerHTML = `<div class="section-dot"></div>${isEn ? 'Detailed Content' : 'Nội dung chi tiết'}`;
  
  const noContentNote = document.getElementById('no-content-note');
  if (noContentNote) {
    noContentNote.innerHTML = isEn 
      ? `<p>No detailed content saved. Press the button below to read the full article on the original source.</p>`
      : `<p>Chưa có nội dung chi tiết được lưu trữ. Nhấn nút bên dưới để đọc bài viết đầy đủ trên trang gốc.</p>`;
  }
  
  const btnOpenTab = document.getElementById('btn-open-tab');
  if (btnOpenTab) btnOpenTab.textContent = isEn ? '🚀 Read Full Article' : '🚀 Đọc bài viết đầy đủ';
  
  const aiTitle = document.getElementById('ai-title');
  if (aiTitle) aiTitle.textContent = isEn ? 'AI Summarization Tool' : 'Tóm tắt tin tức bằng AI';
  
  const btnConfigureApi = document.getElementById('btn-configure-api');
  if (btnConfigureApi) btnConfigureApi.textContent = isEn ? '🔑 API Settings' : '🔑 Cài đặt API Key';
  
  const btnRunAi = document.getElementById('btn-run-ai');
  if (btnRunAi) btnRunAi.textContent = isEn ? '⚡ Summarize' : '⚡ Tóm tắt ngay';
  
  const geminiApiKeyLabel = document.getElementById('gemini-api-key-label');
  if (geminiApiKeyLabel) geminiApiKeyLabel.textContent = isEn ? 'Enter your Gemini API Key (saved securely in your local browser):' : 'Nhập Gemini API Key của bạn (sẽ được lưu an toàn tại local trình duyệt):';
  
  const apiSaveBtn = document.getElementById('api-save-btn');
  if (apiSaveBtn) apiSaveBtn.textContent = isEn ? 'Save' : 'Lưu';
  
  const apiNote = document.getElementById('api-note');
  if (apiNote) apiNote.textContent = isEn ? 'Get a free API key from Google AI Studio to summarize articles instantly.' : 'Nhận API Key miễn phí từ Google AI Studio để tự động tóm tắt tin tức nhanh chóng.';

  if (isYT) renderYouTube(a, videoId);
  else renderRSS(a);
};

// ── PDF ───────────────────────────────────────────────────────
function renderPDF(a) {
  document.getElementById('pdf-card').style.display = 'block';
  document.getElementById('rss-card').style.display = 'none';
  document.getElementById('pdf-title').textContent = a.title || 'File PDF';
  document.getElementById('pdf-btn').href = a.link;
  document.getElementById('pdf-gdocs-btn').href = 'https://docs.google.com/viewer?url=' + encodeURIComponent(a.link);
}

// ── Utilities ─────────────────────────────────────────────────
function showStat(text) {
  document.getElementById('article-stat').textContent = text;
  document.getElementById('article-stat').style.display = 'flex';
  document.getElementById('stat-sep').style.display = 'inline';
}

window.addEventListener('scroll', () => {
  document.getElementById('scroll-top').classList.toggle('visible', scrollY > 350);
});

// ── Client-side AI tools ──────────────────────────────────────
window.toggleApiInput = function() {
  const wrap = document.getElementById('api-key-input-wrap');
  wrap.style.display = wrap.style.display === 'none' ? 'flex' : 'none';
  const savedKey = localStorage.getItem('gemini_api_key');
  if (savedKey) {
    document.getElementById('gemini-api-key').value = savedKey;
  }
};

window.saveApiKey = function() {
  const key = document.getElementById('gemini-api-key').value.trim();
  if (key) {
    localStorage.setItem('gemini_api_key', key);
    alert('Đã lưu API Key thành công!');
    document.getElementById('api-key-input-wrap').style.display = 'none';
  } else {
    localStorage.removeItem('gemini_api_key');
    alert('Đã xóa API Key.');
  }
};

window.runClientAiSummary = async function() {
  const key = localStorage.getItem('gemini_api_key');
  if (!key) {
    alert('Vui lòng cấu hình Gemini API Key trước bằng cách nhấn nút "🔑 Cài đặt API Key"!');
    toggleApiInput();
    return;
  }
  
  const contentToSummarize = currentArticle.content || currentArticle.summary;
  if (!contentToSummarize || contentToSummarize.trim().length < 50) {
    alert('Không đủ nội dung để tóm tắt.');
    return;
  }
  
  const btn = document.getElementById('btn-run-ai');
  btn.textContent = '⏳ Đang tóm tắt...';
  btn.disabled = true;
  
  try {
    const cleanText = currentArticle.content ? cleanTextFromHtml(currentArticle.content) : currentArticle.summary;
    const title = currentArticle.title;
    
    // We restrict token usage by truncating input to 6000 characters
    const truncatedInput = cleanText.slice(0, 6000);
    const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${key}`;
    
    const prompt = `
Hãy tóm tắt bài báo công nghệ sau đây bằng Tiếng Việt.
Tiêu đề: ${title}
Nội dung: ${truncatedInput}

Yêu cầu định dạng đầu ra: Chỉ trả về chuỗi JSON thuần túy, tuyệt đối không bao bọc trong block code \`\`\`json và \`\`\`. Định dạng JSON như sau:
{
  "summary": "Tóm tắt ngắn gọn toàn bộ bài viết trong vòng 2-3 câu hoàn chỉnh, súc tích, văn phong chuyên nghiệp và trôi chảy. Tránh trường hợp bị cắt cụt.",
  "highlights": [
    "Ý chính đáng chú ý thứ nhất (có số liệu cụ thể nếu có)",
    "Ý chính đáng chú ý thứ hai (vắn tắt thông tin quan trọng)",
    "Ý chính đáng chú ý thứ ba (thông tin mới nhất hoặc kết luận)"
  ]
}
`;
    const response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        contents: [{ parts: [{ text: prompt }] }],
        generationConfig: { responseMimeType: 'application/json' }
      })
    });
    
    if (!response.ok) throw new Error('API request failed');
    
    const resData = await response.json();
    const textResponse = resData.candidates[0].content.parts[0].text;
    const parsed = JSON.parse(textResponse.trim());
    
    if (parsed.summary) {
      localStorage.setItem(`gemini_summary_${currentArticle.id}`, parsed.summary);
      localStorage.setItem(`gemini_highlights_${currentArticle.id}`, JSON.stringify(parsed.highlights || []));
      alert('✨ Tóm tắt AI thành công!');
      renderArticle(); 
    } else {
      throw new Error('Mẫu phản hồi JSON không hợp lệ');
    }
  } catch (e) {
    console.error(e);
    alert('Gặp lỗi khi tóm tắt tin tức bằng AI: ' + e.message);
  } finally {
    btn.textContent = '⚡ Tóm tắt ngay';
    btn.disabled = false;
  }
};

function cleanTextFromHtml(html) {
  const div = document.createElement('div');
  div.innerHTML = html;
  return (div.textContent || '').replace(/\s+/g, ' ').trim();
}

window.toggleKeyVisibility = function() {
  const input = document.getElementById('gemini-api-key');
  const icon = document.getElementById('toggle-key-visibility');
  if (input.type === 'password') {
    input.type = 'text';
    icon.textContent = '🔒';
  } else {
    input.type = 'password';
    icon.textContent = '👁️';
  }
};

window.pasteFromClipboard = async function() {
  try {
    const text = await navigator.clipboard.readText();
    if (text) {
      document.getElementById('gemini-api-key').value = text;
    } else {
      alert('Không tìm thấy văn bản nào trong clipboard để dán.');
    }
  } catch (e) {
    console.error(e);
    alert('Không thể tự động đọc clipboard do chính sách bảo mật của trình duyệt. Vui lòng bấm chuột phải chọn Dán hoặc dùng tổ hợp phím Ctrl + V (hoặc Cmd + V trên Mac) trực tiếp vào ô nhập.');
  }
};


// ── Bookmarks ────────────────────────────────────────────────
window.toggleBookmark = function() {
  if (!currentArticle) return;
  let bookmarks = [];
  try { bookmarks = JSON.parse(localStorage.getItem('saved_articles') || '[]'); } catch(e) {}
  
  const idx = bookmarks.findIndex(b => b.id === currentArticle.id);
  if (idx !== -1) {
    bookmarks.splice(idx, 1);
    alert('Đã bỏ lưu bài viết!');
  } else {
    bookmarks.push(currentArticle);
    alert('Đã lưu bài viết! Bài viết này sẽ không bị xóa.');
  }
  localStorage.setItem('saved_articles', JSON.stringify(bookmarks));
  updateBookmarkButtons();
};

function updateBookmarkButtons() {
  if (!currentArticle) return;
  let bookmarks = [];
  try { bookmarks = JSON.parse(localStorage.getItem('saved_articles') || '[]'); } catch(e) {}
  
  const isSaved = bookmarks.some(b => b.id === currentArticle.id);
  const text = isSaved ? '✅ Đã lưu' : '🔖 Lưu lại';
  const color = isSaved ? 'var(--accent-emerald)' : 'var(--surface-light)';
  
  const btnYt = document.getElementById('yt-btn-bookmark');
  if (btnYt) { btnYt.textContent = text; btnYt.style.background = color; }
  
  const btnRss = document.getElementById('btn-bookmark');
  if (btnRss) { btnRss.textContent = text; btnRss.style.background = color; }
}

// Attach event listeners
document.addEventListener('DOMContentLoaded', () => {
  const btnYt = document.getElementById('yt-btn-bookmark');
  if (btnYt) btnYt.addEventListener('click', toggleBookmark);
  
  const btnRss = document.getElementById('btn-bookmark');
  if (btnRss) btnRss.addEventListener('click', toggleBookmark);
});

loadArticle();
