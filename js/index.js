let allItems = [];
let trendingItems = [];
let currentFilter = 'all';

// PWA Service Worker Registration
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./sw.js').catch(err => {
      console.log('ServiceWorker registration failed: ', err);
    });
  });
}

let currentSourceFilter = null;
let savedArticles = safeJsonParse(localStorage.getItem('saved_news'), []);
let currentPage = 1;
const ITEMS_PER_PAGE = 12;

const feedContainer = document.getElementById('feed-content');
const trendingContainer = document.getElementById('trending-list');
const sidebarSources = document.getElementById('sidebar-sources');
const filterBanner = document.getElementById('filter-banner');
const filterSourceName = document.getElementById('filter-source-name');
const hotBannerContainer = document.getElementById('hot-banner-container');

// Safe Color Converter Helper (replaces unsafe color-mix CSS functions)
function hexToRgba(hex, alpha = 0.2) {
  if (!hex) return `rgba(59, 130, 246, ${alpha})`;
  const colorMap = {
    'var(--accent-emerald)': '#10b981',
    'var(--accent-rose)': '#f43f5e',
    'var(--accent-amber)': '#f59e0b',
    'var(--accent-primary)': '#3b82f6',
    'var(--accent-red)': '#ef4444',
    'var(--accent-purple)': '#8b5cf6'
  };
  if (colorMap[hex]) hex = colorMap[hex];
  if (hex.startsWith('var(')) return `rgba(59, 130, 246, ${alpha})`;
  let c = hex.replace('#', '');
  if (c.length === 3) c = c.split('').map(x => x + x).join('');
  const num = parseInt(c, 16);
  if (isNaN(num)) return `rgba(59, 130, 246, ${alpha})`;
  return `rgba(${(num >> 16) & 255}, ${(num >> 8) & 255}, ${num & 255}, ${alpha})`;
}

// Mobile Sidebar Toggles
function toggleSidebar() {
  document.getElementById('sidebar-left').classList.toggle('active');
  const ov = document.getElementById('sidebar-overlay');
  ov.classList.toggle('active');
  ov.onclick = toggleSidebar;
}

function toggleHotSidebar() {
  document.getElementById('sidebar-hot').classList.toggle('active');
  const ov = document.getElementById('sidebar-overlay');
  ov.classList.toggle('active');
  ov.onclick = toggleHotSidebar;
}

window.toggleSidebar = toggleSidebar;
window.toggleHotSidebar = toggleHotSidebar;

const ICON_SAVE_OUTLINE = `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"></path></svg>`;
const ICON_SAVE_FILLED = `<svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"></path></svg>`;

async function loadNews() {
  try {
    feedContainer.innerHTML = `
      <div class="loading" style="padding: 100px 20px;">
        <div class="loader-container" style="margin: 0 auto 24px;">
          <div class="loader-ring loader-ring-outer"></div>
          <div class="loader-ring loader-ring-inner"></div>
          <div class="loader-icon"><i class="ph-fill ph-newspaper" style="color: var(--accent-primary)"></i></div>
        </div>
        <p class="loader-status" style="justify-content: center;"><span class="loader-dot"></span> ĐANG TẢI DỮ LIỆU TIN TỨC...</p>
      </div>
    `;
    const res = await fetch(`data/news.json?_=${Date.now()}`);
    if (!res.ok) throw new Error("Không thể tải tin tức");
    const data = await res.json();
    allItems = data.items || [];
    allItems.sort((a, b) => b.published_ts - a.published_ts);
    trendingItems = data.trending || [];
    trendingItems.sort((a, b) => b.published_ts - a.published_ts);
    
    // Custom sort: Newest -> Hot -> Oldest
    const hotIds = new Set();
    trendingItems.forEach(topic => {
      if (topic.is_hot && topic.articles) {
        topic.articles.forEach(art => hotIds.add(art.id));
      }
    });
    const newNews = allItems.slice(0, 12); // Toàn bộ trang đầu (12 tin) là tin mới nhất
    const remaining = allItems.slice(12);
    const hotNews = remaining.filter(item => hotIds.has(item.id));
    const oldNews = remaining.filter(item => !hotIds.has(item.id));
    allItems = [...newNews, ...hotNews, ...oldNews];
    
    document.getElementById('stat-total').textContent = data.total || 0;
    
    // Đếm lượt Thích/Tệ từ localStorage
    let likes = 0; let downs = 0;
    for (let i = 0; i < localStorage.length; i++) {
        const key = localStorage.key(i);
        if (key && key.startsWith('heuristics_voted_')) {
            const val = localStorage.getItem(key);
            if (val === 'up') likes++;
            else if (val === 'down') downs++;
        }
    }
    const statLikes = document.getElementById('stat-likes');
    const statDowns = document.getElementById('stat-downs');
    if(statLikes) statLikes.textContent = likes;
    if(statDowns) statDowns.textContent = downs;


    
    // Extract unique sources and classify
    const uniqueSources = {};
    allItems.forEach(i => {
      if (!uniqueSources[i.source]) {
        let domain = '';
        try { domain = new URL(i.link).hostname; } catch(e){}
        let type = 'BÁO';
        if (i.type === 'youtube' || domain.includes('youtube.com') || domain.includes('youtu.be')) type = 'VIDEO';
        else if (['facebook.com','twitter.com','x.com','reddit.com','t.me','tiktok.com'].some(d => domain.includes(d))) type = 'MXH';
        
        uniqueSources[i.source] = type;
      }
    });
    
    document.getElementById('stat-sources').textContent = Object.keys(uniqueSources).length;
    
    renderSidebarSources(uniqueSources);
    renderHotBanner();
    
    // ── Khôi phục trạng thái Tab, Trang, Bộ lọc & Vị trí cuộn khi bấm Quay Lại ──
    if (performance.getEntriesByType("navigation").length > 0 && performance.getEntriesByType("navigation")[0].type === "reload") {
      sessionStorage.removeItem('feed_scroll');
      sessionStorage.removeItem('feed_filter');
      sessionStorage.removeItem('feed_source_filter');
      sessionStorage.removeItem('feed_page');
      sessionStorage.removeItem('feed_search');
    }
    
    const savedScroll = sessionStorage.getItem('feed_scroll');
    const savedFilter = sessionStorage.getItem('feed_filter');
    const savedSource = sessionStorage.getItem('feed_source_filter');
    const savedPage = sessionStorage.getItem('feed_page');
    const savedSearch = sessionStorage.getItem('feed_search');

    if (savedScroll || savedFilter || savedPage) {
      if (savedFilter) {
        currentFilter = savedFilter;
        // Cập nhật thẻ Active trên thanh Navigation
        document.querySelectorAll('.nav-link, .nav-btn, .tab-btn').forEach(btn => {
          btn.classList.remove('active');
          if (btn.dataset.filter === currentFilter || btn.getAttribute('onclick')?.includes(currentFilter)) {
            btn.classList.add('active');
          }
        });
      }
      if (savedSource) currentSourceFilter = savedSource || null;
      if (savedPage) currentPage = parseInt(savedPage) || 1;
      
      const searchBox = document.getElementById('search-box');
      if (searchBox && savedSearch) searchBox.value = savedSearch;
      
      renderFeed(savedSearch || '');
      restoreVoteStates();
      
      if (savedScroll) {
        requestAnimationFrame(() => {
          setTimeout(() => {
            window.scrollTo({ top: parseInt(savedScroll), behavior: 'smooth' });
          }, 120);
        });
        sessionStorage.removeItem('feed_scroll');
      }
    } else {
      renderFeed();
    }
    
    renderTrending();
    
    // Hide splash screen
    const appLoader = document.getElementById('app-loader');
    if (appLoader) {
      appLoader.classList.add('fade-out');
      setTimeout(() => appLoader.remove(), 600);
    }
    
  } catch (e) {
    feedContainer.innerHTML = `<div style="text-align:center; color:var(--accent-rose); padding: 40px">Lỗi: ${e.message}</div>`;
    // Hide splash screen on error too
    const appLoader = document.getElementById('app-loader');
    if (appLoader) {
      appLoader.classList.add('fade-out');
      setTimeout(() => appLoader.remove(), 600);
    }
  }
}

window.refreshNews = async function() {
  const btn = document.getElementById('btn-refresh');
  if(btn) btn.innerHTML = '<div class="spinner" style="width:16px;height:16px;border-width:2px;display:inline-block;vertical-align:middle;margin-right:4px;"></div> Đang quét...';
  
  // Try to trigger GitHub Action if credentials exist
  try {
    const creds = JSON.parse(localStorage.getItem('gh_creds'));
    if (creds && creds.owner && creds.repo && creds.token) {
      await fetch(`https://api.github.com/repos/${creds.owner}/${creds.repo}/actions/workflows/fetch_daily.yml/dispatches`, {
        method: 'POST',
        headers: {
          'Accept': 'application/vnd.github.v3+json',
          'Authorization': `token ${creds.token}`
        },
        body: JSON.stringify({ ref: "main" })
      });
      console.log("Đã gửi lệnh kích hoạt GitHub Action lấy tin mới.");
      // Tùy chọn: Hiện thông báo nhỏ
      const toast = document.createElement('div');
      toast.textContent = "🚀 Đã ra lệnh Bot đi lấy tin mới! Dữ liệu sẽ tự cập nhật sau 1-2 phút.";
      toast.style.cssText = "position:fixed; bottom:80px; left:50%; transform:translateX(-50%); background:var(--accent-primary); color:#fff; padding:12px 24px; border-radius:99px; font-size:14px; font-weight:600; z-index:9999; box-shadow:0 10px 30px rgba(0,0,0,0.5); animation: fadeIn 0.3s ease;";
      document.body.appendChild(toast);
      setTimeout(() => toast.remove(), 4000);
    }
  } catch(e) {
    console.error("Lỗi khi gọi GitHub API:", e);
  }

  await loadNews();
  if(btn) btn.innerHTML = '<i class="ph-bold ph-arrows-clockwise"></i> Làm mới';
}

function toggleSave(id, e) {
  e.preventDefault();
  e.stopPropagation();
  const idx = savedArticles.indexOf(id);
  const isNowSaved = idx === -1;
  if (idx > -1) {
    savedArticles.splice(idx, 1);
  } else {
    savedArticles.push(id);
  }
  localStorage.setItem('saved_news', JSON.stringify(savedArticles));
  
  // Update button UI dynamically
  const btn = e.currentTarget;
  if (btn) {
    btn.style.color = isNowSaved ? 'var(--accent-primary)' : 'var(--text-muted)';
    btn.innerHTML = isNowSaved ? ICON_SAVE_FILLED : ICON_SAVE_OUTLINE;
  }
  
  // If we're on the saved tab and we just unsaved it, hide the card smoothly
  if (currentFilter === 'saved' && !isNowSaved) {
    const card = btn.closest('.news-card');
    if (card) {
      card.style.transition = 'opacity 0.3s, transform 0.3s';
      card.style.opacity = '0';
      card.style.transform = 'scale(0.9)';
      setTimeout(() => {
        card.remove();
        // Show empty state if no saved articles left
        if (feedContainer.querySelectorAll('.news-card').length === 0) {
          feedContainer.innerHTML = `
            <div style="grid-column: 1 / -1; text-align:center; padding: 60px 20px; color:var(--text-muted); display:flex; flex-direction:column; align-items:center; justify-content:center;">
              <p style="font-size: 16px; margin-bottom: 16px;">Không tìm thấy bài viết nào phù hợp.</p>
              <i class="ph-duotone ph-ghost" style="font-size: 64px; opacity: 0.5;"></i>
            </div>
          `;
        }
      }, 300);
    }
  }
}

window.toggleSave = toggleSave;

function renderHotBanner() {
  const topTrending = trendingItems.find(t => t.is_hot);
  if (!topTrending) {
    hotBannerContainer.style.display = 'none';
    return;
  }
  
  hotBannerContainer.style.display = 'block';
  hotBannerContainer.innerHTML = `
    <a href="article.html?id=${encodeURIComponent(topTrending.id)}" class="news-card sway-hover morph-up" style="background: linear-gradient(135deg, rgba(239, 68, 68, 0.15), rgba(245, 158, 11, 0.1)); border: 1px solid rgba(239, 68, 68, 0.3); box-shadow: 0 10px 30px -10px rgba(239, 68, 68, 0.2);">
      <div class="card-content" style="padding: 24px;">
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:12px;">
          <span class="tag tag-hot" style="font-size: 14px; padding: 4px 10px;"><span class="pulse-dot"></span> ĐANG NÓNG</span>
          <span style="font-size: 13px; color: var(--text-secondary); font-weight: 600;">Được ${topTrending.sources.length} nguồn đồng loạt đưa tin</span>
        </div>
        <h3 style="font-size: 22px; line-height: 1.4; margin-bottom: 12px; color: var(--text-primary); font-weight: 800;">${topTrending.title}</h3>
        <p style="font-size: 15px; color: var(--text-secondary); line-height: 1.6; margin-bottom: 16px;">${topTrending.summary}</p>
        <div style="display: flex; gap: 8px; flex-wrap: wrap;">
          ${topTrending.sources.map(s => `
            <div style="display:flex; align-items:center; gap:6px; background:var(--bg-elevated); padding:4px 8px; border-radius:4px; font-size:12px; color:var(--text-secondary)">
              <img src="${s.favicon}" style="width:14px; height:14px; border-radius:2px" onerror="this.style.display='none'">
              ${s.name}
            </div>
          `).join('')}
        </div>
      </div>
    </a>
  `;
}

function renderFeed(searchQuery = '', append = false) {
  if (!append) {
    currentPage = 1;
  }
  let filtered = allItems;
  
  if (currentFilter === 'english') {
    filtered = filtered.filter(i => i.is_english_learning);
  } else {
    // Hide english learning articles from other tabs except saved and when a specific source is selected
    if (currentFilter !== 'saved' && !currentSourceFilter) {
      filtered = filtered.filter(i => !i.is_english_learning);
    }
    
    if (currentFilter === 'vn') {
      filtered = filtered.filter(i => i.region === 'vn');
    } else if (currentFilter === 'intl') {
      filtered = filtered.filter(i => i.region === 'intl' || i.region === 'science');
    } else if (currentFilter === 'science') {
      filtered = filtered.filter(i => i.region === 'science');
    } else if (currentFilter === 'saved') {
      filtered = filtered.filter(i => savedArticles.includes(i.id));
    }
  }
  
  if (currentSourceFilter) {
    filtered = filtered.filter(i => i.source === currentSourceFilter);
    filterBanner.style.display = 'flex';
    filterSourceName.textContent = currentSourceFilter;
  } else {
    filterBanner.style.display = 'none';
  }

  if (searchQuery.trim()) {
    const q = searchQuery.toLowerCase();
    filtered = filtered.filter(i => i.title.toLowerCase().includes(q) || (i.summary && i.summary.toLowerCase().includes(q)));
  }

  if (filtered.length === 0) {
    feedContainer.innerHTML = `
      <div style="grid-column: 1 / -1; text-align:center; padding: 60px 20px; color:var(--text-muted); display:flex; flex-direction:column; align-items:center; justify-content:center;">
        <p style="font-size: 16px; margin-bottom: 16px;">Không tìm thấy bài viết nào phù hợp.</p>
        <i class="ph-duotone ph-ghost" style="font-size: 64px; opacity: 0.5;"></i>
      </div>
    `;
    return;
  }
  const itemsToShow = filtered.slice(0, currentPage * ITEMS_PER_PAGE);
  const colCount = window.innerWidth > 768 ? 3 : (window.innerWidth > 600 ? 2 : 1);
  const cols = Array.from({length: colCount}, () => []);
  const colHeights = Array(colCount).fill(0);
  
  itemsToShow.forEach((item, idx) => {
    // Ước tính chiều cao card để cân bằng các cột
    let h = 150; // Base height (padding, meta, footer)
    if (item.thumbnail) h += 180; // Hình ảnh (fixed height)
    h += item.title.length > 60 ? 80 : (item.title.length > 30 ? 50 : 25);
    if (!item.title_only && item.summary) {
      h += item.summary.length > 100 ? 70 : (item.summary.length > 50 ? 45 : 25);
    }
    
    // Bắt buộc 3 hàng ngang đầu tiên (9 tin) chia đều các cột
    let targetIdx = 0;
    if (idx < colCount * 3) {
      targetIdx = idx % colCount;
    } else {
      let minIdx = 0;
      for (let i = 1; i < colCount; i++) {
        if (colHeights[i] < colHeights[minIdx]) {
          minIdx = i;
        }
      }
      targetIdx = minIdx;
    }
    
    cols[targetIdx].push(item);
    colHeights[targetIdx] += h;
  });
  
  let html = cols.map(colItems => {
    return `<div style="display: flex; flex-direction: column; min-width: 0;">` + colItems.map((item, idx) => {
      const isSaved = savedArticles.includes(item.id);
      let domain = '';
      try { domain = new URL(item.link).hostname; } catch(e){}
      
      let sourceTypeLabel = 'BÁO';
      let typeClass = '';
      if (item.type === 'youtube' || domain.includes('youtube.com') || domain.includes('youtu.be')) { sourceTypeLabel = 'VIDEO'; typeClass = 'tag-yt'; }
      else if (['facebook.com','twitter.com','x.com','reddit.com','t.me','tiktok.com'].some(d => domain.includes(d))) { sourceTypeLabel = 'MXH'; typeClass = 'tag-intl'; }
      else if (item.type === 'html' || item.type === 'auto') { sourceTypeLabel = 'WEB'; typeClass = 'tag-intl'; }
      
      const favicon = item.custom_icon ? item.custom_icon : (domain ? `https://www.google.com/s2/favicons?domain=${domain}&sz=32` : '');
      
      // Calculate delay based on original index to keep animation sequential
      const originalIdx = itemsToShow.indexOf(item);
      const morphClass = originalIdx % 2 === 0 ? 'morph-up' : 'morph-right';
      const delay = (originalIdx % 10) * 0.05;
      
      const isDirectLink = item.title_only || sourceTypeLabel === 'MXH';
      const cardHref = isDirectLink ? item.link : `article.html?id=${encodeURIComponent(item.id)}`;
      const cardTarget = isDirectLink ? 'target="_blank" rel="noopener"' : '';
      
      let cardStyle = `animation-delay: ${delay}s;`;
      if (item.color) {
        const intensity = item.glow_intensity !== undefined ? parseFloat(item.glow_intensity) : 0.5;
        const fill = !!item.glow_fill;
        const mixPercent = Math.round(intensity * 20); // 0% to 20%
        
        if (fill) {
          cardStyle += ` background: linear-gradient(135deg, ${hexToRgba(item.color, 0.12)}, var(--bg-card));`;
        }
        cardStyle += ` border: 1px solid ${hexToRgba(item.color, 0.35)};`;
        cardStyle += ` box-shadow: 0 4px 15px rgba(0, 0, 0, 0.4), 0 0 18px ${hexToRgba(item.color, 0.25)}; --hover-glow-color: ${item.color};`;
      }
  
      let displaySummary = (!item.title_only && item.summary) ? item.summary : '';
      let mainSevColor = 'var(--accent-red)';
      let score = null;
      
      // Định dạng riêng cho thẻ bảo mật (CVE & CISA)
      if ((item.link.includes('cvefeed.io') || item.title.match(/CVE-/i)) && (displaySummary || item.original_summary)) {
          let level = null;
          const textToParse = item.original_summary || displaySummary;
          const sevMatch = textToParse.match(/(?:Severity|Mức độ|Nghiêm trọng)[^\d]*([\d.]+)\s*(?:\||-)?\s*([A-Za-z]+)?/i) || textToParse.match(/CVSS[^\d]+([\d.]+)/i);
          if (sevMatch) {
              score = parseFloat(sevMatch[1]);
              level = sevMatch[2] ? sevMatch[2].toUpperCase() : '';
          }
          
          let descText = (displaySummary || '').replace(/<[^>]+>/g, ' ');
          const descMatch = descText.match(/(?:Description|Nội dung|Summary)\s*:\s*([\s\S]+)/i);
          if (descMatch) descText = descMatch[1];
          
          let desc = descText
                                 .replace(/CVE ID\s*:\s*CVE-[\d-]+/ig, '')
                                 .replace(/Published\s*:[^|]+\|\s*[^A-Z]+/ig, '')
                                 .replace(/Severity:\s*[\d.]+\s*\|\s*[A-Z]+/ig, '')
                                 .replace(/(?:Mức độ|Nghiêm trọng)[^\d]*[\d.]+\s*(?:\||-)?\s*[A-Za-z]*/ig, '')
                                 .replace(/Visit the link for more details.*/ig, '')
                                 .replace(/^(BÁO CÁO LỖ HỔNG BẢO MẬT|BÁO CÁO BẢO MẬT|SECURITY ADVISORY|VULNERABILITY REPORT|CẢNH BÁO:?)\s*/gi, '')
                                 .trim();
          
          let badgeHtml = '';
          if (score !== null && !isNaN(score) && score > 0) {
              let sevColor = '#10b981';
              let textColor = '#34d399';
              if (score >= 9.0) { sevColor = '#f43f5e'; textColor = '#f87171'; }
              else if (score >= 7.0) { sevColor = '#ff6600'; textColor = '#fb923c'; }
              else if (score >= 4.0) { sevColor = '#f59e0b'; textColor = '#fbbf24'; }
              mainSevColor = sevColor;
              
              badgeHtml = `<div style="display:inline-flex; align-items:center; gap:6px; background:${hexToRgba(sevColor, 0.15)}; color:${textColor}; padding:4px 10px; border-radius:6px; border: 1px solid ${hexToRgba(sevColor, 0.35)}; font-weight:800; font-size:13px; margin-bottom:10px;"><i class="ph-fill ph-shield-warning" style="font-size:16px;"></i> CVSS ${score}${level && level !== 'NA' ? ' - ' + level : ''}</div>`;
          } else {
              let sevColor = '#3b82f6';
              mainSevColor = sevColor;
              badgeHtml = `<div style="display:inline-flex; align-items:center; gap:6px; background:rgba(59, 130, 246, 0.15); color:#60a5fa; padding:4px 10px; border-radius:6px; border: 1px solid rgba(59, 130, 246, 0.35); font-weight:800; font-size:13px; margin-bottom:10px;"><i class="ph-fill ph-shield-warning" style="font-size:16px;"></i> BÁO CÁO CVE</div>`;
          }
          
          if (badgeHtml) {
              displaySummary = `<div style="background:rgba(0,0,0,0.25); border: 1px solid ${hexToRgba(mainSevColor, 0.3)}; border-radius:8px; padding:12px; margin-top:12px; margin-bottom:12px;">${badgeHtml}<div style="-webkit-line-clamp: 4; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; font-size:14px; color:var(--text-secondary); line-height:1.6; font-family:monospace;">${desc}</div></div>`;
          } else {
              displaySummary = desc;
          }
      } else if (item.link.includes('cisa.gov') && displaySummary) {
          score = null;
          const scoreMatch = displaySummary.match(/(?:v[234]\s+|CVSS[^\d]+)([\d.]+)/i);
          if (scoreMatch) {
              score = parseFloat(scoreMatch[1]);
          }
          
          let descText = displaySummary.replace(/<[^>]+>/g, ' ');
          let desc = descText
                                 .replace(/View CSAF/ig, '')
                                 .replace(/Summary/ig, '')
                                 .replace(/CVSS Vendor Equipment Vulnerabilities.*?v[234]\s+[\d.]+/ig, '')
                                 .replace(/^(BÁO CÁO LỖ HỔNG BẢO MẬT|BÁO CÁO BẢO MẬT|SECURITY ADVISORY|VULNERABILITY REPORT|CẢNH BÁO:?)\s*/gi, '')
                                 .trim();
          
          let badgeHtml = '';
          if (score !== null && !isNaN(score) && score > 0) {
              let sevColor = '#10b981';
              let textColor = '#34d399';
              if (score >= 9.0) { sevColor = '#f43f5e'; textColor = '#f87171'; }
              else if (score >= 7.0) { sevColor = '#ff6600'; textColor = '#fb923c'; }
              else if (score >= 4.0) { sevColor = '#f59e0b'; textColor = '#fbbf24'; }
              mainSevColor = sevColor;
              
              badgeHtml = `<div style="display:inline-flex; align-items:center; gap:6px; background:${hexToRgba(sevColor, 0.15)}; color:${textColor}; padding:4px 10px; border-radius:6px; border: 1px solid ${hexToRgba(sevColor, 0.35)}; font-weight:800; font-size:13px; margin-bottom:10px;"><i class="ph-fill ph-shield-check" style="font-size:16px;"></i> CISA CVSS ${score}</div>`;
          } else {
              let sevColor = '#f59e0b';
              mainSevColor = sevColor;
              badgeHtml = `<div style="display:inline-flex; align-items:center; gap:6px; background:rgba(245,158,11,0.15); color:#fbbf24; padding:4px 10px; border-radius:6px; border: 1px solid rgba(245,158,11,0.35); font-weight:800; font-size:13px; margin-bottom:10px;"><i class="ph-fill ph-warning-circle" style="font-size:16px;"></i> CISA ALERT</div>`;
          }
          
          if (badgeHtml) {
              displaySummary = `<div style="background:rgba(0,0,0,0.25); border: 1px solid ${hexToRgba(mainSevColor, 0.3)}; border-radius:8px; padding:12px; margin-top:12px; margin-bottom:12px;">${badgeHtml}<div style="-webkit-line-clamp: 4; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; font-size:14px; color:var(--text-secondary); line-height:1.6; font-family:monospace;">${desc}</div></div>`;
          } else {
              displaySummary = desc;
          }
      }
  
          let displayTitle = item.title.replace(/</g, "&lt;").replace(/>/g, "&gt;");
          const cveTitleMatch = displayTitle.match(/^(CVE-\d{4}-\d+)\s*[-:]\s*(.*)/i);
          if (cveTitleMatch) {
              displayTitle = `<span style="color:#ef4444; font-family:monospace; font-weight:800; background:rgba(239,68,68,0.15); border:1px solid rgba(239,68,68,0.3); padding:1px 6px; border-radius:4px; margin-right:6px; font-size:0.9em;">${cveTitleMatch[1].toUpperCase()}</span>${cveTitleMatch[2]}`;
          }
          
          // Tự động quét và tạo các tag bảo mật (CVE, CVSS, CWSS)
          let extraTagsHtml = '';
          const allTags = new Set();

          if (score !== null && !isNaN(score) && score > 0) {
              allTags.add(`<i class="ph-bold ph-shield-warning"></i> CVSS ${score}`);
          }

          const securityRegex = /(CVE-\d{4}-\d+)/ig;
          const fullTextForTags = item.title + ' ' + (item.original_summary || '') + ' ' + (item.summary || '');
          let mTag;
          while ((mTag = securityRegex.exec(fullTextForTags)) !== null) {
              allTags.add(`<i class="ph-bold ph-bug"></i> ${mTag[1].toUpperCase()}`);
          }
          
          const cwssRegex = /CWSS:?\s*(\d+(\.\d+)?)/ig;
          while ((mTag = cwssRegex.exec(fullTextForTags)) !== null) {
              allTags.add(`<i class="ph-bold ph-shield-warning"></i> CWSS ${mTag[1]}`);
          }
          
          allTags.forEach(tagContent => {
              extraTagsHtml += `<span class="tag" style="background:${mainSevColor}; color:#fff; font-weight:bold; padding:2px 6px; box-shadow: 0 2px 8px ${hexToRgba(mainSevColor, 0.3)};">${tagContent}</span>`;
          });
          
          const isVideo = sourceTypeLabel === 'VIDEO' || item.type === 'youtube';
          const textOnlyClass = (!item.thumbnail) ? 'card-text-only' : '';
          
          const fallbackImg = "https://images.unsplash.com/photo-1518770660439-4636190af475?w=800&auto=format&fit=crop&q=80";
          let mediaHtml = '';
          if (item.thumbnail) {
            if (isVideo) {
              mediaHtml = `<div class="card-media-wrapper video-media"><img src="${item.thumbnail}" class="card-image" loading="lazy" onerror="this.src='${fallbackImg}'"><span class="video-play-badge"><i class="ph-fill ph-play"></i> Watch Video</span></div>`;
            } else {
              mediaHtml = `<div class="card-media-wrapper article-media"><img src="${item.thumbnail}" class="card-image" loading="lazy" onerror="this.src='${fallbackImg}'"></div>`;
            }
          }

          const onClickSave = `onclick="savePageState()"`;
          const modelBadgeMap = {
            "TextRank": "🏋️‍♂️ FC TextRank",
            "LSA": "🔬 Real LSA",
            "Newspaper3k": "📰 Newspaper3k Utd",
            "LexRank": "📐 LexRank City",
            "Luhn": "📊 Luhn Hotspur",
            "SumBasic": "🎲 SumBasic Munich",
            "PyTextRank": "🧠 PyTextRank PSG",
            "KLSum": "⚖️ KLSum Athletic",
            "Reduction": "✂️ Reduction Rovers"
          };
          const algoDisplayName = item.has_ai_summary ? '✨ Gemini 2.0 AI' : (modelBadgeMap[item.heuristic_algo] || item.heuristic_algo || '🏋️‍♂️ FC TextRank');

          return `
      <a href="${cardHref}" ${cardTarget} ${onClickSave} class="news-card sway-hover ${morphClass} ${textOnlyClass}" style="${cardStyle}">
        ${mediaHtml}
        <div class="card-content">
          <div class="card-meta">
            <div class="card-source">
              ${favicon ? `<img src="${favicon}" alt="logo" onerror="this.style.display='none'">` : ''}
              <span>${item.source}</span>
            </div>
            ${!isVideo ? `<span>${timeAgo(item.published_ts * 1000)}</span>` : ''}
          </div>
          <h3 class="card-title">${displayTitle}</h3>
          ${displaySummary ? `<div class="card-summary" ${displaySummary.includes('CVSS') || displaySummary.includes('CISA ALERT') ? 'style="overflow:visible; display:block;"' : ''}>${displaySummary}</div>` : (item.title_only ? '<div class="card-summary" style="font-style:italic; color:var(--text-muted); font-size:13px;"><i class="ph-bold ph-link"></i> Mở trực tiếp trang web</div>' : '')}
          ${displaySummary && !item.title_only ? `
              <div style="margin-top: 10px; margin-bottom: 10px; font-size: 11px; color: var(--text-muted); display: flex; align-items: center; justify-content: space-between; border-top: 1px solid rgba(255,255,255,0.05); padding-top: 10px;">
                <span>Mô hình: <strong style="color:var(--accent-primary); font-weight:600;">${algoDisplayName}</strong></span>
                <div style="display:flex; gap:8px;" id="rating-group-home-${item.id}">
                  ${localStorage.getItem('heuristics_voted_' + item.id) ? `<span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Đã đóng góp</span>` : `
                  <button onclick="rateHeuristic('${item.heuristic_algo || 'TextRank'}', 'up', event, '${item.id}')" style="cursor:pointer; background:rgba(16,185,129,0.1); color:var(--accent-emerald); border:1px solid rgba(16,185,129,0.2); border-radius:4px; padding:3px 8px; font-size:11px;" title="Tốt (+10 Coins)">👍 Tốt</button>
                  <button onclick="rateHeuristic('${item.heuristic_algo || 'TextRank'}', 'down', event, '${item.id}')" style="cursor:pointer; background:rgba(239,68,68,0.1); color:var(--accent-rose); border:1px solid rgba(239,68,68,0.2); border-radius:4px; padding:3px 8px; font-size:11px;" title="Góp ý (+10 Coins)">👎 Góp ý</button>
                  `}
                </div>
              </div>` : ''}
          <div class="card-footer">
            <div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
              <span class="tag ${item.region === 'vn' ? 'tag-vn' : (item.region === 'science' ? 'tag-science' : 'tag-intl')}">${item.region === 'vn' ? 'VN' : (item.region === 'science' ? 'KHOA HỌC' : 'INTL')}</span>
              <span class="tag ${typeClass}" style="${item.color ? `background: ${item.color}; color: #fff; box-shadow: 0 2px 10px ${hexToRgba(item.color, 0.4)};` : 'background:var(--bg-elevated); color:var(--text-muted);'}">${sourceTypeLabel}</span>
              ${extraTagsHtml}
              ${item.has_ai_summary ? `<span class="ai-badge">✨ AI</span>` : ''}
            </div>
            <button onclick="toggleSave('${item.id}', event)" style="background:none; border:none; color:${isSaved ? 'var(--accent-primary)' : 'var(--text-muted)'}; cursor:pointer;" title="Lưu tin">
              ${isSaved ? ICON_SAVE_FILLED : ICON_SAVE_OUTLINE}
            </button>
          </div>
        </div>
      </a>
    `}).join('') + `</div>`;
  }).join('');

  // Always fully re-render to support Masonry column wrappers cleanly
  feedContainer.innerHTML = html;
  
  // Save current state to sessionStorage for back-navigation restore
  function savePageState() {
    sessionStorage.setItem('feed_scroll', window.scrollY.toString());
    sessionStorage.setItem('feed_filter', currentFilter);
    sessionStorage.setItem('feed_source_filter', currentSourceFilter || '');
    sessionStorage.setItem('feed_page', currentPage.toString());
    sessionStorage.setItem('feed_search', document.getElementById('search-box')?.value || '');
  }
  window.savePageState = savePageState;

  // Push history state for back-navigation
  if (!append) {
    history.replaceState(
      { feed: {
          filter: currentFilter,
          sourceFilter: currentSourceFilter,
          page: currentPage,
          scroll: window.scrollY,
          search: document.getElementById('search-box')?.value || ''
      }},
      '',
      window.location.href
    );
  }
  
  const loadMoreContainer = document.getElementById('load-more-container');
  if (currentPage * ITEMS_PER_PAGE < filtered.length) {
    loadMoreContainer.innerHTML = `
      <button id="btn-load-more" class="btn btn-outline" style="border-radius: 99px; padding: 12px 32px; font-weight: 600;">
        <i class="ph-bold ph-arrow-down"></i> Tải thêm tin bài
      </button>
    `;
  } else {
    loadMoreContainer.innerHTML = '';
  }

  const btnLoadMore = document.getElementById('btn-load-more');
  if (btnLoadMore) {
    btnLoadMore.addEventListener('click', () => {
      currentPage++;
      renderFeed(searchQuery, true);
    });
  }
}

function renderTrending() {
  if (trendingItems.length === 0) {
    trendingContainer.innerHTML = '<p style="color:var(--text-muted); font-size:13px">Chưa có chủ đề nổi bật.</p>';
    return;
  }

  const isMobile = window.innerWidth <= 1024;
  let html = '';
  
  if (isMobile) {
    // 1. Render Hero Card cho tin nóng số #1 trên điện thoại
    const heroTopic = trendingItems[0];
    if (heroTopic) {
      const favIconsHtml = heroTopic.sources.map(s => `
        <div style="display:flex; align-items:center; gap:6px; background:rgba(255,255,255,0.06); padding:4px 8px; border-radius:6px; font-size:11px; color:var(--text-secondary)">
          <img src="${s.favicon}" style="width:12px; height:12px; border-radius:2px" onerror="this.style.display='none'">
          ${s.name}
        </div>
      `).join('');

      html += `
        <div class="sway-hover morph-up" style="background: linear-gradient(135deg, rgba(239, 68, 68, 0.15), rgba(245, 158, 11, 0.1)); border: 1px solid rgba(239, 68, 68, 0.35); box-shadow: 0 10px 30px -10px rgba(239, 68, 68, 0.25); border-radius: var(--radius-lg); padding: 20px; margin-bottom: 24px; animation-delay: 0s;">
          <div style="display:flex; align-items:center; gap:8px; margin-bottom:12px;">
            <span class="tag tag-hot" style="font-size: 12px; padding: 4px 10px;"><span class="pulse-dot"></span> ĐANG NÓNG #1</span>
            <span style="font-size: 11px; color: var(--text-secondary); font-weight: 600;">${heroTopic.sources.length} nguồn đồng loạt đưa tin</span>
          </div>
          <a href="article.html?id=${encodeURIComponent(heroTopic.id)}" style="text-decoration:none; display:block;">
            <h3 style="font-size: 18px; line-height: 1.4; margin-bottom: 10px; color: var(--text-primary); font-weight: 800; font-family: var(--font-tech);">${heroTopic.title}</h3>
          </a>
          <p style="font-size: 14px; color: var(--text-secondary); line-height: 1.6; margin-bottom: 16px; font-family: var(--font-sans);">${heroTopic.summary || ''}</p>
          <div style="display: flex; gap: 8px; flex-wrap: wrap;">
            ${favIconsHtml}
          </div>
        </div>
        <div style="font-size: 11px; font-weight: 700; color: var(--text-muted); margin: 24px 0 16px 0; letter-spacing: 1px; font-family: var(--font-tech); border-bottom: 1px solid var(--border-strong); padding-bottom: 8px;">CÁC CHỦ ĐỀ NÓNG KHÁC</div>
      `;
    }
  }

  // Các bài tin tiếp theo (2 đến 6)
  const displayItems = trendingItems.slice(1, 6);
  
  if (displayItems.length === 0 && !isMobile) {
    trendingContainer.innerHTML = '<p style="color:var(--text-muted); font-size:13px">Chưa có chủ đề nổi bật khác.</p>';
    return;
  }
  
  html += displayItems.map((topic, idx) => {
    if (isMobile) {
      // Bản hiển thị thẻ glassmorphism sang trọng trên điện thoại
      const favIconsRow = topic.sources.slice(0, 4).map(s => `
        <img src="${s.favicon}" style="width:16px; height:16px; border-radius:4px" title="${s.name}" onerror="this.style.display='none'">
      `).join('');
      const plusCount = topic.sources.length > 4 ? `<span style="font-size:11px; color:var(--text-muted); margin-left:4px">+${topic.sources.length - 4}</span>` : '';
      const namesList = topic.sources.map(s => s.name).slice(0, 2).join(', ') + (topic.sources.length > 2 ? '...' : '');

      return `
        <div class="sway-hover morph-up" style="background: rgba(21, 31, 50, 0.45); border: 1px solid rgba(59, 130, 246, 0.15); box-shadow: 0 4px 20px -2px rgba(0, 0, 0, 0.4); border-radius: var(--radius-lg); padding: 16px; animation-delay: ${(idx + 1) * 0.08}s; margin-bottom: 16px; backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);">
          <div style="font-size:11px; color:var(--text-muted); margin-bottom:10px; display:flex; align-items:center; gap:8px">
            <span class="tag tag-hot" style="font-size:10px; padding: 2px 6px;"><span class="pulse-dot"></span> HOT #${idx + 2}</span>
            <span>${topic.sources.length} nguồn đưa tin</span>
          </div>
          <a href="article.html?id=${encodeURIComponent(topic.id)}" style="font-size:16px; font-weight:700; color:var(--text-primary); line-height:1.4; display:block; margin-bottom:10px; text-decoration:none; font-family: var(--font-tech);">
            ${topic.title}
          </a>
          <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
            <div style="display:flex; gap:4px; align-items:center;">
              ${favIconsRow}
              ${plusCount}
            </div>
            <span style="font-size:11px; color:var(--text-muted); font-style:italic;">(${namesList})</span>
          </div>
        </div>
      `;
    } else {
      // Bản hiển thị sidebar nhỏ gọn truyền thống trên desktop
      return `
        <div class="sway-hover morph-left" style="animation-delay: ${idx * 0.1}s; padding-bottom: 16px; border-bottom: 1px solid var(--border-strong); ${idx === displayItems.length - 1 ? 'border:none; padding:0' : ''}">
          <div style="font-size:12px; color:var(--text-muted); margin-bottom:4px; display:flex; align-items:center; gap:6px">
            <span class="tag tag-hot"><span class="pulse-dot"></span> HOT</span>
            <span>${topic.sources.length} nguồn đưa tin</span>
          </div>
          <a href="article.html?id=${encodeURIComponent(topic.id)}" style="font-size:15px; font-weight:700; color:var(--text-primary); line-height:1.4; display:block; margin-bottom:6px">
            ${topic.title}
          </a>
          <div style="display:flex; gap:6px">
            ${topic.sources.slice(0,3).map(s => `<img src="${s.favicon}" style="width:16px; height:16px; border-radius:4px">`).join('')}
            ${topic.sources.length > 3 ? `<span style="font-size:11px; color:var(--text-muted)">+${topic.sources.length - 3}</span>` : ''}
          </div>
        </div>
      `;
    }
  }).join('');
  
  trendingContainer.innerHTML = html;
}

function renderSidebarSources(sourcesObj) {
  let html = '';
  const groups = { 'BÁO': [], 'MXH': [], 'VIDEO': [] };
  
  for (const [name, type] of Object.entries(sourcesObj)) {
    if (groups[type]) groups[type].push(name);
    else groups['BÁO'].push(name);
  }
  
  for (const [type, names] of Object.entries(groups)) {
    if (names.length === 0) continue;
    let typeColor = type === 'VIDEO' ? 'var(--accent-rose)' : (type === 'MXH' ? '#3b82f6' : 'var(--accent-emerald)');
    html += `<div style="font-size: 11px; font-weight: 700; color: var(--text-muted); margin: 16px 0 8px 0; letter-spacing: 1px;">NGUỒN ${type}</div>`;
    
    html += names.sort().map(s => `
      <div class="source-item" onclick="filterBySource('${s}')" style="cursor:pointer; display:flex; align-items:center; gap:12px; padding:8px 12px; border-radius:var(--radius-md); transition:var(--transition); margin-bottom: 2px;">
        <div style="width:8px; height:8px; border-radius:50%; background:${typeColor}"></div>
        <span class="source-item-name" style="font-size: 14px;">${s}</span>
      </div>
    `).join('');
  }
  
  sidebarSources.innerHTML = html;
}

window.filterBySource = function(sourceName) {
  currentSourceFilter = sourceName;
  document.querySelectorAll('.filter-tab').forEach(t => t.classList.remove('active'));
  document.querySelector('[data-filter="all"]').classList.add('active');
  
  const navHome = document.getElementById('nav-home');
  const navSaved = document.getElementById('nav-saved');
  if (navHome) navHome.classList.add('active');
  if (navSaved) navSaved.classList.remove('active');

  currentFilter = 'all';
  renderFeed();
  window.scrollTo({top: 0, behavior: 'smooth'});
  
  // Tự động đóng Bottom Sheet bộ lọc trên mobile sau khi chọn nguồn
  if (window.innerWidth <= 1024) {
    const leftSidebar = document.getElementById('sidebar-left');
    const overlay = document.getElementById('sidebar-overlay');
    if (leftSidebar) leftSidebar.classList.remove('active');
    if (overlay) overlay.classList.remove('active');
  }
};

document.getElementById('btn-clear-filter').addEventListener('click', () => {
  currentSourceFilter = null;
  renderFeed();
});

// Utilities
function timeAgo(ms) {
  const diff = Math.abs((Date.now() - ms) / 1000);
  if (diff < 3600) return Math.floor(diff/60) + ' phút trước';
  if (diff < 86400) return Math.floor(diff/3600) + ' giờ trước';
  return Math.floor(diff/86400) + ' ngày trước';
}

window.setMobileFilter = function(filterName) {
  document.querySelectorAll('.filter-tab').forEach(t => t.classList.remove('active'));
  const targetTab = document.querySelector(`[data-filter="${filterName}"]`);
  if (targetTab) targetTab.classList.add('active');
  
  const navHome = document.getElementById('nav-home');
  const navSaved = document.getElementById('nav-saved');
  if (navHome) navHome.classList.toggle('active', filterName !== 'saved');
  if (navSaved) navSaved.classList.toggle('active', filterName === 'saved');

  currentFilter = filterName;
  currentSourceFilter = null; 
  renderFeed(document.getElementById('search-box') ? document.getElementById('search-box').value : '');
  window.scrollTo({top: 0, behavior: 'smooth'});
}

window.switchTab = function(tab) {
  const hotCol = document.getElementById('sidebar-hot');
  
  // Update Nav visual active state
  ['home', 'hot', 'saved'].forEach(t => {
     const nav = document.getElementById('nav-' + t);
     if (nav) nav.classList.toggle('active', t === tab);
  });

  // Defer heavy DOM work to let the button click animation render
  setTimeout(() => {
    if (tab === 'hot') {
      if (window.innerWidth <= 1024) {
        document.body.classList.add('mobile-hot-view-active');
        renderTrending(); // Tái dựng danh sách theo dạng thẻ card di động sang xịn
        window.scrollTo({top: 0, behavior: 'smooth'});
      } else {
        window.scrollTo({top: 0, behavior: 'smooth'});
      }
    } else {
      document.body.classList.remove('mobile-hot-view-active');
      if (tab === 'saved') {
        window.setMobileFilter('saved');
      } else {
        window.setMobileFilter('all');
      }
    }
  }, 10);
}

// Event Listeners
document.querySelectorAll('.filter-tab').forEach(tab => {
  tab.addEventListener('click', (e) => {
    const targetFilter = e.currentTarget.dataset.filter;
    window.setMobileFilter(targetFilter);
  });
});

document.getElementById('search-box').addEventListener('input', (e) => {
  renderFeed(e.target.value);
});

document.getElementById('btn-refresh').addEventListener('click', () => {
  loadNews();
});

// Github Actions Trigger
document.getElementById('btn-trigger-action').addEventListener('click', async () => {
  const owner = document.getElementById('gh-owner').value.trim();
  const repo = document.getElementById('gh-repo').value.trim();
  let token = document.getElementById('gh-token').value.trim();
  if (token === '********') token = savedCreds.token;
  const statusEl = document.getElementById('gh-status');
  
  if (!owner || !repo || !token) {
    alert("Vui lòng nhập đầy đủ thông tin GitHub PAT."); return;
  }
  
  localStorage.setItem('gh_creds', JSON.stringify({owner, repo, token}));
  
  statusEl.style.display = 'block';
  statusEl.style.color = 'var(--text-secondary)';
  statusEl.innerText = 'Đang gửi lệnh...';
  
  try {
    const res = await fetch(`https://api.github.com/repos/${owner}/${repo}/actions/workflows/fetch_daily.yml/dispatches`, {
      method: 'POST',
      headers: {
        'Accept': 'application/vnd.github.v3+json',
        'Authorization': `token ${token}`
      },
      body: JSON.stringify({ ref: 'main' })
    });
    
    if (res.ok || res.status === 204) {
      statusEl.style.color = 'var(--accent-emerald)';
      statusEl.innerText = '✅ Đã ra lệnh! Bot đang quét tin mới trên GitHub. Vui lòng đợi 1-2 phút rồi F5 tải lại trang.';
    } else {
      const data = await res.json();
      throw new Error(data.message || res.statusText);
    }
  } catch(e) {
    statusEl.style.color = 'var(--accent-rose)';
    statusEl.innerText = '❌ Lỗi: ' + e.message;
  }
});

// Init
const savedCreds = JSON.parse(localStorage.getItem('gh_creds') || '{}');
if(savedCreds.owner) document.getElementById('gh-owner').value = savedCreds.owner;
if(savedCreds.repo) document.getElementById('gh-repo').value = savedCreds.repo;
if(savedCreds.token) document.getElementById('gh-token').value = '********';

// Handle browser back/forward navigation
window.addEventListener('popstate', (e) => {
  if (e.state && e.state.feed) {
    const { filter, sourceFilter, page, scroll, search } = e.state.feed;
    currentFilter = filter || 'all';
    currentSourceFilter = sourceFilter || null;
    currentPage = page || 1;
    renderFeed(search || '');
    restoreVoteStates();
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        window.scrollTo(0, scroll || 0);
      });
    });
  }
});

window.addEventListener('scroll', () => {
  const state = history.state;
  if (state && state.feed) {
    state.feed.scroll = window.scrollY;
    history.replaceState(state, '', window.location.href);
  }
}, { passive: true });

// Tự động đồng bộ trạng thái vote từ article.html khi quay trở lại trang bằng thao tác back (trên điện thoại hoặc nút back của chuột)
window.addEventListener('pageshow', () => {
  if (typeof restoreVoteStates === 'function') {
    restoreVoteStates();
  }
});

document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible') {
    if (typeof restoreVoteStates === 'function') {
      restoreVoteStates();
    }
  }
});

// Sự kiện popstate đặc trị cho thao tác Back/Forward của trình duyệt/chuột
window.addEventListener('popstate', () => {
  if (typeof restoreVoteStates === 'function') {
    restoreVoteStates();
  }
});

loadNews().then(() => {
  if (new URLSearchParams(window.location.search).get('hot') === '1') {
    setTimeout(() => window.switchTab('hot'), 300);
    window.history.replaceState({}, document.title, window.location.pathname);
  }
});

// Responsive resize listener
let lastColCount = window.innerWidth > 768 ? 3 : (window.innerWidth > 600 ? 2 : 1);
let resizeTimer;
window.addEventListener('resize', () => {
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(() => {
    const newColCount = window.innerWidth > 768 ? 3 : (window.innerWidth > 600 ? 2 : 1);
    if (newColCount !== lastColCount) {
      lastColCount = newColCount;
      const searchBox = document.getElementById('search-box');
      renderFeed(searchBox ? searchBox.value : '');
    }
  }, 150);
});


function restoreVoteStates() {
  // Update all vote button groups based on localStorage without full re-render
  document.querySelectorAll('[id^="rating-group-home-"]').forEach(group => {
    const articleId = group.id.replace('rating-group-home-', '');
    const voted = localStorage.getItem('heuristics_voted_' + articleId);
    if (voted) {
      group.innerHTML = `<span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Đã đóng góp</span>`;
    }
  });
  // Restore save button states
  document.querySelectorAll('.news-card').forEach(card => {
    const href = card.getAttribute('href') || '';
    const idMatch = href.match(/id=([^&]+)/);
    if (idMatch) {
      const id = decodeURIComponent(idMatch[1]);
      const saveBtn = card.querySelector('button[title="Lưu tin"]');
      if (saveBtn && savedArticles.includes(id)) {
        saveBtn.style.color = 'var(--accent-primary)';
        saveBtn.innerHTML = ICON_SAVE_FILLED;
      }
    }
  });
}
window.restoreVoteStates = restoreVoteStates;

window.rateHeuristic = async function rateHeuristic(algo, rating, event, articleId) {
  event.stopPropagation();
  event.preventDefault();
  
  const btn = event.currentTarget;
  let reason = null;
  if (rating === 'down') {
    reason = await window.promptFeedbackReason(algo);
    if (!reason) return;
  }
  
  btn.innerHTML = '<i class="ph-bold ph-spinner ph-spin"></i>';
  btn.style.opacity = 0.5;
  btn.style.pointerEvents = "none";
  
  const group = document.getElementById(`rating-group-home-${articleId}`);
  if (group) group.querySelectorAll('button').forEach(b => b.style.pointerEvents = "none");
  
  // Lưu vote vào localStorage ngay (offline-first)
  localStorage.setItem('heuristics_voted_' + articleId, rating);
  
  // Tích lũy Fan Coins thưởng ngay lập tức
  let currentCoins = parseInt(localStorage.getItem('fan_coins') || '100');
  currentCoins += 10;
  localStorage.setItem('fan_coins', currentCoins);

  const markDone = () => {
    if (group) group.innerHTML = `<span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Đã đóng góp</span>`;
  };
  
  let owner = 'Thuantran520', repo = 'tech-news-daily', token = '';
  try {
    const creds = JSON.parse(localStorage.getItem('gh_creds') || '{}');
    if (creds.token) token = creds.token;
    if (creds.owner) owner = creds.owner;
    if (creds.repo) repo = creds.repo;
  } catch (e) {}
  
  if (!token) {
    // Không có token → lưu queue local để sync sau
    const queue = JSON.parse(localStorage.getItem('vote_queue') || '[]');
    queue.push({ algo, rating, articleId, reason, ts: Date.now() });
    localStorage.setItem('vote_queue', JSON.stringify(queue.slice(-50)));
    markDone();
    showToast("💾 Đã lưu đánh giá cục bộ. Thêm GitHub Token để đồng bộ lên server.");
    return;
  }
  
  try {
    // Đọc feedback hiện tại từ GitHub
    const res = await fetch(
      `https://api.github.com/repos/${owner}/${repo}/contents/data/heuristics_feedback.json`,
      { headers: { 'Authorization': `token ${token}` } }
    );
    
    let feedbackData = {};
    let sha = null;
    if (res.ok) {
      const data = await res.json();
      sha = data.sha;
      try {
        const rawDecoded = new TextDecoder('utf-8').decode(Uint8Array.from(atob(data.content.replace(/\s/g, '')), c => c.charCodeAt(0)));
        feedbackData = safeJsonParse(rawDecoded, {});
      } catch (e) {
        feedbackData = safeJsonParse(decodeURIComponent(escape(window.atob(data.content.replace(/\s/g, '')))), {});
      }
    }
    
    // Cập nhật theo format Thompson Sampling mới (alpha/beta)
    const ALL_ALGOS = ['TextRank', 'LSA', 'LexRank', 'Luhn', 'SumBasic', 'PyTextRank', 'Newspaper3k', 'KLSum', 'Reduction'];
    ALL_ALGOS.forEach(a => {
      if (!feedbackData[a]) feedbackData[a] = { alpha: 1.0, beta: 1.0 };
      // Migrate format cũ (up/down) → mới (alpha/beta)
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
    
    // Commit lên GitHub
    const contentStr = JSON.stringify(feedbackData, null, 2);
    const encodedContent = window.btoa(unescape(encodeURIComponent(contentStr)));
    const putBody = {
      message: `\uD83D\uDDF3️ Feedback: ${algo} ${rating === 'up' ? '👍' : '👎'}${reason ? ' — ' + reason : ''}`,
      content: encodedContent,
      ...(sha && { sha })
    };
    
    const putRes = await fetch(
      `https://api.github.com/repos/${owner}/${repo}/contents/data/heuristics_feedback.json`,
      {
        method: 'PUT',
        headers: { 'Accept': 'application/vnd.github.v3+json', 'Authorization': `token ${token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify(putBody)
      }
    );
    
    if (putRes.ok) {
      markDone();
      showToast(`✅ Phản hồi đã lưu — hệ thống sẽ tự học từ đánh giá này.`);
      
      // Auto-trigger training sau mỗi 5 vote
      const voteCount = parseInt(localStorage.getItem('vote_count_since_train') || '0') + 1;
      localStorage.setItem('vote_count_since_train', voteCount.toString());
      if (voteCount >= 5) {
        localStorage.setItem('vote_count_since_train', '0');
        try {
          await fetch(`https://api.github.com/repos/${owner}/${repo}/actions/workflows/train_weekly.yml/dispatches`, {
            method: 'POST',
            headers: { 'Accept': 'application/vnd.github.v3+json', 'Authorization': `token ${token}`, 'Content-Type': 'application/json' },
            body: JSON.stringify({ ref: 'main', inputs: { mode: 'adapt' } })
          });
          showToast("🧠 Auto-Training kích hoạt! Mô hình đang học từ phản hồi.");
        } catch (_) {}
      }
    } else {
      throw new Error('PUT failed: ' + putRes.status);
    }
    
  } catch (e) {
    console.error('[rateHeuristic]', e);
    const queue = JSON.parse(localStorage.getItem('vote_queue') || '[]');
    queue.push({ algo, rating, articleId, reason, ts: Date.now() });
    localStorage.setItem('vote_queue', JSON.stringify(queue.slice(-50)));
    markDone();
    showToast("⚠️ Lỗi kết nối. Đánh giá đã lưu cục bộ và sẽ đồng bộ sau.");
  }
}

function showToast(message, type = 'success') {
  let toast = document.getElementById('toast-notification');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'toast-notification';
    document.body.appendChild(toast);
  }
  const colors = { success: 'rgba(16, 185, 129, 0.92)', warn: 'rgba(245, 158, 11, 0.92)', error: 'rgba(239, 68, 68, 0.92)' };
  toast.style.cssText = `
    position: fixed; bottom: 80px; left: 50%; transform: translateX(-50%);
    background: ${colors[type] || colors.success}; color: white; padding: 12px 24px;
    border-radius: 99px; box-shadow: 0 8px 24px rgba(0,0,0,0.4);
    font-size: 14px; font-weight: 600; z-index: 10000; max-width: 90vw; text-align: center;
    opacity: 0; transition: opacity 0.3s; pointer-events: none; backdrop-filter: blur(8px);
  `;
  toast.textContent = message;
  toast.style.opacity = 1;
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => { toast.style.opacity = 0; }, 3500);
}
window.showToast = showToast;
