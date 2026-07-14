const SOURCES_STORAGE_KEY = 'techNewsActiveSourcesUnified';
let baseSources = [];

const listEl = document.getElementById('source-list');
const nameEl = document.getElementById('new-name');
const urlEl = document.getElementById('new-url');
const urlHotEl = document.getElementById('new-url-hot');
const urlIsHotEl = document.getElementById('url-is-hot');
const urlHotIsHotEl = document.getElementById('url-hot-is-hot');
const regionEl = document.getElementById('new-region');
const jsonEl = document.getElementById('sync-json');
const btnAdd = document.getElementById('btn-add');
const btnCopy = document.getElementById('btn-copy');
const btnReset = document.getElementById('btn-reset');
const formTitleEl = document.getElementById('form-title');
const btnCancelEdit = document.getElementById('btn-cancel-edit');

let editingIndex = -1;

function escapeHtml(str) {
  if (!str) return '';
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

async function init() {
  let fileSources = [];
  try {
    const res = await fetch('sources.json?_=' + Date.now());
    if (res.ok) {
      fileSources = await res.json();
    }
  } catch (e) {
    console.error('Không thể load file sources.json:', e);
  }

  const stored = localStorage.getItem(SOURCES_STORAGE_KEY);
  if (stored) {
    baseSources = JSON.parse(stored);
    
    // Chuẩn hóa và so sánh dữ liệu để phát hiện sự khác biệt
    const normalize = arr => arr.map(s => ({ name: s.name, url: s.url, url_hot: s.url_hot, region: s.region, type: s.type || 'rss' })).sort((a,b) => a.url.localeCompare(b.url));
    const storedStr = JSON.stringify(normalize(baseSources));
    const fileStr = JSON.stringify(normalize(fileSources));

    const warningEl = document.getElementById('sync-warning');
    const btnSyncFile = document.getElementById('btn-sync-file');

    if (storedStr !== fileStr && fileSources.length > 0) {
      warningEl.style.display = 'flex';
      btnSyncFile.onclick = () => {
        if (confirm('Bạn có chắc muốn đồng bộ lại toàn bộ danh sách nguồn từ file sources.json? (Mọi nguồn tự thêm cục bộ chưa lưu vào file sẽ bị ghi đè)')) {
          baseSources = JSON.parse(JSON.stringify(fileSources));
          localStorage.setItem(SOURCES_STORAGE_KEY, JSON.stringify(baseSources));
          warningEl.style.display = 'none';
          render();
        }
      };
    } else {
      warningEl.style.display = 'none';
    }
  } else {
    baseSources = JSON.parse(JSON.stringify(fileSources));
    localStorage.setItem(SOURCES_STORAGE_KEY, JSON.stringify(baseSources));
  }
  render();
}

function render() {
  baseSources.sort((a, b) => a.name.localeCompare(b.name));
  
  if (baseSources.length === 0) {
    listEl.innerHTML = '<p style="color:var(--text-secondary);font-size:14px;text-align:center;padding:20px 0;">Không có nguồn tin nào.</p>';
  } else {
    listEl.innerHTML = baseSources.map((s, idx) => `
      <div class="source-row">
        <div class="source-info">
          <div class="source-head">
            <span class="badge ${s.type === 'youtube' ? 'yt' : s.region}">${s.type === 'youtube' ? '▶ YT' : (s.region === 'vn' ? 'VN' : 'INTL')}</span>
            <span class="source-name">${escapeHtml(s.name)}</span>
          </div>
          <span class="source-url">Chính: ${escapeHtml(s.url)} ${s.url_is_hot ? '<span style="background:var(--accent); color:#000; font-size:9px; padding:1px 4px; border-radius:3px; margin-left:4px; font-weight:700; display:inline-block; vertical-align:middle; line-height:1.2;">HOT</span>' : ''}</span>
          ${s.url_hot ? `<span class="source-url" style="color:var(--accent-emerald); font-weight:600;">Nổi bật: ${escapeHtml(s.url_hot)} ${s.url_hot_is_hot !== false ? '<span style="background:var(--accent); color:#000; font-size:9px; padding:1px 4px; border-radius:3px; margin-left:4px; font-weight:700; display:inline-block; vertical-align:middle; line-height:1.2;">HOT</span>' : ''}</span>` : ''}
        </div>
        <div style="display:flex; gap:8px; align-items:center;">
          <button class="btn-action" style="padding: 6px 12px; border-radius: 6px; font-size: 13px; font-weight: 600; cursor: pointer; background: var(--bg-elevated); border: 1px solid var(--border-color); color: var(--text-primary);" onclick="editSource(${idx})">Sửa</button>
          <button class="btn-remove" onclick="removeSource('${escapeHtml(s.url.replace(/'/g,"\\'"))}')">Xóa</button>
        </div>
      </div>
    `).join('');
  }
  
  jsonEl.value = JSON.stringify(baseSources, null, 2);
}

window.removeSource = function(url) {
  baseSources = baseSources.filter(s => s.url.toLowerCase() !== url.toLowerCase());
  localStorage.setItem(SOURCES_STORAGE_KEY, JSON.stringify(baseSources));
  render();
};

window.editSource = function(index) {
  editingIndex = index;
  const s = baseSources[index];
  nameEl.value = s.name;
  urlEl.value = s.url;
  urlHotEl.value = s.url_hot || '';
  urlIsHotEl.checked = !!s.url_is_hot;
  urlHotIsHotEl.checked = s.url_hot_is_hot !== false;
  regionEl.value = s.region;
  
  formTitleEl.textContent = 'Chỉnh sửa nguồn tin';
  btnAdd.textContent = 'Lưu thay đổi';
  btnCancelEdit.style.display = 'block';
  
  document.getElementById('form-box').scrollIntoView({ behavior: 'smooth' });
};

function resetForm() {
  editingIndex = -1;
  nameEl.value = '';
  urlEl.value = '';
  urlHotEl.value = '';
  urlIsHotEl.checked = false;
  urlHotIsHotEl.checked = true;
  
  formTitleEl.textContent = 'Thêm nguồn mới';
  btnAdd.textContent = 'Thêm nguồn mới';
  btnCancelEdit.style.display = 'none';
}

btnCancelEdit.addEventListener('click', resetForm);

btnAdd.addEventListener('click', () => {
  const name = nameEl.value.trim();
  const url = urlEl.value.trim();
  const url_hot = urlHotEl.value.trim();
  const region = regionEl.value;
  const url_is_hot = urlIsHotEl.checked;
  const url_hot_is_hot = urlHotIsHotEl.checked;

  if (!name || !url) { alert('Vui lòng nhập đầy đủ thông tin.'); return; }
  if (!url.startsWith('http')) { alert('URL không hợp lệ.'); return; }
  
  if (baseSources.some((s, idx) => idx !== editingIndex && s.url.toLowerCase() === url.toLowerCase())) {
    alert('URL chính này đã được sử dụng bởi một nguồn khác!'); return;
  }

  let type = 'rss';
  if (url.includes('youtube.com') || url.includes('youtu.be')) type = 'youtube';

  const sourceObj = { name, url, region, type };
  if (url_is_hot) sourceObj.url_is_hot = true;
  
  if (url_hot) {
    if (!url_hot.startsWith('http')) { alert('URL tin nổi bật không hợp lệ.'); return; }
    sourceObj.url_hot = url_hot;
    sourceObj.url_hot_is_hot = url_hot_is_hot;
  }

  if (editingIndex === -1) {
    baseSources.push(sourceObj);
  } else {
    baseSources[editingIndex] = sourceObj;
  }

  localStorage.setItem(SOURCES_STORAGE_KEY, JSON.stringify(baseSources));
  resetForm();
  render();
});

btnCopy.addEventListener('click', () => {
  jsonEl.select();
  navigator.clipboard.writeText(jsonEl.value).then(() => {
    const origin = btnCopy.textContent;
    btnCopy.textContent = 'Đã sao chép!';
    btnCopy.style.background = 'var(--accent-emerald)';
    btnCopy.style.color = '#000';
    setTimeout(() => {
      btnCopy.textContent = origin;
      btnCopy.style.background = '';
      btnCopy.style.color = '';
    }, 1500);
  });
});

btnReset.addEventListener('click', async () => {
  if (confirm('Khôi phục danh sách nguồn mặc định? Toàn bộ nguồn bạn tự thêm sẽ bị xóa.')) {
    localStorage.removeItem(SOURCES_STORAGE_KEY);
    await init();
    alert('Đã khôi phục thành công!');
  }
});

// Nút kiểm tra nguồn
const btnTest = document.getElementById('btn-test');
const testStatus = document.getElementById('test-status');

btnTest.addEventListener('click', async () => {
  const url = urlEl.value.trim();
  if (!url) {
    alert('Vui lòng nhập URL trước khi kiểm tra.');
    return;
  }
  
  testStatus.style.display = 'block';
  testStatus.style.color = 'var(--text-secondary)';
  testStatus.textContent = '⏳ Đang kết nối và kiểm tra feed...';
  btnTest.disabled = true;

  try {
    // Nếu là Youtube
    if (url.includes('youtube.com') || url.includes('youtu.be')) {
      testStatus.style.color = '#34D399';
      testStatus.textContent = '✅ Phát hiện link YouTube. Kênh YouTube này sẽ được hệ thống parse tự động khi chạy cào tin.';
      btnTest.disabled = false;
      return;
    }

    // Sử dụng cơ chế Proxy dự phòng đa luồng để vượt qua chính sách CORS của trình duyệt
    let xmlText = null;

    // Thử Proxy 1: AllOrigins (Trả về JSON chứa contents)
    try {
      const proxyUrl = `https://api.allorigins.win/get?url=${encodeURIComponent(url)}`;
      const res = await fetch(proxyUrl);
      if (res.ok) {
        const data = await res.json();
        xmlText = data.contents;
      }
    } catch (err) {
      console.warn('Proxy 1 AllOrigins thất bại, chuyển sang Proxy 2...');
    }

    // Thử Proxy 2: Codetabs (Trả về raw text xml trực tiếp, nhanh và không giới hạn)
    if (!xmlText) {
      try {
        const proxyUrl = `https://api.codetabs.com/v1/proxy?quest=${encodeURIComponent(url)}`;
        const res = await fetch(proxyUrl);
        if (res.ok) {
          xmlText = await res.text();
        }
      } catch (err) {
        console.warn('Proxy 2 Codetabs thất bại, chuyển sang Proxy 3...');
      }
    }

    // Thử Proxy 3: Thingproxy
    if (!xmlText) {
      try {
        const proxyUrl = `https://thingproxy.freeboard.io/fetch/${url}`;
        const res = await fetch(proxyUrl);
        if (res.ok) {
          xmlText = await res.text();
        }
      } catch (err) {
        console.warn('Proxy 3 Thingproxy thất bại.');
      }
    }

    if (!xmlText) {
      throw new Error('Không nhận được dữ liệu từ liên kết. Cổng kiểm tra bị lỗi hoặc URL không tồn tại.');
    }

    // Parse XML
    const parser = new DOMParser();
    const xmlDoc = parser.parseFromString(xmlText, 'text/xml');
    
    // Tìm các thẻ item (RSS) hoặc entry (Atom)
    const items = xmlDoc.querySelectorAll('item, entry');
    if (items.length > 0) {
      testStatus.style.color = '#34D399';
      testStatus.textContent = `✅ Hoạt động tốt! Phát hiện XML RSS Feed hợp lệ chứa ${items.length} tin bài mới nhất.`;
    } else {
      const hasRssStructure = xmlDoc.querySelector('rss, feed, channel');
      if (hasRssStructure) {
        testStatus.style.color = '#F59E0B';
        testStatus.textContent = '⚠️ Cảnh báo: Định dạng RSS XML hợp lệ nhưng không chứa bài viết nào (feed trống).';
      } else {
        throw new Error('Định dạng tài liệu không phải là RSS/XML hợp lệ.');
      }
    }
  } catch (e) {
    testStatus.style.color = '#EF4444';
    testStatus.textContent = `❌ Lỗi hoạt động: ${e.message} Vui lòng kiểm tra lại đường dẫn RSS chính xác.`;
  } finally {
    btnTest.disabled = false;
  }
});

// Removed btnSaveToFile as it was replaced by a direct GitHub edit link

init();
