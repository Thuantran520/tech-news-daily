import re

with open("fetch_news.py", "r", encoding="utf-8") as f:
    content = f.read()

# Replace export_recent_to_json signature
content = content.replace("def export_recent_to_json(conn, active_source_names=None):", "def export_recent_to_json(conn, active_source_names=None, api_key=None):")

# Replace group_articles_into_topics call
content = content.replace("trending = group_articles_into_topics(articles)", "trending = group_articles_into_topics(articles, api_key)")

# Replace the export_recent_to_json call in main()
content = content.replace("total, scraped, estimated, topics = export_recent_to_json(conn, active_source_names)", "total, scraped, estimated, topics = export_recent_to_json(conn, active_source_names, api_key)")

# Replace the group_articles_into_topics function
new_clustering_logic = """
def group_articles_into_topics(articles, api_key=None):
    \"\"\"Phân cụm các bài viết liên quan (Topic Clustering) cùng một sự kiện.\"\"\"
    clusters = []
    
    # Sắp xếp theo ngày mới nhất lên trước
    sorted_articles = sorted(articles, key=lambda x: x.get("published_ts", 0), reverse=True)
    
    if api_key and len(sorted_articles) > 0:
        # Sử dụng Gemini để phân cụm thông minh (dựa trên ngữ nghĩa)
        # Lấy top 80 bài mới nhất để tránh quá tải token
        top_articles = sorted_articles[:80]
        titles_data = [{"id": a["id"], "title": a["title"]} for a in top_articles]
        
        prompt = f\"\"\"
Bạn là AI chuyên gia phân tích tin tức. Hãy nhóm các bài báo nói về CÙNG MỘT SỰ KIỆN hoặc CÙNG MỘT CHỦ ĐỀ CỤ THỂ (tin đăng cùng nghĩa nhưng khác nội dung/từ ngữ).
Chỉ nhóm các bài báo có nội dung cốt lõi giống hệt nhau (ví dụ: cùng một sự kiện ra mắt sản phẩm, cùng một vụ việc). Các tin tức độc lập không được nhóm.

Danh sách bài báo:
{json.dumps(titles_data, ensure_ascii=False)}

Yêu cầu đầu ra: Chỉ trả về JSON thuần túy, tuyệt đối không dùng code block ```json.
Định dạng: Mảng các mảng ID bài báo. Ví dụ:
[
  ["id_bai_1", "id_bai_2"],
  ["id_bai_3", "id_bai_4", "id_bai_5"]
]
Chỉ xuất các nhóm có từ 2 bài trở lên.
\"\"\"
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
            data = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json"}
            }
            req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"), headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                text_res = res_data["candidates"][0]["content"]["parts"][0]["text"]
                text_res = text_res.replace('```json', '').replace('```', '').strip()
                ai_clusters = json.loads(text_res)
                
                # Tạo lookup từ ID sang bài viết
                article_dict = {a["id"]: a for a in sorted_articles}
                used_ids = set()
                
                for group in ai_clusters:
                    if not isinstance(group, list) or len(group) < 2:
                        continue
                    group_articles = []
                    for aid in group:
                        if aid in article_dict and aid not in used_ids:
                            group_articles.append(article_dict[aid])
                            used_ids.add(aid)
                    
                    if len(group_articles) > 0:
                        # Bài mới nhất làm lead
                        group_articles.sort(key=lambda x: x.get("published_ts", 0), reverse=True)
                        clusters.append({
                            "id": group_articles[0]["id"],
                            "lead": group_articles[0],
                            "articles": group_articles
                        })
                
                # Những bài chưa được nhóm thì tự làm thành 1 cụm riêng
                for art in sorted_articles:
                    if art["id"] not in used_ids:
                        clusters.append({
                            "id": art["id"],
                            "lead": art,
                            "articles": [art]
                        })
        except Exception as e:
            print(f"Lỗi khi dùng AI phân cụm: {e}, fallback về thuật toán cơ bản.")
            clusters = [] # Reset để chạy thuật toán Jaccard bên dưới

    if not clusters:
        # Fallback thuật toán Jaccard truyền thống
        for art in sorted_articles:
            art_words = get_words(art["title"])
            best_cluster = None
            best_sim = 0.0
            
            for cluster in clusters:
                lead_art = cluster["lead"]
                lead_words = get_words(lead_art["title"])
                sim = title_similarity(art_words, lead_words)
                if sim > best_sim:
                    best_sim = sim
                    best_cluster = cluster
                    
            if best_sim >= 0.22:
                best_cluster["articles"].append(art)
            else:
                clusters.append({
                    "id": art["id"],
                    "lead": art,
                    "articles": [art]
                })
                
    trending_topics = []
"""

# Regex substitution
old_func_pattern = re.compile(r"def group_articles_into_topics\(articles\):.*?(?=\s*trending_topics = \[\])", re.DOTALL)
content = old_func_pattern.sub(new_clustering_logic.strip() + "\n    trending_topics = []", content)

with open("fetch_news.py", "w", encoding="utf-8") as f:
    f.write(content)

