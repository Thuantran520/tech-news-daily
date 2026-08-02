use serde::Deserialize;
use std::fs;
use std::time::Instant;

#[derive(Deserialize, Debug)]
struct NewsData {
    items: Vec<Article>,
}

#[derive(Deserialize, Debug)]
struct Article {
    id: String,
    title: Option<String>,
    link: Option<String>,
    summary: Option<String>,
    content: Option<String>,
    source: Option<String>,
    thumbnail: Option<String>,
    highlights: Option<Vec<String>>,
    original_title: Option<String>,
    original_summary: Option<String>,
    original_content: Option<String>,
    highlights_en: Option<Vec<String>>,
    heuristic_algo: Option<String>,
}

fn main() {
    let start_time = Instant::now();
    println!("🚀 Bắt đầu quá trình render tĩnh bằng Rust...");

    let json_path = "../data/news.json";
    let json_content = match fs::read_to_string(json_path) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("❌ Lỗi đọc file {}: {}", json_path, e);
            return;
        }
    };

    let data: NewsData = match serde_json::from_str(&json_content) {
        Ok(d) => d,
        Err(e) => {
            eprintln!("❌ Lỗi parse JSON: {}", e);
            return;
        }
    };

    println!("✅ Đã parse thành công {} bài báo.", data.items.len());

    let out_dir = "..";
    let articles_dir = format!("{}/articles", out_dir);
    fs::create_dir_all(&articles_dir).unwrap();

    let mut success_count = 0;
    for article in &data.items {
        if article.title.is_none() {
            continue;
        }
        let article_html = generate_article_html(article);
        let out_path = format!("{}/{}.html", articles_dir, article.id);
        if fs::write(&out_path, article_html).is_ok() {
            success_count += 1;
        }
    }

    let duration = start_time.elapsed();
    println!("🎉 Hoàn thành render {} bài viết vào /articles trong {:?}!", success_count, duration);
}

fn generate_article_html(article: &Article) -> String {
    let title = article.title.as_deref().unwrap_or("Không có tiêu đề");
    let content = article.content.as_deref().unwrap_or("");
    let original_content = article.original_content.as_deref().unwrap_or("");
    let source = article.source.as_deref().unwrap_or("Unknown");
    let algo_name = article.heuristic_algo.as_deref().unwrap_or("TextRank");
    
    let mut paras_vn: Vec<String> = Vec::new();
    let mut paras_en: Vec<String> = Vec::new();
    
    if content.trim().is_empty() {
        let summary = article.summary.as_deref().unwrap_or("");
        let original_summary = article.original_summary.as_deref().unwrap_or("");
        paras_vn = summary.lines().filter(|p| !p.trim().is_empty()).map(|s| s.to_string()).collect();
        paras_en = original_summary.lines().filter(|p| !p.trim().is_empty()).map(|s| s.to_string()).collect();
    } else {
        let raw_text_vn = content.replace("<doc>", "").replace("</doc>", "");
        paras_vn = raw_text_vn.lines().filter(|p| !p.trim().is_empty()).take(5).map(|s| s.to_string()).collect();
        let raw_text_en = original_content.replace("<doc>", "").replace("</doc>", "");
        paras_en = raw_text_en.lines().filter(|p| !p.trim().is_empty()).take(5).map(|s| s.to_string()).collect();
    }

    let has_bilingual = if content.trim().is_empty() { !article.original_summary.as_deref().unwrap_or("").trim().is_empty() && article.original_summary.as_deref().unwrap_or("").trim() != article.summary.as_deref().unwrap_or("").trim() } else { !original_content.trim().is_empty() && original_content.trim() != content.trim() };

    let mut body_html = String::new();
    body_html.push_str(r#"<div class="section-card">"#);
    
    body_html.push_str(r#"
        <h3 style="color: #cbd5e1; display: flex; align-items: center; gap: 8px; font-family: 'Outfit', sans-serif; margin-bottom: 20px; font-size: 1.2rem;">
            <i class="ph-fill ph-article"></i> Tóm tắt chi tiết / Detailed Summary 
        </h3>"#);
    
    body_html.push_str(r#"<div class="bilingual-grid">"#);

    body_html.push_str(r#"<div class="lang-block vn"><span class="tag-vn">Tiếng Việt</span>"#);
    for p_vn in paras_vn {
        let is_title_vn = p_vn.len() < 120 && !p_vn.ends_with('.');
        if is_title_vn {
            body_html.push_str(&format!("<h2 class='block-title'>{}</h2>", p_vn));
        } else {
            body_html.push_str(&format!("<p class='block-text'>{}</p>", p_vn));
        }
    }
    body_html.push_str("</div>");

    if has_bilingual {
        body_html.push_str(r#"<div class="lang-block en"><span class="tag-en">English</span>"#);
        for p_en in paras_en {
            let is_title_en = p_en.len() < 120 && !p_en.ends_with('.');
            if is_title_en {
                body_html.push_str(&format!("<h2 class='block-title'>{}</h2>", p_en));
            } else {
                body_html.push_str(&format!("<p class='block-text'>{}</p>", p_en));
            }
        }
        body_html.push_str("</div>");
    }
    
    body_html.push_str("</div></div>");

    let mut highlights_html = String::new();
    if let Some(hl) = &article.highlights {
        if !hl.is_empty() {
            highlights_html.push_str(&format!(r#"
        <div class="ai-glass-box" id="article-highlights">
            <h3 style="color: #c4b5fd; display: flex; align-items: center; gap: 8px; font-family: 'Outfit', sans-serif; margin-bottom: 20px; font-size: 1.3rem;">
                <i class="ph-fill ph-magic-wand"></i> AI Tóm tắt ý chính / AI Summary 
                <span style="font-size: 0.75em; color: var(--text-muted); font-weight: normal; margin-left: 8px; background: rgba(139, 92, 246, 0.2); padding: 2px 8px; border-radius: 99px;">Algo: {}</span>
            </h3>
            <div class="bilingual-grid">
                <div class="lang-block vn">
                    <ul>"#, algo_name));
            for h in hl {
                highlights_html.push_str(&format!("<li>{}</li>", h));
            }
            highlights_html.push_str("</ul></div>");

            if has_bilingual {
                if let Some(hl_en) = &article.highlights_en {
                    if !hl_en.is_empty() {
                        highlights_html.push_str(r#"<div class="lang-block en"><ul>"#);
                        for h in hl_en {
                            highlights_html.push_str(&format!("<li>{}</li>", h));
                        }
                        highlights_html.push_str("</ul></div>");
                    }
                }
            }
            
            highlights_html.push_str(&format!(r#"
            <div id="rating-group" style="margin-top: 24px; font-size: 14px; color: #94a3b8; display: flex; align-items: center; justify-content: space-between; border-top: 1px dashed rgba(255,255,255,0.1); padding-top: 16px;">
                <span><i class="ph-bold ph-robot"></i> Đánh giá chất lượng tóm tắt:</span>
                <div style="display:flex; gap:8px;">
                    <button onclick="submitFeedback('up', '{}', '{}', event)" style="background:rgba(16, 185, 129, 0.1); color:#10b981; padding: 6px 14px; font-size: 13px; font-weight: 600; border-radius: 8px; border: 1px solid rgba(16, 185, 129, 0.3); display:flex; align-items:center; gap:6px; cursor: pointer; transition: 0.2s;">
                        <i class="ph-bold ph-thumbs-up"></i> Hữu ích
                    </button>
                    <button onclick="submitFeedback('down', '{}', '{}', event)" style="background:rgba(244, 63, 94, 0.1); color:#f43f5e; padding: 6px 14px; font-size: 13px; font-weight: 600; border-radius: 8px; border: 1px solid rgba(244, 63, 94, 0.3); display:flex; align-items:center; gap:6px; cursor: pointer; transition: 0.2s;">
                        <i class="ph-bold ph-thumbs-down"></i> Chưa tốt
                    </button>
                </div>
            </div>
            </div></div>"#, article.id, algo_name, article.id, algo_name));
        }
    }

    let img_html = match &article.thumbnail {
        Some(url) => format!("<img src='{}' class='hero-img' />", url),
        None => "".to_string(),
    };

    let lang_toggle = if has_bilingual {
        r#"<div class="lang-toggle-wrap">
            <button class="lang-btn active" data-mode="vn" onclick="setLang('vn')">Tiếng Việt</button>
            <button class="lang-btn" data-mode="en" onclick="setLang('en')">English</button>
            <button class="lang-btn" data-mode="bi" onclick="setLang('bi')">Song ngữ</button>
        </div>"#
    } else {
        ""
    };

    format!(
        r#"<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600&family=Outfit:wght@500;700;800&display=swap" rel="stylesheet">
    <script src="https://unpkg.com/@phosphor-icons/web"></script>
    <style>
        :root {{
            --bg-color: #0b0f19;
            --text-main: #e2e8f0;
            --text-muted: #94a3b8;
            --accent: #3b82f6;
            --accent-glow: rgba(59, 130, 246, 0.5);
            --card-bg: rgba(30, 41, 59, 0.5);
            --card-border: rgba(255, 255, 255, 0.08);
            --lang-vn-color: #38bdf8;
            --lang-en-color: #a78bfa;
        }}

        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            background-color: var(--bg-color);
            background-image: 
                radial-gradient(circle at 15% 50%, rgba(99, 102, 241, 0.12), transparent 25%),
                radial-gradient(circle at 85% 30%, rgba(236, 72, 153, 0.12), transparent 25%);
            background-attachment: fixed;
            color: var(--text-main);
            font-family: 'Inter', sans-serif;
            line-height: 1.7;
            padding: 2rem;
            min-height: 100vh;
        }}

        .container {{ max-width: 900px; margin: 0 auto; position: relative; }}
        .nav-back {{ margin-bottom: 2rem; }}
        .nav-back a {{ color: #38bdf8; text-decoration: none; font-weight: 600; display: inline-flex; align-items: center; gap: 8px; }}
        .nav-back a:hover {{ text-decoration: underline; }}
        
        header {{ text-align: center; margin-bottom: 2rem; animation: fadeInDown 0.8s ease-out; }}
        .source-tag {{ display: inline-block; padding: 4px 12px; background: rgba(139,92,246,0.2); color: #c4b5fd; border-radius: 99px; font-size: 0.85rem; font-weight: 700; margin-bottom: 1rem; }}
        h1 {{
            font-family: 'Outfit', sans-serif;
            font-size: 2.5rem;
            font-weight: 800;
            background: linear-gradient(135deg, #fff, #94a3b8);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            margin-bottom: 1.5rem;
            letter-spacing: -0.5px;
        }}

        .hero-img {{ width: 100%; border-radius: 16px; margin-bottom: 2rem; object-fit: cover; max-height: 400px; box-shadow: 0 10px 30px rgba(0,0,0,0.3); }}

        /* Language Toggle UI */
        .lang-toggle-wrap {{
            display: inline-flex;
            gap: 4px;
            background: rgba(15, 23, 42, 0.6);
            border: 1px solid var(--card-border);
            padding: 6px;
            border-radius: 99px;
            backdrop-filter: blur(10px);
            margin-bottom: 2rem;
        }}
        .lang-btn {{
            padding: 8px 20px;
            font-size: 14px;
            font-weight: 600;
            border-radius: 99px;
            border: none;
            background: transparent;
            color: var(--text-muted);
            cursor: pointer;
            transition: all 0.3s ease;
            font-family: 'Inter', sans-serif;
        }}
        .lang-btn:hover {{ color: #fff; }}
        .lang-btn.active {{ background: var(--accent); color: #fff; box-shadow: 0 4px 15px var(--accent-glow); }}
        .lang-btn.active[data-mode="en"] {{ background: #8b5cf6; box-shadow: 0 4px 15px rgba(139, 92, 246, 0.5); }}
        .lang-btn.active[data-mode="bi"] {{ background: linear-gradient(90deg, #3b82f6, #8b5cf6); box-shadow: 0 4px 15px rgba(139, 92, 246, 0.5); }}

        /* Highlights Section */
        .ai-glass-box {{
            background: linear-gradient(145deg, rgba(30,41,59,0.7) 0%, rgba(15,23,42,0.4) 100%);
            border: 1px solid rgba(139, 92, 246, 0.3);
            border-radius: 16px;
            padding: 1.5rem;
            margin-bottom: 2.5rem;
            backdrop-filter: blur(12px);
            box-shadow: 0 10px 30px rgba(0,0,0,0.2);
            animation: fadeIn 1s ease-out;
        }}
        .ai-glass-box h3 {{ color: #c4b5fd; display: flex; align-items: center; gap: 8px; font-family: 'Outfit', sans-serif; margin-bottom: 12px; }}
        .ai-glass-box ul {{ list-style-type: none; padding-left: 10px; margin: 0; }}
        .ai-glass-box li {{ position: relative; padding-left: 20px; margin-bottom: 8px; color: #e2e8f0; }}
        .ai-glass-box li::before {{ content: "•"; color: #a78bfa; position: absolute; left: 0; font-size: 1.2rem; line-height: 1.4; }}

        /* Article Content */
        .content-body {{ display: flex; flex-direction: column; gap: 2rem; }}
        .section-card {{
            background: var(--card-bg);
            border: 1px solid var(--card-border);
            border-radius: 16px;
            padding: 2rem;
            backdrop-filter: blur(12px);
            transition: transform 0.3s ease, box-shadow 0.3s ease;
            animation: slideUp 0.6s ease-out backwards;
        }}
        .section-card:hover {{ transform: translateY(-5px); box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5); border-color: rgba(255, 255, 255, 0.2); }}
        
        .bilingual-grid {{ display: grid; grid-template-columns: 1fr; gap: 1.5rem; transition: all 0.3s ease; }}
        .show-bi .bilingual-grid {{ grid-template-columns: 1fr 1fr; gap: 2rem; }}

        .lang-block {{ display: none; animation: fadeIn 0.5s ease-out; }}
        .lang-block.vn {{ border-left: 3px solid var(--lang-vn-color); padding-left: 1rem; }}
        .lang-block.en {{ border-left: 3px solid var(--lang-en-color); padding-left: 1rem; }}

        .show-vn .lang-block.vn {{ display: block; }}
        .show-en .lang-block.en {{ display: block; }}
        .show-bi .lang-block {{ display: block; }}

        .block-title {{ font-family: 'Outfit', sans-serif; font-size: 1.3rem; margin-bottom: 0.8rem; color: #fff; }}
        .block-text {{ color: var(--text-muted); font-size: 1.05rem; line-height: 1.7; }}
        .tag-en {{ color: var(--lang-en-color); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 1px; font-weight: 700; display: block; margin-bottom: 4px; }}
        .tag-vn {{ color: var(--lang-vn-color); font-size: 0.8rem; text-transform: uppercase; letter-spacing: 1px; font-weight: 700; display: block; margin-bottom: 4px; }}

        @keyframes fadeInDown {{ from {{ opacity: 0; transform: translateY(-20px); }} to {{ opacity: 1; transform: translateY(0); }} }}
        @keyframes fadeIn {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
        @keyframes slideUp {{ from {{ opacity: 0; transform: translateY(30px); }} to {{ opacity: 1; transform: translateY(0); }} }}

        @media (max-width: 768px) {{
            body {{ padding: 1rem; }}
            h1 {{ font-size: 2rem; }}
            .show-bi .bilingual-grid {{ grid-template-columns: 1fr; }}
            .section-card {{ padding: 1.5rem; }}
        }}
    </style>
</head>
<body class="show-vn">
    <div class="container">
        <div class="nav-back">
            <a href="../index.html"><i class="ph-bold ph-arrow-left"></i> Quay lại trang chủ</a>
        </div>
        <header>
            <span class="source-tag">{source}</span>
            <h1>{title}</h1>
            {lang_toggle}
        </header>
        
        {img}
        {highlights}
        
        <div class="content-body">
            {body}
        </div>
        
        <div style="text-align: center; margin-top: 3rem; margin-bottom: 2rem; animation: slideUp 0.8s ease-out backwards; animation-delay: 0.2s;">
            <a href="{link}" target="_blank" rel="noopener noreferrer" style="display: inline-flex; align-items: center; gap: 10px; background: linear-gradient(135deg, #38bdf8, #3b82f6); color: white; padding: 14px 28px; border-radius: 99px; text-decoration: none; font-weight: 700; font-size: 1.1rem; transition: all 0.3s ease; box-shadow: 0 4px 20px rgba(56, 189, 248, 0.4); font-family: 'Outfit', sans-serif;">
                <span>Đọc bài viết gốc</span> <i class="ph-bold ph-arrow-square-out" style="font-size: 1.2rem;"></i>
            </a>
        </div>
    </div>
    <script>
        function setLang(mode) {{
            document.querySelectorAll('.lang-btn').forEach(btn => btn.classList.remove('active'));
            document.querySelector(`.lang-btn[data-mode="${{mode}}"]`).classList.add('active');
            document.body.className = `show-${{mode}}`;
        }}
    </script>
    <script src="../js/feedback.js"></script>
</body>
</html>"#,
        title = title,
        source = source,
        img = img_html,
        lang_toggle = lang_toggle,
        highlights = highlights_html,
        body = body_html,
        link = article.link.as_deref().unwrap_or("#")
    )
}
