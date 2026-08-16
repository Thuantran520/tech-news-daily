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
          <div style="display: flex; gap: 8px;">
            <input type="text" class="input inp-url" placeholder="VD: https://vnexpress.net" style="flex: 1;">
            <button type="button" class="btn btn-outline btn-demo" style="padding: 12px; margin: 0; border-radius: 8px; cursor: pointer; flex-shrink: 0; font-size: 13px; display: inline-flex; align-items: center; gap: 6px; box-shadow: none;">
              <i class="ph-bold ph-flask"></i> Kiểm tra
            </button>
          </div>
          <div class="demo-result" style="display: none; margin-top: 8px; font-size: 12px; padding: 12px; border-radius: 8px; background: rgba(0,0,0,0.2); border: 1px solid var(--border-strong); overflow: hidden; max-height: 200px; overflow-y: auto;"></div>
        </div>
        
        <div style="margin-bottom:12px">
          <label style="font-size: 12px; font-weight: 600; color: var(--text-secondary); margin-bottom: 4px; display: block">Ảnh đại diện (Tải lên file hoặc nhập URL)</label>
          <div style="display: flex; gap: 8px; align-items: center;">
            <input type="text" class="input inp-custom-icon" placeholder="URL ảnh hoặc Base64..." style="flex: 1;">
            <label class="btn btn-outline" style="padding: 12px; margin: 0; border-radius: 8px; cursor: pointer; flex-shrink: 0; font-size: 13px; display: inline-flex; align-items: center; gap: 6px; box-shadow: none;">
              <i class="ph-bold ph-upload-simple"></i> Chọn File
              <input type="file" class="inp-file-icon" accept="image/*" style="display: none;">
            </label>
          </div>
          <div class="avatar-preview-wrap" style="margin-top: 8px; display: none; align-items: center; gap: 8px;">
            <img class="avatar-preview" src="" style="width: 32px; height: 32px; border-radius: 6px; object-fit: cover; border: 1px solid var(--border-strong);">
            <span style="font-size: 11px; color: var(--text-muted);">Xem trước ảnh đại diện</span>
          </div>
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

        <!-- Cấu hình nguồn tin nâng cao (Toggles & Color) -->
        <div style="display: flex; flex-direction: column; gap: 12px; margin-top: 16px; padding: 16px; background: rgba(255, 255, 255, 0.02); border: 1px solid var(--border-light); border-radius: 12px;">
          <div style="font-size: 11px; font-weight: 700; color: var(--text-muted); letter-spacing: 0.5px; text-transform: uppercase; margin-bottom: 4px;">Cài đặt nguồn tin nâng cao</div>
          
          <!-- Toggle Tin Nóng -->
          <div style="display: flex; flex-direction: column; gap: 8px; padding: 12px; background: rgba(239, 68, 68, 0.03); border: 1px solid rgba(239, 68, 68, 0.1); border-radius: 10px;">
            <label class="switch-label">
              <span style="display: flex; align-items: center; gap: 8px; font-size: 13px;"><i class="ph-bold ph-fire" style="color:var(--accent-rose); font-size: 16px;"></i> Nguồn Tin Nóng (Hot) 🔥</span>
              <input type="checkbox" class="switch-input inp-is-hot">
              <span class="switch-slider"></span>
            </label>
            <div class="url-hot-container" style="display: none; margin-top: 8px; animation: fadeIn 0.3s ease;">
              <label style="font-size: 11px; font-weight: 600; color: var(--text-secondary); margin-bottom: 4px; display: block">Link RSS/Mục chuyên biệt cho tin nóng (Tùy chọn)</label>
              <div style="display: flex; gap: 8px;">
                <input type="text" class="input inp-url-hot" placeholder="VD: https://vnexpress.net/tin-nong.rss" style="padding: 8px 12px; font-size: 13px; flex: 1;">
                <button type="button" class="btn btn-outline btn-demo-hot" style="padding: 8px 12px; margin: 0; border-radius: 8px; cursor: pointer; flex-shrink: 0; font-size: 12px; display: inline-flex; align-items: center; gap: 6px; box-shadow: none;">
                  <i class="ph-bold ph-flask"></i> Test
                </button>
              </div>
              <div class="demo-result-hot" style="display: none; margin-top: 8px; font-size: 11px; padding: 10px; border-radius: 8px; background: rgba(0,0,0,0.2); border: 1px solid var(--border-strong); overflow: hidden; max-height: 200px; overflow-y: auto;"></div>
            </div>
          </div>

          <!-- Toggle Chỉ hiển thị tựa đề -->
          <div style="padding: 12px; background: rgba(59, 130, 246, 0.03); border: 1px solid rgba(59, 130, 246, 0.1); border-radius: 10px; display: flex; flex-direction: column; gap: 6px;">
            <label class="switch-label">
              <span style="display: flex; align-items: center; gap: 8px; font-size: 13px;"><i class="ph-bold ph-link" style="color:var(--accent-primary); font-size: 16px;"></i> Chỉ hiển thị tựa đề (Direct Link) 🔗</span>
              <input type="checkbox" class="switch-input inp-title-only">
              <span class="switch-slider"></span>
            </label>
            <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">Mở trực tiếp link bài gốc khi bấm vào card (dành cho PUBG, Reddit, Facebook, v.v.)</div>
          </div>

          <!-- Toggle Bỏ qua dịch tựa đề -->
          <div style="padding: 12px; background: rgba(139, 92, 246, 0.03); border: 1px solid rgba(139, 92, 246, 0.1); border-radius: 10px; display: flex; flex-direction: column; gap: 6px;">
            <label class="switch-label">
              <span style="display: flex; align-items: center; gap: 8px; font-size: 13px;"><i class="ph-bold ph-translate" style="color:#a855f7; font-size: 16px;"></i> Bỏ qua dịch tựa đề (Tiếng Anh) 🚫</span>
              <input type="checkbox" class="switch-input inp-skip-translate">
              <span class="switch-slider"></span>
            </label>
            <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">Giữ nguyên tựa đề tiếng Anh gốc (rất hữu ích cho các nguồn tin Bảo mật CVE/CISA)</div>
          </div>
          
          <!-- Toggle Nguồn học tiếng Anh -->
          <div style="padding: 12px; background: rgba(16, 185, 129, 0.03); border: 1px solid rgba(16, 185, 129, 0.1); border-radius: 10px; display: flex; flex-direction: column; gap: 6px;">
            <label class="switch-label">
              <span style="display: flex; align-items: center; gap: 8px; font-size: 13px;"><i class="ph-bold ph-graduation-cap" style="color:#10b981; font-size: 16px;"></i> Nguồn học Tiếng Anh 🎓</span>
              <span class="switch-slider"></span>
            </label>
            <div style="font-size: 11px; color: var(--text-muted); line-height: 1.4;">Chỉ hiển thị nguồn này ở phần Luyện Nghe / Học Tiếng Anh.</div>
          </div>

          <!-- Chọn màu thẻ & Độ phát sáng -->
          <div style="padding: 12px; background: rgba(255, 255, 255, 0.03); border: 1px solid var(--border-light); border-radius: 10px; display: flex; flex-direction: column; gap: 12px;">
            <div style="display: flex; align-items: center; justify-content: space-between;">
              <div style="flex: 1; margin-right: 12px;">
                <span style="font-size: 13px; font-weight: 600; color: var(--text-primary); display: block;"><i class="ph-bold ph-palette" style="color:var(--accent-amber); font-size: 16px;"></i> Tông màu thẻ tin 🎨</span>
                <span style="font-size: 11px; color: var(--text-muted); display: block; margin-top: 2px;">Tùy chỉnh màu viền và hiệu ứng phát sáng card</span>
              </div>
              <div style="position: relative; width: 36px; height: 36px; border-radius: 50%; overflow: hidden; border: 2px solid rgba(255,255,255,0.15); box-shadow: 0 0 10px rgba(0,0,0,0.3); cursor: pointer; transition: transform 0.2s;" class="color-picker-btn">
                <input type="color" class="inp-color" value="#3b82f6" style="position: absolute; top: -5px; left: -5px; width: 50px; height: 50px; border: none; cursor: pointer; background: transparent; padding: 0;">
              </div>
            </div>

            <!-- Thanh kéo độ phát sáng (Glow Intensity) -->
            <div style="border-top: 1px solid rgba(255,255,255,0.05); padding-top: 8px;">
              <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                <span style="font-size: 12px; font-weight: 600; color: var(--text-secondary);">Độ sáng hiệu ứng (Glow)</span>
                <span style="font-size: 11px; font-weight: 700; color: var(--accent-amber);" class="glow-val">50%</span>
              </div>
              <input type="range" class="inp-glow-intensity" min="0" max="1" step="0.1" value="0.5" style="width: 100%; cursor: pointer; accent-color: var(--accent-amber); background: rgba(255,255,255,0.1); height: 6px; border-radius: 3px; border: none; outline: none;">
            </div>

            <!-- Toggle Full Fill (Đổ đầy màu nền card) -->
            <div style="border-top: 1px solid rgba(255,255,255,0.05); padding-top: 8px;">
              <label class="switch-label">
                <span style="display: flex; align-items: center; gap: 8px; font-size: 12px;"><i class="ph-bold ph-paint-bucket" style="color:var(--accent-emerald)"></i> Tô màu nền thẻ (Full Fill)</span>
                <input type="checkbox" class="switch-input inp-glow-fill">
                <span class="switch-slider"></span>
              </label>
              <div style="font-size: 10px; color: var(--text-muted); margin-top: 4px; line-height: 1.4;">Bật để đổ bóng màu vào nền card. Tắt để chỉ phát sáng viền.</div>
            </div>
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

// Handle clicks on forms container (Demo button)
formsContainer.addEventListener('click', (e) => {
  const demoBtn = e.target.closest('.btn-demo') || e.target.closest('.btn-demo-hot');
  if (demoBtn) {
    const isHot = demoBtn.classList.contains('btn-demo-hot');
    const formItem = demoBtn.closest('.source-form-item');
    const url = formItem.querySelector(isHot ? '.inp-url-hot' : '.inp-url').value.trim();
    const resultDiv = formItem.querySelector(isHot ? '.demo-result-hot' : '.demo-result');
    if (!url) {
      alert("Vui lòng nhập đường dẫn trước khi kiểm tra!");
      return;
    }
    resultDiv.style.display = 'block';
    resultDiv.innerHTML = '<span style="color:var(--text-muted)"><i class="ph-bold ph-spinner ph-spin"></i> Đang kiểm tra...</span>';
    
    let isYoutube = url.includes('youtube.com') || url.includes('youtu.be');
    if (isYoutube) {
       resultDiv.innerHTML = '<span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Định dạng YouTube hợp lệ. Tiến trình sẽ tự động lấy video mới nhất.</span>';
       return;
    }

    fetch(`https://api.rss2json.com/v1/api.json?rss_url=${encodeURIComponent(url)}`)
      .then(res => res.json())
      .then(data => {
        if (data.status === 'ok') {
           const sourceName = formItem.querySelector('.inp-name').value.trim() || 'Tên Nguồn';
           const color = formItem.querySelector('.inp-color').value;
           const titleOnly = formItem.querySelector('.inp-title-only').checked;
           const region = formItem.querySelector('input.inp-region:checked').value;
           const intensity = parseFloat(formItem.querySelector('.inp-glow-intensity').value) || 0.5;
           const fill = formItem.querySelector('.inp-glow-fill').checked;
           const type = 'WEB'; // RSS usually means web
           const typeClass = 'tag-intl';
           const customIcon = formItem.querySelector('.inp-custom-icon').value.trim();
           let domain = '';
           try { domain = new URL(url).hostname; } catch(e){}
           const favicon = customIcon || (domain ? `https://www.google.com/s2/favicons?domain=${domain}&sz=32` : '');
           
           let cardStyle = '';
           if (color) {
             const mixPercent = Math.round(intensity * 20);
             if (fill) {
               cardStyle += ` background: linear-gradient(135deg, color-mix(in srgb, ${color} ${Math.round(mixPercent * 0.7)}%, var(--bg-card)), var(--bg-card));`;
             }
             cardStyle += ` border: 1px solid color-mix(in srgb, ${color} ${Math.round(25 + mixPercent * 0.5)}%, rgba(255,255,255,0.05));`;
             cardStyle += ` box-shadow: 0 0 20px color-mix(in srgb, ${color} ${mixPercent}%, transparent), 0 4px 15px rgba(0, 0, 0, 0.4);`;
           }
           
           let itemsHtml = `<div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; margin-top: 12px; pointer-events: none;">` + data.items.slice(0, 2).map(item => {
              let thumb = item.thumbnail;
              if (!thumb && item.description) {
                const imgMatch = item.description.match(/<img[^>]+src=["']([^"']+)["']/i);
                if (imgMatch && imgMatch[1]) thumb = imgMatch[1];
              }
              let descHtml = '';
              if (!titleOnly && item.description) {
                  let descText = item.description.replace(/<[^>]+>/g, '');
                  if (item.link && item.link.includes('cvefeed.io/vuln/detail/CVE-')) {
                      let score = null;
                      let level = null;
                      const sevMatch = item.description.match(/Severity:\s*(?:<\/strong>\s*)?([\d.]+)\s*\|\s*([A-Z]+)/i) || item.description.match(/(?:Severity|Mức độ|Nghiêm trọng)[^\d]*([\d.]+)\s*(?:\||-)?\s*([A-Za-z]+)?/i);
                      if (sevMatch) {
                          score = parseFloat(sevMatch[1]);
                          level = sevMatch[2] ? sevMatch[2].toUpperCase() : '';
                      }
                      
                      const descMatch = descText.match(/(?:Description|Nội dung|Summary)\s*:\s*([\s\S]+)/i);
                      let cleanDescText = descMatch ? descMatch[1] : descText;
                      
                      let cleanDesc = cleanDescText.replace(/CVE ID\s*:\s*CVE-[\d-]+/ig, '')
                                              .replace(/Published\s*:[^|]+\|\s*[^A-Z]+/ig, '')
                                              .replace(/Severity:\s*[\d.]+\s*\|\s*[A-Z]+/ig, '')
                                              .replace(/(?:Mức độ|Nghiêm trọng)[^\d]*[\d.]+\s*(?:\||-)?\s*[A-Za-z]*/ig, '')
                                              .replace(/Visit the link for more details.*/ig, '')
                                              .trim();
                      
                      if (score !== null && !isNaN(score)) {
                          let sevColor = 'var(--accent-emerald)';
                          if (score >= 9.0) sevColor = 'var(--accent-rose)';
                          else if (score >= 7.0) sevColor = '#ff6600';
                          else if (score >= 4.0) sevColor = 'var(--accent-amber)';
                          
                          descHtml = `<div style="background:var(--bg-elevated); border-left:4px solid ${sevColor}; border-radius:0 8px 8px 0; padding:10px; margin-top:8px; margin-bottom:8px;"><div style="display:inline-flex; align-items:center; gap:6px; background:color-mix(in srgb, ${sevColor} 15%, transparent); color:${sevColor}; padding:4px 10px; border-radius:6px; border: 1px solid color-mix(in srgb, ${sevColor} 40%, transparent); font-weight:800; font-size:13px; margin-bottom:8px;"><i class="ph-fill ph-shield-warning" style="font-size:16px;"></i> CVSS ${score} ${level ? ' - ' + level : ''}</div><div style="-webkit-line-clamp: 3; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; font-size:13px; color:var(--text-secondary); line-height:1.5; font-family:monospace;">${cleanDesc}</div></div>`;
                      } else {
                          descHtml = `<span style="-webkit-line-clamp: 2; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden;">${cleanDesc}</span>`;
                      }
                  } else if (item.link && item.link.includes('cisa.gov')) {
                      let score = null;
                      const scoreMatch = descText.match(/(?:v[234]\s+|CVSS[^\d]+)([\d.]+)/i);
                      if (scoreMatch) {
                          score = parseFloat(scoreMatch[1]);
                      }
                      
                      let cleanDesc = descText.replace(/View CSAF/ig, '')
                                              .replace(/Summary/ig, '')
                                              .replace(/CVSS Vendor Equipment Vulnerabilities.*?v[234]\s+[\d.]+/ig, '')
                                              .trim();
                      
                      if (score !== null && !isNaN(score)) {
                          let sevColor = 'var(--accent-emerald)';
                          if (score >= 9.0) sevColor = 'var(--accent-rose)';
                          else if (score >= 7.0) sevColor = '#ff6600';
                          else if (score >= 4.0) sevColor = 'var(--accent-amber)';
                          
                          descHtml = `<div style="background:var(--bg-elevated); border-left:4px solid ${sevColor}; border-radius:0 8px 8px 0; padding:10px; margin-top:8px; margin-bottom:8px;"><div style="display:inline-flex; align-items:center; gap:6px; background:color-mix(in srgb, ${sevColor} 15%, transparent); color:${sevColor}; padding:4px 10px; border-radius:6px; border: 1px solid color-mix(in srgb, ${sevColor} 40%, transparent); font-weight:800; font-size:13px; margin-bottom:8px;"><i class="ph-fill ph-shield-check" style="font-size:16px;"></i> CISA CVSS ${score}</div><div style="-webkit-line-clamp: 3; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; font-size:13px; color:var(--text-secondary); line-height:1.5; font-family:monospace;">${cleanDesc}</div></div>`;
                      } else {
                          let sevColor = 'var(--accent-amber)';
                          descHtml = `<div style="background:var(--bg-elevated); border-left:4px solid ${sevColor}; border-radius:0 8px 8px 0; padding:10px; margin-top:8px; margin-bottom:8px;"><div style="display:inline-flex; align-items:center; gap:6px; background:rgba(245,158,11,0.15); color:var(--accent-amber); padding:4px 10px; border-radius:6px; border: 1px solid rgba(245,158,11,0.3); font-weight:800; font-size:13px; margin-bottom:8px;"><i class="ph-fill ph-warning-circle" style="font-size:16px;"></i> CISA ALERT</div><div style="-webkit-line-clamp: 3; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; font-size:13px; color:var(--text-secondary); line-height:1.5; font-family:monospace;">${cleanDesc}</div></div>`;
                      }
                  } else {
                      descHtml = `<span style="-webkit-line-clamp: 2; display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden;">${descText}</span>`;
                  }
                  descHtml = `<div class="card-summary" style="font-size: 12px; overflow:visible; display:block;">${descHtml}</div>`;
              }
              
              return `
              <div class="news-card" style="${cardStyle} opacity: 0.95; transform: none; margin: 0; min-height: 0;">
                ${thumb ? `<img src="${thumb}" class="card-image" style="height: 130px; border-bottom: 1px solid var(--border-light);" onerror="this.style.display='none'">` : ''}
                <div class="card-content" style="padding: 12px;">
                  <div class="card-meta">
                    <div class="card-source">
                      ${favicon ? `<img src="${favicon}" alt="logo" style="width: 14px; height: 14px; border-radius: 2px;">` : ''}
                      <span>${sourceName}</span>
                    </div>
                    <span>Vừa xong</span>
                  </div>
                  <h3 class="card-title" style="font-size: 14px; margin-bottom: 8px;">${item.title.replace(/^CVE-\d+-\d+\s*[-:]\s*/i, '')}</h3>
                  ${descHtml}
                  <div class="card-footer" style="margin-top: 10px;">
                    <div style="display:flex; gap:6px;">
                      <span class="tag ${region === 'vn' ? 'tag-vn' : 'tag-intl'}" style="font-size: 10px; padding: 2px 6px;">${region === 'vn' ? 'VN' : 'QUỐC TẾ'}</span>
                      <span class="tag ${typeClass}" style="font-size: 10px; padding: 2px 6px; ${color ? `background: ${color}; color: #fff;` : ''}">${type}</span>
                    </div>
                  </div>
                </div>
              </div>
           `}).join('') + `</div>`;
           
           resultDiv.innerHTML = `<span style="color:var(--accent-emerald)"><i class="ph-fill ph-check-circle"></i> Thành công! Lấy được ${data.items.length} bài viết. Bản xem trước giao diện thẻ tin:</span>${itemsHtml}`;
        } else {
           resultDiv.innerHTML = `<span style="color:var(--accent-rose)"><i class="ph-fill ph-warning-circle"></i> Không thể phân tích trực tiếp trên trình duyệt (CORS hoặc sai định dạng RSS). Tuy nhiên Backend (Python) có thể vẫn cào được nếu link hợp lệ.</span>`;
        }
      })
      .catch(err => {
         resultDiv.innerHTML = `<span style="color:var(--accent-rose)"><i class="ph-fill ph-warning-circle"></i> Lỗi kết nối (CORS block). Backend Python vẫn sẽ xử lý bình thường nếu link hợp lệ.</span>`;
      });
  }
});

// Handle file upload selection and manual URL input previews
formsContainer.addEventListener('change', (e) => {
  if (e.target.classList.contains('inp-file-icon')) {
    const file = e.target.files[0];
    if (file) {
      const formItem = e.target.closest('.source-form-item');
      if (file.size > 150 * 1024) {
        alert("Khuyến nghị: Hãy chọn ảnh nhỏ dưới 150KB (như icon PNG/SVG) để tránh file cấu hình sources.json quá nặng.");
      }
      const reader = new FileReader();
      reader.onload = (evt) => {
        const base64Url = evt.target.result;
        const inputUrl = formItem.querySelector('.inp-custom-icon');
        if (inputUrl) {
          inputUrl.value = base64Url;
        }
        
        // Show Preview
        const previewWrap = formItem.querySelector('.avatar-preview-wrap');
        const previewImg = formItem.querySelector('.avatar-preview');
        if (previewWrap && previewImg) {
          previewImg.src = base64Url;
          previewWrap.style.display = 'flex';
        }
      };
      reader.readAsDataURL(file);
    }
  }
  
  // Toggle Tin Nóng RSS input display
  if (e.target.classList.contains('inp-is-hot')) {
    const formItem = e.target.closest('.source-form-item');
    const container = formItem.querySelector('.url-hot-container');
    if (container) {
      container.style.display = e.target.checked ? 'block' : 'none';
    }
  }
});

formsContainer.addEventListener('input', (e) => {
  if (e.target.classList.contains('inp-custom-icon')) {
    const formItem = e.target.closest('.source-form-item');
    const url = e.target.value.trim();
    const previewWrap = formItem.querySelector('.avatar-preview-wrap');
    const previewImg = formItem.querySelector('.avatar-preview');
    if (previewWrap && previewImg) {
      if (url) {
        previewImg.src = url;
        previewWrap.style.display = 'flex';
      } else {
        previewWrap.style.display = 'none';
      }
    }
  }
  
  if (e.target.classList.contains('inp-glow-intensity')) {
    const formItem = e.target.closest('.source-form-item');
    const valSpan = formItem.querySelector('.glow-val');
    if (valSpan) {
      valSpan.textContent = Math.round(parseFloat(e.target.value) * 100) + "%";
    }
  }
});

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
    if(token) headers['Authorization'] = `Bearer ${token}`;
    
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

async function pushSourcesToGithub(customCommitMessage = 'Update sources via Web UI') {
  const owner = ghOwner.value.trim() || 'Thuantran520';
  const repo = ghRepo.value.trim() || 'tech-news-daily';
  let token = ghToken.value.trim();
  if (token === '********') token = savedCreds.token;
  
  if(!owner || !repo) {
    setStatus("Vui lòng nhập GitHub Username và Repo.", true);
    return false;
  }

  if(!token) {
    token = prompt("🔐 Nhập GitHub Personal Access Token (PAT) để đồng bộ lưu dữ liệu lên GitHub:")?.trim();
    if (token) {
      ghToken.value = '********';
      savedCreds.token = token;
      savedCreds.owner = owner;
      savedCreds.repo = repo;
      localStorage.setItem('gh_creds', JSON.stringify({ owner, repo, token }));
    } else {
      setStatus("Chưa cung cấp Personal Access Token để đồng bộ GitHub.", true);
      alert("Cần có GitHub Token để đồng bộ thay đổi lên repository.");
      return false;
    }
  }
  
  setStatus("Đang kết nối và đồng bộ lên GitHub...");
  btnSave.disabled = true;
  
  try {
    const headers = {
      'Accept': 'application/vnd.github.v3+json',
      'Authorization': `Bearer ${token}`
    };

    // Luôn lấy SHA mới nhất từ GitHub để tránh lỗi 409/422 Conflict
    try {
      const shaRes = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/sources.json`, { headers });
      if (shaRes.ok) {
        const shaData = await shaRes.json();
        githubSha = shaData.sha;
      }
    } catch(err) {
      console.warn("Could not pre-fetch SHA:", err);
    }

    const contentStr = JSON.stringify(sourcesData, null, 2);
    const encodedContent = window.btoa(unescape(encodeURIComponent(contentStr)));
    
    const res = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/sources.json`, {
      method: 'PUT',
      headers: {
        ...headers,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        message: customCommitMessage,
        content: encodedContent,
        sha: githubSha
      })
    });
    
    if(!res.ok) {
      const errData = await res.json().catch(() => ({}));
      throw new Error(errData.message || res.statusText);
    }
    const data = await res.json();
    githubSha = data.content ? data.content.sha : githubSha;
    
    setStatus("✅ Đã đồng bộ thành công lên GitHub!", false, true);
    resetForm();
    renderSources();
    
    // Tự kích hoạt GitHub Actions để cập nhật cào tin
    try {
      await fetch(`https://api.github.com/repos/${owner}/${repo}/actions/workflows/fetch_daily.yml/dispatches`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ ref: 'main' })
      });
      setStatus("✅ Đã lưu và kích hoạt GitHub Actions cào tin theo nguồn mới!", false, true);
    } catch(e) {}

    return true;
    
  } catch(e) {
    setStatus(`❌ Lỗi lưu GitHub: ${e.message}`, true);
    alert(`Lỗi đồng bộ GitHub: ${e.message}`);
    return false;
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
  
  sourcesList.innerHTML = sourcesData.map((s, idx) => {
    let avatarHtml = '';
    if (s.custom_icon) {
      avatarHtml = `<img src="${s.custom_icon}" style="width: 20px; height: 20px; border-radius: 4px; object-fit: cover;" onerror="this.style.display='none'">`;
    } else {
      let domain = '';
      try { domain = new URL(s.url).hostname; } catch(e){}
      const fallbackFavicon = domain ? `https://www.google.com/s2/favicons?domain=${domain}&sz=32` : '';
      if (fallbackFavicon) {
        avatarHtml = `<img src="${fallbackFavicon}" style="width: 20px; height: 20px; border-radius: 4px; object-fit: cover;" onerror="this.style.display='none'">`;
      }
    }
    return `
    <div style="background: var(--bg-dark); border: 1px solid var(--border-strong); padding: 16px; border-radius: var(--radius-md); display: flex; justify-content: space-between; align-items: center;">
      <div style="min-width: 0; flex: 1; margin-right: 12px;">
        <div style="display:flex; align-items:center; gap:8px; margin-bottom:4px; flex-wrap: wrap;">
          <span class="tag ${s.region === 'vn' ? 'tag-vn' : 'tag-intl'}">${s.region === 'vn' ? 'VN' : 'QUỐC TẾ'}</span>
          <span class="tag" style="${s.color ? `background:${s.color}; color:#fff;` : 'background:var(--bg-elevated); color:var(--text-secondary);'}">${s.type === 'youtube' ? 'YT' : 'WEB'}</span>
          ${s.url_hot_is_hot ? '<span class="tag tag-hot">🔥 NÓNG</span>' : ''}
          ${s.title_only ? '<span class="tag" style="background:rgba(59,130,246,0.2);color:#60a5fa">🔗 DIRECT</span>' : ''}
          ${avatarHtml}
          <h4 style="margin:0; font-size:15px">${s.name}</h4>
        </div>
        <a href="${s.url}" target="_blank" style="font-size:13px; color:var(--text-muted); display: block; overflow-wrap: anywhere; word-break: break-all;">${s.url}</a>
        ${s.url_hot ? `<div style="font-size:11px; color:var(--text-secondary); margin-top:4px; overflow-wrap: anywhere; word-break: break-all;">Link Hot: ${s.url_hot}</div>` : ''}
      </div>
      <div style="display:flex; gap:8px;">
        <button class="btn btn-outline" style="padding: 6px 12px; font-size:12px" onclick="editSource(${idx})">Sửa</button>
        <button class="btn btn-outline" style="padding: 6px 12px; font-size:12px; color:var(--accent-rose); border-color:var(--accent-rose)" onclick="deleteSource(${idx})">Xóa</button>
      </div>
    </div>
  `}).join('');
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
  form.querySelector('.inp-custom-icon').value = s.custom_icon || '';
  
  // Show image preview if custom_icon exists
  const previewWrap = form.querySelector('.avatar-preview-wrap');
  const previewImg = form.querySelector('.avatar-preview');
  if (previewWrap && previewImg) {
    if (s.custom_icon) {
      previewImg.src = s.custom_icon;
      previewWrap.style.display = 'flex';
    } else {
      previewWrap.style.display = 'none';
    }
  }
  
  // Update Radio
  const regionValue = s.region || 'vn';
  form.querySelector(`input.inp-region[value="${regionValue}"]`).checked = true;
  
  form.querySelector('.inp-is-hot').checked = !!s.url_hot_is_hot;
  form.querySelector('.inp-url-hot').value = s.url_hot || '';
  const hotContainer = form.querySelector('.url-hot-container');
  if (hotContainer) {
    hotContainer.style.display = s.url_hot_is_hot ? 'block' : 'none';
  }
  form.querySelector('.inp-title-only').checked = !!s.title_only;
  form.querySelector('.inp-skip-translate').checked = !!s.skip_translate_title;
  form.querySelector('.inp-color').value = s.color || '#3b82f6';
  
  const intensity = s.glow_intensity !== undefined ? s.glow_intensity : 0.5;
  form.querySelector('.inp-glow-intensity').value = intensity;
  const intensitySpan = form.querySelector('.glow-val');
  if (intensitySpan) {
    intensitySpan.textContent = Math.round(intensity * 100) + "%";
  }
  form.querySelector('.inp-glow-fill').checked = !!s.glow_fill;
  
  formTitle.textContent = "Sửa nguồn: " + s.name;
  btnCancel.style.display = 'block';
  btnSave.textContent = "Cập nhật & Đẩy GitHub";
  
  // Tự động cuộn lên form thêm nguồn
  document.getElementById('add-form-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
};

window.deleteSource = async function(idx) {
  const sourceToDelete = sourcesData[idx];
  if (!sourceToDelete) return;
  
  const ok = confirm(`🗑️ Bạn có chắc chắn muốn xóa nguồn "${sourceToDelete.name}" (${sourceToDelete.url}) và đồng bộ cập nhật lên GitHub không?`);
  if (!ok) return;
  
  // Tạm xóa khỏi danh sách giao diện
  sourcesData.splice(idx, 1);
  renderSources();
  
  setStatus(`Đang xóa nguồn "${sourceToDelete.name}" và đồng bộ lên GitHub...`);
  const success = await pushSourcesToGithub(`🗑️ Xóa nguồn tin: ${sourceToDelete.name}`);
  
  if (success) {
    alert(`✅ Đã xóa nguồn "${sourceToDelete.name}" và đồng bộ lên GitHub thành công!`);
  } else {
    // Hoàn tác lại danh sách nếu lưu thất bại
    sourcesData.splice(idx, 0, sourceToDelete);
    renderSources();
  }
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
    const customIcon = form.querySelector('.inp-custom-icon').value.trim();
    const region = form.querySelector('input.inp-region:checked').value;
    const isHot = form.querySelector('.inp-is-hot').checked;
    const urlHot = form.querySelector('.inp-url-hot').value.trim();
    const titleOnly = form.querySelector('.inp-title-only').checked;
    const skipTranslateTitle = form.querySelector('.inp-skip-translate').checked;
    const color = form.querySelector('.inp-color').value;
    const glowIntensity = parseFloat(form.querySelector('.inp-glow-intensity').value);
    const glowFill = form.querySelector('.inp-glow-fill').checked;
    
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
      skip_translate_title: skipTranslateTitle,
      color: color,
      custom_icon: customIcon,
      glow_intensity: glowIntensity,
      glow_fill: glowFill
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

// Tự động tải danh sách nguồn khi khởi động trang
(async function init() {
  if (savedCreds.owner && savedCreds.repo) {
    await fetchSourcesFromGithub();
  } else {
    try {
      const res = await fetch('sources.json?t=' + Date.now());
      if (res.ok) {
        sourcesData = await res.json();
        renderSources();
      }
    } catch(e) {}
  }
})();





