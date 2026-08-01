    :root {
      --bg-gradient: linear-gradient(135deg, #09090b 0%, #18181b 100%);
      --card-bg: rgba(24, 24, 27, 0.6);
      --card-border: rgba(255, 255, 255, 0.08);
      --text-main: #f8fafc;
      --text-muted: #a1a1aa;
      --accent-primary: #3b82f6;
      --accent-glow: rgba(59, 130, 246, 0.4);
      --accent-emerald: #10b981;
      --accent-emerald-glow: rgba(16, 185, 129, 0.3);
      --accent-purple: #8b5cf6;
      --glass-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.37);
    }
    
    * {
      box-sizing: border-box;
      margin: 0;
      padding: 0;
    }

    body {
      background: var(--bg-gradient);
      color: var(--text-main);
      font-family: 'Outfit', sans-serif;
      display: flex;
      flex-direction: column;
      align-items: center;
      min-height: 100vh;
      overflow-x: hidden;
      overflow-y: auto;
    }

    /* Ambient Background Glows */
    .ambient-glow {
      position: absolute;
      width: 400px;
      height: 400px;
      border-radius: 50%;
      filter: blur(100px);
      z-index: 0;
      opacity: 0.5;
      animation: float 10s infinite alternate ease-in-out;
    }
    .glow-1 { top: -100px; left: -100px; background: var(--accent-glow); }
    .glow-2 { bottom: -100px; right: -100px; background: rgba(139, 92, 246, 0.2); animation-delay: -5s; }

    @keyframes float {
      0% { transform: translate(0, 0) scale(1); }
      100% { transform: translate(30px, 30px) scale(1.1); }
    }

    .dashboard {
      position: relative;
      z-index: 1;
      background: var(--card-bg);
      backdrop-filter: blur(16px);
      -webkit-backdrop-filter: blur(16px);
      border: 1px solid var(--card-border);
      border-radius: 24px;
      padding: 32px;
      width: 100%;
      max-width: 1100px; /* Upgraded for desktop */
      box-shadow: var(--glass-shadow);
      transform: translateY(0);
      transition: transform 0.3s ease, box-shadow 0.3s ease;
    }

    .dashboard:hover {
      box-shadow: 0 12px 40px 0 rgba(0, 0, 0, 0.5);
    }

    h1 {
      font-size: 28px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 12px;
      border-bottom: 1px solid var(--card-border);
      padding-bottom: 20px;
      margin-bottom: 28px;
      letter-spacing: -0.5px;
    }

    h1 i {
      font-size: 32px;
      background: linear-gradient(135deg, var(--accent-primary), var(--accent-purple));
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      filter: drop-shadow(0 0 8px var(--accent-glow));
    }

    .dashboard-grid {
      display: grid;
      grid-template-columns: repeat(12, 1fr);
      gap: 20px;
    }

    .col-span-4 { grid-column: span 4; }
    .col-span-8 { grid-column: span 8; }
    .col-span-6 { grid-column: span 6; }
    .col-span-12 { grid-column: span 12; }

    .stat-card {
      background: rgba(255, 255, 255, 0.03);
      border: 1px solid rgba(255, 255, 255, 0.05);
      padding: 24px;
      border-radius: 20px;
      display: flex;
      flex-direction: column;
      gap: 12px;
      transition: background 0.3s ease, border-color 0.3s ease, box-shadow 0.3s ease, transform 0.3s ease;
      position: relative;
      height: 100%;
    }

    .stat-card::before {
      content: '';
      position: absolute;
      top: 0; left: 0; right: 0; bottom: 0;
      background: linear-gradient(135deg, rgba(255,255,255,0.05) 0%, transparent 100%);
      opacity: 0;
      transition: opacity 0.3s ease;
      pointer-events: none;
      border-radius: 20px;
    }

    .stat-card:hover {
      background: rgba(255, 255, 255, 0.05);
      border-color: rgba(255, 255, 255, 0.1);
      box-shadow: 0 8px 32px rgba(0,0,0,0.4);
      transform: translateY(-4px);
    }

    .stat-card:hover::before {
      opacity: 1;
    }

    .stat-label {
      color: var(--text-muted);
      font-size: 14px;
      font-weight: 600;
      display: flex;
      align-items: center;
      gap: 8px;
      text-transform: uppercase;
      letter-spacing: 1px;
    }

    .stat-label i {
      font-size: 18px;
    }

    .stat-value {
      font-size: 32px;
      font-weight: 800;
      color: var(--text-main);
      display: flex;
      align-items: baseline;
      gap: 8px;
      text-shadow: 0 0 20px rgba(255,255,255,0.1);
    }

    .stat-value.primary {
      background: linear-gradient(to right, #60a5fa, #a78bfa);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
    }

    .stat-value.success {
      color: var(--accent-emerald);
      text-shadow: 0 0 15px var(--accent-emerald-glow);
    }

    .flex-row {
      display: flex;
      flex-direction: row;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
    }

    .flex-col {
      flex: 1;
    }
    
    .flex-col:last-child {
      text-align: right;
    }
    .flex-col:last-child .stat-label {
      justify-content: flex-end;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      padding: 6px 12px;
      border-radius: 20px;
      font-size: 12px;
      font-weight: 700;
      background: rgba(16, 185, 129, 0.15);
      color: var(--accent-emerald);
      border: 1px solid rgba(16, 185, 129, 0.3);
      backdrop-filter: blur(4px);
    }

    .footer-note {
      font-size: 13px;
      color: var(--text-muted);
      text-align: center;
      margin-top: 32px;
      display: flex;
      justify-content: center;
      align-items: center;
      gap: 8px;
      opacity: 0.8;
      width: 100%;
    }

    #loading {
      text-align: center;
      color: var(--accent-primary);
      font-weight: 500;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 12px;
      padding: 60px 0;
      width: 100%;
    }
    #loading i {
      font-size: 36px;
      filter: drop-shadow(0 0 12px var(--accent-glow));
    }

    /* Micro-animations */
    @keyframes pulse-subtle {
      0% { opacity: 0.6; transform: scale(0.95); }
      50% { opacity: 1; transform: scale(1.05); }
      100% { opacity: 0.6; transform: scale(0.95); }
    }
    .live-indicator {
      width: 10px; height: 10px;
      background-color: var(--accent-emerald);
      border-radius: 50%;
      display: inline-block;
      box-shadow: 0 0 12px var(--accent-emerald);
      animation: pulse-subtle 2s infinite;
      margin-right: 6px;
    }
    
    /* Toggle Switch */
    .switch { position: relative; display: inline-block; width: 44px; height: 24px; }
    .switch input { opacity: 0; width: 0; height: 0; }
    .slider { position: absolute; cursor: pointer; top: 0; left: 0; right: 0; bottom: 0; background-color: rgba(255,255,255,0.1); transition: .4s; border: 1px solid rgba(255,255,255,0.2); }
    .slider:before { position: absolute; content: ""; height: 18px; width: 18px; left: 2px; bottom: 2px; background-color: #a1a1aa; transition: .4s; }
    input:checked + .slider { background-color: var(--accent-emerald); border-color: var(--accent-emerald); }
    input:checked + .slider:before { background-color: white; transform: translateX(20px); }
    .slider.round { border-radius: 24px; }
    .slider.round:before { border-radius: 50%; }

    /* Custom Scrollbar for inner elements */
    * {
      scrollbar-width: thin;
      scrollbar-color: rgba(255,255,255,0.1) rgba(255,255,255,0.02);
    }
    ::-webkit-scrollbar {
      width: 6px;
      height: 6px;
    }
    ::-webkit-scrollbar-track {
      background: rgba(255,255,255,0.02);
      border-radius: 4px;
    }
    ::-webkit-scrollbar-thumb {
      background: rgba(255,255,255,0.1);
      border-radius: 4px;
    }
    ::-webkit-scrollbar-thumb:hover {
      background: rgba(255,255,255,0.2);
    }

    /* Mobile Responsiveness */
    @media (max-width: 1024px) {
      .col-span-4 { grid-column: span 6; }
      .col-span-8 { grid-column: span 12; }
      .col-span-6 { grid-column: span 12; }
    }

    @media (max-width: 768px) {
      .dashboard-wrapper { padding: 12px !important; }
      .dashboard { padding: 20px !important; width: 100% !important; border-radius: 16px !important; }
      .stat-card { padding: 16px !important; }
      h1 { font-size: 22px !important; }
      .stat-value { font-size: 24px !important; }
      .dashboard-grid { display: flex; flex-direction: column; gap: 16px; }
      table { font-size: 12px !important; }
      th, td { padding: 6px 4px !important; }
    }


        Trạng Thái Hệ Thống AI & Đấu Trường
    
    
        
        





        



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
            const sortedHistory = [...data.daily_history].reverse();
            sortedHistory.forEach(day => {
            });
            historyContainer.innerHTML = html;
        }
        
        const date = new Date(data.last_updated);
        document.getElementById('last-updated').innerText = date.toLocaleTimeString('vi-VN') + " - " + date.toLocaleDateString('vi-VN');
      } catch (e) {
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
      }

      // Wallet removed

      // --- Coach Report ---
      try {
        const resCoach = await fetch('data/coach_report.json?t=' + new Date().getTime());
        if (!resCoach.ok) throw new Error('coach_report.json not found');
        const cData = await resCoach.json();
        window._coachData = cData; // Lưu để VVIP Stadium dùng
        const mContainer = document.getElementById('match-history-container');
        // Scroll wrapper — giới hạn chiều cao, scroll được
        if (cData.tactics) {
          Object.entries(cData.tactics).forEach(([algo, info]) => {
            const wr = ((info.win_rate||0)*100).toFixed(1);
            const bar = Math.round((info.win_rate||0)*20);
            const barFill = '█'.repeat(bar) + '░'.repeat(20-bar);
          });
        }
        mContainer.innerHTML = html;
        // Cập nhật VVIP Stadium nếu đã mở khoá
        if (localStorage.getItem('vvip_stadium_unlocked') === '1') renderVVIPStadium();
      } catch(e) {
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
      { algo:'Luhn',       emoji:'📊', color:'#8b5cf6', glow:'rgba(139,92,246,0.6)' },
      { algo:'SumBasic',   emoji:'🎲', color:'#ec4899', glow:'rgba(236,72,153,0.6)' },
      { algo:'Newspaper3k',emoji:'📰', color:'#10b981', glow:'rgba(16,185,129,0.6)' },
      { algo:'PyTextRank', emoji:'🧠', color:'#f97316', glow:'rgba(249,115,22,0.6)' },
      { algo:'KLSum',      emoji:'⚖️', color:'#eab308', glow:'rgba(234,179,8,0.6)' },
      { algo:'Reduction',  emoji:'✂️', color:'#06b6d4', glow:'rgba(6,182,212,0.6)' }
    ];
    let vvipAnimationInterval;

    function renderVVIPStadium() {
      const el = document.getElementById('vvip-stadium');
      if (!el) return;
      if (localStorage.getItem('vvip_stadium_unlocked') !== '1') { el.style.display='none'; return; }

      const coachRaw = window._coachData || {};
      
      const themeColors = isTrainingActive 
        ? { bg1: '#450a0a', bg2: '#0a0a0f', border: '#ef4444', text: '#ef4444', textLight: '#fca5a5', headerBg1: 'rgba(239,68,68,0.2)', headerBg2: 'rgba(245,158,11,0.2)', title: '🔥 BATTLE & TRAINING IN PROGRESS', sub: 'GitHub Actions Live Workflow' }
        : { bg1: '#052e16', bg2: '#0a0a0f', border: '#10b981', text: '#10b981', textLight: '#6ee7b7', headerBg1: 'rgba(16,185,129,0.2)', headerBg2: 'rgba(59,130,246,0.2)', title: '🏟️ VVIP STADIUM MODE', sub: 'AI Super League — Active Training Camp' };

      el.style.display = 'block';
      el.innerHTML = `
          background: radial-gradient(ellipse at 50% 120%, ${themeColors.bg1} 0%, ${themeColors.bg2} 60%);
          border: 2px solid ${themeColors.border}44;
          border-radius: 20px;
          overflow: hidden;
          position: relative;
          padding: 0;
          box-shadow: 0 10px 40px rgba(0,0,0,0.5);
        ">
            background: linear-gradient(90deg, ${themeColors.headerBg1}, ${themeColors.headerBg2});
            border-bottom: 1px solid ${themeColors.border}44;
            padding: 14px 20px;
            display: flex; justify-content: space-between; align-items: center;
          ">

            
            ${PLAYERS.map((p, idx) => {
              const isChamp = coachRaw.champion === p.algo;
              return `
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
                    ${p.algo}
                    Task...
              `;
            }).join('')}
          
      `;
      startBotAnimation();
    }

    function startBotAnimation() {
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
              taskBubble.innerText = tasks[Math.floor(Math.random() * tasks.length)];
              taskBubble.style.opacity = '1';
              setTimeout(() => { if(taskBubble) taskBubble.style.opacity = '0'; }, intervalSpeed - 500);
            }
          }
        });
      }, intervalSpeed);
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

            TECH NEWS DAILY AI DASHBOARD
            Hệ thống giám sát mô hình tự học Adaptive ML, thuật toán Thompson Sampling và tiến trình cào tin tự động 24/7 từ GitHub Actions.

    console.log("%c🛑 HỆ THỐNG BẢO MẬT TECH NEWS DAILY", "color: #f43f5e; font-size: 24px; font-weight: 800;");
