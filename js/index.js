let allItems = [];
let trendingItems = [];
let currentFilter = 'all';

// PWA Service Worker Registration
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./sw.js?v=37').catch(err => {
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

const ICON_SAVE_OUTLINE = `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display:block; flex-shrink:0;"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"></path></svg>`;
const ICON_SAVE_FILLED = `<svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display:block; flex-shrink:0;"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"></path></svg>`;

function getYoutubeId(item) {
  if (!item) return null;
  if (item.video_id) return item.video_id;
  const link = item.link || '';
  const m1 = link.match(/[?&]v=([^&#]+)/);
  if (m1) return m1[1];
  const m2 = link.match(/youtu\.be\/([^?&#]+)/);
  if (m2) return m2[1];
  const m3 = link.match(/youtube\.com\/embed\/([^?&#]+)/);
  if (m3) return m3[1];
  return null;
}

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
    
    if (!data) throw new Error("Không thể tải tin tức từ máy chủ hoặc tệp cục bộ.");

    allItems = data.items || [];
    allItems.sort((a, b) => b.published_ts - a.published_ts);
    const rawTrending = data.trending || [];
    // Lọc chỉ giữ các chủ đề có từ 2 nguồn đưa tin trở lên
    const validTrending = rawTrending.filter(t => {
      const srcCount = (t.sources || []).length;
      const artSrcs = t.articles ? new Set(t.articles.map(a => a.source)).size : 0;
      return srcCount >= 2 || artSrcs >= 2;
    });
    
    // Tự động phân cụm bổ sung nếu danh sách hợp lệ ít hơn 2 cụm
    if (validTrending.length < 2) {
      const topicMap = {};
      allItems.forEach(art => {
        const ents = art.entities || [];
        const domain = (()=>{ try { return new URL(art.link).hostname; } catch(e){ return ''; } })();
        const favicon = art.custom_icon || (domain ? `https://www.google.com/s2/favicons?domain=${domain}&sz=64` : '');
        
        let primaryKey = ents[0] || (art.source || 'Công nghệ');
        if (!topicMap[primaryKey]) {
          topicMap[primaryKey] = {
            id: art.id,
            title: art.title,
            summary: art.core_takeaway || art.summary || '',
            highlights: art.highlights || [],
            published: art.published,
            published_ts: art.published_ts,
            lead_article: art,
            articles: [art],
            sources: [{ name: art.source, link: art.link, favicon }],
            is_hot: false
          };
        } else {
          topicMap[primaryKey].articles.push(art);
          if (!topicMap[primaryKey].sources.some(s => s.name === art.source)) {
            topicMap[primaryKey].sources.push({ name: art.source, link: art.link, favicon });
          }
        }
      });
      
      const dynamicTopics = Object.values(topicMap).filter(t => t.sources.length >= 2 || t.articles.length >= 2);
      dynamicTopics.forEach(t => { t.is_hot = true; });
      validTrending.push(...dynamicTopics);
    }

    // Sắp xếp: Nhiều nguồn đưa tin nhất luôn nằm trên đầu
    validTrending.sort((a, b) => {
      const diffSrc = ((b.sources || []).length) - ((a.sources || []).length);
      if (diffSrc !== 0) return diffSrc;
      const diffArt = ((b.articles || []).length) - ((a.articles || []).length);
      if (diffArt !== 0) return diffArt;
      return b.published_ts - a.published_ts;
    });

    // Giới hạn tối đa 10 card chủ đề nóng nổi bật nhất
    trendingItems = validTrending.slice(0, 10);
    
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
    
    // Assign 'science' region to specific sources for filtering
    const scienceSources = ['ScienceDaily', 'MIT Tech Review', 'Nature', 'Space'];
    allItems.forEach(item => {
      if (scienceSources.some(s => item.source && item.source.includes(s))) {
        item.region = 'science';
      }
    });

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
    let errMsg = `Lỗi: ${e.message}`;
    if (window.location.protocol === 'file:') {
      errMsg = `
        <div style="background: rgba(239, 68, 68, 0.08); border: 1px solid rgba(239, 68, 68, 0.25); border-radius: 16px; padding: 32px 24px; max-width: 620px; margin: 40px auto; text-align: left; box-shadow: 0 10px 30px rgba(0,0,0,0.3);">
          <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 16px;">
            <div style="width: 42px; height: 42px; border-radius: 10px; background: rgba(239, 68, 68, 0.15); display: flex; align-items: center; justify-content: center; color: var(--accent-rose); font-size: 24px;">
              <i class="ph-bold ph-warning-circle"></i>
            </div>
            <div>
              <h3 style="color: var(--accent-rose); font-size: 17px; font-weight: 700; margin: 0;">Đang mở qua giao thức file://</h3>
              <p style="color: var(--text-muted); font-size: 13px; margin: 2px 0 0 0;">Trình duyệt chặn fetch JSON cục bộ vì chính sách bảo mật CORS</p>
            </div>
          </div>
          <div style="background: var(--bg-card); border: 1px solid var(--border-subtle); border-radius: 10px; padding: 16px; margin-bottom: 18px;">
            <p style="color: var(--text-primary); font-size: 13.5px; font-weight: 600; margin: 0 0 8px 0;">👉 Cách khắc phục nhanh:</p>
            <p style="color: var(--text-secondary); font-size: 13px; margin: 0 0 10px 0;">Vui lòng truy cập qua máy chủ cục bộ (Local Server đã được chạy):</p>
            <a href="http://localhost:8080" class="btn btn-primary" style="display: inline-flex; align-items: center; gap: 8px; font-size: 13px; padding: 8px 18px;">
              <i class="ph-bold ph-globe"></i> Mở http://localhost:8080
            </a>
          </div>
          <div style="font-size: 12px; color: var(--text-muted); line-height: 1.5;">
            💡 Hoặc khởi động server bằng lệnh: <code style="background: rgba(0,0,0,0.4); padding: 2px 6px; border-radius: 4px; color: var(--accent-cyan);">python3 -m http.server 8080</code>
          </div>
        </div>
      `;
    } else {
      errMsg = `
        <div style="text-align:center; color:var(--accent-rose); padding: 50px 20px;">
          <div style="font-size: 32px; margin-bottom: 12px;"><i class="ph-bold ph-warning"></i></div>
          <p style="font-size: 15px; font-weight: 600; margin-bottom: 8px;">Không thể tải dữ liệu tin tức</p>
          <p style="font-size: 13px; color: var(--text-muted); margin-bottom: 20px;">Chi tiết lỗi: ${e.message}</p>
          <button onclick="location.reload()" class="btn btn-outline" style="display: inline-flex; align-items: center; gap: 8px; margin: 0 auto;">
            <i class="ph-bold ph-arrow-clockwise"></i> Thử lại
          </button>
        </div>
      `;
    }
    feedContainer.innerHTML = errMsg;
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
  const topTrending = (trendingItems && trendingItems.length > 0) ? (trendingItems.find(t => t.is_hot) || trendingItems[0]) : null;
  if (!topTrending) {
    hotBannerContainer.style.display = 'none';
    return;
  }
  
  hotBannerContainer.style.display = 'block';
  const srcCount = (topTrending.sources && topTrending.sources.length) || 1;
  const sourcesList = topTrending.sources || [];

  hotBannerContainer.innerHTML = `
    <a href="article.html?id=${encodeURIComponent(topTrending.id)}" class="news-card sway-hover morph-up" style="background: linear-gradient(135deg, rgba(239, 68, 68, 0.15), rgba(245, 158, 11, 0.1)); border: 1px solid rgba(239, 68, 68, 0.3); box-shadow: 0 10px 30px -10px rgba(239, 68, 68, 0.2);">
      <div class="card-content" style="padding: 24px;">
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:12px;">
          <span class="tag tag-hot" style="font-size: 14px; padding: 4px 10px;"><span class="pulse-dot"></span> ĐANG NÓNG</span>
          <span style="font-size: 13px; color: var(--text-secondary); font-weight: 600;">Được ${srcCount} nguồn đồng loạt đưa tin</span>
        </div>
        <h3 style="font-size: 22px; line-height: 1.4; margin-bottom: 12px; color: var(--text-primary); font-weight: 800;">${topTrending.title}</h3>
        <div style="display: flex; gap: 8px; flex-wrap: wrap; align-items: center;">
          ${sourcesList.slice(0, 4).map(s => `
            <div style="display:flex; align-items:center; gap:6px; background:var(--bg-elevated); border:1px solid var(--border-light); padding:4px 10px; border-radius:6px; font-size:12px; color:var(--text-secondary)">
              ${s.favicon ? `<img src="${s.favicon}" style="width:14px; height:14px; border-radius:2px" onerror="this.style.display='none'">` : '<i class="ph-bold ph-newspaper" style="color:var(--accent-primary)"></i>'}
              <span>${s.name}</span>
            </div>
          `).join('')}
          ${sourcesList.length > 4 ? `
            <div style="display:flex; align-items:center; gap:4px; background:var(--bg-elevated); border:1px solid var(--border-light); padding:4px 10px; border-radius:6px; font-size:12px; color:var(--text-muted); font-weight:600">
              +${sourcesList.length - 4} nguồn khác
            </div>
          ` : ''}
        </div>
      </div>
    </a>
  `;
}

function isSecurityArticle(i) {
  if (!i) return false;
  return i.region === 'security' ||
    i.source === 'CVE' ||
    i.source === 'CVE Feed' ||
    i.source === 'CVE Security Advisory' ||
    i.source === 'BleepingComputer' ||
    i.source === 'The Hacker News' ||
    i.source === 'The Hackers News' ||
    i.source === 'Reddit Cybersecurity' ||
    (i.title && /CVE-\d{4}-\d+/i.test(i.title)) ||
    (i.link && i.link.includes('cvefeed'));
}

function renderFeed(searchQuery = '', append = false) {
  if (!append) {
    currentPage = 1;
  }
  let filtered = allItems;
  
  if (currentFilter === 'vn') {
    filtered = filtered.filter(i => i.region === 'vn');
  } else if (currentFilter === 'intl') {
    filtered = filtered.filter(i => (i.region === 'intl' || i.region === 'science') && !i.link.includes('cvefeed'));
  } else if (currentFilter === 'science') {
    filtered = filtered.filter(i => i.region === 'science');
  } else if (currentFilter === 'security') {
    filtered = filtered.filter(i => isSecurityArticle(i));
  } else if (currentFilter === 'saved') {
    filtered = filtered.filter(i => savedArticles.includes(i.id));
  } else if (currentFilter === 'all') {
    // Tab "Tất cả": Ẩn toàn bộ bài báo CVE & Bảo mật để ưu tiên nổi bật tin tức Việt Nam, Quốc tế và Khoa học
    filtered = filtered.filter(i => !isSecurityArticle(i));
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
    let h = 150;
    const ytId = getYoutubeId(item);
    if (ytId) h += 220;
    else if (item.thumbnail) h += 180;
    h += item.title.length > 60 ? 80 : (item.title.length > 30 ? 50 : 25);
    if (!item.title_only && item.summary) {
      h += item.summary.length > 100 ? 70 : (item.summary.length > 50 ? 45 : 25);
    }
    
    // Tìm cột đang có tổng chiều cao nhỏ nhất
    let minColIdx = 0;
    for (let c = 1; c < colCount; c++) {
      if (colHeights[c] < colHeights[minColIdx]) {
        minColIdx = c;
      }
    }
    cols[minColIdx].push({ item, idx });
    colHeights[minColIdx] += h;
  });

  const html = cols.map(columnItems => {
    return `<div class="feed-column">` + columnItems.map(({ item, idx }) => {
      const isSaved = savedArticles.includes(item.id);
      
      let sourceTypeLabel = 'WEB';
      let typeClass = 'tag-web';
      
      if (item.source && item.source.toLowerCase().includes('reddit')) {
        sourceTypeLabel = 'REDDIT';
        typeClass = 'tag-reddit';
      } else {
        const domain = (()=>{ try { return new URL(item.link).hostname; } catch(e){ return ''; } })();
        if (item.type === 'youtube' || domain.includes('youtube.com') || domain.includes('youtu.be') || getYoutubeId(item)) { 
          sourceTypeLabel = 'VIDEO'; 
          typeClass = 'tag-yt'; 
        }
      }

      let favicon = item.custom_icon || "";
      if (!favicon) {
        try {
          const domain = new URL(item.link).hostname;
          favicon = `https://www.google.com/s2/favicons?domain=${domain}&sz=64`;
        } catch(e) {}
      }

      const isBlockedOrExternal = isJsBlockedArticle(item);
      let cardHref = `article.html?id=${encodeURIComponent(item.id)}`;
      let cardTarget = '';
      let cardStyle = '';
      if ((item.source && item.source.toLowerCase().includes('reddit')) || isBlockedOrExternal) {
        cardHref = item.link;
        cardTarget = 'target="_blank" rel="noopener noreferrer"';
      }

      const morphClass = idx % 3 === 0 ? 'morph-up' : (idx % 3 === 1 ? 'morph-left' : 'morph-right');

      let displaySummary = item.summary;
      let score = null;
      let mainSevColor = '#3b82f6';
      
      // Định dạng riêng cho thẻ bảo mật (CVE & CISA)
      const isCVEItem = (item.link && item.link.includes('cvefeed.io')) || (item.title && item.title.match(/CVE-/i));
      if (isCVEItem && (displaySummary || item.original_summary)) {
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
              
              badgeHtml = `<div style="display:inline-flex; align-items:center; gap:6px; background:${hexToRgba(sevColor, 0.15)}; color:${textColor}; padding:3px 8px; border-radius:6px; border: 1px solid ${hexToRgba(sevColor, 0.35)}; font-weight:800; font-size:12px; margin-bottom:8px;"><i class="ph-fill ph-shield-warning" style="font-size:14px;"></i> CVSS ${score}${level && level !== 'NA' ? ' - ' + level : ''}</div>`;
          } else {
              mainSevColor = '#3b82f6';
              badgeHtml = `<div style="display:inline-flex; align-items:center; gap:6px; background:rgba(59, 130, 246, 0.15); color:#60a5fa; padding:3px 8px; border-radius:6px; border: 1px solid rgba(59, 130, 246, 0.35); font-weight:800; font-size:12px; margin-bottom:8px;"><i class="ph-fill ph-shield-warning" style="font-size:14px;"></i> BÁO CÁO CVE</div>`;
          }
          
          if (badgeHtml) {
              displaySummary = `<div style="background:var(--bg-elevated); border: 1px solid ${hexToRgba(mainSevColor, 0.25)}; border-radius:8px; padding:10px 12px; margin-top:8px; margin-bottom:8px;">${badgeHtml}<div style="-webkit-line-clamp: 3; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; font-size:13px; color:var(--text-secondary); line-height:1.5; font-family:monospace;">${desc}</div></div>`;
          } else {
              displaySummary = desc;
          }
      } else if (item.link && item.link.includes('cisa.gov') && displaySummary) {
          score = null;
          const scoreMatch = displaySummary.match(/(?:v[234]\s+|CVSS[^\d]+)([\d.]+)/i);
          if (scoreMatch) score = parseFloat(scoreMatch[1]);
          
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
              badgeHtml = `<div style="display:inline-flex; align-items:center; gap:6px; background:${hexToRgba(sevColor, 0.15)}; color:${textColor}; padding:3px 8px; border-radius:6px; border: 1px solid ${hexToRgba(sevColor, 0.35)}; font-weight:800; font-size:12px; margin-bottom:8px;"><i class="ph-fill ph-shield-check" style="font-size:14px;"></i> CISA CVSS ${score}</div>`;
          } else {
              mainSevColor = '#f59e0b';
              badgeHtml = `<div style="display:inline-flex; align-items:center; gap:6px; background:rgba(245,158,11,0.15); color:#fbbf24; padding:3px 8px; border-radius:6px; border: 1px solid rgba(245,158,11,0.35); font-weight:800; font-size:12px; margin-bottom:8px;"><i class="ph-fill ph-warning-circle" style="font-size:14px;"></i> CISA ALERT</div>`;
          }
          
          if (badgeHtml) {
              displaySummary = `<div style="background:var(--bg-elevated); border: 1px solid ${hexToRgba(mainSevColor, 0.25)}; border-radius:8px; padding:10px 12px; margin-top:8px; margin-bottom:8px;">${badgeHtml}<div style="-webkit-line-clamp: 3; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; font-size:13px; color:var(--text-secondary); line-height:1.5; font-family:monospace;">${desc}</div></div>`;
          } else {
              displaySummary = desc;
          }
      }
  
      let displayTitle = item.title.replace(/</g, "&lt;").replace(/>/g, "&gt;");
      const cveTitleMatch = displayTitle.match(/^(CVE-\d{4}-\d+)\s*[-:]\s*(.*)/i);
      let matchedCveId = null;
      if (cveTitleMatch) {
          matchedCveId = cveTitleMatch[1].toUpperCase();
          displayTitle = `<span style="color:#ef4444; font-family:monospace; font-weight:800; background:rgba(239,68,68,0.15); border:1px solid rgba(239,68,68,0.3); padding:1px 6px; border-radius:4px; margin-right:6px; font-size:0.9em;">${matchedCveId}</span>${cveTitleMatch[2]}`;
      }
      
      // Quét tag bảo mật gọn gàng, loại bỏ tag trùng lặp
      let extraTagsHtml = '';
      if (!isCVEItem && score !== null && !isNaN(score) && score > 0) {
          extraTagsHtml += `<span class="tag" style="background:${mainSevColor}; color:#fff; font-weight:bold; padding:2px 6px;"><i class="ph-bold ph-shield-warning"></i> CVSS ${score}</span>`;
      }
      
      const ytId = getYoutubeId(item);
      const isVideo = sourceTypeLabel === 'VIDEO' || item.type === 'youtube' || !!ytId;
      const textOnlyClass = (!item.thumbnail && !ytId) ? 'card-text-only' : '';
      
      const fallbackImg = "https://images.unsplash.com/photo-1518770660439-4636190af475?w=800&auto=format&fit=crop&q=80";
      let mediaHtml = '';
      if (isVideo && ytId) {
        mediaHtml = `
          <div class="card-media-wrapper video-media" style="position:relative; width:100%; aspect-ratio:16/9; overflow:hidden; border-radius:12px 12px 0 0; background:#000;" onclick="event.stopPropagation();">
            <iframe src="https://www.youtube-nocookie.com/embed/${ytId}" 
              title="${item.title.replace(/"/g, '&quot;')}" 
              style="position:absolute; top:0; left:0; width:100%; height:100%; border:none;" 
              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share" 
              allowfullscreen 
              loading="lazy">
            </iframe>
          </div>`;
      } else if (item.thumbnail) {
        mediaHtml = `<div class="card-media-wrapper article-media"><img src="${item.thumbnail}" class="card-image" loading="lazy" onerror="this.src='${fallbackImg}'"></div>`;
      }

      const onClickSave = `onclick="savePageState()"`;

      return `
      <a href="${cardHref}" ${cardTarget} ${onClickSave} class="news-card sway-hover ${morphClass} ${textOnlyClass}" style="${cardStyle}">
        ${mediaHtml}
        <div class="card-content">
          <div class="card-meta">
            <div class="card-source" style="display:flex; align-items:center; gap:6px; flex-wrap:wrap;">
              ${favicon ? `<img src="${favicon}" alt="logo" onerror="this.style.display='none'">` : ''}
              <span>${item.source}</span>
            </div>
            ${!isVideo ? `<span>${timeAgo(item.published_ts * 1000)}</span>` : ''}
          </div>
          <h3 class="card-title">${displayTitle}</h3>
          
          ${item.core_takeaway ? `
            <div style="background: rgba(56, 189, 248, 0.05); border-left: 3px solid var(--accent-primary); border-radius: 6px; padding: 7px 10px; margin: 8px 0; font-size: 13px; line-height: 1.5; color: var(--text-primary); border-top: 1px solid rgba(56, 189, 248, 0.1); border-right: 1px solid rgba(56, 189, 248, 0.1); border-bottom: 1px solid rgba(56, 189, 248, 0.1);">
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 2px;">
                <span style="font-weight: 800; color: var(--accent-primary); font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.04em;"><i class="ph-fill ph-target"></i> Cốt lõi</span>
                <span onclick="window.openQuickPeek('${item.id}', event)" style="font-size: 11px; color: var(--accent-primary); cursor: pointer; font-weight: 600;" title="Xem nhanh toàn bộ ý chính"><i class="ph-bold ph-eye"></i> Xem nhanh</span>
              </div>
              <div style="display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; text-overflow: ellipsis; color: var(--text-secondary);">
                ${item.core_takeaway}
              </div>
            </div>
          ` : (displaySummary ? `<div class="card-summary" ${displaySummary.includes('CVSS') || displaySummary.includes('CISA ALERT') ? 'style="overflow:visible; display:block;"' : ''}>${displaySummary}</div>` : (item.title_only ? '<div class="card-summary" style="font-style:italic; color:var(--text-muted); font-size:13px;"><i class="ph-bold ph-link"></i> Mở trực tiếp trang web</div>' : ''))}

          ${(item.entities && item.entities.length > 0) ? `
            <div style="display: flex; flex-wrap: wrap; gap: 4px; margin: 8px 0 4px 0;">
              ${item.entities.filter(e => !matchedCveId || !e.toUpperCase().includes(matchedCveId)).slice(0, 3).map(e => `
                <span onclick="event.preventDefault(); event.stopPropagation(); document.getElementById('search-box').value='${e}'; renderFeed('${e}');" class="quantum-entity-tag" style="font-size: 10.5px; padding: 2px 7px; cursor: pointer;" title="Lọc theo #${e}">
                  #${e}
                </span>
              `).join('')}
            </div>
          ` : ''}

          <div class="card-footer" style="display:flex; justify-content:space-between; align-items:center; gap:8px; margin-top:auto; padding-top:10px;">
            <div class="card-footer-tags" style="display:flex; gap:5px; flex-wrap:wrap; align-items:center; flex:1; min-width:0;">
              <span class="tag ${item.region === 'vn' ? 'tag-vn' : (item.region === 'science' ? 'tag-science' : 'tag-intl')}">${item.region === 'vn' ? 'VN' : (item.region === 'science' ? 'KHOA HỌC' : 'QUỐC TẾ')}</span>
              <span class="tag tag-tech">${sourceTypeLabel}</span>
              ${item.reading_time_mins ? `<span class="tag" style="background: rgba(56, 189, 248, 0.08); color: var(--accent-primary); border: 1px solid rgba(56, 189, 248, 0.2);"><i class="ph-bold ph-clock"></i> ${item.reading_time_mins}p</span>` : ''}
              ${extraTagsHtml}
            </div>
            <div class="card-actions" style="display:flex; align-items:center; gap:6px; flex-shrink:0; margin-left:auto;">
              <button onclick="window.openQuickPeek('${item.id}', event)" class="btn-ghost" style="width:28px; height:28px; padding:0; display:inline-flex; align-items:center; justify-content:center; flex-shrink:0; border:none; color:var(--text-muted); cursor:pointer; font-size:16px;" title="Xem nhanh tóm tắt">
                <i class="ph-bold ph-eye"></i>
              </button>
              <button onclick="toggleSave('${item.id}', event)" class="btn-ghost" style="width:28px; height:28px; padding:0; display:inline-flex; align-items:center; justify-content:center; flex-shrink:0; border:none; color:${isSaved ? 'var(--accent-primary)' : 'var(--text-muted)'}; cursor:pointer;" title="Lưu tin">
                ${isSaved ? ICON_SAVE_FILLED : ICON_SAVE_OUTLINE}
              </button>
            </div>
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
      const topSources = (heroTopic.sources || []).slice(0, 3);
      const remainingCount = (heroTopic.sources || []).length - 3;
      const favIconsHtml = topSources.map(s => `
        <div style="display:flex; align-items:center; gap:6px; background:var(--bg-elevated); border:1px solid var(--border-light); padding:4px 8px; border-radius:6px; font-size:11px; color:var(--text-secondary)">
          ${s.favicon ? `<img src="${s.favicon}" style="width:12px; height:12px; border-radius:2px" onerror="this.style.display='none'">` : '<i class="ph-bold ph-newspaper" style="color:var(--accent-primary); font-size:11px;"></i>'}
          <span>${s.name}</span>
        </div>
      `).join('') + (remainingCount > 0 ? `
        <div style="display:flex; align-items:center; gap:4px; background:var(--bg-elevated); border:1px solid var(--border-light); padding:4px 8px; border-radius:6px; font-size:11px; color:var(--text-muted); font-weight:600">
          +${remainingCount} nguồn khác
        </div>
      ` : '');

      html += `
        <div class="sway-hover morph-up" style="background: linear-gradient(135deg, rgba(239, 68, 68, 0.12), rgba(245, 158, 11, 0.08)); border: 1px solid rgba(239, 68, 68, 0.35); box-shadow: 0 10px 30px -10px rgba(239, 68, 68, 0.2); border-radius: var(--radius-lg); padding: 18px; margin-bottom: 20px; animation-delay: 0s;">
          <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:10px;">
            <span class="tag tag-hot" style="font-size: 11px; padding: 3px 8px;"><span class="pulse-dot"></span> ĐANG NÓNG #1</span>
            <span style="font-size: 11px; color: var(--text-secondary); font-weight: 600;">${heroTopic.sources.length} nguồn đưa tin</span>
          </div>
          <a href="article.html?id=${encodeURIComponent(heroTopic.id)}" style="text-decoration:none; display:block;">
            <h3 style="font-size: 17px; line-height: 1.4; margin-bottom: 10px; color: var(--text-primary); font-weight: 800; font-family: var(--font-tech);">${heroTopic.title}</h3>
          </a>
          <div style="display: flex; gap: 6px; flex-wrap: wrap;">
            ${favIconsHtml}
          </div>
        </div>
        <div style="font-size: 11px; font-weight: 700; color: var(--text-muted); margin: 20px 0 14px 0; letter-spacing: 1px; font-family: var(--font-tech); border-bottom: 1px solid var(--border-strong); padding-bottom: 6px;">CÁC CHỦ ĐỀ NÓNG KHÁC</div>
      `;
    }
  }

  // Hiển thị tối đa 10 card chủ đề nóng (trên mobile 1 hero + 9 bài tiếp theo, trên desktop 10 bài hot nhất)
  const displayItems = isMobile ? trendingItems.slice(1, 10) : trendingItems.slice(0, 10);
  
  if (displayItems.length === 0) {
    trendingContainer.innerHTML = '<p style="color:var(--text-muted); font-size:13px">Đang cập nhật các chủ đề nổi bật...</p>';
    return;
  }
  
  html += displayItems.map((topic, idx) => {
    const srcLen = (topic.sources || []).length;
    if (isMobile) {
      // Bản hiển thị thẻ glassmorphism sang trọng trên điện thoại
      const topSourcesList = (topic.sources || []).slice(0, 2).map(s => s.name).join(', ') + (srcLen > 2 ? ` (+${srcLen - 2})` : '');
      const favIconsRow = (topic.sources || []).slice(0, 3).map(s => `
        ${s.favicon ? `<img src="${s.favicon}" style="width:14px; height:14px; border-radius:3px" title="${s.name}" onerror="this.style.display='none'">` : '<i class="ph-bold ph-newspaper" style="color:var(--accent-primary); font-size:12px;"></i>'}
      `).join('');

      return `
        <div class="sway-hover morph-up" style="background: var(--bg-card); border: 1px solid var(--border-light); box-shadow: 0 4px 16px -2px rgba(0, 0, 0, 0.05); border-radius: var(--radius-lg); padding: 14px 16px; animation-delay: ${(idx + 1) * 0.06}s; margin-bottom: 14px;">
          <div style="font-size:11px; color:var(--text-muted); margin-bottom:8px; display:flex; align-items:center; justify-content:space-between;">
            <span class="tag tag-hot" style="font-size:10px; padding: 2px 6px;"><span class="pulse-dot"></span> HOT #${idx + 2}</span>
            <span style="font-weight:600; color:var(--text-secondary)">${srcLen} nguồn đưa tin</span>
          </div>
          <a href="article.html?id=${encodeURIComponent(topic.id)}" style="font-size:15px; font-weight:700; color:var(--text-primary); line-height:1.4; display:block; margin-bottom:8px; text-decoration:none; font-family: var(--font-tech);">
            ${topic.title}
          </a>
          <div style="display:flex; align-items:center; gap:6px; font-size:11.5px; color:var(--text-muted);">
            <div style="display:flex; gap:3px; align-items:center;">
              ${favIconsRow}
            </div>
            <span style="overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-style:italic;">(${topSourcesList})</span>
          </div>
        </div>
      `;
    } else {
      // Bản hiển thị sidebar nhỏ gọn sang trọng trên desktop
      const topSrcs = (topic.sources || []).slice(0, 2).map(s => s.name).join(', ') + (srcLen > 2 ? ` (+${srcLen - 2})` : '');
      const favIcons = (topic.sources || []).slice(0, 3).map(s => `
        ${s.favicon ? `<img src="${s.favicon}" style="width:13px; height:13px; border-radius:2px;" onerror="this.style.display='none'">` : '<i class="ph-bold ph-newspaper" style="color:var(--accent-primary); font-size:11px;"></i>'}
      `).join('');

      return `
        <div class="sway-hover morph-left" style="animation-delay: ${idx * 0.06}s; padding: 12px 0; border-bottom: 1px solid var(--border-strong); ${idx === displayItems.length - 1 ? 'border:none; padding-bottom:0' : ''}">
          <div style="font-size:11px; color:var(--text-muted); margin-bottom:6px; display:flex; align-items:center; justify-content:space-between;">
            <span class="tag tag-hot" style="font-size:9.5px; padding:2px 6px;"><span class="pulse-dot"></span> HOT #${idx + 1}</span>
            <span style="font-size:10.5px; font-weight:600; color:var(--text-secondary)">${srcLen} nguồn</span>
          </div>
          <a href="article.html?id=${encodeURIComponent(topic.id)}" style="font-size:14px; font-weight:700; color:var(--text-primary); line-height:1.4; display:block; margin-bottom:6px; text-decoration:none; font-family: var(--font-tech);">
            ${topic.title}
          </a>
          <div style="display:flex; align-items:center; gap:6px; font-size:11px; color:var(--text-muted); overflow:hidden; text-overflow:ellipsis; white-space:nowrap;">
            <div style="display:flex; gap:3px; align-items:center; flex-shrink:0;">
              ${favIcons}
            </div>
            <span style="overflow:hidden; text-overflow:ellipsis; font-style:italic;">${topSrcs}</span>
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

// ─────────────────────────────────────────────────────────────────────────────
// DYNAMIC KNOWLEDGE GRAPH FORCE SIMULATION (GRADUATION EDITION)
// ─────────────────────────────────────────────────────────────────────────────

let kgAnimationId = null;
let kgData = null;
let kgNodes = [];
let kgLinks = [];

window.openKnowledgeGraphModal = async function() {
  const modal = document.getElementById('kg-modal');
  if (!modal) return;
  modal.style.display = 'flex';

  try {
    if (!kgData) {
      try {
        const res = await fetch(`data/graph.json?t=${Date.now()}`);
        if (res.ok) kgData = await res.json();
      } catch(e) {}
      if (!kgData && typeof window.__TECH_GRAPH_DATA__ !== 'undefined' && window.__TECH_GRAPH_DATA__) {
        kgData = window.__TECH_GRAPH_DATA__;
      }
    }
    if (kgData) {
      initKnowledgeGraphSimulation(kgData);
    }
  } catch (e) {
    console.error("Lỗi nạp graph.json:", e);
    showToast("Không thể tải dữ liệu đồ thị tri thức", "error");
  }
};

window.closeKnowledgeGraphModal = function() {
  const modal = document.getElementById('kg-modal');
  if (modal) modal.style.display = 'none';
  if (kgAnimationId) cancelAnimationFrame(kgAnimationId);
};

function initKnowledgeGraphSimulation(data) {
  const canvas = document.getElementById('kg-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  
  const width = canvas.parentElement.clientWidth || 900;
  const height = canvas.parentElement.clientHeight || 480;
  canvas.width = width;
  canvas.height = height;

  document.getElementById('kg-stats-text').textContent = `${data.nodes.length} Thực thể • ${data.links.length} Liên kết đồng xuất hiện`;

  const groupColors = {
    1: '#38bdf8', // General Tech (Cyan)
    2: '#818cf8', // AI & LLM (Indigo)
    3: '#34d399', // Chip & GPU (Emerald)
    4: '#f87171', // Security / CVE (Rose)
    5: '#fbbf24'  // Big Tech (Amber)
  };

  // Khởi tạo vị trí nodes
  kgNodes = data.nodes.map((n, i) => {
    const angle = (i / data.nodes.length) * 2 * Math.PI;
    const radius = 120 + Math.random() * 80;
    return {
      ...n,
      x: width / 2 + radius * Math.cos(angle),
      y: height / 2 + radius * Math.sin(angle),
      vx: (Math.random() - 0.5) * 0.5,
      vy: (Math.random() - 0.5) * 0.5,
      radius: Math.min(24, Math.max(8, Math.sqrt(n.value || 1) * 4.5)),
      color: groupColors[n.group] || '#38bdf8'
    };
  });

  const nodeMap = new Map(kgNodes.map(n => [n.id, n]));
  kgLinks = data.links.map(l => ({
    source: nodeMap.get(l.source),
    target: nodeMap.get(l.target),
    value: l.value
  })).filter(l => l.source && l.target);

  // Force-directed loop
  let step = 0;
  function simulate() {
    ctx.clearRect(0, 0, width, height);

    // 1. Repulsion giữa các hạt
    for (let i = 0; i < kgNodes.length; i++) {
      for (let j = i + 1; j < kgNodes.length; j++) {
        const n1 = kgNodes[i];
        const n2 = kgNodes[j];
        const dx = n2.x - n1.x;
        const dy = n2.y - n1.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        if (dist < 200) {
          const force = (200 - dist) / dist * 0.04;
          n1.vx -= dx * force;
          n1.vy -= dy * force;
          n2.vx += dx * force;
          n2.vy += dy * force;
        }
      }
    }

    // 2. Spring attraction giữa các liên kết
    for (const link of kgLinks) {
      const dx = link.target.x - link.source.x;
      const dy = link.target.y - link.source.y;
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const targetDist = 90;
      const force = (dist - targetDist) * 0.005 * (link.value || 1);
      link.source.vx += (dx / dist) * force;
      link.source.vy += (dy / dist) * force;
      link.target.vx -= (dx / dist) * force;
      link.target.vy -= (dy / dist) * force;
    }

    // 3. Center gravity & Dampening
    for (const node of kgNodes) {
      node.vx += (width / 2 - node.x) * 0.0015;
      node.vy += (height / 2 - node.y) * 0.0015;
      node.vx *= 0.88;
      node.vy *= 0.88;
      node.x += node.vx;
      node.y += node.vy;

      // Bound to canvas
      node.x = Math.max(node.radius + 10, Math.min(width - node.radius - 10, node.x));
      node.y = Math.max(node.radius + 10, Math.min(height - node.radius - 10, node.y));
    }

    // Draw Links
    ctx.lineWidth = 1;
    for (const link of kgLinks) {
      ctx.strokeStyle = 'rgba(148, 163, 184, 0.15)';
      ctx.beginPath();
      ctx.moveTo(link.source.x, link.source.y);
      ctx.lineTo(link.target.x, link.target.y);
      ctx.stroke();
    }

    // Draw Nodes
    for (const node of kgNodes) {
      ctx.fillStyle = node.color;
      ctx.beginPath();
      ctx.arc(node.x, node.y, node.radius, 0, Math.PI * 2);
      ctx.fill();

      // Halo ring
      ctx.strokeStyle = 'rgba(255,255,255,0.2)';
      ctx.lineWidth = 1.5;
      ctx.stroke();

      // Label
      ctx.fillStyle = '#f8fafc';
      ctx.font = '10px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.fillText(node.label, node.x, node.y + node.radius + 12);
    }

    step++;
    kgAnimationId = requestAnimationFrame(simulate);
  }

  if (kgAnimationId) cancelAnimationFrame(kgAnimationId);
  simulate();

  // Canvas Click to search
  canvas.onclick = function(e) {
    const rect = canvas.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;

    for (const node of kgNodes) {
      const dist = Math.sqrt((clickX - node.x) ** 2 + (clickY - node.y) ** 2);
      if (dist <= node.radius + 5) {
        window.closeKnowledgeGraphModal();
        const searchBox = document.getElementById('search-box');
        if (searchBox) {
          searchBox.value = node.id;
          renderFeed(node.id);
          showToast(`Đang lọc tin tức theo chủ đề: #${node.id}`);
        }
        break;
      }
    }
  };
}

// ─────────────────────────────────────────────────────────────────────────────
// QUANTUM QUICK PEEK CONTROLLER (SMART CARD EXPANDER)
// ─────────────────────────────────────────────────────────────────────────────
let qpCurrentItem = null;
let qpUtterance = null;

window.openQuickPeek = function(itemId, event) {
  if (event) {
    event.preventDefault();
    event.stopPropagation();
  }

  const item = allItems.find(i => i.id === itemId);
  if (!item) return;
  qpCurrentItem = item;

  const modal = document.getElementById('quick-peek-modal');
  if (!modal) return;

  document.getElementById('qp-title').textContent = item.title;
  document.getElementById('qp-source').textContent = item.source;
  document.getElementById('qp-readtime').textContent = `~${item.reading_time_mins || 2}p đọc`;
  document.getElementById('qp-takeaway').textContent = item.core_takeaway || item.summary || 'Không có tóm tắt.';

  const insightsContainer = document.getElementById('qp-insights');
  const insights = item.highlights || [item.core_takeaway || item.summary];
  insightsContainer.innerHTML = insights.map((h, i) => `
    <div class="quantum-insight-item" style="font-size: 13px;">
      <span class="quantum-insight-num">${i + 1}</span>
      <span>${h}</span>
    </div>
  `).join('');

  const entitiesWrap = document.getElementById('qp-entities-wrap');
  const entitiesList = document.getElementById('qp-entities');
  if (item.entities && item.entities.length > 0) {
    entitiesList.innerHTML = item.entities.map(e => `
      <span class="quantum-entity-tag" onclick="window.closeQuickPeek(); document.getElementById('search-box').value='${e}'; renderFeed('${e}');">
        #${e}
      </span>
    `).join('');
    entitiesWrap.style.display = 'block';
  } else {
    entitiesWrap.style.display = 'none';
  }

  const isBlocked = isJsBlockedArticle(item);
  const fullBtn = document.getElementById('btn-qp-full');
  if (isBlocked || item.title_only) {
    fullBtn.href = item.link;
    fullBtn.target = "_blank";
    fullBtn.innerHTML = `<i class="ph-bold ph-arrow-square-out"></i> Mở tại trang nguồn ↗`;
  } else {
    fullBtn.href = `article.html?id=${encodeURIComponent(item.id)}`;
    fullBtn.target = "_self";
    fullBtn.innerHTML = `Đọc toàn bộ bài ↗`;
  }

  modal.style.display = 'flex';
};

window.closeQuickPeek = function() {
  const modal = document.getElementById('quick-peek-modal');
  if (modal) modal.style.display = 'none';
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
};


