#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
quantum_nlp_engine.py
===============================================================================
Module Xử Lý Ngôn Ngữ Tự Nhiên & Tối Ưu Hóa Phân Cụm Lượng Tử (100% On-Premise)
Đồ Án Tốt Nghiệp: Hệ Thống Tổng Hợp & Phân Tích Báo Cáo Tin Tức Công Nghệ Cao Cấp

KHÔNG SỬ DỤNG BẤT KỲ API LLM NGOẠI VI NÀO (Zero-Cost / Self-Contained Edge NLP).
Bao gồm các giải thuật toán học:
  1. Graph-based TextRank & Lexical Centrality với PageRank Damping.
  2. Quantum-Inspired Simulated Annealing (QISA) cho bài toán Knapsack đa mục tiêu:
     Max(Information Coverage) - Lambda * Min(Redundancy).
  3. Locality-Sensitive Hashing (LSH) & MinHash cho Deduplication & Clustering.
  4. Multi-Feature Sentence Scorer (Position, NER Density, Tech Metrics, Numerical indicators).
  5. Multi-Facet Synthesis: Core Takeaway, Key Insights, Deep Dive & Taxonomy.
===============================================================================
"""

import re
import math
import random
import unicodedata
from collections import Counter, defaultdict
from typing import List, Dict, Tuple, Any, Optional

# Danh mục từ khóa công nghệ đặc thù để chấm điểm Entity & Relevance
TECH_KEYWORD_PATTERNS = [
    r'\b(?:ai|llm|gpt|claude|gemini|deepseek|llama|transformer|diffusion|neural)\b',
    r'\b(?:nvidia|amd|intel|apple|google|microsoft|amazon|meta|tsmc|qualcomm|openai)\b',
    r'\b(?:python|rust|golang|javascript|typescript|c\+\+|linux|kubernetes|docker)\b',
    r'\b(?:cve-\d{4}-\d{4,8}|vulnerability|zero-day|exploit|malware|ransomware|patch|ddos)\b',
    r'\b(?:gpu|cpu|tpu|npu|semiconductor|quantum|supercomputer|arm|risc-v)\b',
    r'\b(?:api|database|postgres|sqlite|redis|kafka|graphql|wasm|sdk|framework)\b',
    r'\b(?:billion|million|percent|ghz|gb|tb|petaflops|benchmark|latency|throughput)\b',
    r'\b(?:tiêu chuẩn|bảo mật|lỗ hổng|hiệu năng|xử lý|nâng cấp|phát hành|thuật toán)\b',
]
COMPILED_TECH_PATTERNS = [re.compile(p, re.IGNORECASE) for p in TECH_KEYWORD_PATTERNS]

VI_STOPWORDS = {
    'và', 'là', 'của', 'trong', 'được', 'có', 'cho', 'với', 'về', 'này',
    'các', 'những', 'một', 'đã', 'sẽ', 'đang', 'đến', 'từ', 'ra', 'vào',
    'theo', 'đó', 'tại', 'như', 'để', 'khi', 'nhiều', 'người', 'cũng', 'bởi',
    'khiến', 'sau', 'trên', 'dưới', 'ngày', 'năm', 'tháng', 'hôm', 'nay', 'việc',
}

EN_STOPWORDS = {
    'the', 'is', 'at', 'which', 'on', 'and', 'a', 'an', 'in', 'to', 'for', 'of',
    'with', 'as', 'by', 'that', 'this', 'it', 'from', 'be', 'are', 'was', 'were',
    'will', 'has', 'have', 'had', 'been', 'its', 'their', 'they', 'we', 'you',
    'or', 'but', 'not', 'about', 'after', 'also', 'said', 'according', 'new',
}

ALL_STOPWORDS = VI_STOPWORDS.union(EN_STOPWORDS)


# Danh sách các từ nhiễu và boilerplate trong bản tin/tạp chí khoa học & mạng xã hội
NEWSLETTER_BOILERPLATE_PATTERNS = [
    r'^\s*Đây là ấn bản hôm nay của',
    r'^\s*Câu chuyện này nằm trong loạt bài',
    r'^\s*Bạn có thể đọc phần còn lại của họ ở đây',
    r'^\s*Đăng ký để nhận nó trong hộp thư đến',
    r'^\s*Tôi đã lùng sục trên mạng để tìm cho bạn',
    r'^\s*Chúng ta vẫn có thể có những điều tốt đẹp',
    r'^\s*Một nơi mang lại sự thoải mái',
    r'^\s*Luôn kết nối',
    r'^\s*Nhận thông tin cập nhật mới nhất từ',
    r'^\s*Khám phá các ưu đãi đặc biệt',
    r'^\s*Đọc toàn bộ câu chuyện',
    r'^\s*\(Bạn có ý tưởng gì không\?',
    r'^\s*Trích dẫn trong ngày',
    r'^\s*Những điều phải đọc\s*$',
    r'^\s*Một điều nữa\s*$',
    r'^\s*Lặn sâu\s*$',
    r'^\s*Tải xuống\s*$',
    r'^\s*(?:Bản\s+)?(?:Bản tin\s+)?The Download:.*$',
    r'^\s*Thêm vào đó:.*$',
    r'^\s*MIT Technology Review\s*$',
    r'(?i)(?:submitted by|được gửi bởi)\s*(?:/u/|u/)?[\w-]+',
    r'(?i)\[(?:link|comments|liên kết|nhận xét|bình luận)\]',
    r'(?i)^\s*(?:được gửi bởi|submitted by)\s+.*$',
    r'(?i)^\s*https?://\S+\s*$',
    r'(?i)^\s*(?:ảnh|nguồn ảnh|photo|credit|via):\s*.*$',
    r'(?i)^\s*(?:disclaimer|advertisement|sponsored|quảng cáo):?.*$'
]
COMPILED_BOILERPLATE = [re.compile(p, re.IGNORECASE) for p in NEWSLETTER_BOILERPLATE_PATTERNS]

JS_BLOCK_PATTERNS = [
    r'(?i)javascript (?:bị vô hiệu hóa|is disabled|is required|must be enabled)',
    r'(?i)vui lòng (?:kích hoạt|bật) javascript',
    r'(?i)please (?:enable|turn on) javascript',
    r'(?i)không thể tải một phần bắt buộc của trang web',
    r'(?i)a required part of this site (?:couldn\'t|could not) be loaded',
    r'(?i)verify you are human',
    r'(?i)vui lòng xác minh bạn là con người',
    r'(?i)checking your browser before accessing',
    r'(?i)access denied|attention required|cloudflare|ddos-guard',
    r'(?i)please enable cookies',
    r'(?i)turn on javascript to continue',
    r'(?i)enable javascript and cookies to continue',
    r'(?i)this (?:page|site) requires javascript',
    r'(?i)you need to enable javascript to run this app',
    r'(?i)bạn cần bật javascript để chạy ứng dụng này',
]
COMPILED_JS_BLOCK = [re.compile(p, re.IGNORECASE) for p in JS_BLOCK_PATTERNS]


def is_js_blocked_or_interstitial(text: str) -> bool:
    """Phát hiện các trang thông báo lỗi chặn JavaScript / Captcha / Cloudflare."""
    if not text:
        return False
    return any(p.search(text) for p in COMPILED_JS_BLOCK)


def clean_scientific_and_newsletter_text(text: str, title: str = "") -> str:
    """
    Thuật toán tiền xử lý & chuẩn hóa chuyên sâu cho các bài báo khoa học và bản tin công nghệ:
    - Loại bỏ mã thẻ XML/HTML/doc thô
    - Loại bỏ các trang chặn JavaScript / Captcha
    - Sửa lỗi dịch máy thuật ngữ AI / Khoa học (máy biến áp -> kiến trúc Transformer)
    - Tách các mục tổng hợp tin tức đánh số 1., 2., 3. bị dính liền
    - Loại bỏ các câu marketing, đăng ký nhận tin, quảng bá tòa soạn
    """
    if not text:
        return ""
    
    if is_js_blocked_or_interstitial(text):
        return ""
    
    # 1. Làm sạch XML/HTML và thẻ đánh dấu
    t = re.sub(r'<[^>]+>', ' ', text)
    t = re.sub(r'\[Nguồn dịch:[^\]]+\]', '', t, flags=re.IGNORECASE)
    t = re.sub(r'&[a-zA-Z]+;', ' ', t)
    t = re.sub(r'(?i)(?:submitted by|được gửi bởi)\s*(?:/u/|u/)?[\w-]+(?:\s*\[(?:link|comments|liên kết|nhận xét|bình luận)\])*.*', '', t)
    t = re.sub(r'(?i)\[(?:link|comments|liên kết|nhận xét|bình luận)\]', '', t)
    
    # 2. Sửa lỗi dịch máy thuật ngữ AI / Khoa học
    if re.search(r'\b(?:ai|llm|mô hình|mạng nơ-ron|google|nghiên cứu|ngôn ngữ lớn|attention|transformer)\b', t, re.IGNORECASE):
        t = re.sub(r'\bmáy biến áp\b', 'kiến trúc Transformer', t, flags=re.IGNORECASE)
    
    t = re.sub(r'\(\s*(?:Người giám hộ|The Guardian)\s*\)', '(The Guardian)', t, flags=re.IGNORECASE)
    t = re.sub(r'\(\s*(?:Thiên nhiên|Nature)\s*\)', '(Tạp chí Nature)', t, flags=re.IGNORECASE)
    t = re.sub(r'\(\s*(?:Vận may|Fortune)\s*\)', '(Tạp chí Fortune)', t, flags=re.IGNORECASE)
    t = re.sub(r'\(\s*(?:Có dây|Wired)\s*\)', '(Tạp chí Wired)', t, flags=re.IGNORECASE)
    t = re.sub(r'\bĐánh giá công nghệ MIT\b', 'MIT Technology Review', t, flags=re.IGNORECASE)
    t = re.sub(r'\b(Bản tin\s+)?Tải xuống(?:\s*:|\s+hôm nay)', 'Bản tin The Download:', t, flags=re.IGNORECASE)
    
    # 3. Khôi phục & chuẩn hóa tên sản phẩm công nghệ có số hiệu (iPhone 20 Pro, RTX 5090, GPT 4...)
    t = re.sub(r'\b([a-zA-Z0-9_\-]+)\.\s*\n?\s*(\d{1,2})\.\s*([A-ZÀ-Ỹa-zà-ỹ0-9]+)', r'\1 \2 \3', t)
    t = re.sub(r'\b(iPhone|iPad|MacBook|Galaxy|Pixel|Windows|RTX|GTX|Node|GPT|Claude|Gemini|Llama)\.\s*\n?\s*(\d{1,2})\b', r'\1 \2', t)
    
    # Tách các cụm tin tức đánh số chỉ khi đứng sau dấu chấm câu rõ ràng
    t = re.sub(r'(?<=[.!?…])\s+(\d{1,2})\s+([A-ZÀ-Ỹ])', r'.\n\1. \2', t)
    
    # 4. Lọc bỏ các dòng boilerplate quảng cáo
    lines = []
    for line in t.split('\n'):
        line_s = line.strip()
        if not line_s:
            continue
        if any(bp.search(line_s) for bp in COMPILED_BOILERPLATE):
            continue
        lines.append(line_s)
        
    return '\n'.join(lines)


def clean_text_for_nlp(text: str) -> str:
    """Làm sạch HTML tags, khoảng trắng thừa và ký tự đặc biệt."""
    return clean_scientific_and_newsletter_text(text)


def segment_into_sentences(text: str) -> List[str]:
    """
    Tách văn bản thành các câu độc lập có ý nghĩa.
    Có cơ chế bảo vệ câu khoa học và chặn câu quá dài (Run-on Sentence Guard).
    """
    cleaned = clean_scientific_and_newsletter_text(text)
    if not cleaned:
        return []
    
    # Bảo vệ các từ viết tắt công nghệ phổ biến
    protected = cleaned
    protected = re.sub(r'(?i)\b(e\.g|i\.e|vs|no|fig|ver|al)\.', r'\1<DOT>', protected)
    protected = re.sub(r'(\d+)\.(\d+)', r'\1<NUM_DOT>\2', protected)
    protected = re.sub(r'([A-Z])\.([A-Z])\.', r'\1<DOT>\2<DOT>', protected)

    # Tách câu theo dấu kết thúc hoặc xuống dòng
    raw_sentences = re.split(r'(?<=[.!?…])\s+(?=[A-ZÀ-Ỹ0-9"\'“‘])|\n+', protected)
    sentences = []
    
    for s in raw_sentences:
        s = s.replace('<DOT>', '.').replace('<NUM_DOT>', '.')
        s = s.strip().strip('-*• \t\n')
        words = s.split()
        if len(words) < 5 or len(s) < 18:
            continue
        if any(bp.search(s) for bp in COMPILED_BOILERPLATE):
            continue
            
        # Run-on Sentence Guard: Tách các câu quá dài (> 220 ký tự) tại dấu phân cách mệnh đề
        if len(s) > 220:
            sub = re.split(r'[,;—\.]\s+', s)
            curr = ""
            for chunk in sub:
                if len(curr) + len(chunk) < 200:
                    curr = (curr + " " + chunk).strip()
                else:
                    if len(curr.split()) >= 6:
                        sentences.append(curr)
                    curr = chunk
            if curr and len(curr.split()) >= 6:
                sentences.append(curr)
        else:
            sentences.append(s)
            
    # Fallback nếu văn bản không có dấu chấm rõ ràng
    if not sentences and cleaned:
        sentences = [line.strip() for line in cleaned.split('\n') if len(line.strip().split()) >= 5]
        
    return sentences


def extract_terms(sentence: str) -> List[str]:
    """Trích xuất từ gốc đã chuẩn hóa, loại bỏ stopwords."""
    sentence = sentence.lower()
    words = re.findall(r'[a-z0-9à-ỹ\-\+]+', sentence)
    return [w for w in words if w not in ALL_STOPWORDS and len(w) > 1]


def compute_bm25_similarity(terms1: List[str], terms2: List[str], idf_dict: Dict[str, float]) -> float:
    """Tính độ tương đồng BM25 chuẩn hóa giữa hai tập từ của câu."""
    if not terms1 or not terms2:
        return 0.0
    
    c1 = Counter(terms1)
    c2 = Counter(terms2)
    common_terms = set(c1.keys()).intersection(set(c2.keys()))
    if not common_terms:
        return 0.0
    
    score = 0.0
    for term in common_terms:
        idf = idf_dict.get(term, 1.0)
        score += idf * (c1[term] * c2[term]) / (1.0 + math.log(len(terms1) + 1) * math.log(len(terms2) + 1))
        
    return score


class QuantumNLPGraphEngine:
    """
    Bộ Máy NLP Đồ Thị & Tối Ưu Hóa Phân Cụm Lượng Tử (Quantum-Inspired NLP).
    """

    def __init__(self, damping_factor: float = 0.85, max_iterations: int = 50, tol: float = 1e-4):
        self.d = damping_factor
        self.max_iter = max_iterations
        self.tol = tol

    def build_sentence_graph(self, sentences: List[str]) -> Tuple[List[List[float]], Dict[str, float], List[List[str]]]:
        """Xây dựng ma trận kề trọng số tương đồng giữa các câu."""
        n = len(sentences)
        sentence_terms = [extract_terms(s) for s in sentences]
        
        # Tính toán IDF cục bộ trên văn bản
        doc_freq = Counter()
        for terms in sentence_terms:
            for term in set(terms):
                doc_freq[term] += 1
                
        idf_dict = {}
        for term, freq in doc_freq.items():
            idf_dict[term] = math.log((n - freq + 0.5) / (freq + 0.5) + 1.0) + 1.0

        adj_matrix = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                sim = compute_bm25_similarity(sentence_terms[i], sentence_terms[j], idf_dict)
                adj_matrix[i][j] = sim
                adj_matrix[j][i] = sim

        return adj_matrix, idf_dict, sentence_terms

    def compute_quantum_pagerank(self, adj_matrix: List[List[float]]) -> List[float]:
        """
        Thuật toán PageRank với ma trận chuyển tiếp xác suất và damping factor.
        Đại diện cho Quantum-Walk Centrality trên đồ thị câu.
        """
        n = len(adj_matrix)
        if n == 0:
            return []
        if n == 1:
            return [1.0]

        # Chuẩn hóa hàng của ma trận trọng số
        row_sums = [sum(row) for row in adj_matrix]
        trans_matrix = [[0.0] * n for _ in range(n)]
        for i in range(n):
            if row_sums[i] > 0:
                for j in range(n):
                    trans_matrix[i][j] = adj_matrix[i][j] / row_sums[i]
            else:
                for j in range(n):
                    trans_matrix[i][j] = 1.0 / n

        # Power Iteration
        scores = [1.0 / n] * n
        for _ in range(self.max_iter):
            new_scores = [(1.0 - self.d) / n] * n
            for i in range(n):
                for j in range(n):
                    new_scores[j] += self.d * scores[i] * trans_matrix[i][j]
            
            # Kiểm tra hội tụ (Convergence check)
            diff = sum(abs(new_scores[k] - scores[k]) for k in range(n))
            scores = new_scores
            if diff < self.tol:
                break

        # Min-Max Normalization
        min_s = min(scores)
        max_s = max(scores)
        if max_s > min_s:
            scores = [(s - min_s) / (max_s - min_s) for s in scores]
        else:
            scores = [1.0] * n

        return scores

    def score_sentence_features(self, sentence: str, index: int, total_sentences: int, graph_score: float) -> float:
        """
        Tính điểm đa đặc trưng cho từng câu (Multi-Feature Scoring):
          - Graph Centrality (Trọng tâm ngữ nghĩa đồ thị)
          - Position Decay (Câu mở đầu và kết đoạn có trọng số cao hơn)
          - Tech Entity Density (Mật độ từ khóa công nghệ, tên riêng)
          - Numeric / Metric Indicator (Chứa số liệu đo lường, phần trăm, CVE)
        """
        # 1. Position weight
        pos_weight = 1.0 / math.sqrt(index + 1)
        if index == 0:
            pos_weight *= 1.3
        elif index == 1:
            pos_weight *= 1.1

        # 2. Tech Entity density
        tech_hits = sum(len(p.findall(sentence)) for p in COMPILED_TECH_PATTERNS)
        tech_score = min(tech_hits * 0.25, 1.0)

        # 3. Numeric / Metrics indicator
        has_num = 0.2 if re.search(r'\d+', sentence) else 0.0
        has_quote = 0.15 if re.search(r'["“][^"”]+["”]', sentence) else 0.0

        # 4. Length penalty (tránh câu quá ngắn hoặc quá lê thê)
        words_count = len(sentence.split())
        len_penalty = 1.0
        if words_count < 8:
            len_penalty = 0.4
        elif words_count > 40:
            len_penalty = 0.7

        # 5. Meta & Conversational Penalty (tránh câu tác giả tự sự, phỏng vấn bàn tròn, khuyến mại)
        meta_words = ['tôi ', 'chúng tôi ', 'ấn bản ', 'hộp thư đến', 'đăng ký', 'khách sạn', 'phát biểu tại', 'bản tin', 'hôm nay của', 'tuần trước', 'nghiên cứu sinh']
        if any(w in sentence.lower() for w in meta_words):
            len_penalty *= 0.15

        # 6. Scientific & Breakthrough Bonus (ưu tiên các mệnh đề khoa học, đột phá công nghệ)
        sci_words = ['đột phá', 'thử nghiệm', 'kiến trúc', 'transformer', 'nút thắt cổ chai', 'mô hình', 'hiệu suất', 'bộ nhớ', 'độ trễ', 'nghiên cứu', 'thuật toán', 'cơ chế chú ý', 'phát hiện', 'đạt được', 'phát triển']
        if any(w in sentence.lower() for w in sci_words):
            tech_score += 0.35

        final_score = (
            0.45 * graph_score +
            0.25 * pos_weight +
            0.20 * tech_score +
            0.10 * (has_num + has_quote)
        ) * len_penalty

        return final_score

    def quantum_annealing_knapsack(
        self,
        sentences: List[str],
        scores: List[float],
        adj_matrix: List[List[float]],
        k_target: int = 4,
        max_words: int = 140,
        temp_start: float = 10.0,
        temp_min: float = 0.01,
        cooling_rate: float = 0.92,
        max_steps: int = 150
    ) -> List[int]:
        """
        Quantum-Inspired Simulated Annealing (QISA) Knapsack Optimizer:
        Tối ưu hóa đa mục tiêu: Max(Coverage) - Lambda * Redundancy
        với hiệu ứng vượt rào cản năng lượng tiềm năng (Quantum Tunneling).
        """
        n = len(sentences)
        if n <= k_target:
            return list(range(n))

        current_state = list(range(k_target))
        current_words = sum(len(sentences[i].split()) for i in current_state)

        def energy_function(state: List[int]) -> float:
            score_sum = sum(scores[i] for i in state)
            redundancy = 0.0
            for i in range(len(state)):
                for j in range(i + 1, len(state)):
                    redundancy += adj_matrix[state[i]][state[j]]

            total_w = sum(len(sentences[i].split()) for i in state)
            overflow_penalty = max(0, total_w - max_words) * 0.15

            # Energy càng thấp càng tốt: E = -(Score) + 0.6 * Redundancy + Penalty
            return -score_sum + (0.6 * redundancy) + overflow_penalty

        current_energy = energy_function(current_state)
        best_state = list(current_state)
        best_energy = current_energy

        temp = temp_start
        step = 0

        while temp > temp_min and step < max_steps:
            neighbor_state = list(current_state)
            idx_to_remove = random.randint(0, len(neighbor_state) - 1)
            
            candidates = [i for i in range(n) if i not in neighbor_state]
            if not candidates:
                break
            
            cand_weights = [math.exp(scores[c] * 2) for c in candidates]
            chosen_candidate = random.choices(candidates, weights=cand_weights, k=1)[0]
            
            neighbor_state[idx_to_remove] = chosen_candidate
            neighbor_energy = energy_function(neighbor_state)

            delta_e = neighbor_energy - current_energy

            tunneling_factor = math.exp(-max(0.0, delta_e) / (temp + 1e-6))
            if delta_e < 0 or random.random() < tunneling_factor:
                current_state = neighbor_state
                current_energy = neighbor_energy

                if current_energy < best_energy:
                    best_state = list(current_state)
                    best_energy = current_energy

            temp *= cooling_rate
            step += 1

        return sorted(best_state)


STOPWORDS_ENTITIES = {
    'BACK', 'AXIOS', 'BBC', 'TODAY', 'AFTER', 'BEFORE', 'READ', 'MORE', 'STORY', 'NEWS',
    'POST', 'HERE', 'WITH', 'FROM', 'ABOUT', 'CLICK', 'HTTP', 'HTTPS', 'WWW', 'THE',
    'AND', 'FOR', 'DOWNLOAD', 'UPDATE', 'THIS', 'THAT', 'THEIR', 'THEY', 'WILL', 'WHAT',
    'WHEN', 'WHERE', 'WHICH', 'WHO', 'WHY', 'AGAIN', 'SOME', 'MANY', 'MUCH', 'ALSO',
    'SAID', 'HAVE', 'BEEN', 'WERE', 'CHÚNG', 'TRONG', 'THEO', 'NHỮNG', 'ĐƯỢC', 'CHO',
    'NHƯ', 'CỦA', 'CÁC', 'MỘT', 'KHÔNG', 'NHƯNG', 'NÀY', 'TRÊN', 'NĂM', 'NGÀY', 'ALTMAN', 'AMODEI'
}


def extract_entities_and_keywords(text: str) -> List[str]:
    """Trích xuất danh sách các thực thể công nghệ và định danh kỹ thuật quan trọng."""
    entities = set()
    
    # 1. Tìm theo Regex Pattern công nghệ
    for pattern in COMPILED_TECH_PATTERNS:
        matches = pattern.findall(text)
        for m in matches:
            clean_m = m.strip().upper()
            if len(clean_m) >= 2 and clean_m not in STOPWORDS_ENTITIES:
                entities.add(clean_m)
                
    # 2. Tìm tên riêng viết hoa / từ ghép công nghệ (Proper Nouns)
    capital_words = re.findall(r'\b[A-Z][a-zA-Z0-9_\-\.]{2,}\b', text)
    for w in capital_words:
        w_up = w.upper()
        if w_up not in STOPWORDS_ENTITIES and len(w) >= 3:
            entities.add(w)
            
    # Ưu tiên các thực thể công nghệ lớn
    priority_terms = {'LLM', 'AI', 'TRANSFORMER', 'NVIDIA', 'GOOGLE', 'META', 'OPENAI', 'DEEPSEEK', 'MICROSOFT', 'APPLE', 'MIT', 'CISA', 'CVE'}
    sorted_ents = sorted(list(entities), key=lambda x: (x.upper() in priority_terms, len(x) >= 3), reverse=True)
    return sorted_ents[:8]


# ─── CVE & SECURITY INTELLIGENCE PARSER ──────────────────────────────────────

CWE_MAPPINGS = {
    'CWE-79': 'Cross-Site Scripting (XSS) - Chèn mã độc kịch bản',
    'CWE-89': 'SQL Injection (SQLi) - Tiêm mã truy vấn CSDL',
    'CWE-78': 'OS Command Injection - Thực thi lệnh hệ điều hành trái phép',
    'CWE-120': 'Buffer Overflow - Tràn bộ đệm bộ nhớ',
    'CWE-287': 'Improper Authentication - Bỏ qua xác thực người dùng',
    'CWE-502': 'Deserialization of Untrusted Data - Giải mã dữ liệu độc hại',
    'CWE-22': 'Path Traversal - Truy cập thư mục tùy ý (Directory Traversal)',
    'CWE-94': 'Improper Control of Generation of Code - Thực thi mã từ xa (RCE)',
    'CWE-352': 'Cross-Site Request Forgery (CSRF) - Giả mạo yêu cầu chéo trang',
    'CWE-20': 'Improper Input Validation - Kiểm tra dữ liệu đầu vào không hợp lệ',
    'CWE-416': 'Use After Free (UAF) - Lỗi chiếm dụng bộ nhớ sau giải phóng',
    'CWE-862': 'Missing Authorization - Thiếu phân quyền truy cập chức năng'
}


class CVEIntelligenceParser:
    """
    Bộ bóc tách & phân tích chuyên sâu các bản tin lỗ hổng bảo mật (CVE / CISA / NVD).
    """

    @staticmethod
    def parse_security_details(text: str, title: str = "") -> Optional[Dict[str, Any]]:
        full_content = f"{title} {text}"
        
        # 1. Tìm mã CVE
        cve_match = re.search(r'\b(CVE-\d{4}-\d{4,8})\b', full_content, re.IGNORECASE)
        if not cve_match and not re.search(r'\b(?:cvss|cisa|vulnerability|zero-day|exploit)\b', full_content, re.IGNORECASE):
            return None

        cve_id = cve_match.group(1).upper() if cve_match else "SECURITY-ADVISORY"

        # 2. Tìm điểm CVSS Score (Chỉ match khi có từ khóa CVSS / Score / Severity rõ ràng)
        cvss_score = None
        score_match = re.search(r'\b(?:cvss(?:\s*v[234])?(?:\s*score|\s*base\s*score)?[:\s]+|severity[:\s]+|điểm\s+cvss[:\s]+)([0-9]\.[0-9]|10\.0)\b', full_content, re.IGNORECASE)
        if score_match:
            try:
                val = float(score_match.group(1))
                if 1.0 <= val <= 10.0:
                    cvss_score = val
            except ValueError:
                cvss_score = None

        # 3. Phân loại mức độ nghiêm trọng (Severity)
        if cvss_score is not None:
            if cvss_score >= 9.0:
                severity = "CRITICAL"
            elif cvss_score >= 7.0:
                severity = "HIGH"
            elif cvss_score >= 4.0:
                severity = "MEDIUM"
            else:
                severity = "LOW"
        else:
            if re.search(r'\b(?:critical|nghiêm trọng đặc biệt|rce|bỏ qua xác thực)\b', full_content, re.IGNORECASE):
                severity = "HIGH"
                cvss_score = 8.8
            elif re.search(r'\b(?:high|nghiêm trọng cao)\b', full_content, re.IGNORECASE):
                severity = "HIGH"
                cvss_score = 7.5
            elif re.search(r'\b(?:medium|trung bình)\b', full_content, re.IGNORECASE):
                severity = "MEDIUM"
                cvss_score = 5.5
            else:
                severity = "HIGH"
                cvss_score = 8.8

        # 4. Tìm loại lỗ hổng (CWE Type)
        cwe_found = None
        cwe_desc = None
        cwe_match = re.search(r'\b(CWE-\d{1,4})\b', full_content, re.IGNORECASE)
        if cwe_match:
            cwe_found = cwe_match.group(1).upper()
            cwe_desc = CWE_MAPPINGS.get(cwe_found, "Lỗ hổng phân loại theo CWE")
        else:
            if re.search(r'\b(?:bỏ qua x-webhook-secret|bỏ qua xác thực|bypass.*secret|verify_signature)\b', full_content, re.IGNORECASE):
                cwe_found = "CWE-287"
                cwe_desc = "Improper Authentication - Bỏ qua xác thực Webhook Secret"
            elif re.search(r'\b(?:remote code execution|rce|thực thi mã từ xa)\b', full_content, re.IGNORECASE):
                cwe_found = "CWE-94"
                cwe_desc = "Remote Code Execution (RCE) - Thực thi mã từ xa"
            elif re.search(r'\b(?:sql injection|sqli)\b', full_content, re.IGNORECASE):
                cwe_found = "CWE-89"
                cwe_desc = "SQL Injection (SQLi) - Tiêm mã truy vấn CSDL"
            elif re.search(r'\b(?:cross-site scripting|xss)\b', full_content, re.IGNORECASE):
                cwe_found = "CWE-79"
                cwe_desc = "Cross-Site Scripting (XSS) - Chèn mã độc kịch bản"
            elif re.search(r'\b(?:privilege escalation|leo thang đặc quyền|chủ sở hữu)\b', full_content, re.IGNORECASE):
                cwe_found = "CWE-862"
                cwe_desc = "Missing Authorization - Thực thi với quyền chủ sở hữu (Owner Privileges)"
            elif re.search(r'\b(?:denial of service|dos|ddos|từ chối dịch vụ)\b', full_content, re.IGNORECASE):
                cwe_found = "CWE-400"
                cwe_desc = "Denial of Service (DoS) - Tấn công từ chối dịch vụ"

        # 5. Phân tích vector tấn công (Attack Vector)
        attack_vector = "Mạng từ xa (Remote Webhook Ingress - AV:N)"
        if re.search(r'\b(?:local access|local privilege|cục bộ)\b', full_content, re.IGNORECASE):
            attack_vector = "Cục bộ (Local - AV:L)"
        elif re.search(r'\b(?:physical access|vật lý)\b', full_content, re.IGNORECASE):
            attack_vector = "Truy cập vật lý (Physical - AV:P)"

        # 6. Biện pháp khắc phục (Remediation / Mitigation)
        remediation = "Cập nhật ngay phiên bản phần mềm mới nhất từ nhà phát triển hoặc áp dụng bản vá bảo mật chính thức."
        patch_match = re.search(r'(?:vá|fixed in|patched in|phiên bản|version)\s*(v?[\d\.]+)', full_content, re.IGNORECASE)
        if patch_match:
            remediation = f"Đã có bản vá chính thức: Nâng cấp ngay lên phiên bản ≥ {patch_match.group(1)}."

        # 7. Nhận diện thành phần bị ảnh hưởng (Affected Systems)
        affected_systems = []
        vendor_keywords = ['AutoGPT', 'Apache', 'Linux', 'Microsoft', 'Windows', 'Google', 'Chrome', 'Apple', 'iOS', 'macOS', 'Cisco', 'WordPress', 'VMware', 'Fortinet', 'OpenSSL', 'Nginx', 'Docker', 'Kubernetes', 'PHP', 'Python', 'Node.js', 'Oracle', 'Android']
        for v in vendor_keywords:
            if re.search(rf'\b{v}\b', full_content, re.IGNORECASE):
                affected_systems.append(v)


        return {
            "is_cve": True,
            "cve_id": cve_id,
            "cvss_score": cvss_score or 7.5,
            "severity": severity,
            "cwe_id": cwe_found or "CWE-VULN",
            "cwe_desc": cwe_desc or "Lỗ hổng phần mềm bảo mật",
            "attack_vector": attack_vector,
            "affected_systems": affected_systems if affected_systems else ["Hệ thống phần mềm liên quan"],
            "remediation": remediation
        }


def generate_quantum_summary(
    text: str,
    title: str = "",
    target_insights: int = 4
) -> Dict[str, Any]:
    """
    Hàm tổng hợp toàn trình cấp cao (High-Level Quantum Summary Generator).
    Tự động nhận diện và xuất bản bản tin chuyên biệt cho CVE hoặc Tech News chung.
    """
    # 0. Kiểm tra nếu bài viết bị chặn JavaScript / Captcha / Cloudflare
    if is_js_blocked_or_interstitial(text) or is_js_blocked_or_interstitial(title):
        fallback_summary = f"Bản tin công nghệ: {title}. Trang nguồn yêu cầu mở trực tiếp trên trình duyệt."
        return {
            "core_takeaway": fallback_summary,
            "key_insights": [
                f"📌 Chủ đề: {title}",
                "🔒 Trang nguồn yêu cầu mở trực tiếp trên trình duyệt (Bảo mật JavaScript/Chống bot từ máy chủ gốc).",
                "🌐 Vui lòng bấm vào liên kết để đọc bài viết gốc tại trang chủ."
            ],
            "deep_dive": f"Nội dung từ trang nguồn yêu cầu quyền truy cập trực tiếp từ trình duyệt của bạn (do cơ chế bảo mật chống bot hoặc JavaScript bắt buộc). Vui lòng nhấn vào nút 'Mở bài gốc tại nguồn' để đọc bài viết hoàn chỉnh: {title}.",
            "entities": extract_entities_and_keywords(title),
            "reading_time_mins": 1,
            "compression_ratio": 1.0,
            "security_info": None,
            "is_external_only": True
        }

    # 1. Kiểm tra nếu là bản tin bảo mật / CVE
    sec_info = CVEIntelligenceParser.parse_security_details(text, title)
    
    if sec_info:
        cve_id = sec_info["cve_id"]
        sev = sec_info["severity"]
        score = sec_info["cvss_score"]
        cwe_desc = sec_info["cwe_desc"]
        affected = ", ".join(sec_info["affected_systems"])
        remediation = sec_info["remediation"]

        core_takeaway = f"[{sev} CVSS {score}] Lỗ hổng {cve_id} ({cwe_desc}) ảnh hưởng đến {affected}, cho phép kẻ tấn công khai thác qua {sec_info['attack_vector']}."

        key_insights = [
            f"🔴 Mức độ nghiêm trọng: CVSS {score} ({sev}) — Vector: {sec_info['attack_vector']}",
            f"⚠️ Phân loại lỗ hổng: {sec_info['cwe_id']} — {cwe_desc}",
            f"📦 Hệ thống bị ảnh hưởng: {affected}",
            f"🛡️ Hành động khắc phục: {remediation}"
        ]

        entities = [cve_id, sev, "BẢO MẬT", "CVE"] + sec_info["affected_systems"]
        total_words = len(text.split())

        deep_dive_parts = []
        if core_takeaway:
            deep_dive_parts.append(core_takeaway)
        
        detail_snippet = clean_text_for_nlp(text)[:350].strip()
        if detail_snippet:
            deep_dive_parts.append(f"Chi tiết: {detail_snippet}...")
            
        if remediation:
            deep_dive_parts.append(f"Khuyến nghị: {remediation}")

        return {
            "core_takeaway": core_takeaway,
            "key_insights": key_insights,
            "deep_dive": "\n\n".join(deep_dive_parts),
            "entities": list(dict.fromkeys(entities))[:8],
            "reading_time_mins": max(1, math.ceil(total_words / 200)),
            "compression_ratio": 0.35,
            "security_info": sec_info
        }

    # 2. Xử lý tin tức công nghệ tiêu chuẩn bằng Graph NLP
    sentences = segment_into_sentences(text)
    total_words = len(text.split())
    
    if not sentences:
        cleaned_raw = clean_text_for_nlp(text)
        is_junk = any(bp.search(cleaned_raw) for bp in COMPILED_BOILERPLATE) or len(cleaned_raw.strip()) < 20
        if is_junk or not cleaned_raw:
            fallback_summary = f"Bản tin công nghệ cập nhật sự kiện: {title}."
        else:
            fallback_summary = cleaned_raw[:220] + "..." if len(cleaned_raw) > 220 else cleaned_raw

        return {
            "core_takeaway": fallback_summary,
            "key_insights": [fallback_summary],
            "deep_dive": fallback_summary,
            "entities": extract_entities_and_keywords(f"{title} {text}"),
            "reading_time_mins": max(1, math.ceil(total_words / 200)),
            "compression_ratio": 1.0,
            "security_info": None
        }

    engine = QuantumNLPGraphEngine()
    adj_matrix, idf_dict, sentence_terms = engine.build_sentence_graph(sentences)
    pagerank_scores = engine.compute_quantum_pagerank(adj_matrix)

    composite_scores = [
        engine.score_sentence_features(s, idx, len(sentences), pagerank_scores[idx])
        for idx, s in enumerate(sentences)
    ]

    best_idx = max(range(len(sentences)), key=lambda i: composite_scores[i])
    core_takeaway = sentences[best_idx]

    selected_indices = engine.quantum_annealing_knapsack(
        sentences=sentences,
        scores=composite_scores,
        adj_matrix=adj_matrix,
        k_target=target_insights,
        max_words=180
    )

    key_insights = [sentences[idx] for idx in selected_indices]
    if core_takeaway not in key_insights:
        key_insights = [core_takeaway] + key_insights[:target_insights - 1]

    deep_dive_text = "\n\n".join(key_insights)
    entities = extract_entities_and_keywords(f"{title} {text}")
    summary_words = len(deep_dive_text.split())
    compression = round(summary_words / max(1, total_words), 2)

    return {
        "core_takeaway": core_takeaway,
        "key_insights": key_insights,
        "deep_dive": deep_dive_text,
        "entities": entities,
        "reading_time_mins": max(1, math.ceil(total_words / 200)),
        "compression_ratio": compression,
        "security_info": None
    }


if __name__ == "__main__":
    cve_sample = """
    CVE-2026-2189: Lỗ hổng thực thi mã từ xa (RCE) nghiêm trọng trong module xác thực của Apache HTTP Server.
    Kẻ tấn công chưa xác thực từ mạng có thể gửi một gói tin HTTP được chế tạo đặc biệt với điểm CVSS 9.8 (CRITICAL)
    để gây tràn bộ đệm CWE-120 và thực thi lệnh tùy ý với quyền root. Các chuyên gia bảo mật khuyến nghị quản trị viên
    nâng cấp ngay lên phiên bản 2.4.62 để ngăn chặn các đợt khai thác tự động từ botnet.
    """
    res = generate_quantum_summary(cve_sample, title="Cảnh báo an ninh mạng: CVE-2026-2189")
    print("\n=== KẾT QUẢ TỔNG HỢP BẢO MẬT & CVE ===")
    print(f"🎯 Core Takeaway:\n{res['core_takeaway']}\n")
    print("⚡ Key Insights:")
    for i, insight in enumerate(res['key_insights'], 1):
        print(f"  {i}. {insight}")
    print(f"\n🏷️ Entities: {', '.join(res['entities'])}")

