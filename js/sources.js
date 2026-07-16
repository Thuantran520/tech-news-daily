let sourcesData = [];
let githubSha = null;
let editingIndex = -1;

const ghOwner = document.getElementById('gh-owner');
const ghRepo = document.getElementById('gh-repo');
const ghToken = document.getElementById('gh-token');
const ghStatus = document.getElementById('gh-status');
const btnLoadGh = document.getElementById('btn-load-gh');
const sourcesList = document.getElementById('sources-list');

const formsContainer = document.getElementById('forms-container');
const inpCount = document.getElementById('inp-count');

const btnSave = document.getElementById('btn-save');
const btnCancel = document.getElementById('btn-cancel');
const formTitle = document.getElementById('form-title');
const sourceCount = document.getElementById('source-count');

// Load saved creds
const savedCreds = JSON.parse(localStorage.getItem('gh_creds') || '{}');
if(savedCreds.owner) ghOwner.value = savedCreds.owner;
if(savedCreds.repo) ghRepo.value = savedCreds.repo;
if(savedCreds.token) ghToken.value = '********';

function renderForms(count = 1) {
  let html = '';
  for(let i=0; i<count; i++) {
    html += `
      <div class="source-form-item" data-idx="${i}" style="border: 1px solid var(--border-strong); padding: 16px; border-radius: var(--radius-md); background: rgba(0,0,0,0.1);">
        ${count > 1 ? `<div style="font-size:12px; font-weight:700; color:var(--text-muted); margin-bottom:12px;">Nguồn #${i+1}</div>` : ''}
        
        <div style="margin-bottom:12px">
          <label style="font-size: 12px; font-weight: 600; color: var(--text-secondary); margin-bottom: 4px; display: block">Tên hiển thị</label>
          <input type="text" class="input inp-name" placeholder="VD: VnExpress">
        </div>
        
        <div style="margin-bottom:12px">
          <label style="font-size: 12px; font-weight: 600; color: var(--text-secondary); margin-bottom: 4px; display: block">Đường dẫn (URL/RSS)</label>
          <input type="text" class="input inp-url" placeholder="VD: https://vnexpress.net">
        </div>
        
        <div style="margin-bottom:12px">
          <label style="font-size: 12px; font-weight: 600; color: var(--text-secondary); margin-bottom: 4px; display: block">Khu vực</label>
          <div style="display:flex; gap: 8px;" class="region-toggle-group">
            <label style="flex:1; cursor:pointer;">
              <input type="radio" name="region_${i}" value="vn" class="inp-region" checked style="display:none">
              <div style="padding: 8px; text-align: center; background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: var(--radius-md); font-size: 13px; transition: var(--transition);" class="region-btn">Việt Nam</div>
            </label>
            <label style="flex:1; cursor:pointer;">
              <input type="radio" name="region_${i}" value="intl" class="inp-region" style="display:none">
              <div style="padding: 8px; text-align: center; background: var(--bg-card); border: 1px solid var(--border-strong); border-radius: var(--radius-md); font-size: 13px; transition: var(--transition);" class="region-btn">Quốc tế</div>
            </label>
          </div>
        </div>

        <!-- Tính năng Tin Nóng -->
        <div style="margin-bottom:12px; padding: 12px; background: rgba(239, 68, 68, 0.05); border: 1px solid rgba(239,68,68,0.2); border-radius: 8px;">
          <label style="display:flex; align-items:center; gap:8px; font-size:13px; font-weight:600; color:var(--text-primary); cursor:pointer;">
            <input type="checkbox" class="inp-is-hot"> Đánh dấu là Nguồn Tin Nóng (Hot) 🔥
          </label>
          <div style="margin-top: 8px;">
            <label style="font-size: 12px; font-weight: 600; color: var(--text-secondary); margin-bottom: 4px; display: block">Link RSS/Mục chuyên biệt cho tin nóng (Tùy chọn)</label>
            <input type="text" class="input inp-url-hot" placeholder="VD: https://vnexpress.net/tin-nong.rss">
          </div>
        </div>
        
        <!-- Tính năng MXH / Mở trực tiếp -->
        <div style="display: flex; gap: 12px; margin-bottom: 12px;">
          <div style="flex: 1; padding: 12px; background: rgba(59, 130, 246, 0.05); border: 1px solid rgba(59,130,246,0.2); border-radius: 8px;">
            <label style="display:flex; align-items:center; gap:8px; font-size:13px; font-weight:600; color:var(--text-primary); cursor:pointer;">
              <input type="checkbox" class="inp-title-only"> Chỉ hiển thị tựa đề (Mở trực tiếp web/MXH) 🔗
            </label>
            <div style="font-size: 11px; color: var(--text-secondary); margin-top: 4px;">Dành cho Google News, PUBG, Facebook, v.v. Bấm vào sẽ mở tab mới thay vì vào trang đọc.</div>
          </div>
          
          <!-- Chọn màu thẻ -->
          <div style="padding: 12px; background: rgba(255, 255, 255, 0.05); border: 1px solid var(--border-strong); border-radius: 8px; display: flex; flex-direction: column; align-items: center; justify-content: center;">
            <label style="font-size: 11px; font-weight: 600; color: var(--text-secondary); margin-bottom: 4px; display: block">Màu thẻ</label>
            <input type="color" class="inp-color" value="#3b82f6" style="width: 32px; height: 32px; border: none; border-radius: 4px; cursor: pointer; padding: 0; background: transparent;">
          </div>
        </div>

      </div>
    `;
  }
  formsContainer.innerHTML = html;
}

let currentFormCount = 1;

document.getElementById('btn-count-inc').addEventListener('click', () => {
  if (editingIndex >= 0) return;
  if (currentFormCount < 10) {
    currentFormCount++;
    document.getElementById('txt-count').textContent = currentFormCount;
    renderForms(currentFormCount);
  }
});

document.getElementById('btn-count-dec').addEventListener('click', () => {
  if (editingIndex >= 0) return;
  if (currentFormCount > 1) {
    currentFormCount--;
    document.getElementById('txt-count').textContent = currentFormCount;
    renderForms(currentFormCount);
  }
});

// Khởi tạo form ban đầu
renderForms(1);

function setStatus(msg, isError=false, isSuccess=false) {
  ghStatus.textContent = msg;
  ghStatus.style.color = isError ? 'var(--accent-rose)' : (isSuccess ? 'var(--accent-emerald)' : 'var(--text-secondary)');
}

async function fetchSourcesFromGithub() {
  const owner = ghOwner.value.trim();
  const repo = ghRepo.value.trim();
  let token = ghToken.value.trim();
  if (token === '********') token = savedCreds.token;
  
  if(!owner || !repo) return setStatus("Vui lòng nhập GitHub Username và Repo.", true);
  
  localStorage.setItem('gh_creds', JSON.stringify({owner, repo, token}));
  setStatus("Đang tải dữ liệu từ GitHub...");
  btnLoadGh.disabled = true;
  
  try {
    const headers = { 'Accept': 'application/vnd.github.v3+json' };
    if(token) headers['Authorization'] = `token ${token}`;
    
    const res = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/sources.json`, { headers });
    if(!res.ok) throw new Error(res.statusText);
    
    const data = await res.json();
    githubSha = data.sha;
    
    const decodedContent = decodeURIComponent(escape(window.atob(data.content)));
    sourcesData = JSON.parse(decodedContent);
    
    setStatus("Tải thành công!", false, true);
    renderSources();
  } catch(e) {
    setStatus(`Lỗi: ${e.message}`, true);
  } finally {
    btnLoadGh.disabled = false;
  }
}

async function pushSourcesToGithub() {
  const owner = ghOwner.value.trim();
  const repo = ghRepo.value.trim();
  let token = ghToken.value.trim();
  if (token === '********') token = savedCreds.token;
  
  if(!owner || !repo || !token) {
    alert("Vui lòng nhập Personal Access Token để có quyền lưu thay đổi lên GitHub.");
    return;
  }
  
  setStatus("Đang lưu lên GitHub...");
  btnSave.disabled = true;
  
  try {
    const contentStr = JSON.stringify(sourcesData, null, 2);
    const encodedContent = window.btoa(unescape(encodeURIComponent(contentStr)));
    
    const res = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/sources.json`, {
      method: 'PUT',
      headers: {
        'Accept': 'application/vnd.github.v3+json',
        'Authorization': `token ${token}`,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        message: 'Update sources via Web UI',
        content: encodedContent,
        sha: githubSha
      })
    });
    
    if(!res.ok) throw new Error(res.statusText);
    const data = await res.json();
    githubSha = data.content.sha;
    
    setStatus("Đã lưu thành công lên GitHub!", false, true);
    resetForm();
    renderSources();
    
    // Tự kích hoạt actions
    try {
      await fetch(`https://api.github.com/repos/${owner}/${repo}/actions/workflows/update-news.yml/dispatches`, {
        method: 'POST',
        headers: {
          'Accept': 'application/vnd.github.v3+json',
          'Authorization': `token ${token}`
        },
        body: JSON.stringify({ ref: 'main' })
      });
      setStatus("Đã lưu và tự động kích hoạt tiến trình cào tin!", false, true);
    } catch(e) {}
    
  } catch(e) {
    setStatus(`Lỗi lưu file: ${e.message}`, true);
    alert(`Lỗi lưu: ${e.message}`);
  } finally {
    btnSave.disabled = false;
  }
}

function renderSources() {
  sourceCount.textContent = sourcesData.length;
  
  if (sourcesData.length === 0) {
    sourcesList.innerHTML = '<p style="color:var(--text-muted)">Không có nguồn nào.</p>';
    return;
  }
  
  sourcesList.innerHTML = sourcesData.map((s, idx) => `
    <div style="background: var(--bg-dark); border: 1px solid var(--border-strong); padding: 16px; border-radius: var(--radius-md); display: flex; justify-content: space-between; align-items: center;">
      <div>
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:4px">
          <span class="tag ${s.region === 'vn' ? 'tag-vn' : 'tag-intl'}">${s.region === 'vn' ? 'VN' : 'INTL'}</span>
          <span class="tag" style="background:${s.color || 'rgba(255,255,255,0.1)'};color:#fff">${s.type === 'youtube' ? 'YT' : 'WEB'}</span>
          ${s.url_hot_is_hot ? '<span class="tag tag-hot">🔥 NÓNG</span>' : ''}
          ${s.title_only ? '<span class="tag" style="background:rgba(59,130,246,0.2);color:#60a5fa">🔗 DIRECT</span>' : ''}
          <h4 style="margin:0; font-size:15px">${s.name}</h4>
        </div>
        <a href="${s.url}" target="_blank" style="font-size:13px; color:var(--text-muted)">${s.url}</a>
        ${s.url_hot ? `<div style="font-size:11px; color:var(--text-secondary); margin-top:4px;">Link Hot: ${s.url_hot}</div>` : ''}
      </div>
      <div style="display:flex; gap:8px;">
        <button class="btn btn-outline" style="padding: 6px 12px; font-size:12px" onclick="editSource(${idx})">Sửa</button>
        <button class="btn btn-outline" style="padding: 6px 12px; font-size:12px; color:var(--accent-rose); border-color:var(--accent-rose)" onclick="deleteSource(${idx})">Xóa</button>
      </div>
    </div>
  `).join('');
}

window.editSource = function(idx) {
  editingIndex = idx;
  const s = sourcesData[idx];
  
  // Ép số lượng về 1 để sửa
  currentFormCount = 1;
  document.getElementById('txt-count').textContent = 1;
  document.getElementById('btn-count-inc').disabled = true;
  document.getElementById('btn-count-dec').disabled = true;
  renderForms(1);
  
  const form = document.querySelector('.source-form-item');
  form.querySelector('.inp-name').value = s.name;
  form.querySelector('.inp-url').value = s.url;
  
  // Update Radio
  const regionValue = s.region || 'vn';
  form.querySelector(`input.inp-region[value="${regionValue}"]`).checked = true;
  
  form.querySelector('.inp-is-hot').checked = !!s.url_hot_is_hot;
  form.querySelector('.inp-url-hot').value = s.url_hot || '';
  form.querySelector('.inp-title-only').checked = !!s.title_only;
  form.querySelector('.inp-color').value = s.color || '#3b82f6';
  
  formTitle.textContent = "Sửa nguồn: " + s.name;
  btnCancel.style.display = 'block';
  btnSave.textContent = "Cập nhật & Đẩy GitHub";
  
  // Tự động cuộn lên form thêm nguồn
  document.getElementById('add-form-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
};

window.deleteSource = async function(idx) {
  if(!confirm(`Xóa nguồn "${sourcesData[idx].name}"?`)) return;
  sourcesData.splice(idx, 1);
  await pushSourcesToGithub();
};

function resetForm() {
  editingIndex = -1;
  document.getElementById('btn-count-inc').disabled = false;
  document.getElementById('btn-count-dec').disabled = false;
  currentFormCount = 1;
  document.getElementById('txt-count').textContent = 1;
  renderForms(1);
  formTitle.textContent = "Thêm Nguồn Mới";
  btnCancel.style.display = 'none';
  btnSave.textContent = "Lưu & Đẩy lên GitHub";
}

btnCancel.addEventListener('click', resetForm);

btnSave.addEventListener('click', () => {
  const formItems = document.querySelectorAll('.source-form-item');
  let hasValid = false;
  
  formItems.forEach(form => {
    const name = form.querySelector('.inp-name').value.trim();
    const url = form.querySelector('.inp-url').value.trim();
    const region = form.querySelector('input.inp-region:checked').value;
    const isHot = form.querySelector('.inp-is-hot').checked;
    const urlHot = form.querySelector('.inp-url-hot').value.trim();
    const titleOnly = form.querySelector('.inp-title-only').checked;
    const color = form.querySelector('.inp-color').value;
    
    if(!name || !url) return;
    hasValid = true;
    
    let type = 'auto';
    if(url.includes('youtube.com') || url.includes('youtu.be')) type = 'youtube';
    else if(url.endsWith('.rss') || url.endsWith('.xml')) type = 'rss';
    
    const newItem = { 
      name, 
      url, 
      region, 
      type,
      url_hot_is_hot: isHot,
      url_hot: urlHot,
      title_only: titleOnly,
      color: color
    };
    
    if (editingIndex >= 0) {
      sourcesData[editingIndex] = newItem;
    } else {
      sourcesData.push(newItem);
    }
  });
  
  if(!hasValid) return alert("Vui lòng nhập Tên và URL cho ít nhất 1 nguồn.");
  
  pushSourcesToGithub();
});

btnLoadGh.addEventListener('click', fetchSourcesFromGithub);

// Auto load if creds exist
if(savedCreds.owner && savedCreds.repo) {
  fetchSourcesFromGithub();
}


// Global Bottom Nav Scroll Logic
let lastScrollY = window.scrollY;
window.addEventListener('scroll', () => {
  const currentScrollY = window.scrollY;
  const bottomNav = document.querySelector('.bottom-nav');
  if (bottomNav) {
    if (currentScrollY > lastScrollY && currentScrollY > 60) {
      bottomNav.classList.add('nav-hidden');
    } else {
      bottomNav.classList.remove('nav-hidden');
    }
  }
  lastScrollY = currentScrollY;
}, { passive: true });




// Tactile Feedback Logic for Bottom Nav (using Pointer Events for 100% reliability)
document.querySelectorAll('.bottom-nav-item').forEach(item => {
  item.addEventListener('pointerdown', (e) => {
    item.classList.add('is-pressed');
    item.setPointerCapture(e.pointerId);
  }, {passive: true});
  const removePress = (e) => {
    item.classList.remove('is-pressed');
    if (e && e.pointerId) {
      try { item.releasePointerCapture(e.pointerId); } catch(err) {}
    }
  };
  item.addEventListener('pointerup', removePress);
  item.addEventListener('pointercancel', removePress);
  item.addEventListener('pointerleave', removePress);
});

  const removePress = () => item.classList.remove('is-pressed');
  item.addEventListener('touchend', removePress);
  item.addEventListener('touchcancel', removePress);
  item.addEventListener('mouseleave', removePress);
});

