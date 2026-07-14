// State - v=fix3
console.log('[TechNews] JS v=fix3 loaded at', new Date().toLocaleTimeString('vi-VN'));
let allItems = [];
let trendingItems = [];
let baseSources = [];
let selectedRegion = 'all';
let selectedSource = null;
let searchQuery = '';

const SOURCES_STORAGE_KEY = 'techNewsActiveSourcesUnified';

// Elements
const feedContainer = document.getElementById('feed-container');
const statusText = document.getElementById('status-text');
const searchInput = document.getElementById('search-input');
const sourcesSideList = document.getElementById('sources-side-list');
const mobileSourcesList = document.getElementById('mobile-sources-list');
const filterBanner = document.getElementById('filter-banner');
const filterSourceName = document.getElementById('filter-source-name');
const clearFilterBtn = document.getElementById('clear-filter-btn');

// Dashboard Elements
const statTotalArticles = document.getElementById('stat-total-articles');
const statActiveSources = document.getElementById('stat-active-sources');
const statScrapedRatio = document.getElementById('stat-scraped-ratio');
const statTodayArticles = document.getElementById('stat-today-articles');

const openManageSourcesBtn = document.getElementById('open-manage-sources');

// Helpers
function timeAgo(isoString) {
  if (!isoString) return 'vừa xong';
  const then = new Date(isoString);
  if (isNaN(then.getTime())) return 'vừa xong';
  const now = new Date();
  const diffMs = now - then;
  if (diffMs < 0) return 'vừa xong';
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return 'vừa xong';
  if (mins < 60) return `${mins} phút trước`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} giờ trước`;
  const days = Math.floor(hours / 24);
  return `${days} ngày trước`;
}

function escapeHtml(str) {
  if (!str) return '';
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function formatViews(num) {
  if (!num || num <= 0) return '';
  if (num >= 1000000) {
    return (num / 1000000).toFixed(1).replace(/\.0$/, '') + 'M';
  }
  if (num >= 1000) {
    return (num / 1000).toFixed(1).replace(/\.0$/, '') + 'K';
  }
  return num;
}

// Unified sources storage helpers
async function loadUnifiedSources() {
  const stored = localStorage.getItem(SOURCES_STORAGE_KEY);
  if (stored) {
    baseSources = JSON.parse(stored);
  } else {
    // Tải mặc định từ sources.json lần đầu tiên
    try {
      const res = await fetch('sources.json?_=' + Date.now());
      if (res.ok) {
        baseSources = await res.json();
        localStorage.setItem(SOURCES_STORAGE_KEY, JSON.stringify(baseSources));
      }
    } catch (e) {
      console.error('Không thể load file sources.json mặc định:', e);
      baseSources = [];
    }
  }
}

function saveUnifiedSources() {
  localStorage.setItem(SOURCES_STORAGE_KEY, JSON.stringify(baseSources));
}

function getArticleCountForSource(sourceName) {
  if (!sourceName) return 0;
  return allItems.filter(item => item && item.source && item.source.toLowerCase() === sourceName.toLowerCase()).length;
}

// Filters State Management
function saveFiltersState() {
  sessionStorage.setItem('techNews_selectedRegion', selectedRegion);
  sessionStorage.setItem('techNews_selectedSource', selectedSource || '');
  sessionStorage.setItem('techNews_searchQuery', searchQuery);
}

function restoreFiltersState() {
  const region = sessionStorage.getItem('techNews_selectedRegion');
  if (region) selectedRegion = region;
  
  const source = sessionStorage.getItem('techNews_selectedSource');
  if (source !== null) selectedSource = source || null;
  
  const q = sessionStorage.getItem('techNews_searchQuery');
  if (q) {
    searchQuery = q;
    searchInput.value = q;
  }

  // Update UI for region tabs
  document.querySelectorAll('.tab').forEach(t => {
    if (t.dataset.region === selectedRegion) t.classList.add('active');
    else t.classList.remove('active');
  });

  // Update UI for selected source banner
  if (selectedSource) {
    filterSourceName.textContent = selectedSource;
    filterBanner.style.display = 'flex';
  } else {
    filterBanner.style.display = 'none';
  }
}

// Fetch and Load Initial Data
async function loadData() {
    await loadUnifiedSources();
    
    try {
      statusText.textContent = 'Đang tải dữ liệu...';
    const cacheBuster = Date.now();
    const newsRes = await fetch(`data/news.json?v=${cacheBuster}`, {
      cache: 'no-store',
      headers: {
        'Cache-Control': 'no-cache'
      }
    });
    if (!newsRes.ok) throw new Error('Lỗi load news.json');
    const newsData = await newsRes.json();
    allItems = newsData.items || [];
    trendingItems = newsData.trending || [];
    
    const genAt = newsData.generated_at;
    const genDate = genAt ? new Date(genAt) : null;
    const genStr = genDate && !isNaN(genDate.getTime())
      ? `Cập nhật ${timeAgo(genAt)} · ${genDate.toLocaleString('vi-VN', {hour:'2-digit',minute:'2-digit',day:'2-digit',month:'2-digit'})}`
      : 'Mới nhất';
    statusText.innerHTML = `${allItems.length} tin bài · ${genStr}`;
    
    // Cập nhật thống kê Dashboard
    updateDashboardStats(newsData);
    
    restoreFiltersState();
    renderApp();
  } catch (err) {
    console.error(err);
    feedContainer.innerHTML = `
      <div class="empty-state">
        <h3>Lỗi tải dữ liệu</h3>
        <p style="margin-top:8px;">Không thể đồng bộ dữ liệu tin tức công nghệ. Vui lòng làm mới lại trang.</p>
      </div>
    `;
    statusText.textContent = 'Lỗi kết nối';
  }
}

// Update Dashboard Analytics Stats
function updateDashboardStats(data) {
  statTotalArticles.textContent = allItems.length;
  statActiveSources.textContent = baseSources.length;
  
  // Tính tỷ lệ cào tin
  const scrapedCount = data.scraped_full || 0;
  const totalCount = allItems.length || 1;
  statScrapedRatio.textContent = `${Math.round((scrapedCount / totalCount) * 100)}%`;
  
  // Tính số bài mới đăng hôm nay (trong vòng 24h qua)
  const now = Date.now();
  const oneDayMs = 24 * 60 * 60 * 1000;
  const todayCount = allItems.filter(item => {
    const pubTime = new Date(item.published).getTime();
    return (now - pubTime) <= oneDayMs;
  }).length;
  statTodayArticles.textContent = todayCount;
}

// Render App
function renderApp() {
  renderFeed();
  renderSidebarSources();
  renderFeaturedList();
}

function renderFeaturedList() {
  const featuredListEl = document.getElementById('featured-list');
  if (!featuredListEl) return;

  // Lọc các bài viết được đánh dấu is_hot = 1 hoặc true
  let hotArticles = allItems.filter(item => item.is_hot === 1 || item.is_hot === true);
  
  // Sắp xếp theo số lượt xem giảm dần, sau đó theo ngày mới nhất
  hotArticles.sort((a, b) => (b.views || 0) - (a.views || 0) || new Date(b.published) - new Date(a.published));
  
  // Dự phòng: lấy trending nếu không có bài is_hot
  if (hotArticles.length === 0 && trendingItems) {
    hotArticles = trendingItems.slice(0, 6).map(t => t.lead_article).filter(Boolean);
  }

  // Loại bỏ trùng nguồn: tối đa 1 bài nóng nhất mỗi nguồn
  const seenTitles  = new Set();
  const seenSources = new Set();
  hotArticles = hotArticles.filter(a => {
    if (!a || !a.title || !a.source) return false;
    const titleKey  = a.title.trim().toLowerCase();
    const sourceKey = a.source.trim().toLowerCase();
    if (seenTitles.has(titleKey) || seenSources.has(sourceKey)) return false;
    seenTitles.add(titleKey);
    seenSources.add(sourceKey);
    return true;
  });

  const itemsToShow = hotArticles.slice(0, 6);

  if (itemsToShow.length === 0) {
    featuredListEl.innerHTML = '<div style="color:var(--text-muted);font-size:12px;padding:10px 0;text-align:center;">Không có tin nổi bật nào hôm nay</div>';
    return;
  }

  featuredListEl.innerHTML = itemsToShow.map((item, idx) => {
    let faviconUrl = '';
    try { faviconUrl = `https://www.google.com/s2/favicons?domain=${new URL(item.link).hostname}&sz=64`; } catch(e) {}

    // Thumbnail ảnh từ content (nếu có)
    let thumbHtml = '';
    if (item.image) {
      thumbHtml = `<img class="fi-thumb" src="${escapeHtml(item.image)}" alt="" onerror="this.closest('.fi-thumb-wrap').remove()"/>`;
    }

    // Tóm tắt ngắn (cắt 80 ký tự)
    const summary = item.summary ? item.summary.replace(/<[^>]*>/g,'').trim().slice(0, 85) + (item.summary.length > 85 ? '…' : '') : '';

    // Badge số thứ tự
    const rankColor = idx === 0 ? 'var(--accent-emerald)' : idx === 1 ? 'var(--tag-intl)' : 'var(--text-muted)';
    const rankBg    = idx === 0 ? 'rgba(16,185,129,0.15)' : idx === 1 ? 'rgba(99,102,241,0.12)' : 'rgba(255,255,255,0.06)';

    const viewsHtml = item.views ? `
      <span style="display:inline-flex;align-items:center;gap:3px;color:var(--accent-emerald);font-size:10.5px;font-weight:700;">
        <svg width="10" height="10" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/><path d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"/></svg>
        ${formatViews(item.views)}
      </span>` : '';

    const isYT = item.type === 'youtube';
    const ytBadge = isYT ? `<span style="font-size:10px;background:rgba(255,0,0,0.15);color:#ff4444;padding:1px 5px;border-radius:4px;font-weight:700;">▶ YT</span>` : '';

    return `
      <div class="featured-card" data-id="${item.id}">
        <div class="fc-rank" style="color:${rankColor};background:${rankBg};">${idx + 1}</div>
        <div class="fc-body">
          <div class="fc-meta">
            ${faviconUrl ? `<img class="src-favicon-mini" src="${faviconUrl}" alt="" onerror="this.style.display='none'" style="width:13px;height:13px;"/>` : ''}
            <span class="fc-source">${escapeHtml(item.source)}</span>
            <span class="fc-dot">·</span>
            <span class="fc-time">${timeAgo(item.published)}</span>
            ${ytBadge}
            ${viewsHtml}
          </div>
          ${thumbHtml ? `<div class="fi-thumb-wrap">${thumbHtml}</div>` : ''}
          <h4 class="fc-title">${escapeHtml(item.title)}</h4>
          ${summary ? `<p class="fc-summary">${escapeHtml(summary)}</p>` : ''}
        </div>
      </div>`;
  }).join('');

  // Click handler
  featuredListEl.querySelectorAll('.featured-card').forEach(el => {
    el.addEventListener('click', () => {
      window.location.href = `article.html?id=${el.dataset.id}`;
    });
  });
}


// Render Sidebar Sources
function getSourceIcon(s) {
  try {
    const urlObj = new URL(s.url);
    if (s.type === 'youtube') {
      return `https://www.google.com/s2/favicons?domain=${urlObj.hostname}${urlObj.pathname}&sz=64`;
    }
    return `https://www.google.com/s2/favicons?domain=${urlObj.hostname}&sz=64`;
  } catch (e) {
    return '';
  }
}

function renderSidebarSources() {
  baseSources.sort((a, b) => a.name.localeCompare(b.name));

  const rssSources = baseSources.filter(s => s.type !== 'youtube');
  const ytSources  = baseSources.filter(s => s.type === 'youtube');

  function buildSourceItem(s) {
    const count    = getArticleCountForSource(s.name);
    const isActive = selectedSource && selectedSource.toLowerCase() === s.name.toLowerCase();
    const regText  = s.region === 'vn' ? 'VN' : 'INTL';
    const favicon  = getSourceIcon(s);
    return `
      <div class="source-side-item ${isActive ? 'active' : ''}">
        <div class="source-info">
          ${favicon ? `<img class="src-favicon-mini" src="${favicon}" alt="" onerror="this.style.display='none'"/>` : '<span class="source-dot-indicator"></span>'}
          <span class="source-name-text">${escapeHtml(s.name)}</span>
          <span class="badge ${s.region}" style="font-size:8px;padding:1px 4px;border-radius:4px;">${regText}</span>
        </div>
        <span class="source-count">${count}</span>
      </div>`;
  }

  let sideHtml = '';
  if (rssSources.length > 0) {
    sideHtml += `<div class="source-group-title">📰 Báo chí &amp; RSS</div>
      <div style="display:flex;flex-direction:column;gap:8px;margin-bottom:18px;">
        ${rssSources.map(buildSourceItem).join('')}
      </div>`;
  }
  if (ytSources.length > 0) {
    sideHtml += `<div class="source-group-title">📺 Kênh YouTube</div>
      <div style="display:flex;flex-direction:column;gap:8px;">
        ${ytSources.map(buildSourceItem).join('')}
      </div>`;
  }

  sourcesSideList.innerHTML = sideHtml || '<div style="color:var(--text-muted);font-size:13px;text-align:center;padding:20px 0;">Không có nguồn nào</div>';

  const allSorted = [...rssSources, ...ytSources];
  sourcesSideList.querySelectorAll('.source-side-item').forEach((el, i) => {
    const sourceName = allSorted[i]?.name || null;
    el.addEventListener('click', () => selectSourceFilter(sourceName));
  });

  let mobileHtml = `<div class="mobile-source-chip ${!selectedSource ? 'active' : ''}">Tất cả nguồn</div>`;
  baseSources.forEach(s => {
    const count    = getArticleCountForSource(s.name);
    const isActive = selectedSource && selectedSource.toLowerCase() === s.name.toLowerCase();
    mobileHtml += `<div class="mobile-source-chip ${isActive ? 'active' : ''}">${escapeHtml(s.name)} <span style="opacity:0.6;font-size:10px;">(${count})</span></div>`;
  });
  mobileSourcesList.innerHTML = mobileHtml;

  const mobileChips = mobileSourcesList.querySelectorAll('.mobile-source-chip');
  mobileChips[0]?.addEventListener('click', () => selectSourceFilter(null));
  baseSources.forEach((s, i) => {
    mobileChips[i + 1]?.addEventListener('click', () => selectSourceFilter(s.name));
  });
}

function selectSourceFilter(sourceName) {
  console.log('[Filter] selectSourceFilter called with:', sourceName, '| allItems.length:', allItems.length);
  selectedSource = sourceName || null;
  if (selectedSource) {
    filterSourceName.textContent = selectedSource;
    filterBanner.style.display = 'flex';
    const matched = allItems.filter(i => i.source?.toLowerCase() === selectedSource.toLowerCase());
    console.log('[Filter] Matched items for', selectedSource, ':', matched.length);
  } else {
    filterBanner.style.display = 'none';
  }
  saveFiltersState();
  renderFeed();
  renderSidebarSources();
}

// Render Feed List
function renderFeed() {
  const activeSourceNames = baseSources.map(s => s.name.toLowerCase());

  // Nếu có tìm kiếm hoặc chọn lọc nguồn cụ thể, hoặc đang xem Tin đã lưu -> Hiển thị dạng lưới từng tin riêng lẻ (de-clustered)
  if (selectedRegion === 'saved' || selectedSource || searchQuery.trim().length > 0) {
    // Khi lọc theo nguồn cụ thể: KHÔNG dùng activeSourceNames pre-filter vì có thể thiếu bài
    // Chỉ dùng pre-filter khi hiển thị tất cả (không có selectedSource)
    let items;
    if (selectedRegion === 'saved') {
      try { items = JSON.parse(localStorage.getItem('saved_articles') || '[]'); } catch(e){ items = []; }
    } else if (selectedSource) {
      // Lọc trực tiếp từ allItems theo tên nguồn đã chọn
      items = allItems.filter(item => item.source.toLowerCase() === selectedSource.toLowerCase());
      if (selectedRegion !== 'all') {
        items = items.filter(item => item.region === selectedRegion);
      }
    } else {
      // Không có selectedSource: dùng activeSourceNames filter bình thường
      items = allItems.filter(item => activeSourceNames.includes(item.source.toLowerCase()));
      if (selectedRegion !== 'all') {
        items = items.filter(item => item.region === selectedRegion);
      }
    }

    if (searchQuery.trim().length > 0) {
      const query = searchQuery.toLowerCase().trim();
      items = items.filter(item =>
        item.title.toLowerCase().includes(query) ||
        item.summary.toLowerCase().includes(query) ||
        (item.content && item.content.toLowerCase().includes(query))
      );
    }

    if (items.length === 0) {
      const emptyMsg = selectedRegion === 'saved'
        ? 'Bạn chưa lưu bài viết nào. Hãy bấm "Lưu lại" khi đang đọc tin nhé!'
        : selectedSource
          ? `Chưa có bài viết nào từ <strong>${escapeHtml(selectedSource)}</strong> trong khoảng thời gian gần đây.`
          : 'Hãy thử thay đổi từ khóa tìm kiếm hoặc bộ lọc nguồn.';
      feedContainer.innerHTML = `
        <div class="empty-state">
          <h3>Không có bài viết nào</h3>
          <p style="margin-top:8px;">${emptyMsg}</p>
        </div>
      `;
      return;
    }

    feedContainer.innerHTML = items.map((item, idx) => {
      let faviconUrl = '';
      try {
        faviconUrl = `https://www.google.com/s2/favicons?domain=${new URL(item.link).hostname}&sz=64`;
      } catch (e) {
        faviconUrl = '';
      }

      const regText    = item.region === 'vn' ? 'VN' : 'INTL';
      const isYT       = item.type === 'youtube';
      const hasContent = !!item.content;
      const hasAILocal = !!localStorage.getItem(`gemini_summary_${item.id}`);

      return `
        <div class="item-card ${item.region}" style="animation: slideUp 0.3s ease forwards; animation-delay: ${Math.min(idx * 20, 200)}ms" data-id="${item.id}">
          <div class="card-meta-top">
            <div class="source-info-header">
              ${faviconUrl ? `<img class="src-favicon-mini" src="${faviconUrl}" alt="${escapeHtml(item.source)}" onerror="this.style.display='none'"/>` : ''}
              <span class="card-source-name">${escapeHtml(item.source)}</span>
            </div>
            <span class="card-time-ago" ${item.published_is_estimated ? 'title="Thời gian ước lượng do nguồn thiếu ngày đăng"' : ''}>
              • ${item.published_is_estimated ? '≈ ' : ''}${timeAgo(item.published)}
            </span>
            <span class="badge-mini ${item.region}">${regText}</span>
            ${item.views ? `
              <span class="card-views-badge" style="display:inline-flex; align-items:center; gap:3px; color:var(--text-muted); font-size:11.5px; margin-left:6px;" title="${item.views} lượt xem">
                <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" style="vertical-align:middle;"><path d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/><path d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"/></svg>
                ${formatViews(item.views)}
              </span>
            ` : ''}
          </div>
          <h2>${escapeHtml(item.title)}</h2>
          <p class="card-desc">${escapeHtml(item.summary)}</p>
          <div class="card-features">
            ${isYT ? '<span class="feat-badge youtube-badge">▶ YouTube</span>' : ''}
            ${hasContent ? '<span class="feat-badge">⚡ Reader Sẵn Sàng</span>' : '<span class="feat-badge proxy-mode">🌐 Hỗ Trợ Nhúng &amp; Proxy</span>'}
            ${item.has_ai_summary || hasAILocal ? '<span class="feat-badge" style="color:var(--text-primary); background-color:rgba(255,255,255,0.05); border-color:var(--border-color)">✨ Đã Tóm Tắt AI</span>' : ''}
          </div>
        </div>
      `;
    }).join('');

    // Xử lý click mở bài viết (cho de-clustered)
    document.querySelectorAll('.item-card').forEach(card => {
      card.addEventListener('click', (e) => {
        if (e.target.tagName.toLowerCase() !== 'a' && e.target.closest('a') === null) {
          window.location.href = `article.html?id=${card.dataset.id}`;
        }
      });
    });
    return;
  }

  // NẾU LÀ TRANG CHỦ BÌNH THƯỜNG -> PHÂN CỤM THEO CHỦ ĐỀ & HIỂN THỊ TIN NÓNG
  let topics = trendingItems.filter(t => {
    const isLeadActive = activeSourceNames.includes(t.lead_article.source.toLowerCase());
    return isLeadActive;
  });

  if (selectedRegion !== 'all') {
    topics = topics.filter(t => t.lead_article.region === selectedRegion);
  }

  if (topics.length === 0) {
    let items = allItems.filter(item => activeSourceNames.includes(item.source.toLowerCase()));
    if (selectedRegion !== 'all') {
      items = items.filter(item => item.region === selectedRegion);
    }
    
    if (items.length > 0) {
      // Fallback: render basic grid if trending topics are missing
      feedContainer.innerHTML = items.map((item, idx) => {
        const hasContent = !!item.content;
        const regText = item.region === 'vn' ? 'VN' : 'INTL';
        const hasAILocal = !!localStorage.getItem(`gemini_summary_${item.id}`);
        const isYT = item.type === 'youtube';

        return `
          <div class="item-card ${item.region}" style="animation: slideUp 0.3s ease forwards; animation-delay: ${Math.min(idx * 20, 200)}ms" data-id="${item.id}">
            <div class="card-meta">
              <span class="badge ${item.region}">${regText}</span>
              <span class="card-source">${escapeHtml(item.source)}</span>
              <span class="card-time" ${item.published_is_estimated ? 'title="Thời gian ước lượng do nguồn thiếu ngày đăng"' : ''}>
                ${item.published_is_estimated ? '≈ ' : ''}${timeAgo(item.published)}
              </span>
            </div>
            <h2>${escapeHtml(item.title)}</h2>
            <p class="card-desc">${escapeHtml(item.summary)}</p>
            <div class="card-features">
              ${isYT ? '<span class="feat-badge youtube-badge">▶ YouTube</span>' : ''}
              ${hasContent ? '<span class="feat-badge">⚡ Reader Sẵn Sàng</span>' : '<span class="feat-badge proxy-mode">🌐 Hỗ Trợ Nhúng &amp; Proxy</span>'}
              ${item.has_ai_summary || hasAILocal ? '<span class="feat-badge" style="color:var(--text-primary); background-color:rgba(255,255,255,0.05); border-color:var(--border-color)">✨ Đã Tóm Tắt AI</span>' : ''}
            </div>
          </div>
        `;
      }).join('');

      document.querySelectorAll('.item-card').forEach(card => {
        card.addEventListener('click', () => {
          window.location.href = `article.html?id=${card.dataset.id}`;
        });
      });
      return;
    }

    feedContainer.innerHTML = `
      <div class="empty-state">
        <h3>Không có bản tin nào trong khu vực này</h3>
        <p style="margin-top:8px;">Hãy làm mới feed hoặc kiểm tra nguồn tin.</p>
      </div>
    `;
    return;
  }

  // Tách Tin Nóng làm Banner Hero ở đầu
  const hotTopics = topics.filter(t => t.is_hot);
  let heroHtml = '';
  let remainingTopics = [...topics];

  if (hotTopics.length > 0) {
    const heroTopic = hotTopics[0];
    remainingTopics = remainingTopics.filter(t => t.id !== heroTopic.id);

    const lead = heroTopic.lead_article;
    const regText = lead.region === 'vn' ? 'VN' : 'INTL';
    const highlightsList = heroTopic.highlights || [];

    let highlightsHtml = '';
    if (highlightsList.length > 0) {
      highlightsHtml = `
        <div class="banner-highlights">
          ${highlightsList.slice(0, 3).map(h => `<div class="banner-highlight-bullet">${escapeHtml(h)}</div>`).join('')}
        </div>
      `;
    }

    const sourceAvatars = heroTopic.sources.map(src => 
      `<img class="src-favicon" src="${src.favicon}" alt="${escapeHtml(src.name)}" title="${escapeHtml(src.name)}" onerror="this.style.display='none'"/>`
    ).join('');

    const sourceNames = heroTopic.sources.map(src => src.name).join(', ');

    heroHtml = `
      <div class="hero-news-banner" data-id="${lead.id}">
        <div class="card-meta">
          <span class="hot-badge">🔥 Tin Nóng</span>
          <span class="badge ${lead.region}">${regText}</span>
          <span class="card-time" style="color: rgba(255,255,255,0.6);">${timeAgo(lead.published)}</span>
        </div>
        <h2><a href="article.html?id=${lead.id}">${escapeHtml(heroTopic.title)}</a></h2>
        <p class="banner-desc">${escapeHtml(heroTopic.summary)}</p>
        ${highlightsHtml}
        <div class="banner-footer">
          <div class="card-sources-row" style="margin: 0; padding: 0; border: none;">
            <div class="sources-favicons">${sourceAvatars}</div>
            <span class="sources-text">${heroTopic.sources.length} nguồn đưa tin: ${escapeHtml(sourceNames)}</span>
          </div>
          <a href="article.html?id=${lead.id}" class="btn-secondary" style="margin: 0; padding: 8px 16px; font-size: 13px; background-color: var(--accent-emerald); color: var(--bg-dark); border: none;">Chi tiết →</a>
        </div>
      </div>
    `;
  }

  // Danh sách các cụm tin tiếp theo
  const cardsHtml = remainingTopics.map((topic, idx) => {
    const lead = topic.lead_article;
    const hasContent = !!lead.content;
    const regText = lead.region === 'vn' ? 'VN' : 'INTL';
    const hasAILocal = !!localStorage.getItem(`gemini_summary_${lead.id}`);
    const isYT = lead.type === 'youtube';
    const highlightsList = topic.highlights || [];

    let highlightsHtml = '';
    if (highlightsList.length > 0) {
      highlightsHtml = `
        <div class="card-highlights">
          ${highlightsList.slice(0, 3).map(h => `<div class="card-highlight-bullet">${escapeHtml(h)}</div>`).join('')}
        </div>
      `;
    }

    const sourceAvatars = topic.sources.map(src => 
      `<img class="src-favicon" src="${src.favicon}" alt="${escapeHtml(src.name)}" title="${escapeHtml(src.name)}" onerror="this.style.display='none'"/>`
    ).join('');
    
    let sourceHeaderHtml = '';
    if (topic.sources.length > 1) {
      sourceHeaderHtml = `
        <div class="source-info-header">
          <div class="sources-favicons-mini">${sourceAvatars}</div>
          <span class="card-source-name">${topic.sources.length} nguồn đưa tin</span>
        </div>
      `;
    } else {
      let faviconUrl = '';
      try {
        faviconUrl = `https://www.google.com/s2/favicons?domain=${new URL(lead.link).hostname}&sz=64`;
      } catch (e) {
        faviconUrl = '';
      }
      sourceHeaderHtml = `
        <div class="source-info-header">
          ${faviconUrl ? `<img class="src-favicon-mini" src="${faviconUrl}" alt="${escapeHtml(lead.source)}" onerror="this.style.display='none'"/>` : ''}
          <span class="card-source-name">${escapeHtml(lead.source)}</span>
        </div>
      `;
    }

    return `
      <div class="item-card ${lead.region}" style="animation: slideUp 0.3s ease forwards; animation-delay: ${Math.min(idx * 20, 200)}ms" data-id="${lead.id}">
        <div class="card-meta-top">
          ${sourceHeaderHtml}
          <span class="card-time-ago" ${lead.published_is_estimated ? 'title="Thời gian ước lượng do nguồn thiếu ngày đăng"' : ''}>
            • ${lead.published_is_estimated ? '≈ ' : ''}${timeAgo(lead.published)}
          </span>
          <span class="badge-mini ${lead.region}">${regText}</span>
          ${lead.views ? `
            <span class="card-views-badge" style="display:inline-flex; align-items:center; gap:3px; color:var(--text-muted); font-size:11.5px; margin-left:6px;" title="${lead.views} lượt xem">
              <svg width="12" height="12" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24" style="vertical-align:middle;"><path d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"/><path d="M2.458 12C3.732 7.943 7.523 5 12 5c4.478 0 8.268 2.943 9.542 7-1.274 4.057-5.064 7-9.542 7-4.477 0-8.268-2.943-9.542-7z"/></svg>
              ${formatViews(lead.views)}
            </span>
          ` : ''}
        </div>
        <h2>${escapeHtml(topic.title)}</h2>
        <p class="card-desc">${escapeHtml(topic.summary)}</p>
        ${highlightsHtml}
        <div class="card-features">
          ${isYT ? '<span class="feat-badge youtube-badge">▶ YouTube</span>' : ''}
          ${hasContent ? '<span class="feat-badge">⚡ Reader Sẵn Sàng</span>' : '<span class="feat-badge proxy-mode">🌐 Hỗ Trợ Nhúng &amp; Proxy</span>'}
          ${lead.has_ai_summary || hasAILocal ? '<span class="feat-badge" style="color:var(--text-primary); background-color:rgba(255,255,255,0.05); border-color:var(--border-color)">✨ Đã Tóm Tắt AI</span>' : ''}
        </div>
      </div>
    `;
  }).join('');

  feedContainer.innerHTML = heroHtml + cardsHtml;

  document.querySelectorAll('.item-card, .hero-news-banner').forEach(card => {
    card.addEventListener('click', (e) => {
      if (e.target.tagName.toLowerCase() !== 'a' && e.target.closest('a') === null) {
        window.location.href = `article.html?id=${card.dataset.id}`;
      }
    });
  });
}

// region tabs event listeners
document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
    selectedRegion = tab.dataset.region;
    saveFiltersState();
    renderFeed();
  });
});

document.getElementById('btn-refresh-feed').addEventListener('click', () => {
  document.getElementById('status-text').textContent = 'Đang tải lại...';
  document.getElementById('btn-refresh-feed').style.opacity = '0.5';
  loadData().then(() => {
    document.getElementById('btn-refresh-feed').style.opacity = '1';
  });
});

document.getElementById('search-input').addEventListener('input', (e) => {
  searchQuery = e.target.value;
  saveFiltersState();
  renderFeed();
});

clearFilterBtn.addEventListener('click', () => {
  selectSourceFilter(null);
});

// Start App
loadData();

// GitHub Actions Trigger Integration
const btnToggleGithub = document.getElementById('btn-toggle-github');
const githubTriggerWrap = document.getElementById('github-trigger-wrap');
const ghOwnerInput = document.getElementById('gh-owner');
const ghRepoInput = document.getElementById('gh-repo');
const ghTokenInput = document.getElementById('gh-token');
const btnSaveGh = document.getElementById('btn-save-gh');
const btnRunWorkflow = document.getElementById('btn-run-workflow');
const ghStatus = document.getElementById('gh-status');

// Load configurations if stored
function loadGithubConfig() {
  const owner = localStorage.getItem('gh_owner') || '';
  const repo = localStorage.getItem('gh_repo') || '';
  const token = localStorage.getItem('gh_token') || '';
  
  ghOwnerInput.value = owner;
  ghRepoInput.value = repo;
  ghTokenInput.value = token;
}

btnToggleGithub.addEventListener('click', () => {
  const isHidden = githubTriggerWrap.style.display === 'none';
  githubTriggerWrap.style.display = isHidden ? 'flex' : 'none';
  if (isHidden) {
    loadGithubConfig();
  }
});

btnSaveGh.addEventListener('click', () => {
  const owner = ghOwnerInput.value.trim();
  const repo = ghRepoInput.value.trim();
  const token = ghTokenInput.value.trim();
  
  if (owner) localStorage.setItem('gh_owner', owner);
  else localStorage.removeItem('gh_owner');
  
  if (repo) localStorage.setItem('gh_repo', repo);
  else localStorage.removeItem('gh_repo');
  
  if (token) localStorage.setItem('gh_token', token);
  else localStorage.removeItem('gh_token');
  
  alert('Đã lưu cấu hình GitHub thành công!');
});

btnRunWorkflow.addEventListener('click', async () => {
  const owner = ghOwnerInput.value.trim();
  const repo = ghRepoInput.value.trim();
  const token = ghTokenInput.value.trim();
  
  if (!owner || !repo || !token) {
    alert('Vui lòng nhập đầy đủ thông tin GitHub (Username, Repo và PAT Token) trước khi chạy.');
    return;
  }
  
  ghStatus.style.display = 'block';
  ghStatus.style.color = '#10B981';
  ghStatus.textContent = '⏳ Đang gửi yêu cầu kích hoạt cào tin lên GitHub Actions...';
  btnRunWorkflow.disabled = true;
  
  try {
    const url = `https://api.github.com/repos/${owner}/${repo}/actions/workflows/update-news.yml/dispatches`;
    const res = await fetch(url, {
      method: 'POST',
      headers: {
        'Authorization': `token ${token}`,
        'Accept': 'application/vnd.github.v3+json',
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ ref: 'main' })
    });
    
    if (res.status === 204) {
      ghStatus.style.color = '#10B981';
      ghStatus.textContent = '✅ Đã kích hoạt Actions thành công! Hệ thống đang cào tin tức mới, quá trình mất khoảng 1-2 phút. Hãy đợi một chút rồi bấm nút "Làm mới" phía trên.';
      
      // Lưu lại thông tin tự động
      localStorage.setItem('gh_owner', owner);
      localStorage.setItem('gh_repo', repo);
      localStorage.setItem('gh_token', token);
    } else {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.message || `Mã lỗi HTTP: ${res.status}`);
    }
  } catch (err) {
    ghStatus.style.color = '#EF4444';
    ghStatus.textContent = `❌ Kích hoạt thất bại: ${err.message}. Đảm bảo Token của bạn có quyền 'actions' và thông tin Repo chính xác.`;
    console.error(err);
  } finally {
    btnRunWorkflow.disabled = false;
  }
});
