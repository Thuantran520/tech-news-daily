/**
 * background.js — Manifest V3 service worker for Tech News Daily Scraper
 */
'use strict';

chrome.runtime.onInstalled.addListener(async () => {
  // Enable opening side panel on request
  if (chrome.sidePanel && chrome.sidePanel.setPanelBehavior) {
    try {
      await chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: false });
    } catch {
      // Ignore if unsupported in older Chromium builds
    }
  }

  // Seed default sources on first install
  const existing = await chrome.storage.local.get(['tn_sources']);
  if (!existing.tn_sources || !Array.isArray(existing.tn_sources) || existing.tn_sources.length === 0) {
    try {
      const resp = await fetch(chrome.runtime.getURL('sources.default.json'));
      const defaults = await resp.json();
      const normalized = defaults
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
      await chrome.storage.local.set({ tn_sources: normalized });
    } catch (e) {
      console.warn('[TND] Không nạp được sources.default.json:', e);
    }
  }

  chrome.action.setBadgeBackgroundColor({ color: '#2563eb' });
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || !msg.type) return;

  if (msg.type === 'UPDATE_BADGE') {
    const count = Number(msg.count || 0);
    chrome.action.setBadgeText({ text: count > 0 ? (count > 99 ? '99+' : String(count)) : '' });
    sendResponse({ ok: true });
    return;
  }

  if (msg.type === 'OPEN_SIDE_PANEL') {
    chrome.tabs.query({ active: true, currentWindow: true }, async (tabs) => {
      try {
        if (chrome.sidePanel && tabs[0]?.windowId) {
          await chrome.sidePanel.open({ windowId: tabs[0].windowId });
          sendResponse({ ok: true });
        } else {
          sendResponse({ ok: false, error: 'Trình duyệt chưa hỗ trợ Side Panel.' });
        }
      } catch (e) {
        sendResponse({ ok: false, error: e.message });
      }
    });
    return true;
  }
});
