use serde::{Deserialize, Serialize};
use std::fs;
use std::path::Path;
use std::time::Instant;

#[derive(Deserialize, Debug)]
struct NewsData {
    items: Vec<Article>,
}

#[derive(Deserialize, Debug)]
struct Article {
    id: String,
    title: Option<String>,
    summary: Option<String>,
    content: Option<String>,
    source: Option<String>,
    thumbnail: Option<String>,
    highlights: Option<Vec<String>>,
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
        if article.title.is_none() || article.content.is_none() {
            continue;
        }
        let article_html = generate_article_html(article);
        let out_path = format!("{}/{}.html", articles_dir, article.id);
        if fs::write(&out_path, article_html).is_ok() {
            success_count += 1;
        }
    }

    // Không ghi đè index.html cũ của người dùng
    // let index_html = generate_index_html(&data.items);
    // fs::write(format!("{}/index.html", out_dir), index_html).expect("Không thể ghi file index");

    let duration = start_time.elapsed();
    println!("🎉 Hoàn thành render {} bài viết vào /articles trong {:?}!", success_count, duration);
}

fn generate_index_html(articles: &[Article]) -> String {
    let mut cards = String::new();
    let mut count = 0;
    for article in articles {
        if count >= 30 { break; }
        let title = article.title.as_deref().unwrap_or("Không có tiêu đề");
        if title == "Không có tiêu đề" { continue; }
        
        let mut summary = article.summary.as_deref().unwrap_or("").to_string();
        if summary.chars().count() > 150 {
            summary = format!("{}...", summary.chars().take(150).collect::<String>());
        }
        
        let source = article.source.as_deref().unwrap_or("Unknown");
        let img = article.thumbnail.as_deref().unwrap_or("https://via.placeholder.com/400x200");
        
        cards.push_str(&format!(
            r#"
            <a href="articles/{id}.html" class="news-card">
                <img src="{img}" alt="Thumbnail" />
                <div class="content">
                    <span class="source">{source}</span>
                    <h3>{title}</h3>
                    <p>{summary}</p>
                </div>
            </a>
            "#,
            id = article.id,
            title = title,
            summary = summary,
            source = source,
            img = img
        ));
        count += 1;
    }

    format!(
        r#"<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Tech News Daily - Rust Powered</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Outfit:wght@700;800&display=swap" rel="stylesheet">
    <style>
        body {{ background: #0b0f19; color: #e2e8f0; font-family: 'Inter', sans-serif; margin: 0; padding: 0; }}
        header {{ text-align: center; padding: 4rem 2rem; background: linear-gradient(180deg, #1e293b, #0b0f19); }}
        h1 {{ font-family: 'Outfit', sans-serif; font-size: 3rem; margin: 0; background: linear-gradient(135deg, #38bdf8, #8b5cf6); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 2rem; padding: 2rem; max-width: 1200px; margin: 0 auto; }}
        .news-card {{ background: rgba(30,41,59,0.5); border: 1px solid rgba(255,255,255,0.05); border-radius: 16px; overflow: hidden; text-decoration: none; color: inherit; transition: all 0.3s ease; display: flex; flex-direction: column; }}
        .news-card:hover {{ transform: translateY(-8px); border-color: rgba(56,189,248,0.5); box-shadow: 0 12px 30px rgba(0,0,0,0.5); }}
        .news-card img {{ width: 100%; height: 200px; object-fit: cover; }}
        .news-card .content {{ padding: 1.5rem; display: flex; flex-direction: column; gap: 0.8rem; flex-grow: 1; }}
        .news-card .source {{ font-size: 0.8rem; font-weight: 700; text-transform: uppercase; color: #8b5cf6; }}
        .news-card h3 {{ font-family: 'Outfit', sans-serif; font-size: 1.2rem; margin: 0; color: #fff; line-height: 1.4; }}
        .news-card p {{ font-size: 0.95rem; color: #94a3b8; margin: 0; line-height: 1.6; }}
    </style>
</head>
<body>
    <header>
        <h1>Tech News Daily</h1>
        <p style="color: #94a3b8; margin-top: 1rem; font-size: 1.2rem;">⚡ Siêu tốc độ - Tối ưu 100% bằng Rust Engine</p>
    </header>
    <div class="grid">
        {cards}
    </div>
</body>
</html>"#
    )
}

fn generate_article_html(article: &Article) -> String {
    let title = article.title.as_deref().unwrap_or("Không có tiêu đề");
    let content = article.content.as_deref().unwrap_or("");
    let source = article.source.as_deref().unwrap_or("Unknown");
    
    let raw_text = content.replace("<doc>", "").replace("</doc>", "");
    let paragraphs: Vec<&str> = raw_text.split("\n\n").filter(|p| !p.trim().is_empty()).collect();
    
    let mut body_html = String::new();
    for p in paragraphs {
        if p.len() < 120 && !p.ends_with('.') {
            body_html.push_str(&format!("<h2 class='block-title'>{}</h2>", p));
        } else {
            body_html.push_str(&format!("<p class='block-text'>{}</p>", p));
        }
    }

    let mut highlights_html = String::new();
    if let Some(hl) = &article.highlights {
        if !hl.is_empty() {
            highlights_html.push_str("<div class='ai-glass-box'><h3>✨ Tóm tắt ý chính</h3><ul>");
            for h in hl {
                highlights_html.push_str(&format!("<li>{}</li>", h));
            }
            highlights_html.push_str("</ul></div>");
        }
    }

    let img_html = match &article.thumbnail {
        Some(url) => format!("<img src='{}' class='hero-img' />", url),
        None => "".to_string(),
    };

    format!(
        r#"<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=Outfit:wght@700;800&display=swap" rel="stylesheet">
    <style>
        body {{ background: #0b0f19; color: #e2e8f0; font-family: 'Inter', sans-serif; line-height: 1.8; margin: 0; padding: 0; }}
        .container {{ max-width: 800px; margin: 0 auto; padding: 2rem; }}
        .nav {{ margin-bottom: 2rem; }}
        .nav a {{ color: #38bdf8; text-decoration: none; font-weight: 600; display: inline-flex; align-items: center; gap: 8px; }}
        .nav a:hover {{ text-decoration: underline; }}
        .source-tag {{ display: inline-block; padding: 4px 12px; background: rgba(139,92,246,0.2); color: #c4b5fd; border-radius: 99px; font-size: 0.85rem; font-weight: 700; margin-bottom: 1rem; }}
        h1 {{ font-family: 'Outfit', sans-serif; font-size: 2.5rem; color: #fff; margin-bottom: 1.5rem; line-height: 1.3; }}
        .hero-img {{ width: 100%; border-radius: 16px; margin-bottom: 2rem; object-fit: cover; max-height: 400px; box-shadow: 0 10px 30px rgba(0,0,0,0.3); }}
        .ai-glass-box {{ background: linear-gradient(145deg, rgba(30,41,59,0.7), rgba(15,23,42,0.4)); border: 1px solid rgba(139,92,246,0.3); border-radius: 16px; padding: 1.5rem; margin-bottom: 2rem; backdrop-filter: blur(12px); }}
        .ai-glass-box h3 {{ color: #c4b5fd; margin-top: 0; font-family: 'Outfit', sans-serif; font-size: 1.2rem; margin-bottom: 1rem; }}
        .ai-glass-box ul {{ padding-left: 1rem; margin: 0; }}
        .ai-glass-box li {{ margin-bottom: 0.5rem; }}
        .content {{ background: rgba(30,41,59,0.3); padding: 2.5rem; border-radius: 16px; border: 1px solid rgba(255,255,255,0.05); }}
        .block-title {{ font-family: 'Outfit', sans-serif; font-size: 1.5rem; color: #38bdf8; margin: 2.5rem 0 1rem; }}
        .block-text {{ margin-bottom: 1.2rem; color: #cbd5e1; font-size: 1.1rem; }}
        @media (max-width: 768px) {{ .container {{ padding: 1rem; }} .content {{ padding: 1.5rem; }} h1 {{ font-size: 1.8rem; }} }}
    </style>
</head>
<body>
    <div class="container">
        <div class="nav">
            <a href="../index.html">← Quay lại trang chủ</a>
        </div>
        <span class="source-tag">{source}</span>
        <h1>{title}</h1>
        {img}
        {highlights}
        <div class="content">
            {body}
        </div>
    </div>
</body>
</html>"#,
        title = title,
        source = source,
        img = img_html,
        highlights = highlights_html,
        body = body_html
    )
}
