/**
 * Tech News Daily - Common Utility Functions & Navigation
 */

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

// Feedback Reason Modal
window.promptFeedbackReason = function() {
  return new Promise((resolve) => {
    // create overlay
    const overlay = document.createElement('div');
    overlay.style.position = 'fixed';
    overlay.style.top = '0'; overlay.style.left = '0';
    overlay.style.width = '100vw'; overlay.style.height = '100vh';
    overlay.style.backgroundColor = 'rgba(0,0,0,0.6)';
    overlay.style.backdropFilter = 'blur(4px)';
    overlay.style.display = 'flex';
    overlay.style.alignItems = 'center';
    overlay.style.justifyContent = 'center';
    overlay.style.zIndex = '99999';
    overlay.style.opacity = '0';
    overlay.style.transition = 'opacity 0.2s';
    
    // modal container
    const modal = document.createElement('div');
    modal.style.background = 'var(--bg-card, #1f2937)';
    modal.style.padding = '24px';
    modal.style.borderRadius = '16px';
    modal.style.width = '90%';
    modal.style.maxWidth = '400px';
    modal.style.boxShadow = '0 10px 25px rgba(0,0,0,0.5)';
    modal.style.transform = 'translateY(20px)';
    modal.style.transition = 'transform 0.2s, opacity 0.2s';
    modal.style.opacity = '0';
    
    modal.innerHTML = `
      <h3 style="margin-top:0; font-size:18px; color:var(--text-main, #f3f4f6); display:flex; align-items:center; gap:8px;">
        <i class="ph-bold ph-robot" style="color:var(--accent-primary)"></i> Đóng góp cho AI
      </h3>
      <p style="font-size:14px; color:var(--text-secondary, #9ca3af); line-height:1.5; margin-bottom:20px;">
        Phản hồi của bạn giúp huấn luyện và cải thiện độ chính xác của hệ thống Máy học (Machine Learning). Vui lòng cho biết lý do bạn đánh giá bài viết này tệ:
      </p>
      <div style="display:flex; flex-direction:column; gap:12px;">
        <button class="feedback-reason-btn" data-reason="Nội dung sai lệch/Không liên quan" style="background:var(--bg-hover, #374151); color:var(--text-main, #f3f4f6); border:1px solid var(--border-color, #4b5563); padding:12px; border-radius:8px; text-align:left; cursor:pointer; font-size:14px; display:flex; align-items:center; gap:10px; transition:all 0.2s;">
           <i class="ph-bold ph-warning-circle" style="font-size:18px; color:var(--accent-rose, #ef4444);"></i> Nội dung sai lệch hoặc không liên quan
        </button>
        <button class="feedback-reason-btn" data-reason="Thiếu thông tin quan trọng" style="background:var(--bg-hover, #374151); color:var(--text-main, #f3f4f6); border:1px solid var(--border-color, #4b5563); padding:12px; border-radius:8px; text-align:left; cursor:pointer; font-size:14px; display:flex; align-items:center; gap:10px; transition:all 0.2s;">
           <i class="ph-bold ph-info" style="font-size:18px; color:var(--accent-amber, #f59e0b);"></i> Thiếu thông tin quan trọng
        </button>
        <button class="feedback-reason-btn" data-reason="Văn phong lủng củng/Khó hiểu" style="background:var(--bg-hover, #374151); color:var(--text-main, #f3f4f6); border:1px solid var(--border-color, #4b5563); padding:12px; border-radius:8px; text-align:left; cursor:pointer; font-size:14px; display:flex; align-items:center; gap:10px; transition:all 0.2s;">
           <i class="ph-bold ph-text-aa" style="font-size:18px; color:var(--accent-emerald, #10b981);"></i> Văn phong lủng củng, khó hiểu
        </button>
      </div>
      <div style="margin-top:20px; text-align:right;">
        <button id="feedback-cancel-btn" style="background:transparent; color:var(--text-secondary, #9ca3af); border:none; padding:8px 16px; cursor:pointer; font-size:14px; transition:color 0.2s;">Hủy bỏ</button>
      </div>
    `;
    
    overlay.appendChild(modal);
    document.body.appendChild(overlay);
    
    // Animate in
    requestAnimationFrame(() => {
      overlay.style.opacity = '1';
      modal.style.opacity = '1';
      modal.style.transform = 'translateY(0)';
    });

    // Add hover effects via JS
    modal.querySelectorAll('.feedback-reason-btn').forEach(btn => {
      btn.addEventListener('mouseenter', () => { btn.style.borderColor = 'var(--accent-primary, #3b82f6)'; btn.style.background = 'rgba(59,130,246,0.1)'; });
      btn.addEventListener('mouseleave', () => { btn.style.borderColor = 'var(--border-color, #4b5563)'; btn.style.background = 'var(--bg-hover, #374151)'; });
      btn.addEventListener('click', () => {
        closeModal(btn.getAttribute('data-reason'));
      });
    });

    modal.querySelector('#feedback-cancel-btn').addEventListener('click', () => {
      closeModal(null);
    });
    
    overlay.addEventListener('click', (e) => {
      if(e.target === overlay) closeModal(null);
    });

    function closeModal(result) {
      overlay.style.opacity = '0';
      modal.style.opacity = '0';
      modal.style.transform = 'translateY(20px)';
      setTimeout(() => {
        if(document.body.contains(overlay)) {
          document.body.removeChild(overlay);
        }
        resolve(result);
      }, 200);
    }
  });
};
