    async function fetchStats() {
      try {
        const response = await fetch('data/stats.json?t=' + new Date().getTime());
        if (!response.ok) throw new Error("Chưa có data/stats.json");
        const data = await response.json();
        
        document.getElementById('loading').style.display = 'none';
        
        const contentEl = document.getElementById('content');
        if(contentEl.style.display === 'none') {
            contentEl.style.display = 'block';
            contentEl.style.animation = 'fadeIn 0.5s ease forwards';
        }

        // Animate numbers if they change
        const aiCountEl = document.getElementById('ai-count');
        const oldAiCount = parseInt(aiCountEl.innerText) || 0;
        const newAiCount = data.ml_used_this_run || 0;
        if(oldAiCount !== newAiCount) aiCountEl.innerText = newAiCount;

        const totalScrapedEl = document.getElementById('total-scraped');
        const oldTotalScraped = parseInt(totalScrapedEl.innerText) || 0;
        const newTotalScraped = data.total_scraped_this_run || 0;
        if(oldTotalScraped !== newTotalScraped) totalScrapedEl.innerText = newTotalScraped;
        
        if (data.model_name) {
          document.getElementById('model-name').innerText = data.model_name;
        }
        
        if (data.daily_history && data.daily_history.length > 0) {
            const historyContainer = document.getElementById('daily-history-container');
            let html = '<table style="width:100%; border-collapse: collapse; font-size: 14px; text-align: left;">';
            html += '<thead><tr style="border-bottom: 1px solid rgba(255,255,255,0.1);"><th style="padding: 8px 0; color: var(--text-muted);">Ngày</th><th style="padding: 8px 0; color: var(--text-muted);">Tổng bài</th><th style="padding: 8px 0; color: var(--text-muted);">Dùng AI</th></tr></thead><tbody>';
            const sortedHistory = [...data.daily_history].reverse();
            sortedHistory.forEach(day => {
                html += `<tr style="border-bottom: 1px solid rgba(255,255,255,0.05);"><td style="padding: 8px 0;">${day.date}</td><td style="padding: 8px 0; color: var(--accent-primary); font-weight: bold;">${day.total_scraped}</td><td style="padding: 8px 0; color: var(--accent-emerald);">${day.ml_used}</td></tr>`;
            });
            html += '</tbody></table>';
            historyContainer.innerHTML = html;
        }
        
        const date = new Date(data.last_updated);
        document.getElementById('last-updated').innerText = date.toLocaleTimeString('vi-VN') + " - " + date.toLocaleDateString('vi-VN');
      } catch (e) {
        document.getElementById('loading').innerHTML = '<i class="ph-bold ph-warning-circle" style="color:#f59e0b;"></i> <span style="color:var(--text-muted)">Đang chờ Workflow chạy...</span>';
      }
    }

    let evolutionChartInstance = null;
    const chartColors = ['#ef4444', '#3b82f6', '#10b981', '#f59e0b', '#8b5cf6', '#ec4899', '#06b6d4'];

    async function fetchEvolutionData() {
      try {
        const response = await fetch('data/metrics_history.jsonl?t=' + new Date().getTime());
        if (!response.ok) return;
        const text = await response.text();
        const lines = text.trim().split(/\r?\n/).filter(line => line.trim().length > 0);
        
        const labels = [];
        const datasetsMap = {};
        
        lines.forEach(line => {
          const entry = JSON.parse(line);
          const t = new Date(entry.timestamp);
          labels.push(t.getHours() + ':' + t.getMinutes().toString().padStart(2, '0'));
          
          Object.keys(entry.algo_win_rates).forEach(algo => {
             if (!datasetsMap[algo]) datasetsMap[algo] = [];
             datasetsMap[algo].push((entry.algo_win_rates[algo] * 100).toFixed(1));
          });
        });

        // Chỉ lấy tối đa 15 điểm gần nhất để biểu đồ không quá nát
        const maxPoints = 15;
        const slicedLabels = labels.slice(-maxPoints);
        
        const datasets = Object.keys(datasetsMap).map((algo, index) => {
          return {
            label: algo,
            data: datasetsMap[algo].slice(-maxPoints),
            borderColor: chartColors[index % chartColors.length],
            backgroundColor: chartColors[index % chartColors.length] + '22',
            borderWidth: 2,
            tension: 0.4,
            pointRadius: 3,
            fill: false
          };
        });

        const ctx = document.getElementById('evolutionChart').getContext('2d');
        if (evolutionChartInstance) {
          evolutionChartInstance.data.labels = slicedLabels;
          evolutionChartInstance.data.datasets = datasets;
          evolutionChartInstance.update();
        } else {
          evolutionChartInstance = new Chart(ctx, {
            type: 'line',
            data: { labels: slicedLabels, datasets: datasets },
            options: {
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                legend: { labels: { color: '#f8fafc', font: { size: 10 } } }
              },
              scales: {
                y: { min: 0, max: 100, ticks: { color: '#a1a1aa' }, grid: { color: 'rgba(255,255,255,0.05)' } },
                x: { ticks: { color: '#a1a1aa', maxRotation: 45, minRotation: 45 }, grid: { display: false } }
              }
            }
          });
        }
      } catch(e) {}
    }

    async function fetchLeagueAndStore() {
      // --- V-League Table ---
      try {
        const resLeague = await fetch('data/ai_league.json?t=' + new Date().getTime());
        if (!resLeague.ok) throw new Error('ai_league.json not found');
        const lData = await resLeague.json();
        const lContainer = document.getElementById('league-container');
        const algoFunBadges = {
          "Thuật toán TextRank": "Thuật toán TextRank", "Thuật toán LSA": "Thuật toán LSA",
          "Thuật toán Newspaper3k": "Thuật toán Newspaper3k", "Thuật toán LexRank": "Thuật toán LexRank",
          "Thuật toán Luhn": "Thuật toán Luhn", "Thuật toán SumBasic": "Thuật toán SumBasic",
          "Thuật toán PyTextRank": "Thuật toán PyTextRank"
        };
        const sortedClubs = Object.values(lData.table || {}).sort((a,b) => b.pts - a.pts);
        let html = '<table style="width:100%;border-collapse:collapse;font-size:13px;">';
        html += '<thead><tr style="border-bottom:1px solid rgba(255,255,255,0.1);color:var(--text-muted);font-size:11px;"><th style="padding:6px">Hạng</th><th style="padding:6px">CLB</th><th style="padding:6px">ST</th><th style="padding:6px;color:#10b981">T</th><th style="padding:6px;color:#ef4444">B</th><th style="padding:6px;color:#f59e0b">Điểm</th></tr></thead><tbody>';
        sortedClubs.forEach((c, idx) => {
          const medal = ['🥇','🥈','🥉'][idx] || (idx+1);
          const name = algoFunBadges[c.club_name] || c.club_name;
          html += `<tr style="border-bottom:1px solid rgba(255,255,255,0.05);"><td style="padding:6px">${medal}</td><td style="padding:6px;color:#60a5fa;font-weight:500">${name}</td><td style="padding:6px">${c.mp}</td><td style="padding:6px;color:#10b981">${c.w}</td><td style="padding:6px;color:#ef4444">${c.l}</td><td style="padding:6px;color:#f59e0b;font-weight:700">${c.pts}pts</td></tr>`;
        });
        html += '</tbody></table>';
        if (lData.intl_champions_league_table) {
          html += '<div style="margin-top:10px;padding:8px;background:rgba(59,130,246,0.1);border-radius:6px;font-size:12px;"><strong style="color:#60a5fa;">🌍 Top Enterprise Models:</strong><br>';
          Object.entries(lData.intl_champions_league_table).forEach(([club, info]) => {
            html += `<span style="display:inline-block;margin-top:4px;margin-right:10px;color:var(--text-main);">• ${club}: <b style="color:#f59e0b">${info.pts}pts</b></span>`;
          });
          html += '</div>';
        }
        lContainer.innerHTML = html;
      } catch(e) {
        document.getElementById('league-container').innerHTML = `<span style="color:#f59e0b;font-size:12px;">⚠️ Chưa có dữ liệu. Chạy lại GitHub Actions để cập nhật.</span>`;
      }

      // Wallet removed

      // --- Coach Report ---
      try {
        const resCoach = await fetch('data/coach_report.json?t=' + new Date().getTime());
        if (!resCoach.ok) throw new Error('coach_report.json not found');
        const cData = await resCoach.json();
        window._coachData = cData; // Lưu để VVIP Stadium dùng
        const mContainer = document.getElementById('match-history-container');
        let html = `<div style="font-size:12px;margin-bottom:10px;color:var(--text-muted);">Vô địch: <b style="color:#f59e0b;">🏆 ${cData.champion||'?'}</b> &nbsp;|&nbsp; Cần phụ đạo: <b style="color:#ef4444;">⚠️ ${cData.struggler||'?'}</b></div>`;
        // Scroll wrapper — giới hạn chiều cao, scroll được
        html += '<div style="max-height:260px;overflow-y:auto;padding-right:4px;display:flex;flex-direction:column;gap:6px;">';
        if (cData.tactics) {
          Object.entries(cData.tactics).forEach(([algo, info]) => {
            const wr = ((info.win_rate||0)*100).toFixed(1);
            const bar = Math.round((info.win_rate||0)*20);
            const barFill = '█'.repeat(bar) + '░'.repeat(20-bar);
            html += `<div style="background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);padding:10px 12px;border-radius:8px;font-size:12px;">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
                <strong style="color:#ec4899;font-size:13px;">${algo}</strong>
                <span style="color:#10b981;font-weight:700;">${wr}%</span>
              </div>
              <div style="font-family:monospace;font-size:10px;color:#60a5fa;margin:2px 0;letter-spacing:0;">[${barFill}]</div>
              <div style="color:var(--text-muted);font-size:11px;margin-top:4px;">↳ ${info.specialist_coach||''}</div>
              <div style="color:#a1a1aa;font-size:11px;">${info.specialist_advice||''}</div>
            </div>`;
          });
        }
        html += '</div>';
        mContainer.innerHTML = html;
        // Cập nhật VVIP Stadium nếu đã mở khoá
        if (localStorage.getItem('vvip_stadium_unlocked') === '1') renderVVIPStadium();
      } catch(e) {
        document.getElementById('match-history-container').innerHTML = `<span style="color:#f59e0b;font-size:12px;">⚠️ Chưa có nhật ký HLV. Chạy ai_coach.py để tạo.</span>`;
      }
    }

    // Hàm Mua vật phẩm từ Reward Store — trừ Coins thực tế và cập nhật UI
    function showToast(msg, color = '#10b981') {
      const t = document.createElement('div');
      t.innerHTML = msg;
      t.style.cssText = `position:fixed;bottom:24px;left:50%;transform:translateX(-50%);background:${color === '#10b981' ? 'rgba(16,185,129,0.15)' : 'rgba(239,68,68,0.15)'};border:1px solid ${color};color:#fff;padding:10px 20px;border-radius:10px;font-size:13px;font-weight:600;z-index:9999;backdrop-filter:blur(8px);box-shadow:0 4px 20px rgba(0,0,0,0.4);transition:opacity 0.4s;`;
      document.body.appendChild(t);
      setTimeout(() => { t.style.opacity = '0'; setTimeout(() => t.remove(), 400); }, 2500);
    }

    function toggleVVIP() {
      const isChecked = document.getElementById('vvip-toggle').checked;
      if (isChecked) {
        localStorage.setItem('vvip_stadium_unlocked', '1');
        renderVVIPStadium();
        showToast('🏟️ VVIP Stadium Mode đã bật! Sân bóng hoạt hình đã hiển thị.', '#10b981');
      } else {
        localStorage.removeItem('vvip_stadium_unlocked');
        document.getElementById('vvip-stadium').style.display = 'none';
        if (vvipAnimationInterval) clearInterval(vvipAnimationInterval);
        showToast('Đã tắt VVIP Stadium Mode.', '#f59e0b');
      }
    }

    async function toggleDNA() {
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
    }

    const PLAYERS = [
      { algo:'TextRank',   emoji:'🤖', color:'#3b82f6', glow:'rgba(59,130,246,0.6)' },
      { algo:'LSA',        emoji:'🔬', color:'#8b5cf6', glow:'rgba(139,92,246,0.6)' },
      { algo:'LexRank',    emoji:'📐', color:'#06b6d4', glow:'rgba(6,182,212,0.6)' },
      { algo:'SumBasic',   emoji:'🎲', color:'#f59e0b', glow:'rgba(245,158,11,0.6)' },
      { algo:'Newspaper3k',emoji:'📰', color:'#10b981', glow:'rgba(16,185,129,0.6)' },
      { algo:'Luhn',       emoji:'📊', color:'#ec4899', glow:'rgba(236,72,153,0.6)' },
      { algo:'PyTextRank', emoji:'🧠', color:'#f97316', glow:'rgba(249,115,22,0.6)' },
    ];
    let vvipAnimationInterval;

    function renderVVIPStadium() {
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
          <div id="stadium-field" style="position:relative; width: 100%; height: 350px; overflow: hidden; background: repeating-linear-gradient(90deg, transparent, transparent 49%, rgba(16,185,129,0.06) 49%, rgba(16,185,129,0.06) 51%, transparent 51%);">
            <!-- Center circle -->
            <div style="position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:120px;height:120px;border:2px solid rgba(16,185,129,0.15);border-radius:50%;pointer-events:none;"></div>
            <!-- Halfway line -->
            <div style="position:absolute;top:0;left:50%;width:2px;height:100%;background:rgba(16,185,129,0.15);transform:translateX(-50%);pointer-events:none;"></div>
            
            ${PLAYERS.map((p, idx) => {
              const isChamp = coachRaw.champion === p.algo;
              return `
                <div class="bot-icon" id="bot-${idx}" style="
                  position: absolute;
                  width: 50px;
                  height: 50px;
                  background: rgba(0,0,0,0.7);
                  border: 2px solid ${p.color};
                  border-radius: 50%;
                  display: flex;
                  align-items: center;
                  justify-content: center;
                  font-size: 24px;
                  box-shadow: 0 0 15px ${p.glow};
                  transition: all 1.5s cubic-bezier(0.25, 1, 0.5, 1);
                  z-index: 10;
                  flex-direction: column;
                ">
                  ${p.emoji}
                  ${isChamp ? '<div style="position:absolute;top:-8px;right:-8px;font-size:14px;filter:drop-shadow(0 0 5px gold);">👑</div>' : ''}
                  <div style="position:absolute; bottom: -18px; font-size: 10px; font-weight: bold; color: ${p.color}; white-space: nowrap; background: rgba(0,0,0,0.5); padding: 2px 4px; border-radius: 4px;">
                    ${p.algo}
                  </div>
                  <!-- Mini task bubble -->
                  <div id="bot-task-${idx}" style="position:absolute; top: -30px; left: 50%; transform: translateX(-50%); font-size: 10px; background: rgba(255,255,255,0.9); color: black; padding: 4px 8px; border-radius: 12px; font-weight: bold; opacity: 0; transition: opacity 0.3s; white-space: nowrap; pointer-events: none; box-shadow: 0 4px 10px rgba(0,0,0,0.3);">
                    Task...
                  </div>
                </div>
              `;
            }).join('')}
          </div>
          
          <!-- Scoreboard / Status -->
          <div style="background:rgba(0,0,0,0.6);border-top:1px solid rgba(16,185,129,0.2);padding:12px 20px;display:flex;justify-content:space-between;align-items:center;">
             <div style="font-size:11px;color:#10b981;font-weight:700;">🏆 MVP: <span style="font-size:14px;font-weight:800;color:#f59e0b;margin-left:4px;">${coachRaw.champion || '?'}</span></div>
             <div style="font-size:11px;color:#ef4444;font-weight:700;">⚠️ CẦN TRAIN: <span style="font-size:14px;font-weight:800;color:#ef4444;margin-left:4px;">${coachRaw.struggler || '?'}</span></div>
          </div>
        </div>
      `;
      startBotAnimation();
    }

    function startBotAnimation() {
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
    }

    // Add keyframes for fade in
    const style = document.createElement('style');
    style.innerHTML = `
      @keyframes fadeIn {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
      }
    `;
    document.head.appendChild(style);

    fetchStats();
    fetchEvolutionData();
    fetchLeagueAndStore();
    // Kiểm tra VVIP mode ngay khi load
    if (localStorage.getItem('vvip_stadium_unlocked') === '1') {
      // Render sau khi coach data load xong
      setTimeout(renderVVIPStadium, 1200);
    }
    setInterval(() => {
      fetchStats();
      fetchEvolutionData();
      fetchLeagueAndStore();
    }, 10000);
    console.log("%c🛑 HỆ THỐNG BẢO MẬT TECH NEWS DAILY", "color: #f43f5e; font-size: 24px; font-weight: 800;");
