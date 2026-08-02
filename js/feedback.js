window.submitFeedback = async function(rating, articleId, event) {
  if (event) {
    event.stopPropagation();
    event.preventDefault();
    let btn = event.currentTarget;
    let group = btn.closest('#rating-group');
    if (group) {
        let isUp = rating === 'up';
        group.innerHTML = `
          <span style="color: ${isUp ? 'var(--accent-primary, #10b981)' : 'var(--accent-rose, #f43f5e)'}; font-weight: 500; display:flex; align-items:center; gap:4px;">
            <i class="ph-fill ph-check-circle"></i> Đã đóng góp đánh giá (${isUp ? 'Hữu ích 👍' : 'Chưa tốt 👎'})
          </span>
        `;
    }
  }

  try {
    const creds = JSON.parse(localStorage.getItem('gh_creds') || '{}');
    if (creds.token) {
      const owner = creds.owner || 'Thuantran520';
      const repo = creds.repo || 'tech-news-daily';
      const res = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/data/heuristics_feedback.json`, {
        headers: { 'Authorization': `token ${creds.token}` }
      });
      let feedbackData = { "TextRank": {"up":0,"down":0}, "LSA": {"up":0,"down":0}, "LexRank": {"up":0,"down":0} };
      let sha = null;
      if (res.ok) {
        const data = await res.json();
        sha = data.sha;
        try {
          const rawDecoded = new TextDecoder('utf-8').decode(Uint8Array.from(atob(data.content.replace(/\s/g, '')), c => c.charCodeAt(0)));
          feedbackData = JSON.parse(rawDecoded);
        } catch (e) {
          feedbackData = JSON.parse(decodeURIComponent(escape(window.atob(data.content.replace(/\s/g, '')))));
        }
      }
      
      const algo = 'TextRank'; // default fallback for static site
      
      const ALL_ALGOS = ['TextRank', 'LSA', 'LexRank', 'Luhn', 'SumBasic', 'PyTextRank', 'Newspaper3k', 'KLSum', 'Reduction'];
      ALL_ALGOS.forEach(a => {
        if (!feedbackData[a]) feedbackData[a] = { alpha: 1.0, beta: 1.0 };
        if ('up' in feedbackData[a] && !('alpha' in feedbackData[a])) {
          feedbackData[a] = {
            alpha: (feedbackData[a].up || 0) + 1.0,
            beta: (feedbackData[a].down || 0) + 1.0
          };
        }
      });
      
      if (!feedbackData[algo]) feedbackData[algo] = { alpha: 1.0, beta: 1.0 };
      if (rating === 'up') {
        feedbackData[algo].alpha = (feedbackData[algo].alpha || 1.0) + 1.0;
      } else {
        feedbackData[algo].beta = (feedbackData[algo].beta || 1.0) + 1.0;
      }
      feedbackData[algo].last_updated = new Date().toISOString();
      feedbackData._last_vote = { articleId, algo, rating, ts: new Date().toISOString() };
      
      const contentStr = JSON.stringify(feedbackData, null, 2);
      const encodedContent = window.btoa(unescape(encodeURIComponent(contentStr)));
      await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/data/heuristics_feedback.json`, {
        method: 'PUT',
        headers: { 'Accept': 'application/vnd.github.v3+json', 'Authorization': `token ${creds.token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: `Summary Rating: ${algo} ${rating}`, content: encodedContent, ...(sha ? {sha} : {}) })
      });
    }
  } catch(e) {}
};
