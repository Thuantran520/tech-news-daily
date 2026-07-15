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
  
  // Content
  const bodyEl = document.getElementById('a-body');
  
  const linkLower = (articleData.link || "").toLowerCase();
  if (linkLower.endsWith('.pdf')) {
    bodyEl.innerHTML = `
      <div style="width: 100%; height: 85vh; border-radius: 12px; overflow: hidden; margin-bottom: 24px;">
        <iframe src="${articleData.link}" width="100%" height="100%" style="border: none;"></iframe>
      </div>
      <p style="font-size:16px; color:var(--text-secondary)">${(articleData.summary || '').replace(/\\n/g, '<br>')}</p>
    `;
  } else if (articleData.type === 'youtube' && articleData.video_id) {
    bodyEl.innerHTML = `
      <div style="position:relative; padding-bottom:56.25%; height:0; overflow:hidden; border-radius:16px; margin-bottom:24px">
        <iframe src="https://www.youtube.com/embed/${articleData.video_id}" style="position:absolute; top:0; left:0; width:100%; height:100%; border:0" allowfullscreen></iframe>
      </div>
      <div style="font-size: 16px; line-height: 1.8; color: var(--text-secondary);">${(articleData.summary || '').replace(/\n/g, '<br>').replace(/\\n/g, '<br>')}</div>
    `;
  } else {
    // Estimate read time
    const mins = Math.max(1, Math.ceil((articleData.content || '').length / 1000));
    document.getElementById('a-readtime').textContent = `~${mins} phút đọc`;

    // Tính toán số lượng nguồn đưa tin
    let sourceCount = 1;
    if (cachedData.trending) {
      const topic = cachedData.trending.find(t => t.id === articleData.id || t.sources.some(s => s.id === articleData.id));
      if (topic) sourceCount = topic.sources.length;
    }
    
    // Thêm tag hiển thị số lượng nguồn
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
    
    if (articleData.content) {
      // Chỉ lấy đoạn mở bài hấp dẫn nhất (2 đoạn hoặc 400 ký tự)
      let truncatedContent = articleData.content;
      let paragraphs = articleData.content.split(/\n\n+/);
      
      // Lọc bỏ các đoạn văn bị trùng lặp với Tiêu đề hoặc Tóm tắt (Trafilatura hay bị lỗi này)
      paragraphs = paragraphs.filter(p => {
        let text = p.replace(/^#+\s*/, '').replace(/[*_]/g, '').trim();
        let textLower = text.toLowerCase();
        let titleLower = articleData.title.trim().toLowerCase();
        
        if (!text) return false;
        
        // Trùng tiêu đề hoặc chứa tiêu đề mà không dài hơn tiêu đề quá 20 ký tự
        if (textLower === titleLower || (textLower.length < titleLower.length + 20 && textLower.includes(titleLower))) return false;
        
        const sumText = (articleData.summary || '').trim().toLowerCase();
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
      
      let html = '';
      if (articleData.summary) {
        html += `<h3 style="font-size:16px; color:var(--accent-emerald); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px;">✨ Ý chính đáng đọc</h3>`;
        html += `<div style="font-size: 18px; font-weight: 600; color: var(--text-secondary); margin-bottom: 40px; padding-left: 16px; border-left: 4px solid var(--accent-emerald);">${articleData.summary.replace(/\\n/g, '<br>')}</div>`;
      }
      
      html += `<style>.lang-en, .original-text { display: none !important; }</style>`;
      html += `<h3 style="font-size:16px; color:var(--text-primary); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px; border-bottom:1px solid var(--border-strong); padding-bottom:8px;">Nguyên văn từ nguồn gốc</h3>`;
      html += marked.parse(truncatedContent);
      
      // Gradient fade out
      html += `
        <div style="position: relative; margin-top: -80px; height: 180px; background: linear-gradient(to bottom, transparent, var(--bg) 80%); display: flex; align-items: flex-end; justify-content: center; padding-bottom: 20px;">
          <div style="text-align:center; color: var(--text-muted); font-size: 14px; font-weight: 500; font-style: italic; background: rgba(0,0,0,0.4); padding: 8px 16px; border-radius: 20px; backdrop-filter: blur(4px);">
            Trích từ nguồn gốc. Đọc bài đầy đủ qua nút "Mở bài gốc ↗" bên dưới.
          </div>
        </div>
      `;
      bodyEl.innerHTML = html;
    } else {
      bodyEl.innerHTML = `<h3 style="font-size:16px; color:var(--accent-emerald); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px;">✨ Ý chính đáng đọc</h3><p style="font-size:20px; font-weight:500; color:var(--text-secondary)">${(articleData.summary || '').replace(/\\n/g, '<br>')}</p><br><p><a href="${articleData.link}" target="_blank">Mở bài gốc ↗</a></p>`;
    }
  }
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
    
    document.getElementById('a-title').textContent = articleData.title;
    const bodyEl = document.getElementById('a-body');
    if (articleData.content) {
      let paragraphs = articleData.content.split(/\n\n+/);
      
      paragraphs = paragraphs.filter(p => {
        let text = p.replace(/^#+\s*/, '').replace(/[*_]/g, '').trim();
        let textLower = text.toLowerCase();
        let titleLower = articleData.title.trim().toLowerCase();
        if (!text) return false;
        if (textLower === titleLower || (textLower.length < titleLower.length + 20 && textLower.includes(titleLower))) return false;
        const sumText = (articleData.summary || '').trim().toLowerCase();
        if (sumText && (textLower === sumText || (textLower.length < sumText.length + 20 && textLower.includes(sumText)))) return false;
        return true;
      });

      let truncatedContent = '';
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
      }
      
      let html = '';
      if (articleData.summary) {
        html += `<h3 style="font-size:16px; color:var(--accent-emerald); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px;">✨ Ý chính đáng đọc</h3>`;
        html += `<div style="font-size: 18px; font-weight: 600; color: var(--text-secondary); margin-bottom: 40px; padding-left: 16px; border-left: 4px solid var(--accent-emerald);">${articleData.summary.replace(/\\n/g, '<br>')}</div>`;
      }
      
      html += `<style>.lang-en, .original-text { display: none !important; }</style>`;
      html += `<h3 style="font-size:16px; color:var(--text-primary); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px; border-bottom:1px solid var(--border-strong); padding-bottom:8px;">Nguyên văn từ nguồn gốc</h3>`;
      html += marked.parse(truncatedContent);
      
      // Gradient fade out
      html += `
        <div style="position: relative; margin-top: -80px; height: 180px; background: linear-gradient(to bottom, transparent, var(--bg) 80%); display: flex; align-items: flex-end; justify-content: center; padding-bottom: 20px;">
          <div style="text-align:center; color: var(--text-muted); font-size: 14px; font-weight: 500; font-style: italic; background: rgba(0,0,0,0.4); padding: 8px 16px; border-radius: 20px; backdrop-filter: blur(4px);">
            Trích từ nguồn gốc. Đọc bài đầy đủ qua nút "Mở bài gốc ↗" bên dưới.
          </div>
        </div>
      `;
      bodyEl.innerHTML = html;
    } else {
      bodyEl.innerHTML = `<h3 style="font-size:16px; color:var(--accent-emerald); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px;">✨ Ý chính đáng đọc</h3><p style="font-size:20px; font-weight:500; color:var(--text-secondary)">${(articleData.summary || '').replace(/\\n/g, '<br>')}</p><br><p><a href="${articleData.link}" target="_blank">Mở bài gốc ↗</a></p>`;
    }
  } else {
    btnEn.style.background = 'var(--bg-card)';
    btnEn.style.color = 'var(--text-primary)';
    btnVn.style.background = 'transparent';
    btnVn.style.color = 'var(--text-secondary)';
    
    document.getElementById('a-title').textContent = articleData.original_title || articleData.title;
    const bodyEl = document.getElementById('a-body');
    const origContent = articleData.original_content;
    if (origContent) {
      let truncatedContent = origContent;
      let paragraphs = origContent.split(/\n\n+/);
      
      paragraphs = paragraphs.filter(p => {
        let text = p.replace(/^#+\s*/, '').replace(/[*_]/g, '').trim();
        let textLower = text.toLowerCase();
        let titleLower = (articleData.original_title || articleData.title).trim().toLowerCase();
        
        if (!text) return false;
        if (textLower === titleLower || (textLower.length < titleLower.length + 20 && textLower.includes(titleLower))) return false;
        
        const origSum = (articleData.original_summary || articleData.summary || '').trim().toLowerCase();
        if (origSum && (textLower === origSum || (textLower.length < origSum.length + 20 && textLower.includes(origSum)))) return false;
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
      
      let html = '';
      const origSum = articleData.original_summary || articleData.summary || '';
      if (origSum) {
        html += `<h3 style="font-size:16px; color:var(--accent-emerald); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px;">✨ Ý chính đáng đọc</h3>`;
        html += `<div style="font-size: 18px; font-weight: 600; color: var(--text-secondary); margin-bottom: 40px; padding-left: 16px; border-left: 4px solid var(--accent-emerald);">${origSum.replace(/\\n/g, '<br>')}</div>`;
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
      const origSum = articleData.original_summary || articleData.summary || '';
      bodyEl.innerHTML = `<h3 style="font-size:16px; color:var(--accent-emerald); text-transform:uppercase; letter-spacing:1px; margin-bottom:12px;">✨ Ý chính đáng đọc</h3><p style="font-size:20px; font-weight:500; color:var(--text-secondary)">${origSum.replace(/\\n/g, '<br>')}</p><br><p><a href="${articleData.link}" target="_blank">Mở bài gốc ↗</a></p>`;
    }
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
  let key = localStorage.getItem('gemini_key');
  
  if (!key) {
    aiSettingsPanel.style.display = 'block';
    geminiKey.focus();
    return alert('Vui lòng cấu hình Gemini API Key trước khi sử dụng tính năng này!');
  }
  
  const aiResBox = document.getElementById('ai-result');
  const aiResContent = document.getElementById('ai-result-content');
  const btn = document.getElementById('btn-summarize');
  
  aiResBox.style.display = 'block';
  aiSettingsPanel.style.display = 'none';
  aiResContent.innerHTML = '<span class="animate-pulse">Đang dùng AI để đọc và phân tích bài viết...</span>';
  btn.disabled = true;
  
  const textToSummarize = (articleData.content || articleData.summary || articleData.title).substring(0, 8000);
  const prompt = `Bạn là một trợ lý ảo chuyên gia công nghệ. Hãy tóm tắt bài viết sau đây một cách cực kỳ cuốn hút, súc tích, chia làm các gạch đầu dòng rõ ràng bằng tiếng Việt. \n\nTiêu đề: ${articleData.title}\n\nNội dung: ${textToSummarize}`;
  
  try {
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
