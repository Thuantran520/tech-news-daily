/**
 * scraper.js — Browser-native RSS & full-article scraper for Tech News Daily Extension.
 * Runs with the user's real browser IP & Chrome TLS stack + MV3 host_permissions (no CORS).
 */
(function (global) {
  'use strict';

  const BOT_BLOCK_RE = /(just a moment\.\.\.|checking your browser before accessing|attention required!\s*\|\s*cloudflare|cf-browser-verification|__cf_chl_opt|enable javascript and cookies to continue|access denied|you have been blocked|verify you are human|are you a robot|px-captcha|datadome|incapsula incident id|error 1020)/i;
  const TRACKING_PARAMS = new Set([
    'utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content',
    'fbclid', 'gclid', 'ref', 'mc_cid', 'mc_eid', 'ocid'
  ]);
  const SOCIAL_HOSTS = ['facebook.com', 'twitter.com', 'x.com', 'reddit.com', 't.me', 'instagram.com', 'tiktok.com'];
  const REMOVE_SELECTORS = [
    'script', 'style', 'noscript', 'iframe', 'svg', 'canvas', 'form', 'button',
    'nav', 'header', 'footer', 'aside', '.sidebar', '.advertisement', '.ads', '.ad-container',
    '.cookie-banner', '.newsletter', '.related-posts', '.share-buttons', '.comments', '#comments'
  ].join(',');

  function canonicalizeUrl(rawUrl) {
    try {
      const u = new URL(rawUrl);
      for (const k of [...u.searchParams.keys()]) {
        if (TRACKING_PARAMS.has(k.toLowerCase()) || k.toLowerCase().startsWith('utm_')) {
          u.searchParams.delete(k);
        }
      }
      u.hash = '';
      return u.toString();
    } catch {
      return (rawUrl || '').trim();
    }
  }

  function hashId(str) {
    let h1 = 0xdeadbeef ^ str.length;
    let h2 = 0x41c6ce57 ^ str.length;
    for (let i = 0; i < str.length; i++) {
      const ch = str.charCodeAt(i);
      h1 = Math.imul(h1 ^ ch, 2654435761);
      h2 = Math.imul(h2 ^ ch, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return ((h2 >>> 0).toString(16).padStart(8, '0') + (h1 >>> 0).toString(16).padStart(8, '0'));
  }

  function isBotBlockedHtml(text, status = 200) {
    if (status === 401 || status === 403 || status === 429 || status === 503) {
      if (!text) return true;
      if (BOT_BLOCK_RE.test(text.slice(0, 6000))) return true;
      if ((status === 403 || status === 429) && text.trim().length < 2500) return true;
    }
    if (!text) return false;
    const sample = text.slice(0, 5000);
    if (text.trim().length < 15000 && BOT_BLOCK_RE.test(sample)) return true;
    const titleMatch = sample.match(/<title[^>]*>([\s\S]*?)<\/title>/i);
    if (titleMatch) {
      const t = titleMatch[1].trim().toLowerCase();
      if (t.includes('just a moment') || t.includes('attention required') || t.includes('access denied') || t.includes('verify you are human')) {
        return true;
      }
    }
    return false;
  }

  async function fetchWithTimeout(url, options = {}, timeoutMs = 15000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      return await fetch(url, {
        ...options,
        signal: controller.signal,
        credentials: 'omit',
        redirect: 'follow'
      });
    } finally {
      clearTimeout(timer);
    }
  }

  function stripHtml(rawHtml) {
    if (!rawHtml) return '';
    const doc = new DOMParser().parseFromString(rawHtml, 'text/html');
    return (doc.body.textContent || '').replace(/\s+/g, ' ').trim();
  }

  function parseDateSafe(rawDate) {
    if (!rawDate) return { ts: Date.now() / 1000, estimated: true };
    const parsed = Date.parse(rawDate.trim());
    if (!Number.isNaN(parsed)) {
      const now = Date.now();
      // Guard against feeds with future timestamps
      const clamped = parsed > now + 5 * 60 * 1000 ? now : parsed;
      return { ts: clamped / 1000, estimated: false };
    }
    return { ts: Date.now() / 1000, estimated: true };
  }

  function extractThumbFromNode(node, rawSummaryHtml, baseUrl) {
    const resolve = (val) => {
      if (!val) return '';
      val = val.trim();
      if (val.startsWith('data:')) return '';
      try {
        return new URL(val, baseUrl).toString();
      } catch {
        return val;
      }
    };

    const mediaNodes = node.getElementsByTagNameNS('*', 'content');
    for (const m of mediaNodes) {
      const u = m.getAttribute('url');
      const med = (m.getAttribute('medium') || '').toLowerCase();
      if (u && (med === 'image' || /\.(jpg|jpeg|png|webp|gif)(\?|$)/i.test(u))) {
        return resolve(u);
      }
    }
    const thumbNodes = node.getElementsByTagNameNS('*', 'thumbnail');
    if (thumbNodes.length > 0 && thumbNodes[0].getAttribute('url')) {
      return resolve(thumbNodes[0].getAttribute('url'));
    }
    const enclosures = node.getElementsByTagName('enclosure');
    for (const enc of enclosures) {
      const u = enc.getAttribute('url');
      const t = (enc.getAttribute('type') || '').toLowerCase();
      if (u && (t.startsWith('image/') || /\.(jpg|jpeg|png|webp|gif)(\?|$)/i.test(u))) {
        return resolve(u);
      }
    }
    if (rawSummaryHtml) {
      const imgMatch = rawSummaryHtml.match(/<img[^>]+src=["']([^"']+)["']/i);
      if (imgMatch) return resolve(imgMatch[1]);
    }
    return '';
  }

  function getFirstText(parent, tags) {
    for (const tag of tags) {
      const el = parent.getElementsByTagName(tag)[0];
      if (el && el.textContent && el.textContent.trim()) {
        return el.textContent.trim();
      }
    }
    return '';
  }

  function parseFeedXml(xmlText, source) {
    const doc = new DOMParser().parseFromString(xmlText, 'text/xml');
    if (doc.querySelector('parsererror')) {
      throw new Error('XML RSS/Atom không hợp lệ');
    }

    const items = [];
    const rssItems = Array.from(doc.getElementsByTagName('item'));
    const atomEntries = rssItems.length ? [] : Array.from(doc.getElementsByTagName('entry'));
    const nodes = rssItems.length ? rssItems : atomEntries;
    const isAtom = atomEntries.length > 0;
    const maxPerFeed = 12;

    for (const node of nodes.slice(0, maxPerFeed)) {
      const title = stripHtml(getFirstText(node, ['title']));
      let link = '';
      if (isAtom) {
        const links = Array.from(node.getElementsByTagName('link'));
        const alt = links.find(l => (l.getAttribute('rel') || 'alternate') === 'alternate');
        link = (alt || links[0])?.getAttribute('href') || '';
      } else {
        link = getFirstText(node, ['link', 'guid']);
      }
      link = canonicalizeUrl(link);
      if (!title || !link || !/^https?:\/\//i.test(link)) continue;

      const rawSummary = getFirstText(node, isAtom ? ['summary', 'content'] : ['description', 'content:encoded']);
      const summary = stripHtml(rawSummary).slice(0, 600);
      const rawDate = getFirstText(node, isAtom ? ['published', 'updated'] : ['pubDate', 'dc:date', 'published', 'updated']);
      const { ts, estimated } = parseDateSafe(rawDate);
      const thumbnail = extractThumbFromNode(node, rawSummary, link);

      const sumObj = global.TNSummarizer
        ? global.TNSummarizer.summarize(title, summary, summary, 3)
        : { coreTakeaway: summary, highlights: [], cves: [], readingTimeMins: 1 };

      items.push({
        id: hashId(link),
        title,
        link,
        summary,
        content: null,
        core_takeaway: sumObj.coreTakeaway,
        highlights: sumObj.highlights,
        cves: sumObj.cves,
        reading_time_mins: sumObj.readingTimeMins,
        source: source.name,
        region: source.region || 'intl',
        category: source.category || '',
        type: 'rss',
        title_only: Boolean(source.title_only),
        thumbnail,
        published: new Date(ts * 1000).toISOString(),
        published_ts: ts,
        published_is_estimated: estimated,
        scraped_full: false
      });
    }
    return items;
  }

  async function fetchRssFeed(source) {
    const urls = [source.url];
    if (source.url_hot && source.url_hot !== source.url) {
      urls.push(source.url_hot);
    }
    const collected = [];
    const seen = new Set();

    for (const url of urls) {
      const resp = await fetchWithTimeout(url, {
        headers: {
          'Accept': 'application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.5',
          'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7'
        }
      }, 15000);

      if (!resp.ok) {
        throw new Error(`HTTP ${resp.status} khi tải ${new URL(url).hostname}`);
      }
      const text = await resp.text();
      if (isBotBlockedHtml(text, resp.status)) {
        throw new Error(`Bị chặn bot (Cloudflare/WAF) tại ${new URL(url).hostname}`);
      }
      const entries = parseFeedXml(text, source);
      for (const e of entries) {
        if (!seen.has(e.id)) {
          seen.add(e.id);
          collected.push(e);
        }
      }
    }
    return collected;
  }

  function extractArticleFromDocument(doc, url) {
    // 1. Metadata image
    let thumbnail = '';
    const metaImg = doc.querySelector('meta[property="og:image"], meta[name="twitter:image"], meta[property="og:image:secure_url"]');
    if (metaImg && metaImg.getAttribute('content')) {
      try {
        thumbnail = new URL(metaImg.getAttribute('content'), url).toString();
      } catch {
        thumbnail = metaImg.getAttribute('content');
      }
    }

    const title = (
      doc.querySelector('meta[property="og:title"]')?.getAttribute('content') ||
      doc.querySelector('h1')?.textContent ||
      doc.title ||
      ''
    ).replace(/\s+/g, ' ').trim();

    // 2. Clone body so cleanup doesn't mutate caller DOM (e.g. live tab)
    const clone = doc.body ? doc.body.cloneNode(true) : null;
    if (!clone) return { title, text: '', paragraphs: [], thumbnail };

    clone.querySelectorAll(REMOVE_SELECTORS).forEach(el => el.remove());

    // 3. Score candidate containers for highest paragraph density
    const selectors = [
      'article',
      '[itemprop="articleBody"]',
      '.article-content',
      '.article-body',
      '.post-content',
      '.entry-content',
      '.story-body',
      'main',
      '#content'
    ];
    let bestContainer = null;
    let bestScore = 0;

    for (const sel of selectors) {
      for (const el of clone.querySelectorAll(sel)) {
        const paras = Array.from(el.querySelectorAll('p')).map(p => (p.textContent || '').trim()).filter(t => t.length >= 40);
        const charLen = paras.reduce((acc, t) => acc + t.length, 0);
        const linkLen = Array.from(el.querySelectorAll('a')).reduce((acc, a) => acc + (a.textContent || '').length, 0);
        const density = charLen > 0 ? Math.max(0.1, 1 - linkLen / Math.max(charLen, 1)) : 0;
        const score = charLen * density;
        if (score > bestScore) {
          bestScore = score;
          bestContainer = el;
        }
      }
    }

    const root = bestContainer || clone;
    const rawBlocks = Array.from(root.querySelectorAll('h2, h3, p, li'))
      .map(el => ({
        tag: el.tagName.toLowerCase(),
        text: (el.textContent || '').replace(/\s+/g, ' ').trim()
      }))
      .filter(b => {
        if (b.tag === 'h2' || b.tag === 'h3') return b.text.length >= 8 && b.text.length <= 180;
        return b.text.length >= 35;
      });

    // Deduplicate consecutive identical blocks
    const paragraphs = [];
    const seenTexts = new Set();
    for (const b of rawBlocks) {
      if (!seenTexts.has(b.text)) {
        seenTexts.add(b.text);
        paragraphs.push(b);
      }
    }

    const fullText = paragraphs.map(p => p.text).join('\n\n');
    return { title, text: fullText, paragraphs, thumbnail };
  }

  function isSocialHost(url) {
    try {
      const host = new URL(url).hostname.toLowerCase();
      return SOCIAL_HOSTS.some(d => host === d || host.endsWith('.' + d));
    } catch {
      return false;
    }
  }

  async function scrapeArticle(url) {
    if (!url || isSocialHost(url)) {
      return { blocked: false, skipped: true, text: '', paragraphs: [], thumbnail: '' };
    }
    const resp = await fetchWithTimeout(url, {
      headers: {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7'
      }
    }, 15000);

    const html = await resp.text();
    if (!resp.ok || isBotBlockedHtml(html, resp.status)) {
      return {
        blocked: true,
        status: resp.status,
        text: '',
        paragraphs: [],
        thumbnail: '',
        error: `Trang chặn bot hoặc lỗi HTTP ${resp.status}. Hãy mở bài trong tab rồi bấm "Cào tab hiện tại".`
      };
    }

    const doc = new DOMParser().parseFromString(html, 'text/html');
    const extracted = extractArticleFromDocument(doc, url);
    return {
      blocked: false,
      status: resp.status,
      ...extracted
    };
  }

  async function crawlActiveTab() {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !tab.id || !tab.url || !/^https?:\/\//i.test(tab.url)) {
      throw new Error('Tab hiện tại không phải trang web http/https.');
    }
    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => ({
        url: location.href,
        title: document.title,
        html: document.documentElement.outerHTML
      })
    });
    const payload = results && results[0] ? results[0].result : null;
    if (!payload || !payload.html) {
      throw new Error('Không đọc được nội dung DOM từ tab hiện tại.');
    }
    const doc = new DOMParser().parseFromString(payload.html, 'text/html');
    const extracted = extractArticleFromDocument(doc, payload.url);
    const title = extracted.title || payload.title || payload.url;
    const sumObj = global.TNSummarizer
      ? global.TNSummarizer.summarize(title, extracted.text, extracted.text.slice(0, 400), 4)
      : { coreTakeaway: extracted.text.slice(0, 300), highlights: [], cves: [], readingTimeMins: 1 };

    let host = 'Web';
    try { host = new URL(payload.url).hostname.replace(/^www\./, ''); } catch {}

    return {
      id: hashId(canonicalizeUrl(payload.url)),
      title,
      link: canonicalizeUrl(payload.url),
      summary: sumObj.coreTakeaway || extracted.text.slice(0, 280),
      content: extracted.text,
      paragraphs: extracted.paragraphs,
      core_takeaway: sumObj.coreTakeaway,
      highlights: sumObj.highlights,
      cves: sumObj.cves,
      reading_time_mins: sumObj.readingTimeMins,
      source: host,
      region: 'intl',
      type: 'tab',
      thumbnail: extracted.thumbnail || '',
      published: new Date().toISOString(),
      published_ts: Date.now() / 1000,
      published_is_estimated: false,
      scraped_full: Boolean(extracted.text && extracted.text.length >= 100)
    };
  }

  global.TNScraper = {
    fetchRssFeed,
    parseFeedXml,
    scrapeArticle,
    crawlActiveTab,
    isBotBlockedHtml,
    canonicalizeUrl,
    hashId
  };
})(typeof window !== 'undefined' ? window : self);
