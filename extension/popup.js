/**
 * popup.js — UI controller for Tech News Daily Extension (Popup / Side Panel / Full Tab)
 * Strict Manifest V3 CSP compliant: no inline scripts or handlers, safe DOM rendering.
 */
(function () {
  'use strict';

  const STORAGE_KEYS = {
    articles: 'tn_articles',
    sources: 'tn_sources',
    bookmarks: 'tn_bookmarks',
    lastSync: 'tn_last_sync',
    ghConfig: 'tn_gh_config'
  };

  const MAX_STORED_ARTICLES = 250;
  const FETCH_CONCURRENCY = 4;

  const state = {
    articles: [],
    sources: [],
    bookmarks: new Set(),
    ghConfig: { owner: '', repo: 'tech-news-daily', branch: 'main', token: '' },
    filter: 'all',
    sourceFilter: 'all',
    query: '',
    currentArticle: null,
    view: 'list' // list | reader | sources | sync
  };

  const el = (id) => document.getElementById(id);

  function detectViewMode() {
    const params = new URLSearchParams(location.search);
    const view = params.get('view');
    document.body.classList.remove('mode-popup', 'mode-panel', 'mode-tab');
    if (view === 'panel') {
      document.body.classList.add('mode-panel');
      el('btn-panel')?.classList.add('hidden');
    } else if (view === 'tab') {
      document.body.classList.add('mode-tab');
      el('btn-tab')?.classList.add('hidden');
    } else {
      document.body.classList.add('mode-popup');
    }
  }

  function setStatus(text, tone = '') {
    const node = el('status-text');
    node.textContent = text;
    node.className = tone;
  }

  function timeAgo(tsSec) {
    const diff = Math.max(0, Math.floor(Date.now() / 1000 - (tsSec || 0)));
    if (diff < 60) return 'Vừa xong';
    if (diff < 3600) return `${Math.floor(diff / 60)}p trước`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}g trước`;
    return `${Math.floor(diff / 86400)} ngày trước`;
  }

  function switchView(nextView) {
    state.view = nextView;
    el('list-view').classList.toggle('hidden', nextView !== 'list');
    el('reader-view').classList.toggle('hidden', nextView !== 'reader');
    el('sources-view').classList.toggle('hidden', nextView !== 'sources');
    el('sync-view')?.classList.toggle('hidden', nextView !== 'sync');
    el('toolbar').classList.toggle('hidden', nextView !== 'list');
  }

  async function loadDefaultSources() {
    const resp = await fetch(chrome.runtime.getURL('sources.default.json'));
    const defaults = await resp.json();
    return defaults
      .filter(s => s && s.url && s.type !== 'youtube')
      .map(s => ({
        name: s.name,
        url: s.url,
        url_hot: s.url_hot || '',
        region: s.region || 'intl',
        category: s.category || '',
        title_only: Boolean(s.title_only),
        enabled: true
      }));
  }

  async function loadState() {
    const data = await chrome.storage.local.get(Object.values(STORAGE_KEYS));
    state.articles = Array.isArray(data.tn_articles) ? data.tn_articles : [];
    state.bookmarks = new Set(Array.isArray(data.tn_bookmarks) ? data.tn_bookmarks : []);
    if (Array.isArray(data.tn_sources) && data.tn_sources.length > 0) {
      state.sources = data.tn_sources;
    } else {
      state.sources = await loadDefaultSources();
      await chrome.storage.local.set({ tn_sources: state.sources });
    }
    if (data.tn_gh_config && typeof data.tn_gh_config === 'object') {
      state.ghConfig = {
        owner: data.tn_gh_config.owner || '',
        repo: data.tn_gh_config.repo || 'tech-news-daily',
        branch: data.tn_gh_config.branch || 'main',
        token: data.tn_gh_config.token || ''
      };
    }
    fillSyncForm();
    if (data.tn_last_sync) {
      setStatus(`Cập nhật lần cuối: ${timeAgo(data.tn_last_sync / 1000)}`, 'ok');
    }
    renderSourceFilter();
    renderList();
  }

  function fillSyncForm() {
    if (!el('gh-owner')) return;
    el('gh-owner').value = state.ghConfig.owner || '';
    el('gh-repo').value = state.ghConfig.repo || 'tech-news-daily';
    el('gh-branch').value = state.ghConfig.branch || 'main';
    el('gh-token').value = state.ghConfig.token || '';
  }

  function showSyncLog(msg) {
    const box = el('sync-log');
    const txt = el('sync-log-text');
    if (box && txt) {
      box.classList.remove('hidden');
      txt.textContent = msg;
    }
  }

  async function pushArticlesToWeb(articlesToPush) {
    if (!state.ghConfig.owner || !state.ghConfig.repo || !state.ghConfig.token) {
      switchView('sync');
      fillSyncForm();
      showSyncLog('Chưa cấu hình GitHub. Hãy nhập Owner, Repo và PAT rồi bấm "Lưu cấu hình".');
      setStatus('Cần cấu hình GitHub trước khi đẩy lên Web.', 'warn');
      return;
    }
    if (!articlesToPush || articlesToPush.length === 0) {
      setStatus('Chưa có bài viết nào để đẩy. Hãy cào RSS hoặc cào tab trước.', 'warn');
      return;
    }
    const pushBtn = el('btn-push-web');
    const pushOneBtn = el('btn-push-one');
    const syncNowBtn = el('btn-sync-now');
    if (pushBtn) pushBtn.disabled = true;
    if (pushOneBtn) pushOneBtn.disabled = true;
    if (syncNowBtn) syncNowBtn.disabled = true;
    try {
      const res = await window.TNGithubSync.pushNewsToGithub(
        state.ghConfig,
        articlesToPush,
        (msg) => {
          setStatus(msg);
          showSyncLog(msg);
        }
      );
      const doneMsg = `Đã đẩy lên Web thành công! Tổng ${res.total} bài (+${res.added} mới, nâng cấp ${res.upgraded} full-text).`;
      setStatus(doneMsg, 'ok');
      showSyncLog(doneMsg);
    } catch (err) {
      const errMsg = `Lỗi đồng bộ GitHub: ${err.message}`;
      setStatus(errMsg, 'warn');
      showSyncLog(errMsg);
    } finally {
      if (pushBtn) pushBtn.disabled = false;
      if (pushOneBtn) pushOneBtn.disabled = false;
      if (syncNowBtn) syncNowBtn.disabled = false;
    }
  }

  async function persistArticles() {
    state.articles.sort((a, b) => (b.published_ts || 0) - (a.published_ts || 0));
    state.articles = state.articles.slice(0, MAX_STORED_ARTICLES);
    await chrome.storage.local.set({
      tn_articles: state.articles,
      tn_last_sync: Date.now()
    });
    chrome.runtime.sendMessage({ type: 'UPDATE_BADGE', count: state.articles.length }).catch(() => {});
  }

  function renderSourceFilter() {
    const select = el('source-select');
    const current = state.sourceFilter;
    select.innerHTML = '';
    const allOpt = document.createElement('option');
    allOpt.value = 'all';
    allOpt.textContent = 'Tất cả nguồn';
    select.appendChild(allOpt);

    const names = [...new Set(state.articles.map(a => a.source))].sort((a, b) => a.localeCompare(b));
    for (const name of names) {
      const opt = document.createElement('option');
      opt.value = name;
      opt.textContent = name;
      select.appendChild(opt);
    }
    select.value = names.includes(current) ? current : 'all';
    state.sourceFilter = select.value;
  }

  function getFilteredArticles() {
    const q = state.query.trim().toLowerCase();
    return state.articles.filter(item => {
      if (state.filter === 'vn' && item.region !== 'vn') return false;
      if (state.filter === 'intl' && item.region === 'vn') return false;
      if (state.filter === 'saved' && !state.bookmarks.has(item.id)) return false;
      if (state.sourceFilter !== 'all' && item.source !== state.sourceFilter) return false;
      if (q) {
        const hay = `${item.title || ''} ${item.summary || ''} ${item.source || ''} ${(item.cves || []).join(' ')}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }

  function renderList() {
    const container = el('article-list');
    const empty = el('empty-state');
    const filtered = getFilteredArticles();
    el('count-text').textContent = `${filtered.length} bài`;
    container.innerHTML = '';

    if (filtered.length === 0) {
      empty.classList.remove('hidden');
      return;
    }
    empty.classList.add('hidden');

    for (const item of filtered) {
      const card = document.createElement('article');
      card.className = 'card';
      card.addEventListener('click', () => openArticle(item));

      const meta = document.createElement('div');
      meta.className = 'card-meta';

      const metaLeft = document.createElement('div');
      metaLeft.className = 'meta-left';

      const srcPill = document.createElement('span');
      srcPill.className = 'source-pill';
      srcPill.textContent = item.source || 'RSS';
      metaLeft.appendChild(srcPill);

      const regTag = document.createElement('span');
      regTag.className = `region-tag ${item.region === 'vn' ? 'region-vn' : 'region-intl'}`;
      regTag.textContent = item.region === 'vn' ? 'VN' : 'INTL';
      metaLeft.appendChild(regTag);

      const timeNode = document.createElement('span');
      timeNode.textContent = timeAgo(item.published_ts);
      metaLeft.appendChild(timeNode);

      const bmBtn = document.createElement('button');
      const isSaved = state.bookmarks.has(item.id);
      bmBtn.className = `bm-btn ${isSaved ? 'saved' : ''}`;
      bmBtn.title = isSaved ? 'Bỏ lưu' : 'Lưu bài';
      bmBtn.textContent = isSaved ? '★' : '☆';
      bmBtn.addEventListener('click', async (ev) => {
        ev.stopPropagation();
        if (state.bookmarks.has(item.id)) state.bookmarks.delete(item.id);
        else state.bookmarks.add(item.id);
        await chrome.storage.local.set({ tn_bookmarks: [...state.bookmarks] });
        renderList();
      });

      meta.appendChild(metaLeft);
      meta.appendChild(bmBtn);

      const body = document.createElement('div');
      body.className = 'card-body';

      const textWrap = document.createElement('div');
      textWrap.className = 'card-text';

      const title = document.createElement('h3');
      title.className = 'card-title';
      title.textContent = item.title;
      textWrap.appendChild(title);

      if (item.summary || item.core_takeaway) {
        const sum = document.createElement('p');
        sum.className = 'card-summary';
        sum.textContent = item.core_takeaway || item.summary;
        textWrap.appendChild(sum);
      }

      body.appendChild(textWrap);

      if (item.thumbnail && /^https?:\/\//i.test(item.thumbnail)) {
        const img = document.createElement('img');
        img.className = 'card-thumb';
        img.src = item.thumbnail;
        img.loading = 'lazy';
        img.alt = '';
        img.addEventListener('error', () => img.remove());
        body.appendChild(img);
      }

      card.appendChild(meta);
      card.appendChild(body);

      const badges = [];
      if (item.scraped_full) {
        const okBadge = document.createElement('span');
        okBadge.className = 'scraped-badge';
        okBadge.textContent = `Full text • ${item.reading_time_mins || 1}p đọc`;
        badges.push(okBadge);
      }
      if (Array.isArray(item.cves)) {
        for (const cve of item.cves.slice(0, 3)) {
          const b = document.createElement('span');
          b.className = 'cve-badge';
          b.textContent = cve;
          badges.push(b);
        }
      }
      if (badges.length) {
        const row = document.createElement('div');
        row.className = 'badge-row';
        badges.forEach(b => row.appendChild(b));
        card.appendChild(row);
      }

      container.appendChild(card);
    }
  }

  function renderReaderContent(item, warningText = '') {
    const body = el('reader-body');
    body.innerHTML = '';

    const title = document.createElement('h2');
    title.className = 'reader-title';
    title.textContent = item.title;
    body.appendChild(title);

    const meta = document.createElement('div');
    meta.className = 'reader-meta';
    meta.textContent = `${item.source || 'RSS'} • ${timeAgo(item.published_ts)} • ~${item.reading_time_mins || 1} phút đọc`;
    body.appendChild(meta);

    if (item.cves && item.cves.length) {
      const cveRow = document.createElement('div');
      cveRow.className = 'badge-row';
      cveRow.style.marginBottom = '10px';
      item.cves.forEach(c => {
        const b = document.createElement('span');
        b.className = 'cve-badge';
        b.textContent = c;
        cveRow.appendChild(b);
      });
      body.appendChild(cveRow);
    }

    if (warningText) {
      const warn = document.createElement('div');
      warn.className = 'warn-box';
      warn.textContent = warningText;
      body.appendChild(warn);
    }

    if (item.thumbnail && /^https?:\/\//i.test(item.thumbnail)) {
      const img = document.createElement('img');
      img.className = 'reader-thumb';
      img.src = item.thumbnail;
      img.alt = '';
      img.addEventListener('error', () => img.remove());
      body.appendChild(img);
    }

    if (item.core_takeaway || (item.highlights && item.highlights.length)) {
      const box = document.createElement('div');
      box.className = 'summary-box';
      const h4 = document.createElement('h4');
      h4.textContent = 'Tóm tắt nhanh (Client-side NLP)';
      box.appendChild(h4);

      if (item.core_takeaway) {
        const p = document.createElement('p');
        p.textContent = item.core_takeaway;
        box.appendChild(p);
      }

      if (Array.isArray(item.highlights) && item.highlights.length > 1) {
        const ul = document.createElement('ul');
        for (const hi of item.highlights) {
          const li = document.createElement('li');
          li.textContent = hi;
          ul.appendChild(li);
        }
        box.appendChild(ul);
      }
      body.appendChild(box);
    }

    const contentWrap = document.createElement('div');
    contentWrap.className = 'article-content';

    if (Array.isArray(item.paragraphs) && item.paragraphs.length > 0) {
      for (const block of item.paragraphs) {
        const node = document.createElement(block.tag === 'h2' || block.tag === 'h3' ? block.tag : 'p');
        node.textContent = block.text;
        contentWrap.appendChild(node);
      }
    } else if (item.content) {
      item.content.split(/\n{2,}/).forEach(chunk => {
        const t = chunk.trim();
        if (!t) return;
        const p = document.createElement('p');
        p.textContent = t;
        contentWrap.appendChild(p);
      });
    } else if (item.summary) {
      const p = document.createElement('p');
      p.textContent = item.summary;
      contentWrap.appendChild(p);
    }

    body.appendChild(contentWrap);
  }

  async function scrapeAndUpdateArticle(item, force = false) {
    if (!force && (item.scraped_full || item.title_only)) return '';
    setStatus(`Đang cào nội dung: ${item.source}...`);
    try {
      const res = await window.TNScraper.scrapeArticle(item.link);
      if (res.skipped) {
        return 'Nguồn mạng xã hội — bỏ qua cào full text để tiết kiệm tài nguyên.';
      }
      if (res.blocked) {
        return res.error || 'Trang chặn bot. Hãy mở gốc rồi bấm "⌖ Cào tab hiện tại".';
      }
      if (res.text && res.text.length >= 100) {
        item.content = res.text;
        item.paragraphs = res.paragraphs;
        if (!item.thumbnail && res.thumbnail) item.thumbnail = res.thumbnail;
        item.scraped_full = true;
        const sumObj = window.TNSummarizer.summarize(item.title, res.text, item.summary, 4);
        item.core_takeaway = sumObj.coreTakeaway;
        item.highlights = sumObj.highlights;
        item.cves = sumObj.cves;
        item.reading_time_mins = sumObj.readingTimeMins;
        await persistArticles();
        setStatus(`Đã cào xong toàn văn (${sumObj.wordCount} từ).`, 'ok');
        return '';
      }
      return 'Trang này có quá ít văn bản (có thể render bằng JS). Bạn có thể mở gốc và bấm "⌖ Cào tab hiện tại".';
    } catch (e) {
      setStatus(`Lỗi cào bài: ${e.message}`, 'warn');
      return `Không tải được nội dung (${e.message}). Hãy thử mở trang gốc rồi bấm "⌖ Cào tab hiện tại".`;
    }
  }

  async function openArticle(item) {
    state.currentArticle = item;
    switchView('reader');
    renderReaderContent(item, item.scraped_full ? '' : 'Đang tự động cào nội dung đầy đủ...');
    const warning = await scrapeAndUpdateArticle(item, false);
    if (state.currentArticle && state.currentArticle.id === item.id) {
      renderReaderContent(item, warning);
    }
  }

  async function fetchAllFeeds() {
    const active = state.sources.filter(s => s.enabled !== false && s.url);
    if (active.length === 0) {
      setStatus('Chưa bật nguồn RSS nào.', 'warn');
      return;
    }

    const btn = el('btn-fetch-all');
    btn.disabled = true;
    setStatus(`Đang cào ${active.length} nguồn RSS bằng IP trình duyệt...`);

    const byId = new Map(state.articles.map(a => [a.id, a]));
    let okCount = 0;
    let failCount = 0;
    let newCount = 0;

    let idx = 0;
    async function worker() {
      while (idx < active.length) {
        const current = active[idx++];
        try {
          const items = await window.TNScraper.fetchRssFeed(current);
          okCount++;
          for (const it of items) {
            if (!byId.has(it.id)) {
              byId.set(it.id, it);
              newCount++;
            } else {
              // Keep already scraped full text if exists
              const old = byId.get(it.id);
              if (!old.thumbnail && it.thumbnail) old.thumbnail = it.thumbnail;
            }
          }
          setStatus(`Đã quét ${okCount + failCount}/${active.length} nguồn (${newCount} bài mới)...`);
        } catch (err) {
          failCount++;
          console.warn(`[TND] Lỗi nguồn ${current.name}:`, err.message);
        }
      }
    }

    const workers = Array.from({ length: Math.min(FETCH_CONCURRENCY, active.length) }, () => worker());
    await Promise.all(workers);

    state.articles = [...byId.values()];
    await persistArticles();
    renderSourceFilter();
    renderList();

    btn.disabled = false;
    setStatus(`Hoàn tất: ${okCount}/${active.length} nguồn OK, +${newCount} bài mới${failCount ? `, ${failCount} lỗi` : ''}.`, failCount ? 'warn' : 'ok');
  }

  async function crawlCurrentTabAction() {
    const btn = el('btn-crawl-tab');
    btn.disabled = true;
    setStatus('Đang trích xuất nội dung trực tiếp từ tab hiện tại...');
    try {
      const article = await window.TNScraper.crawlActiveTab();
      const idx = state.articles.findIndex(a => a.id === article.id);
      if (idx >= 0) state.articles[idx] = article;
      else state.articles.unshift(article);
      await persistArticles();
      renderSourceFilter();
      renderList();
      state.currentArticle = article;
      switchView('reader');
      renderReaderContent(article);
      setStatus(`Đã cào tab hiện tại: ${article.title.slice(0, 40)}...`, 'ok');
    } catch (e) {
      setStatus(`Lỗi cào tab: ${e.message}`, 'warn');
    } finally {
      btn.disabled = false;
    }
  }

  function exportJson() {
    const payload = {
      generated_at: new Date().toISOString(),
      total: state.articles.length,
      engine: 'Tech News Daily Browser Extension (MV3 Local Scraper)',
      items: state.articles,
      trending: []
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'news.json';
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    setStatus(`Đã xuất ${state.articles.length} bài ra news.json`, 'ok');
  }

  function renderSourcesView() {
    const wrap = el('sources-list');
    wrap.innerHTML = '';
    state.sources.forEach((src, i) => {
      const row = document.createElement('div');
      row.className = 'source-item';

      const info = document.createElement('div');
      info.className = 'source-item-info';

      const name = document.createElement('div');
      name.className = 'source-item-name';
      name.textContent = `${src.name} (${src.region === 'vn' ? 'VN' : 'INTL'})`;

      const url = document.createElement('div');
      url.className = 'source-item-url';
      url.textContent = src.url;

      info.appendChild(name);
      info.appendChild(url);

      const controls = document.createElement('div');
      controls.className = 'top-actions';

      const toggle = document.createElement('button');
      toggle.className = `btn ${src.enabled !== false ? 'btn-primary' : ''}`;
      toggle.textContent = src.enabled !== false ? 'Bật' : 'Tắt';
      toggle.addEventListener('click', async () => {
        src.enabled = src.enabled === false;
        await chrome.storage.local.set({ tn_sources: state.sources });
        renderSourcesView();
      });

      const del = document.createElement('button');
      del.className = 'btn';
      del.textContent = 'Xóa';
      del.addEventListener('click', async () => {
        state.sources.splice(i, 1);
        await chrome.storage.local.set({ tn_sources: state.sources });
        renderSourcesView();
      });

      controls.appendChild(toggle);
      controls.appendChild(del);
      row.appendChild(info);
      row.appendChild(controls);
      wrap.appendChild(row);
    });
  }

  function bindEvents() {
    el('btn-fetch-all').addEventListener('click', fetchAllFeeds);
    el('btn-crawl-tab').addEventListener('click', crawlCurrentTabAction);
    el('btn-push-web').addEventListener('click', () => pushArticlesToWeb(state.articles));
    el('btn-push-one').addEventListener('click', () => {
      if (state.currentArticle) pushArticlesToWeb([state.currentArticle]);
    });
    el('btn-export').addEventListener('click', exportJson);

    el('btn-sync-view').addEventListener('click', () => {
      fillSyncForm();
      switchView('sync');
    });
    el('btn-sync-back').addEventListener('click', () => switchView('list'));

    el('sync-config-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      state.ghConfig = {
        owner: el('gh-owner').value.trim(),
        repo: el('gh-repo').value.trim() || 'tech-news-daily',
        branch: el('gh-branch').value.trim() || 'main',
        token: el('gh-token').value.trim()
      };
      await chrome.storage.local.set({ tn_gh_config: state.ghConfig });
      showSyncLog('Đã lưu cấu hình GitHub thành công.');
      setStatus('Đã lưu cấu hình đồng bộ GitHub.', 'ok');
    });

    el('btn-sync-now').addEventListener('click', async () => {
      state.ghConfig = {
        owner: el('gh-owner').value.trim(),
        repo: el('gh-repo').value.trim() || 'tech-news-daily',
        branch: el('gh-branch').value.trim() || 'main',
        token: el('gh-token').value.trim()
      };
      await chrome.storage.local.set({ tn_gh_config: state.ghConfig });
      await fetchAllFeeds();
      await pushArticlesToWeb(state.articles);
    });

    el('btn-pull-sources').addEventListener('click', async () => {
      try {
        setStatus('Đang kéo sources.json từ GitHub...');
        const synced = await window.TNGithubSync.pullSourcesFromGithub(state.ghConfig);
        state.sources = synced;
        await chrome.storage.local.set({ tn_sources: state.sources });
        const msg = `Đã đồng bộ ${synced.length} nguồn từ sources.json trên GitHub.`;
        setStatus(msg, 'ok');
        showSyncLog(msg);
      } catch (err) {
        const msg = `Lỗi kéo sources.json: ${err.message}`;
        setStatus(msg, 'warn');
        showSyncLog(msg);
      }
    });

    el('btn-panel').addEventListener('click', () => {
      chrome.runtime.sendMessage({ type: 'OPEN_SIDE_PANEL' }, (res) => {
        if (!res || !res.ok) {
          chrome.tabs.create({ url: chrome.runtime.getURL('popup.html?view=tab') });
        }
      });
    });

    el('btn-tab').addEventListener('click', () => {
      chrome.tabs.create({ url: chrome.runtime.getURL('popup.html?view=tab') });
    });

    el('btn-sources').addEventListener('click', () => {
      renderSourcesView();
      switchView('sources');
    });

    el('btn-sources-back').addEventListener('click', () => switchView('list'));
    el('btn-back').addEventListener('click', () => {
      switchView('list');
      renderList();
    });

    el('btn-rescrape').addEventListener('click', async () => {
      if (!state.currentArticle) return;
      const warn = await scrapeAndUpdateArticle(state.currentArticle, true);
      renderReaderContent(state.currentArticle, warn);
    });

    el('btn-open-orig').addEventListener('click', () => {
      if (state.currentArticle?.link) {
        chrome.tabs.create({ url: state.currentArticle.link });
      }
    });

    el('btn-copy-md').addEventListener('click', async () => {
      const a = state.currentArticle;
      if (!a) return;
      const lines = [
        `# ${a.title}`,
        `- Nguồn: ${a.source}`,
        `- Link: ${a.link}`,
        ''
      ];
      if (a.core_takeaway) lines.push(`> ${a.core_takeaway}`, '');
      if (a.highlights && a.highlights.length) {
        lines.push('## Điểm chính');
        a.highlights.forEach(h => lines.push(`- ${h}`));
        lines.push('');
      }
      if (a.content) lines.push('## Nội dung', a.content);
      try {
        await navigator.clipboard.writeText(lines.join('\n'));
        setStatus('Đã copy bài viết dạng Markdown!', 'ok');
      } catch {
        setStatus('Không thể truy cập clipboard.', 'warn');
      }
    });

    document.querySelectorAll('.tab').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.filter = btn.dataset.filter || 'all';
        renderList();
      });
    });

    el('search-input').addEventListener('input', (ev) => {
      state.query = ev.target.value || '';
      renderList();
    });

    el('source-select').addEventListener('change', (ev) => {
      state.sourceFilter = ev.target.value || 'all';
      renderList();
    });

    el('add-source-form').addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const name = el('src-name').value.trim();
      const url = el('src-url').value.trim();
      const region = el('src-region').value;
      if (!name || !url) return;
      state.sources.unshift({ name, url, region, url_hot: '', category: '', title_only: false, enabled: true });
      await chrome.storage.local.set({ tn_sources: state.sources });
      el('src-name').value = '';
      el('src-url').value = '';
      renderSourcesView();
      setStatus(`Đã thêm nguồn: ${name}`, 'ok');
    });

    el('btn-reset-sources').addEventListener('click', async () => {
      state.sources = await loadDefaultSources();
      await chrome.storage.local.set({ tn_sources: state.sources });
      renderSourcesView();
      setStatus('Đã khôi phục danh sách nguồn mặc định.', 'ok');
    });
  }

  detectViewMode();
  bindEvents();
  loadState();
})();
