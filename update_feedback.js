const fs = require('fs');

let articleJs = fs.readFileSync('/mnt/c/Tools/tech-news-daily/js/article.js', 'utf-8');

// 1. Replace the buttons in article.js
articleJs = articleJs.replace(
    /<div style="\$\{hideButtons\}">[\s\S]*?<\/div>/,
    `<div style="\${hideButtons}">
              <button onclick="window.openUnifiedFeedback('${algo}', '${articleData.id}', \${lang === 'vi'})" style="cursor:pointer; background:rgba(59,130,246,0.1); color:#3b82f6; border:1px solid rgba(59,130,246,0.2); border-radius:6px; padding:6px 14px; display:flex; align-items:center; gap:6px; font-weight:500;" title="Phản hồi & Cải thiện">
                <i class="ph-bold ph-lightbulb"></i> Phản hồi / Đóng góp
              </button>
            </div>`
);

// 2. We need to add window.openUnifiedFeedback to js/utils.js
let utilsJs = fs.readFileSync('/mnt/c/Tools/tech-news-daily/js/utils.js', 'utf-8');

const unifiedFeedbackCode = `
window.openUnifiedFeedback = function(algoName, articleId, hasTranslation) {
  const overlay = document.createElement('div');
  overlay.className = 'feedback-modal-overlay';
  overlay.style.cssText = \`
    position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
    background: rgba(9, 14, 23, 0.82);
    display: flex; align-items: center; justify-content: center; z-index: 99999;
    opacity: 0; transition: opacity 0.2s ease-out;
  \`;
  
  const modal = document.createElement('div');
  modal.className = 'feedback-modal-container';
  modal.style.cssText = \`
    background: #0f172a;
    border: 1px solid #1e293b;
    border-radius: 8px; width: 92%; max-width: 440px;
    box-shadow: 0 12px 28px -4px rgba(0, 0, 0, 0.5);
    transform: translateY(10px) scale(0.98); transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.2s ease-out;
    color: #f8fafc; font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif);
    overflow: hidden; display: flex; flex-direction: column;
  \`;
  
  const displayAlgo = algoName || 'Thuật toán';

  modal.innerHTML = \`
    <div style="display:flex; justify-content:space-between; align-items:center; padding:16px 20px; border-bottom:1px solid #1e293b; background:#0b0f19;">
      <div style="display:flex; align-items:center; gap:8px;">
        <span style="display:inline-flex; align-items:center; justify-content:center; width:24px; height:24px; border-radius:4px; background:rgba(59,130,246,0.12); color:#60a5fa; font-size:13px;">
          <i class="ph-bold ph-lightbulb"></i>
        </span>
        <h3 style="margin:0; font-size:14px; font-weight:700; color:#f8fafc; letter-spacing:-0.2px;">
          Đóng góp Cải thiện
        </h3>
      </div>
      <button id="feedback-close-x" style="background:transparent; border:none; color:#64748b; cursor:pointer; font-size:16px; width:28px; height:28px; border-radius:4px; display:inline-flex; align-items:center; justify-content:center; transition:background 0.15s, color 0.15s;">
        <i class="ph-bold ph-x"></i>
      </button>
    </div>

    <div style="display:flex; border-bottom:1px solid #1e293b; background:#0b0f19;">
      <button id="tab-summary" style="flex:1; padding:12px; background:transparent; border:none; color:#3b82f6; border-bottom:2px solid #3b82f6; font-weight:600; cursor:pointer; font-size:13px;">Tóm tắt (Thuật toán)</button>
      <button id="tab-translate" style="flex:1; padding:12px; background:transparent; border:none; color:#64748b; border-bottom:2px solid transparent; font-weight:500; cursor:pointer; font-size:13px; display:\${hasTranslation ? 'block' : 'none'}">Dịch thuật (AI/ML)</button>
    </div>

    <!-- SUMMARY SECTION -->
    <div id="section-summary" style="padding:20px; display:block;">
      <p style="font-size:13px; color:#94a3b8; margin:0 0 16px 0;">Đánh giá chất lượng tóm tắt của <strong>\${displayAlgo}</strong>:</p>
      <div style="display:flex; gap:12px; margin-bottom:16px;">
        <button id="btn-rate-up" style="flex:1; padding:10px; background:#1e293b; border:1px solid #334155; border-radius:6px; color:#f8fafc; font-weight:600; cursor:pointer; display:flex; align-items:center; justify-content:center; gap:6px;">
          <i class="ph-bold ph-thumbs-up" style="color:#10b981;"></i> Tốt
        </button>
        <button id="btn-rate-down" style="flex:1; padding:10px; background:#1e293b; border:1px solid #334155; border-radius:6px; color:#f8fafc; font-weight:600; cursor:pointer; display:flex; align-items:center; justify-content:center; gap:6px;">
          <i class="ph-bold ph-thumbs-down" style="color:#ef4444;"></i> Chưa Tốt
        </button>
      </div>
      
      <div id="reasons-container" style="display:none;">
          <div style="font-size:11px; font-weight:700; text-transform:uppercase; color:#64748b; margin-bottom:10px;">Lý do (Chọn 1)</div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:16px;">
            <button class="feedback-reason-chip is-selected" data-reason="Nội dung sai lệch" style="background:#1e293b; color:#f8fafc; border:1px solid #3b82f6; border-left:3px solid #ef4444; padding:8px; border-radius:6px; text-align:left; cursor:pointer; font-size:12px; display:flex; align-items:center; gap:6px;">
              <span>Sai lệch</span>
            </button>
            <button class="feedback-reason-chip" data-reason="Thiếu thông tin" style="background:#0b0f19; color:#94a3b8; border:1px solid #1e293b; padding:8px; border-radius:6px; text-align:left; cursor:pointer; font-size:12px; display:flex; align-items:center; gap:6px;">
              <span>Thiếu ý chính</span>
            </button>
          </div>
          <button id="btn-submit-summary-bad" style="width:100%; background:#2563eb; color:#fff; border:none; padding:10px; border-radius:6px; cursor:pointer; font-weight:600;">Gửi Phản Hồi</button>
      </div>
    </div>

    <!-- TRANSLATE SECTION -->
    <div id="section-translate" style="padding:20px; display:none;">
      <p style="font-size:13px; color:#94a3b8; margin:0 0 16px 0;">Giúp hệ thống học các thuật ngữ chuyên ngành tốt hơn. (Feedback sẽ được thêm vào Glossary)</p>
      
      <div style="margin-bottom:12px;">
        <label style="display:block; font-size:11px; font-weight:700; color:#64748b; margin-bottom:6px;">Từ Tiếng Anh Gốc (Sai)</label>
        <input type="text" id="trans-en-term" placeholder="Ví dụ: zero-day, container..." style="width:100%; background:#0b0f19; border:1px solid #1e293b; padding:10px; border-radius:6px; color:#fff; font-size:13px; box-sizing:border-box;">
      </div>
      <div style="margin-bottom:16px;">
        <label style="display:block; font-size:11px; font-weight:700; color:#64748b; margin-bottom:6px;">Nghĩa Tiếng Việt Đề Xuất</label>
        <input type="text" id="trans-vi-term" placeholder="Ví dụ: lỗ hổng zero-day..." style="width:100%; background:#0b0f19; border:1px solid #1e293b; padding:10px; border-radius:6px; color:#fff; font-size:13px; box-sizing:border-box;">
      </div>
      <button id="btn-submit-translate" style="width:100%; background:#10b981; color:#fff; border:none; padding:10px; border-radius:6px; cursor:pointer; font-weight:600; display:flex; align-items:center; justify-content:center; gap:6px;">
        <i class="ph-bold ph-graduation-cap"></i> Huấn Luyện AI
      </button>
    </div>
  \`;
  
  overlay.appendChild(modal);
  document.body.appendChild(overlay);
  
  requestAnimationFrame(() => {
    overlay.style.opacity = '1';
    modal.style.transform = 'translateY(0) scale(1)';
  });

  const close = () => {
    overlay.style.opacity = '0';
    modal.style.transform = 'translateY(10px) scale(0.98)';
    setTimeout(() => overlay.remove(), 200);
  };
  
  modal.querySelector('#feedback-close-x').onclick = close;
  overlay.onclick = (e) => { if(e.target === overlay) close(); };

  // TABS
  const tabSum = modal.querySelector('#tab-summary');
  const tabTrans = modal.querySelector('#tab-translate');
  const secSum = modal.querySelector('#section-summary');
  const secTrans = modal.querySelector('#section-translate');

  tabSum.onclick = () => {
    tabSum.style.color = '#3b82f6'; tabSum.style.borderBottomColor = '#3b82f6'; tabSum.style.fontWeight = '600';
    tabTrans.style.color = '#64748b'; tabTrans.style.borderBottomColor = 'transparent'; tabTrans.style.fontWeight = '500';
    secSum.style.display = 'block'; secTrans.style.display = 'none';
  };
  tabTrans.onclick = () => {
    tabTrans.style.color = '#3b82f6'; tabTrans.style.borderBottomColor = '#3b82f6'; tabTrans.style.fontWeight = '600';
    tabSum.style.color = '#64748b'; tabSum.style.borderBottomColor = 'transparent'; tabSum.style.fontWeight = '500';
    secTrans.style.display = 'block'; secSum.style.display = 'none';
  };

  // SUMMARY RATING
  let selectedReason = "Nội dung sai lệch";
  const chips = modal.querySelectorAll('.feedback-reason-chip');
  chips.forEach(chip => {
    chip.onclick = () => {
      chips.forEach(c => {
        c.classList.remove('is-selected');
        c.style.borderColor = '#1e293b'; c.style.borderLeftColor = 'transparent';
        c.style.background = '#0b0f19'; c.style.color = '#94a3b8';
      });
      chip.classList.add('is-selected');
      chip.style.borderColor = '#3b82f6'; chip.style.borderLeftColor = '#ef4444';
      chip.style.background = '#1e293b'; chip.style.color = '#f8fafc';
      selectedReason = chip.getAttribute('data-reason');
    };
  });

  const btnUp = modal.querySelector('#btn-rate-up');
  const btnDown = modal.querySelector('#btn-rate-down');
  const reasonsCont = modal.querySelector('#reasons-container');

  btnUp.onclick = () => {
    window.rateHeuristicArticle(algoName, 'up', null, articleId);
    close();
  };
  btnDown.onclick = () => {
    btnUp.style.display = 'none';
    btnDown.style.display = 'none';
    reasonsCont.style.display = 'block';
  };
  modal.querySelector('#btn-submit-summary-bad').onclick = () => {
    window.rateHeuristicArticle(algoName, 'down', selectedReason, articleId);
    close();
  };

  // TRANSLATE GLOSSARY
  modal.querySelector('#btn-submit-translate').onclick = async () => {
    const enTerm = modal.querySelector('#trans-en-term').value.trim();
    const viTerm = modal.querySelector('#trans-vi-term').value.trim();
    if(!enTerm || !viTerm) {
      alert("Vui lòng nhập đủ thuật ngữ!"); return;
    }
    
    // Save locally to display
    let toastHtml = \`<div style="display:flex; align-items:center; gap:8px;"><i class="ph-fill ph-check-circle" style="color:var(--accent-emerald);"></i> Đã ghi nhận học thuật ngữ: <strong>\${enTerm} -> \${viTerm}</strong></div>\`;
    if(window.showToastArticle) window.showToastArticle(toastHtml);
    
    // Attempt to sync to GitHub backend
    try {
      const creds = JSON.parse(localStorage.getItem('gh_creds') || '{}');
      if (creds.token) {
        const owner = creds.owner || 'Thuantran520';
        const repo = creds.repo || 'tech-news-daily';
        
        // Let's create an issue with label "glossary-training"
        await fetch(\`https://api.github.com/repos/\${owner}/\${repo}/issues\`, {
          method: 'POST',
          headers: {
            'Authorization': \`token \${creds.token}\`,
            'Accept': 'application/vnd.github.v3+json'
          },
          body: JSON.stringify({
            title: \`[Glossary Train] \${enTerm} -> \${viTerm}\`,
            body: \`Thuật toán dịch chưa tốt.\\n\\n**Từ gốc:** \${enTerm}\\n**Nghĩa đúng:** \${viTerm}\\n\\nAuto-generated by Glossary Training UI.\`,
            labels: ['glossary-training', 'enhancement']
          })
        });
      }
    } catch(e) {}
    
    close();
  };
};
`;

if (!utilsJs.includes('window.openUnifiedFeedback')) {
    utilsJs += '\n' + unifiedFeedbackCode;
}

fs.writeFileSync('/mnt/c/Tools/tech-news-daily/js/article.js', articleJs, 'utf-8');
fs.writeFileSync('/mnt/c/Tools/tech-news-daily/js/utils.js', utilsJs, 'utf-8');
