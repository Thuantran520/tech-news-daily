import re

with open('dashboard.html', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace toggleDNA function
old_toggle_dna = """    async function toggleDNA() {
      const isChecked = document.getElementById('dna-toggle').checked;
      if (isChecked) {
        let token = localStorage.getItem('gh_pat');
        if (!token) {
          token = prompt('Vui lòng nhập GitHub Personal Access Token (PAT) để trigger workflow:\\n(Token này sẽ được lưu ở localStorage)');
          if (token) {
            localStorage.setItem('gh_pat', token);
          } else {
            document.getElementById('dna-toggle').checked = false;
            showToast('❌ Cần token để chạy GitHub Actions.', '#ef4444');
            return;
          }
        }

        showToast('🧬 Bắt đầu quy trình Tăng Cường Đột Biến ADN...', '#f59e0b');
        try {
          const response = await fetch('https://api.github.com/repos/Thuantran520/tech-news-daily/actions/workflows/train_weekly.yml/dispatches', {
            method: 'POST',
            headers: {
              'Accept': 'application/vnd.github.v3+json',
              'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({ ref: 'main' })
          });
          if (response.ok) {
            showToast('✅ Đã gửi yêu cầu huấn luyện lên GitHub Actions thành công!', '#10b981');
          } else {
            throw new Error('API Error: ' + response.statusText);
          }
        } catch(e) {
          showToast('⚠️ Lỗi: ' + e.message, '#ef4444');
          if(e.message.includes('401') || e.message.includes('404')) {
            localStorage.removeItem('gh_pat'); // clear invalid token
          }
        }
        setTimeout(() => {
          document.getElementById('dna-toggle').checked = false;
        }, 3000);
      }
    }"""

new_toggle_dna = """    let isTrainingActive = false;
    let ghToken = null;

    async function toggleDNA() {
      const isChecked = document.getElementById('dna-toggle').checked;
      if (isChecked) {
        ghToken = localStorage.getItem('gh_pat');
        if (!ghToken) {
          ghToken = prompt('Vui lòng nhập GitHub Personal Access Token (PAT) để trigger workflow:\\n(Token này sẽ được lưu ở localStorage)');
          if (ghToken) {
            localStorage.setItem('gh_pat', ghToken);
          } else {
            document.getElementById('dna-toggle').checked = false;
            showToast('❌ Cần token để chạy GitHub Actions.', '#ef4444');
            return;
          }
        }

        showToast('🧬 Bắt đầu quy trình Tăng Cường Đột Biến ADN...', '#f59e0b');
        try {
          const response = await fetch('https://api.github.com/repos/Thuantran520/tech-news-daily/actions/workflows/train_weekly.yml/dispatches', {
            method: 'POST',
            headers: {
              'Accept': 'application/vnd.github.v3+json',
              'Authorization': `Bearer ${ghToken}`
            },
            body: JSON.stringify({ ref: 'main' })
          });
          if (response.ok) {
            showToast('✅ Đã gửi yêu cầu huấn luyện! Kích hoạt BATTLE MODE...', '#10b981');
            startTrainingBattleMode();
          } else {
            throw new Error('API Error: ' + response.statusText);
          }
        } catch(e) {
          showToast('⚠️ Lỗi: ' + e.message, '#ef4444');
          if(e.message.includes('401') || e.message.includes('404')) {
            localStorage.removeItem('gh_pat');
          }
        }
        setTimeout(() => {
          document.getElementById('dna-toggle').checked = false;
        }, 3000);
      }
    }

    async function checkTrainingStatus() {
      if (!isTrainingActive || !ghToken) return;
      try {
        const response = await fetch('https://api.github.com/repos/Thuantran520/tech-news-daily/actions/runs?event=workflow_dispatch&status=in_progress', {
          headers: { 'Authorization': `Bearer ${ghToken}` }
        });
        const data = await response.json();
        // If total_count === 0, it means no workflow is currently running -> completed!
        if (data.total_count === 0) {
          stopTrainingBattleMode();
        }
      } catch(e) {}
    }

    let checkStatusInterval = null;
    function startTrainingBattleMode() {
      isTrainingActive = true;
      localStorage.setItem('vvip_stadium_unlocked', '1');
      document.getElementById('vvip-toggle').checked = true;
      renderVVIPStadium();
      
      if (checkStatusInterval) clearInterval(checkStatusInterval);
      // Wait a few seconds for the GitHub action to actually register as in_progress before polling
      setTimeout(() => {
        checkStatusInterval = setInterval(checkTrainingStatus, 15000);
      }, 10000);
    }

    function stopTrainingBattleMode() {
      if (!isTrainingActive) return;
      isTrainingActive = false;
      if (checkStatusInterval) clearInterval(checkStatusInterval);
      showToast('🎉 Huấn luyện hoàn tất! Đang cập nhật dữ liệu MVP mới...', '#f59e0b');
      fetchStats();
      fetchLeagueAndStore();
      setTimeout(renderVVIPStadium, 2000);
    }"""

content = content.replace(old_toggle_dna, new_toggle_dna)

# Replace renderVVIPStadium
old_render = """    function renderVVIPStadium() {
      const el = document.getElementById('vvip-stadium');
      if (!el) return;
      if (localStorage.getItem('vvip_stadium_unlocked') !== '1') { el.style.display='none'; return; }

      const coachRaw = window._coachData || {};
      
      el.style.display = 'block';
      el.innerHTML = `
        <div style="
          background: radial-gradient(ellipse at 50% 120%, #052e16 0%, #0a0a0f 60%);
          border: 2px solid rgba(16,185,129,0.4);
          border-radius: 20px;
          overflow: hidden;
          position: relative;
          padding: 0;
          box-shadow: 0 10px 40px rgba(0,0,0,0.5);
        ">
          <!-- Header -->
          <div style="
            background: linear-gradient(90deg, rgba(16,185,129,0.2), rgba(59,130,246,0.2));
            border-bottom: 1px solid rgba(16,185,129,0.3);
            padding: 14px 20px;
            display: flex; justify-content: space-between; align-items: center;
          ">
            <div>
              <div style="font-weight:800;font-size:15px;color:#10b981;letter-spacing:1px;">🏟️ VVIP STADIUM MODE</div>
              <div style="font-size:11px;color:#6ee7b7;margin-top:2px;">AI Super League — Active Training Camp</div>
            </div>
            <div style="display:flex;align-items:center;gap:6px;">
              <div style="width:8px;height:8px;border-radius:50%;background:#10b981;box-shadow:0 0 8px #10b981;animation:pulse-subtle 1.5s infinite;"></div>
              <span style="font-size:11px;color:#10b981;font-weight:600;">LIVE</span>
            </div>
          </div>

          <!-- The Field -->
          <div id="stadium-field" style="position:relative; width: 100%; height: 350px; overflow: hidden; background: repeating-linear-gradient(90deg, transparent, transparent 49%, rgba(16,185,129,0.06) 49%, rgba(16,185,129,0.06) 51%, transparent 51%);">"""

new_render = """    function renderVVIPStadium() {
      const el = document.getElementById('vvip-stadium');
      if (!el) return;
      if (localStorage.getItem('vvip_stadium_unlocked') !== '1') { el.style.display='none'; return; }

      const coachRaw = window._coachData || {};
      
      const themeColors = isTrainingActive 
        ? { bg1: '#450a0a', bg2: '#0a0a0f', border: '#ef4444', text: '#ef4444', textLight: '#fca5a5', headerBg1: 'rgba(239,68,68,0.2)', headerBg2: 'rgba(245,158,11,0.2)', title: '🔥 BATTLE & TRAINING IN PROGRESS', sub: 'GitHub Actions Live Workflow' }
        : { bg1: '#052e16', bg2: '#0a0a0f', border: '#10b981', text: '#10b981', textLight: '#6ee7b7', headerBg1: 'rgba(16,185,129,0.2)', headerBg2: 'rgba(59,130,246,0.2)', title: '🏟️ VVIP STADIUM MODE', sub: 'AI Super League — Active Training Camp' };

      el.style.display = 'block';
      el.innerHTML = `
        <div style="
          background: radial-gradient(ellipse at 50% 120%, ${themeColors.bg1} 0%, ${themeColors.bg2} 60%);
          border: 2px solid ${themeColors.border}44;
          border-radius: 20px;
          overflow: hidden;
          position: relative;
          padding: 0;
          box-shadow: 0 10px 40px rgba(0,0,0,0.5);
        ">
          <!-- Header -->
          <div style="
            background: linear-gradient(90deg, ${themeColors.headerBg1}, ${themeColors.headerBg2});
            border-bottom: 1px solid ${themeColors.border}44;
            padding: 14px 20px;
            display: flex; justify-content: space-between; align-items: center;
          ">
            <div>
              <div style="font-weight:800;font-size:15px;color:${themeColors.text};letter-spacing:1px;${isTrainingActive ? 'animation: pulse-subtle 1s infinite;' : ''}">${themeColors.title}</div>
              <div style="font-size:11px;color:${themeColors.textLight};margin-top:2px;">${themeColors.sub}</div>
            </div>
            <div style="display:flex;align-items:center;gap:6px;">
              <div style="width:8px;height:8px;border-radius:50%;background:${themeColors.text};box-shadow:0 0 8px ${themeColors.text};animation:pulse-subtle 1.5s infinite;"></div>
              <span style="font-size:11px;color:${themeColors.text};font-weight:600;">LIVE</span>
            </div>
          </div>

          <!-- The Field -->
          <div id="stadium-field" style="position:relative; width: 100%; height: 350px; overflow: hidden; background: repeating-linear-gradient(90deg, transparent, transparent 49%, ${themeColors.text}11 49%, ${themeColors.text}11 51%, transparent 51%);">"""

content = content.replace(old_render, new_render)

# Replace startBotAnimation
old_bot = """    function startBotAnimation() {
      if (vvipAnimationInterval) clearInterval(vvipAnimationInterval);
      const field = document.getElementById('stadium-field');
      if (!field) return;
      
      const width = field.clientWidth - 60;
      const height = field.clientHeight - 80;
      
      const tasks = ["Đọc báo 📰", "Phân tích NLP 🧠", "Tính ma trận 📐", "Tối ưu weights ⚙️", "Crawl dữ liệu 🕷️", "Đánh giá 📊"];
      
      // Initialize positions
      PLAYERS.forEach((p, idx) => {
        const bot = document.getElementById(`bot-${idx}`);
        if(bot) {
           bot.style.left = Math.floor(Math.random() * width) + 'px';
           bot.style.top = Math.floor(Math.random() * height) + 'px';
        }
      });

      vvipAnimationInterval = setInterval(() => {
        PLAYERS.forEach((p, idx) => {
          const bot = document.getElementById(`bot-${idx}`);
          const taskBubble = document.getElementById(`bot-task-${idx}`);
          if (bot) {
            // random movement inside bounds
            const newX = Math.floor(Math.random() * width);
            const newY = Math.floor(Math.random() * height);
            bot.style.left = newX + 'px';
            bot.style.top = newY + 'px';
            
            // random task popup (35% chance)
            if (Math.random() < 0.35 && taskBubble) {
              taskBubble.innerText = tasks[Math.floor(Math.random() * tasks.length)];
              taskBubble.style.opacity = '1';
              setTimeout(() => { if(taskBubble) taskBubble.style.opacity = '0'; }, 2000);
            }
          }
        });
      }, 2500);
    }"""

new_bot = """    function startBotAnimation() {
      if (vvipAnimationInterval) clearInterval(vvipAnimationInterval);
      const field = document.getElementById('stadium-field');
      if (!field) return;
      
      const width = field.clientWidth - 60;
      const height = field.clientHeight - 80;
      
      const tasks = isTrainingActive 
        ? ["Backprop... 🔥", "Tính đạo hàm 💥", "Loss function 📉", "Tối ưu weights ⚙️", "Cross-valid ⚔️", "Update Matrix 💥"]
        : ["Đọc báo 📰", "Phân tích NLP 🧠", "Tính ma trận 📐", "So sánh diff 🔍", "Crawl dữ liệu 🕷️", "Đánh giá 📊"];
      
      const intervalSpeed = isTrainingActive ? 1200 : 2500;
      const taskChance = isTrainingActive ? 0.6 : 0.35;
      
      // Initialize positions
      PLAYERS.forEach((p, idx) => {
        const bot = document.getElementById(`bot-${idx}`);
        if(bot) {
           bot.style.transition = `all ${isTrainingActive ? '0.8s' : '1.5s'} cubic-bezier(0.25, 1, 0.5, 1)`;
           bot.style.left = Math.floor(Math.random() * width) + 'px';
           bot.style.top = Math.floor(Math.random() * height) + 'px';
        }
      });

      vvipAnimationInterval = setInterval(() => {
        PLAYERS.forEach((p, idx) => {
          const bot = document.getElementById(`bot-${idx}`);
          const taskBubble = document.getElementById(`bot-task-${idx}`);
          if (bot) {
            // random movement inside bounds
            const newX = Math.floor(Math.random() * width);
            const newY = Math.floor(Math.random() * height);
            bot.style.left = newX + 'px';
            bot.style.top = newY + 'px';
            
            // random task popup
            if (Math.random() < taskChance && taskBubble) {
              taskBubble.innerText = tasks[Math.floor(Math.random() * tasks.length)];
              taskBubble.style.opacity = '1';
              setTimeout(() => { if(taskBubble) taskBubble.style.opacity = '0'; }, intervalSpeed - 500);
            }
          }
        });
      }, intervalSpeed);
    }"""

content = content.replace(old_bot, new_bot)

with open('dashboard.html', 'w', encoding='utf-8') as f:
    f.write(content)

print("Updated dashboard.html successfully.")
