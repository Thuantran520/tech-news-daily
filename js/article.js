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
  document.getElementById('a-source').className = `tag ${articleData.region === 'vn' ? 'tag-vn' : 'tag-intl'}`;
  
  const d = new Date(articleData.published_ts * 1000);
  document.getElementById('a-date').textContent = d.toLocaleString('vi-VN');
  
  document.getElementById('a-title').textContent = articleData.title;
  document.getElementById('btn-original-bottom').href = articleData.link;
  
  if (articleData.region === 'intl' && (articleData.original_content || articleData.original_summary)) {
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
  
  // Highlights
  if (articleData.highlights && Array.isArray(articleData.highlights) && articleData.highlights.length > 0) {
    const hlBox = document.getElementById('article-highlights');
    const hlList = document.getElementById('highlights-list');
    
    if (hlBox && hlList) {
      hlList.innerHTML = articleData.highlights.map(h => `<li style="margin-bottom: 8px; font-size: 15px; line-height: 1.5;">${h}</li>`).join('');
      hlBox.style.display = 'block';
      
      // If it's a video, customize the highlights box title and icon
      if (articleData.type === 'youtube') {
        const titleEl = hlBox.querySelector('h3');
        if (titleEl) {
          titleEl.innerHTML = `<i class="ph-fill ph-book-open"></i> Ý chính video`;
        }
      }
    }
  }
  
  renderBodyContent('vn');
}

let currentLang = 'vn';
function setLang(lang) {
  if (lang === currentLang) return;
  currentLang = lang;
  
  const btnVn = document.getElementById('lang-btn-vn');
  const btnEn = document.getElementById('lang-btn-en');
  
  if (lang === 'vn') {
    btnVn.style.background = 'var(--bg-card)';
    btnVn.style.color = 'var(--text-primary)';
    btnEn.style.background = 'transparent';
    btnEn.style.color = 'var(--text-secondary)';
  } else {
    btnEn.style.background = 'var(--bg-card)';
    btnEn.style.color = 'var(--text-primary)';
    btnVn.style.background = 'transparent';
    btnVn.style.color = 'var(--text-secondary)';
  }
  
  renderBodyContent(lang);
}

function generateExtractiveSummary(text, numSentences = 4) {
  if (!text) return "";
  let sentences = text.match(/[^.!?\n]+[.!?\n]+/g) || [];
  sentences = sentences.map(s => s.trim()).filter(s => s.length > 20);
  if (sentences.length <= numSentences) return text;
  
  let wordFreq = {};
  let words = text.toLowerCase().match(/\b[\wđĐáàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵ]+\b/g) || [];
  let stopWords = new Set(["và", "của", "cho", "trong", "với", "tại", "nhà", "người", "ngày", "được", "the", "and", "for", "with", "that", "this", "from", "tin", "bài", "về", "có", "thể", "đã", "sẽ", "đang", "là", "nhiều", "một", "những", "các", "như", "để", "không", "nhưng", "khi", "đến"]);
  
  for (let word of words) {
    if (!stopWords.has(word) && word.length > 2) {
      wordFreq[word] = (wordFreq[word] || 0) + 1;
    }
  }
  
  let scoredSentences = sentences.map((sentence, index) => {
    let sentenceWords = sentence.toLowerCase().match(/\b[\wđĐáàảãạăắằẳẵặâấầẩẫậéèẻẽẹêếềểễệíìỉĩịóòỏõọôốồổỗộơớờởỡợúùủũụưứừửữựýỳỷỹỵ]+\b/g) || [];
    let score = 0;
    for (let word of sentenceWords) {
      if (wordFreq[word]) score += wordFreq[word];
    }
    score = score / Math.max(1, sentenceWords.length);
    if (index < 3) score *= 1.5; // Ưu tiên các câu đầu tiên
    return { sentence, score, index };
  });
  
  scoredSentences.sort((a, b) => b.score - a.score);
  let topSentences = scoredSentences.slice(0, numSentences).sort((a, b) => a.index - b.index);
  
  return `<ul style="margin-left: 20px; display: flex; flex-direction: column; gap: 8px;">` + topSentences.map(s => `<li>${s.sentence.replace(/^[*-]\s*/, '')}</li>`).join('') + `</ul>`;
}

function renderBodyContent(lang) {
  const bodyEl = document.getElementById('a-body');
  const titleEl = document.getElementById('a-title');
  
  // Set Title
  titleEl.textContent = lang === 'en' ? (articleData.original_title || articleData.title) : articleData.title;
  
  // Get content and summary
  const contentText = lang === 'en' ? (articleData.original_content || articleData.content || '') : (articleData.content || '');
  const summaryText = lang === 'en' ? (articleData.original_summary || articleData.summary || '') : (articleData.summary || '');
  
  let summaryCardHtml = '';
  if (summaryText || contentText) {
    const mainSummary = summaryText ? summaryText.replace(/\n/g, '<br>').replace(/\n/g, '<br>') : 'Chưa có ý chính từ nguồn.';
    const detailedSummary = generateExtractiveSummary(contentText, 5);
    
    summaryCardHtml = `
      <div class="summary-card" style="box-sizing: border-box; background: rgba(16, 185, 129, 0.05); border: 1px solid rgba(16, 185, 129, 0.2); border-radius: var(--radius-lg); padding: 24px; margin-bottom: 32px; border-top: 4px solid var(--accent-emerald); text-align: left; word-break: break-word; overflow-wrap: break-word;">
        <h3 style="font-size:16px; color:var(--accent-emerald); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px; display: flex; align-items: center; gap: 8px;"><i class="ph-fill ph-book-open"></i> Ý chính đáng đọc</h3>
        <div style="font-size: 17px; font-weight: 500; color: var(--text-secondary); line-height: 1.6; margin-bottom: 16px;">${mainSummary}</div>
        
        ${contentText && detailedSummary.length > 50 ? `
        <details style="background: rgba(0,0,0,0.15); border-radius: var(--radius-md); overflow: hidden; border: 1px solid var(--border-light);">
          <summary style="padding: 12px 16px; cursor: pointer; font-size: 15px; font-weight: 600; color: var(--text-primary); user-select: none; list-style: none; display: flex; align-items: center; justify-content: space-between;">
            <span style="display: flex; align-items: center; gap: 8px;"><i class="ph-bold ph-list-dashes"></i> Xem Tóm tắt chi tiết (Offline)</span>
            <i class="ph-bold ph-caret-down"></i>
          </summary>
          <div style="padding: 16px; border-top: 1px solid var(--border-light); font-size: 15px; color: var(--text-secondary); line-height: 1.7;">
            ${detailedSummary}
          </div>
        </details>
        ` : ''}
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
    bodyEl.innerHTML = `
      ${summaryCardHtml}
      <div style="position:relative; padding-bottom:56.25%; height:0; overflow:hidden; border-radius:16px; margin-bottom:24px">
        <iframe src="https://www.youtube.com/embed/${articleData.video_id}" style="position:absolute; top:0; left:0; width:100%; height:100%; border:0" allowfullscreen></iframe>
      </div>
    `;
    return;
  }
  
  // Handle Normal Articles
  if (contentText) {
    let truncatedContent = contentText;
    let paragraphs = contentText.split(/\n\n+/);
    
    paragraphs = paragraphs.filter(p => {
      let text = p.replace(/^#+\s*/, '').replace(/[*_]/g, '').trim();
      let textLower = text.toLowerCase();
      let titleLower = titleEl.textContent.trim().toLowerCase();
      
      if (!text) return false;
      if (textLower === titleLower || (textLower.length < titleLower.length + 20 && textLower.includes(titleLower))) return false;
      
      const sumText = summaryText.trim().toLowerCase();
      if (sumText && (textLower === sumText || (textLower.length < sumText.length + 20 && textLower.includes(sumText)))) return false;
      return true;
    });
    
    if (paragraphs.length > 2) {
      truncatedContent = paragraphs.slice(0, Math.ceil(paragraphs.length * 0.25)).join('\n\n');
    } else if (paragraphs.length > 0) {
      let subParagraphs = paragraphs.join('\n\n').split(/\n/);
      if (subParagraphs.length > 2) {
        truncatedContent = subParagraphs.slice(0, Math.ceil(subParagraphs.length * 0.25)).join('\n');
      } else {
        const limit = Math.ceil(paragraphs.join('\n\n').length * 0.25);
        truncatedContent = paragraphs.join('\n\n').substring(0, limit) + (paragraphs.join('\n\n').length > limit ? '...' : '');
      }
    } else {
      truncatedContent = '';
    }
    
    let html = summaryCardHtml;
    
    if (lang === 'en') {
      html += `<style>.lang-vi, .translated-text { display: none !important; }</style>`;
    } else {
      html += `<style>.lang-en, .original-text { display: none !important; }</style>`;
    }
    
    html += `<h3 style="font-size:16px; color:var(--text-primary); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px; border-bottom:1px solid var(--border-strong); padding-bottom:8px;">Nguyên văn từ nguồn gốc</h3>`;
    html += marked.parse(truncatedContent);
    
    html += `
      <div style="position: relative; margin-top: -80px; height: 180px; background: linear-gradient(to bottom, transparent, var(--bg) 80%); display: flex; align-items: flex-end; justify-content: center; padding-bottom: 20px;">
        <div style="text-align:center; color: var(--text-muted); font-size: 14px; font-weight: 500; font-style: italic; background: rgba(0,0,0,0.4); padding: 8px 16px; border-radius: 20px; backdrop-filter: blur(4px);">
          Trích từ nguồn gốc. Đọc bài đầy đủ qua nút "Mở bài gốc ↗" bên dưới.
        </div>
      </div>
    `;
    bodyEl.innerHTML = html;
  } else {
    bodyEl.innerHTML = summaryCardHtml + `<br><p><a href="${articleData.link}" target="_blank" class="btn btn-outline" style="border-radius:99px; padding:8px 24px;">Mở bài gốc ↗</a></p>`;
  }
}

document.getElementById('lang-btn-vn').addEventListener('click', () => setLang('vn'));
document.getElementById('lang-btn-en').addEventListener('click', () => setLang('en'));

// AI Summarize
const geminiKey = document.getElementById('gemini-key');
const aiSettingsPanel = document.getElementById('ai-settings-panel');
const savedKey = localStorage.getItem('gemini_key');
if (savedKey) geminiKey.value = savedKey;

document.getElementById('btn-ai-settings').addEventListener('click', () => {
  aiSettingsPanel.style.display = aiSettingsPanel.style.display === 'none' ? 'block' : 'none';
});

document.getElementById('btn-save-key').addEventListener('click', () => {
  const key = geminiKey.value.trim();
  if (key) {
    localStorage.setItem('gemini_key', key);
    alert('Đã lưu API Key thành công!');
    aiSettingsPanel.style.display = 'none';
  }
});

document.getElementById('btn-summarize').addEventListener('click', async () => {
  const aiResBox = document.getElementById('ai-result');
  const aiResContent = document.getElementById('ai-result-content');
  const btn = document.getElementById('btn-summarize');
  
  aiResBox.style.display = 'block';
  aiSettingsPanel.style.display = 'none';
  aiResContent.innerHTML = '<span class="animate-pulse">Đang dùng AI để đọc và phân tích bài viết...</span>';
  btn.disabled = true;
  
  const textToSummarize = (articleData.content || articleData.summary || articleData.title).substring(0, 8000);
  const prompt = `Bạn là một trợ lý ảo chuyên gia công nghệ. Hãy tóm tắt bài viết sau đây một cách cực kỳ cuốn hút, súc tích, chia làm các gạch đầu dòng rõ ràng bằng tiếng Việt.\n\nTiêu đề: ${articleData.title}\n\nNội dung: ${textToSummarize}`;
  
  try {
    // 1. Cố gắng sử dụng mô hình AI siêu nhỏ gọn tích hợp sẵn trên trình duyệt (window.ai / Gemini Nano)
    // Giúp tóm tắt miễn phí, không tốn API, chạy hoàn toàn offline trên máy tính/điện thoại
    if (window.ai && window.ai.languageModel) {
      const capabilities = await window.ai.languageModel.capabilities();
      if (capabilities.available !== 'no') {
        const session = await window.ai.languageModel.create();
        const text = await session.prompt(prompt);
        aiResContent.innerHTML = marked.parse(text) + '<br><small style="color:var(--text-muted); font-style:italic;">⚡ Đã tóm tắt bằng mô hình AI Local tích hợp trên trình duyệt.</small>';
        return; // Thành công, thoát hàm
      }
    } else if (window.ai && window.ai.createTextSession) {
      // API cũ của window.ai
      const session = await window.ai.createTextSession();
      const text = await session.prompt(prompt);
      aiResContent.innerHTML = marked.parse(text) + '<br><small style="color:var(--text-muted); font-style:italic;">⚡ Đã tóm tắt bằng mô hình AI Local tích hợp trên trình duyệt.</small>';
      return;
    }
    
    // 2. Dự phòng: Dùng Gemini API nếu máy không có Local AI
    let key = localStorage.getItem('gemini_key');
    if (!key) {
      aiSettingsPanel.style.display = 'block';
      geminiKey.focus();
      aiResBox.style.display = 'none';
      return alert('Máy của bạn không hỗ trợ Local AI. Vui lòng cấu hình Gemini API Key trước khi sử dụng tính năng này!');
    }
    
    const res = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=${key}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        contents: [{ parts: [{ text: prompt }] }]
      })
    });
    
    if (!res.ok) throw new Error("API Key không hợp lệ hoặc bị lỗi.");
    
    const data = await res.json();
    const text = data.candidates[0].content.parts[0].text;
    
    aiResContent.innerHTML = marked.parse(text);
  } catch(e) {
    aiResContent.innerHTML = `<span style="color:var(--accent-rose)">❌ Lỗi: ${e.message}</span>`;
  } finally {
    btn.disabled = false;
  }
});

loadArticle();
