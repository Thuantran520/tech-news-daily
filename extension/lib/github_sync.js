/**
 * github_sync.js — Đồng bộ dữ liệu từ Extension (IP thật của máy tính) thẳng lên GitHub repo
 * để Web/PWA trên điện thoại (GitHub Pages / Vercel) luôn có tin mới mà không bị chặn bot.
 */
(function (global) {
  'use strict';

  const GITHUB_API = 'https://api.github.com';

  function utf8ToBase64(str) {
    const bytes = new TextEncoder().encode(str);
    let binary = '';
    const chunkSize = 0x8000;
    for (let i = 0; i < bytes.length; i += chunkSize) {
      binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunkSize));
    }
    return btoa(binary);
  }

  function base64ToUtf8(b64) {
    const clean = (b64 || '').replace(/\s+/g, '');
    const binary = atob(clean);
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) {
      bytes[i] = binary.charCodeAt(i);
    }
    return new TextDecoder('utf-8').decode(bytes);
  }

  function makeHeaders(token) {
    const h = {
      'Accept': 'application/vnd.github.v3+json',
      'Content-Type': 'application/json'
    };
    if (token) {
      h['Authorization'] = `Bearer ${token}`;
    }
    return h;
  }

  async function getFileMeta(cfg, path) {
    const url = `${GITHUB_API}/repos/${encodeURIComponent(cfg.owner)}/${encodeURIComponent(cfg.repo)}/contents/${path}?ref=${encodeURIComponent(cfg.branch || 'main')}`;
    const resp = await fetch(url, { headers: makeHeaders(cfg.token) });
    if (resp.status === 404) return null;
    if (!resp.ok) {
      const errText = await resp.text().catch(() => '');
      throw new Error(`GitHub GET ${path} lỗi HTTP ${resp.status}: ${errText.slice(0, 120)}`);
    }
    return await resp.json();
  }

  async function putFile(cfg, path, contentStr, message) {
    const existing = await getFileMeta(cfg, path);
    const url = `${GITHUB_API}/repos/${encodeURIComponent(cfg.owner)}/${encodeURIComponent(cfg.repo)}/contents/${path}`;
    const body = {
      message: message || `Update ${path} via Tech News Extension`,
      content: utf8ToBase64(contentStr),
      branch: cfg.branch || 'main'
    };
    if (existing && existing.sha) {
      body.sha = existing.sha;
    }
    const resp = await fetch(url, {
      method: 'PUT',
      headers: makeHeaders(cfg.token),
      body: JSON.stringify(body)
    });
    if (!resp.ok) {
      const errText = await resp.text().catch(() => '');
      throw new Error(`GitHub PUT ${path} lỗi HTTP ${resp.status}: ${errText.slice(0, 160)}`);
    }
    return await resp.json();
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /**
   * Chuẩn hóa bài viết từ Extension sang đúng schema `data/news.json` của Web/PWA chính.
   */
  function toWebArticleSchema(item) {
    let htmlContent = null;
    if (Array.isArray(item.paragraphs) && item.paragraphs.length > 0) {
      htmlContent = item.paragraphs
        .map(b => {
          const tag = (b.tag === 'h2' || b.tag === 'h3') ? b.tag : 'p';
          return `<${tag}>${escapeHtml(b.text)}</${tag}>`;
        })
        .join('\n');
    } else if (item.content && typeof item.content === 'string') {
      htmlContent = item.content.includes('<p>')
        ? item.content
        : item.content
            .split(/\n{2,}/)
            .map(p => p.trim())
            .filter(Boolean)
            .map(p => `<p>${escapeHtml(p)}</p>`)
            .join('\n');
    }

    const publishedTs = item.published_ts || Math.floor(Date.now() / 1000);
    const publishedIso = item.published || new Date(publishedTs * 1000).toISOString();
    const highlights = Array.isArray(item.highlights) ? item.highlights : [];
    const summary = item.core_takeaway || item.summary || '';

    return {
      id: item.id,
      title: item.title,
      link: item.link,
      summary,
      content: htmlContent,
      core_takeaway: item.core_takeaway || summary,
      source: item.source || 'Web',
      region: item.region || 'intl',
      published: publishedIso,
      published_ts: publishedTs,
      published_is_estimated: Boolean(item.published_is_estimated),
      original_title: item.original_title || item.title,
      original_summary: item.original_summary || item.summary || '',
      original_content: item.original_content || htmlContent,
      video_id: null,
      thumbnail: item.thumbnail || null,
      highlights,
      highlights_en: Array.isArray(item.highlights_en) ? item.highlights_en : [],
      has_ai_summary: Boolean(item.has_ai_summary),
      type: item.type || 'rss',
      title_only: Boolean(item.title_only),
      color: item.color || '',
      custom_icon: item.custom_icon || '',
      glow_intensity: 0.5,
      glow_fill: false,
      is_english_learning: false,
      reading_paragraphs: Array.isArray(item.reading_paragraphs) ? item.reading_paragraphs : [],
      listening_lines: [],
      human_feedback: 0,
      is_trained: false,
      heuristic_algo: 'Extension-TextRank',
      reading_time_mins: item.reading_time_mins || 1,
      scraped_full: Boolean(htmlContent),
      synced_by: 'chrome-extension'
    };
  }

  /**
   * Merge bài mới từ Extension với `data/news.json` hiện có trên GitHub.
   * Giữ lại các bài còn trong cửa sổ 4 ngày & không ghi đè bản đã được Python/AI làm giàu nếu bản mới rỗng.
   */
  async function pullExistingNews(cfg) {
    try {
      const meta = await getFileMeta(cfg, 'data/news.json');
      if (!meta || !meta.content) return { items: [], trending: [] };
      const parsed = JSON.parse(base64ToUtf8(meta.content));
      return {
        items: Array.isArray(parsed.items) ? parsed.items : [],
        trending: Array.isArray(parsed.trending) ? parsed.trending : []
      };
    } catch {
      return { items: [], trending: [] };
    }
  }

  async function pullSourcesFromGithub(cfg) {
    const meta = await getFileMeta(cfg, 'sources.json');
    if (!meta || !meta.content) {
      throw new Error('Không tìm thấy sources.json trên GitHub.');
    }
    const list = JSON.parse(base64ToUtf8(meta.content));
    if (!Array.isArray(list)) {
      throw new Error('sources.json không đúng định dạng mảng.');
    }
    return list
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

  async function pushNewsToGithub(cfg, extensionArticles, onProgress) {
    if (!cfg.owner || !cfg.repo || !cfg.token) {
      throw new Error('Vui lòng nhập đầy đủ GitHub Owner, Repo và Token (PAT) trong mục ☁ Sync.');
    }

    if (onProgress) onProgress('Đang tải data/news.json hiện có từ GitHub để gộp tin...');
    const existing = await pullExistingNews(cfg);

    const byLink = new Map();
    for (const old of existing.items) {
      if (old && old.link) byLink.set(old.link, old);
    }

    let added = 0;
    let upgraded = 0;
    for (const raw of extensionArticles) {
      const norm = toWebArticleSchema(raw);
      if (!norm.link) continue;
      if (!byLink.has(norm.link)) {
        byLink.set(norm.link, norm);
        added++;
      } else {
        const prev = byLink.get(norm.link);
        // Nếu bài cũ trên GitHub chưa có content (bị bot-block trên CI) mà Extension cào được -> nâng cấp!
        const prevHasContent = Boolean(prev.content && String(prev.content).length > 100);
        const newHasContent = Boolean(norm.content && String(norm.content).length > 100);
        if (!prevHasContent && newHasContent) {
          byLink.set(norm.link, {
            ...prev,
            content: norm.content,
            original_content: prev.original_content || norm.original_content,
            thumbnail: prev.thumbnail || norm.thumbnail,
            highlights: (prev.highlights && prev.highlights.length) ? prev.highlights : norm.highlights,
            summary: prev.summary || norm.summary,
            scraped_full: true,
            synced_by: 'chrome-extension'
          });
          upgraded++;
        } else if (!prev.thumbnail && norm.thumbnail) {
          prev.thumbnail = norm.thumbnail;
        }
      }
    }

    // Giữ bài trong 4 ngày gần nhất (tối đa 220 bài để file gọn cho điện thoại tải nhanh)
    const cutoffTs = Math.floor(Date.now() / 1000) - 4 * 86400;
    const mergedItems = [...byLink.values()]
      .filter(a => (a.published_ts || 0) >= cutoffTs)
      .sort((a, b) => (b.published_ts || 0) - (a.published_ts || 0))
      .slice(0, 220);

    const scrapedFullCount = mergedItems.filter(i => i.content).length;
    const estimatedCount = mergedItems.filter(i => i.published_is_estimated).length;

    const payload = {
      generated_at: new Date().toISOString(),
      total: mergedItems.length,
      scraped_full: scrapedFullCount,
      estimated_dates: estimatedCount,
      engine: 'Hybrid Web + Chrome Extension Anti-Bot Crawler',
      items: mergedItems,
      trending: existing.trending
    };

    const jsonStr = JSON.stringify(payload, null, 2);
    const jsStr = `window.__TECH_NEWS_DATA__ = ${JSON.stringify(payload)};\n`;
    const commitMsg = `📰 Extension sync: +${added} bài mới, nâng cấp ${upgraded} bài full-text`;

    if (onProgress) onProgress('Đang đẩy data/news.json lên GitHub...');
    await putFile(cfg, 'data/news.json', jsonStr, commitMsg);

    if (onProgress) onProgress('Đang đẩy data/news.js lên GitHub...');
    await putFile(cfg, 'data/news.js', jsStr, commitMsg);

    return {
      total: mergedItems.length,
      added,
      upgraded,
      scrapedFullCount
    };
  }

  global.TNGithubSync = {
    pushNewsToGithub,
    pullSourcesFromGithub,
    toWebArticleSchema
  };
})(typeof window !== 'undefined' ? window : self);
