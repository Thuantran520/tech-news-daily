/**
 * Tech News Daily - Common Utility Functions & Navigation
 */

// Safe JSON Parse Helper — Prevents Firefox / Chrome Syntax Errors on corrupted localStorage or strings
function safeJsonParse(str, fallback = null) {
  if (!str) return fallback;
  if (typeof str === 'object') return str;
  try {
    return JSON.parse(str);
  } catch (e) {
    console.warn("[safeJsonParse] Invalid JSON encountered, using fallback:", e.message);
    return fallback;
  }
}

// Format relative time
function timeAgo(ms) {
  const diff = Math.abs((Date.now() - ms) / 1000);
  if (diff < 3600) return Math.floor(diff / 60) + ' phút trước';
  if (diff < 86400) return Math.floor(diff / 3600) + ' giờ trước';
  return Math.floor(diff / 86400) + ' ngày trước';
}

// Extract domain from URL
function getDomain(url) {
  try {
    return new URL(url).hostname;
  } catch (e) {
    return '';
  }
}

// Global Bottom Nav Scroll & Pointer Logic
function initBottomNav() {
  let lastScrollY = window.scrollY;
  const bottomNav = document.querySelector('.bottom-nav');
  
  if (bottomNav) {
    // Đảm bảo ban đầu luôn hiển thị khi tải trang
    bottomNav.classList.remove('nav-hidden');
    
    // Khóa việc tự động ẩn thanh bottom bar trong 1.5 giây đầu (tránh layout shift và cuộn khôi phục của trình duyệt)
    let isLocked = true;
    setTimeout(() => {
      isLocked = false;
    }, 1500);

    // Khôi phục hiển thị bottom nav khi thay đổi kích thước sang màn hình di động (cho Device Emulation)
    window.addEventListener('resize', () => {
      if (window.innerWidth <= 768) {
        bottomNav.classList.remove('nav-hidden');
      }
    }, { passive: true });

    window.addEventListener('scroll', () => {
      const currentScrollY = window.scrollY;
      
      // Nếu cuộn lên sát đầu trang (trong khoảng 100px đầu), luôn hiển thị thanh điều hướng
      if (currentScrollY <= 100) {
        bottomNav.classList.remove('nav-hidden');
        lastScrollY = currentScrollY;
        return;
      }
      
      // Nếu đang trong thời gian khóa, luôn giữ thanh điều hướng hiển thị
      if (isLocked) {
        bottomNav.classList.remove('nav-hidden');
        lastScrollY = currentScrollY;
        return;
      }
      
      // Tính khoảng cách di chuyển để tránh việc nhạy quá mức hoặc bị ẩn do giật trang/F5 khôi phục cuộn
      const diff = currentScrollY - lastScrollY;
      if (diff > 15) {
        // Cuộn xuống đủ nhiều: ẩn đi
        bottomNav.classList.add('nav-hidden');
      } else if (diff < -15) {
        // Cuộn lên đủ nhiều: hiện lại
        bottomNav.classList.remove('nav-hidden');
      }
      
      lastScrollY = currentScrollY;
    }, { passive: true });
  }

  // Tactile Feedback Logic for Bottom Nav (using Pointer Events for 100% reliability)
  document.querySelectorAll('.bottom-nav-item').forEach(item => {
    item.addEventListener('pointerdown', (e) => {
      item.classList.add('is-pressed');
      item.setPointerCapture(e.pointerId);
    }, { passive: true });
    
    const removePress = (e) => {
      item.classList.remove('is-pressed');
      if (e && e.pointerId) {
        try {
          item.releasePointerCapture(e.pointerId);
        } catch (err) {}
      }
    };
    
    item.addEventListener('pointerup', removePress);
    item.addEventListener('pointercancel', removePress);
    item.addEventListener('pointerleave', removePress);
  });
}

// Initialize on DOMContentLoaded
document.addEventListener('DOMContentLoaded', () => {
  initBottomNav();
});

// Feedback Reason Modal (Production-ready Minimalist SaaS / Linear.app Style)
window.promptFeedbackReason = function(algoName) {
  return new Promise((resolve) => {
    const overlay = document.createElement('div');
    overlay.className = 'feedback-modal-overlay';
    overlay.style.cssText = `
      position: fixed; top: 0; left: 0; width: 100vw; height: 100vh;
      background: rgba(9, 14, 23, 0.82);
      display: flex; align-items: center; justify-content: center; z-index: 99999;
      opacity: 0; transition: opacity 0.2s ease-out;
    `;
    
    const modal = document.createElement('div');
    modal.className = 'feedback-modal-container';
    modal.style.cssText = `
      background: #0f172a;
      border: 1px solid #1e293b;
      border-radius: 8px; width: 92%; max-width: 440px;
      box-shadow: 0 12px 28px -4px rgba(0, 0, 0, 0.5);
      transform: translateY(10px) scale(0.98); transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), opacity 0.2s ease-out;
      color: #f8fafc; font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif);
      overflow: hidden;
    `;
    
    const displayAlgo = algoName || 'TextRank & ML';

    modal.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; padding:16px 20px; border-bottom:1px solid #1e293b; background:#0b0f19;">
        <div style="display:flex; align-items:center; gap:8px;">
          <span style="display:inline-flex; align-items:center; justify-content:center; width:24px; height:24px; border-radius:4px; background:rgba(59,130,246,0.12); color:#60a5fa; font-size:13px;">
            <i class="ph-bold ph-sliders"></i>
          </span>
          <h3 style="margin:0; font-size:14px; font-weight:700; color:#f8fafc; letter-spacing:-0.2px;">
            Góp Ý Đánh Giá Tóm Tắt
          </h3>
          <span style="font-size:11px; font-weight:600; padding:2px 7px; border-radius:4px; background:#1e293b; color:#94a3b8; border:1px solid #334155;">
            ${displayAlgo}
          </span>
        </div>
        <button id="feedback-close-x" aria-label="Đóng" style="background:transparent; border:none; color:#64748b; cursor:pointer; font-size:16px; width:28px; height:28px; border-radius:4px; display:inline-flex; align-items:center; justify-content:center; transition:background 0.15s, color 0.15s;">
          <i class="ph-bold ph-x"></i>
        </button>
      </div>

      <div style="padding:20px;">
        <p style="font-size:13px; color:#94a3b8; line-height:1.5; margin:0 0 16px 0;">
          Chọn phân loại vấn đề để hệ thống tự động cân chỉnh trọng số cho mô hình <strong>${displayAlgo}</strong>:
        </p>
        
        <div style="font-size:11px; font-weight:700; text-transform:uppercase; color:#64748b; margin-bottom:10px; letter-spacing:0.6px;">
          Phân loại phản hồi
        </div>
        
        <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:16px;">
          <button class="feedback-reason-chip is-selected" data-reason="Nội dung sai lệch/Không liên quan" style="background:#1e293b; color:#f8fafc; border:1px solid #3b82f6; border-left:3px solid #ef4444; padding:10px 12px; border-radius:6px; text-align:left; cursor:pointer; font-size:12px; font-weight:600; display:flex; align-items:center; gap:8px; transition:all 0.15s;">
            <i class="ph-bold ph-warning-circle" style="color:#ef4444; font-size:15px; flex-shrink:0;"></i>
            <span>Sai lệch / Khác bài</span>
          </button>

          <button class="feedback-reason-chip" data-reason="Thiếu thông tin quan trọng" style="background:#0b0f19; color:#94a3b8; border:1px solid #1e293b; border-left:3px solid transparent; padding:10px 12px; border-radius:6px; text-align:left; cursor:pointer; font-size:12px; font-weight:500; display:flex; align-items:center; gap:8px; transition:all 0.15s;">
            <i class="ph-bold ph-info" style="color:#f59e0b; font-size:15px; flex-shrink:0;"></i>
            <span>Thiếu chi tiết</span>
          </button>

          <button class="feedback-reason-chip" data-reason="Quá dài/Lan man" style="background:#0b0f19; color:#94a3b8; border:1px solid #1e293b; border-left:3px solid transparent; padding:10px 12px; border-radius:6px; text-align:left; cursor:pointer; font-size:12px; font-weight:500; display:flex; align-items:center; gap:8px; transition:all 0.15s;">
            <i class="ph-bold ph-scissors" style="color:#a855f7; font-size:15px; flex-shrink:0;"></i>
            <span>Quá dài / Lan man</span>
          </button>

          <button class="feedback-reason-chip" data-reason="Văn phong lủng củng/Khó hiểu" style="background:#0b0f19; color:#94a3b8; border:1px solid #1e293b; border-left:3px solid transparent; padding:10px 12px; border-radius:6px; text-align:left; cursor:pointer; font-size:12px; font-weight:500; display:flex; align-items:center; gap:8px; transition:all 0.15s;">
            <i class="ph-bold ph-text-aa" style="color:#10b981; font-size:15px; flex-shrink:0;"></i>
            <span>Khó hiểu / Lủng củng</span>
          </button>
        </div>

        <div style="margin-bottom:20px;">
          <label style="display:block; font-size:11px; font-weight:700; text-transform:uppercase; color:#64748b; margin-bottom:6px; letter-spacing:0.6px;">
            Ghi chú chi tiết (Không bắt buộc)
          </label>
          <textarea id="feedback-custom-note" placeholder="Nhập chi tiết cụ thể để mô hình học chính xác hơn..." style="width:100%; height:72px; background:#0b0f19; border:1px solid #1e293b; border-radius:6px; padding:10px 12px; color:#f8fafc; font-size:12.5px; resize:none; outline:none; box-sizing:border-box; font-family:inherit; transition:border-color 0.15s, box-shadow 0.15s;"></textarea>
        </div>
        
        <div style="display:flex; justify-content:space-between; align-items:center; pt-12; border-top:1px solid #1e293b; padding-top:16px;">
          <span style="font-size:11px; color:#64748b; display:flex; align-items:center; gap:5px;">
            <i class="ph-fill ph-shield-check" style="color:#10b981;"></i> Bộ Não Học Máy Thông Minh (Smart ML Active)
          </span>
          <div style="display:flex; gap:8px;">
            <button id="feedback-cancel-btn" style="background:transparent; color:#94a3b8; border:1px solid #1e293b; padding:7px 14px; border-radius:6px; cursor:pointer; font-size:12.5px; font-weight:500; transition:all 0.15s;">Hủy</button>
            <button id="feedback-submit-btn" style="background:#2563eb; color:#ffffff; border:none; padding:7px 16px; border-radius:6px; cursor:pointer; font-size:12.5px; font-weight:600; transition:all 0.15s; display:inline-flex; align-items:center; gap:6px;">
              <span>Gửi đánh giá</span>
              <i class="ph-bold ph-paper-plane-tilt"></i>
            </button>
          </div>
        </div>
      </div>
    `;
    
    overlay.appendChild(modal);
    document.body.appendChild(overlay);
    
    requestAnimationFrame(() => {
      overlay.style.opacity = '1';
      modal.style.transform = 'translateY(0) scale(1)';
    });

    let selectedReason = "Nội dung sai lệch/Không liên quan";

    // Setup chip states
    const chips = modal.querySelectorAll('.feedback-reason-chip');
    chips.forEach(chip => {
      chip.addEventListener('mouseenter', () => {
        if (chip.getAttribute('data-reason') !== selectedReason) {
          chip.style.background = '#1e293b';
          chip.style.color = '#f8fafc';
        }
      });
      chip.addEventListener('mouseleave', () => {
        if (chip.getAttribute('data-reason') !== selectedReason) {
          chip.style.background = '#0b0f19';
          chip.style.color = '#94a3b8';
        }
      });
      chip.addEventListener('click', () => {
        chips.forEach(c => {
          c.classList.remove('is-selected');
          c.style.borderColor = '#1e293b';
          c.style.borderLeftColor = 'transparent';
          c.style.background = '#0b0f19';
          c.style.color = '#94a3b8';
          c.style.fontWeight = '500';
        });
        
        chip.classList.add('is-selected');
        chip.style.borderColor = '#3b82f6';
        const icon = chip.querySelector('i');
        const iconColor = icon ? icon.style.color : '#3b82f6';
        chip.style.borderLeftColor = iconColor;
        chip.style.background = '#1e293b';
        chip.style.color = '#f8fafc';
        chip.style.fontWeight = '600';
        
        selectedReason = chip.getAttribute('data-reason');
      });
    });

    // Setup textarea focus state
    const noteTextarea = modal.querySelector('#feedback-custom-note');
    noteTextarea.addEventListener('focus', () => { 
      noteTextarea.style.borderColor = '#3b82f6'; 
      noteTextarea.style.boxShadow = '0 0 0 1px #3b82f6';
    });
    noteTextarea.addEventListener('blur', () => { 
      noteTextarea.style.borderColor = '#1e293b'; 
      noteTextarea.style.boxShadow = 'none';
    });

    // Close button hover
    const closeX = modal.querySelector('#feedback-close-x');
    closeX.addEventListener('mouseenter', () => { closeX.style.background = '#1e293b'; closeX.style.color = '#f8fafc'; });
    closeX.addEventListener('mouseleave', () => { closeX.style.background = 'transparent'; closeX.style.color = '#64748b'; });

    // Submit button state
    const submitBtn = modal.querySelector('#feedback-submit-btn');
    submitBtn.addEventListener('mouseenter', () => { submitBtn.style.background = '#1d4ed8'; });
    submitBtn.addEventListener('mouseleave', () => { submitBtn.style.background = '#2563eb'; });

    // Cancel button state
    const cancelBtn = modal.querySelector('#feedback-cancel-btn');
    cancelBtn.addEventListener('mouseenter', () => { cancelBtn.style.background = '#1e293b'; cancelBtn.style.color = '#f8fafc'; });
    cancelBtn.addEventListener('mouseleave', () => { cancelBtn.style.background = 'transparent'; cancelBtn.style.color = '#94a3b8'; });

    submitBtn.addEventListener('click', () => {
      const note = noteTextarea.value.trim();
      const finalReason = note ? `${selectedReason} (${note})` : selectedReason;
      closeModal(finalReason);
    });

    cancelBtn.addEventListener('click', () => closeModal(null));
    closeX.addEventListener('click', () => closeModal(null));
    overlay.addEventListener('click', (e) => { if (e.target === overlay) closeModal(null); });

    // Escape key
    const onKeydown = (e) => {
      if (e.key === 'Escape') {
        document.removeEventListener('keydown', onKeydown);
        closeModal(null);
      }
    };
    document.addEventListener('keydown', onKeydown);

    function closeModal(result) {
      document.removeEventListener('keydown', onKeydown);
      overlay.style.opacity = '0';
      modal.style.transform = 'translateY(10px) scale(0.98)';
      setTimeout(() => {
        if (document.body.contains(overlay)) {
          document.body.removeChild(overlay);
        }
        resolve(result);
      }, 150);
    }
  });
};


