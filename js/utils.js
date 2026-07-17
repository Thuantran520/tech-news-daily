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
