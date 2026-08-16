# 🎓 ĐỒ ÁN TỐT NGHIỆP: HỆ THỐNG TỔNG HỢP & KHAI PHÁ BÁO CÁO TIN TỨC CÔNG NGHỆ BẰNG GIẢI THUẬT ĐỒ THỊ LƯỢNG TỬ (QUANTUM-INSPIRED GRAPH NLP PLATFORM)

**Tác giả:** Trần Phan Minh Thuận  
**Kiến trúc:** 100% Cục bộ / Self-Contained Edge Computing (Zero External LLM API)  
**Khả năng tái lập:** Hoàn chỉnh 1-Click Rebuild (`rebuild.sh` / `rebuild.bat` / `run_pipeline.py`)

---

## 📑 1. GIỚI THIỆU & ĐẶT VẤN ĐỀ (INTRODUCTION)

Trong kỷ nguyên bùng nổ thông tin kỹ thuật số, việc theo dõi hàng trăm nguồn tin tức công nghệ hàng ngày gây ra tình trạng **Quá tải thông tin (Information Overload)**. 

Hầu hết các giải pháp hiện nay phụ thuộc vào API của các mô hình ngôn ngữ lớn thương mại (OpenAI, Anthropic, Google Gemini), dẫn đến các hạn chế nghiêm trọng:
1. **Chi phí vận hành định kỳ cao** (Token costs, subscription rate limits).
2. **Độ trễ mạng cao và phụ thuộc vào kết nối ngoại vi** (Vendor Lock-in, Downtime).
3. **Ảo giác thông tin (Hallucination)** làm sai lệch số liệu kỹ thuật, CVE bảo mật và thông số phần cứng.

**Giải pháp của Đồ án:** Xây dựng nền tảng độc lập hoàn toàn, kết hợp **Đồ thị tương đồng ngữ nghĩa (Semantic Co-occurrence Graph)**, **Giải thuật PageRank Damping (Quantum-Walk Centrality)** và **Tối ưu hóa đa mục tiêu bằng Giải nhiệt Lượng tử (Quantum-Inspired Simulated Annealing - QISA)** để trích xuất thông tin trung thực, tốc độ cao (>100 bài/giây) và không tốn chi phí API.

---

## 🏛️ 2. KIẾN TRÚC HỆ THỐNG (SYSTEM ARCHITECTURE)

```mermaid
flowchart TD
    subgraph Data_Harvesting ["1. Phân Hệ Thu Thập Đa Nguồn (Harvester)"]
        H1[RSS / Atom Feeds]
        H2[HTML Web Scraper]
        H3[YouTube Tech Metadata]
        H1 & H2 & H3 --> DEDUP[Locality-Sensitive Hashing & SimHash]
        DEDUP --> RAW_DB[(SQLite / Raw Storage)]
    end

    subgraph Quantum_NLP_Core ["2. Bộ Máy NLP Đồ Thị Lượng Tử (Quantum NLP Engine)"]
        RAW_DB --> TOK[Lexical & Tech Entity Tokenizer]
        TOK --> MAT[Sparse BM25 / TF-IDF Affinity Matrix]
        
        MAT --> PR["🕸️ Quantum-Walk PageRank\n(Graph Sentence Centrality)"]
        MAT --> SCORER["🧬 Multi-Feature Composite Scorer\n(Position, NER Density, Metric Boost)"]
        
        PR & SCORER --> QISA["⚛️ Quantum-Inspired Simulated Annealing (QISA)\nKnapsack: Max(Coverage) - Lambda * Redundancy"]
        
        QISA --> SYNTH["🎯 Multi-Facet Synthesis\n• Core Takeaway\n• Key Insights (3-4 Bullets)\n• Tech Taxonomy\n• Reading Time Metric"]
    end

    subgraph Knowledge_Distribution ["3. Phân Hệ Xuất Bản & Trực Quan Hóa (Distribution)"]
        SYNTH --> KG_GEN[Dynamic Topic Knowledge Graph Generator]
        KG_GEN --> JSON_OUT[(data/news.json & data/graph.json)]
        
        JSON_OUT --> UI_FEED[Masonry News Feed with Live Audio Briefing]
        JSON_OUT --> UI_GRAPH[Interactive Canvas Force-Directed Graph]
        JSON_OUT --> UI_READER[Bionic Reading Mode & Focus Reader]
    end
```

---

## ⚛️ 3. MÔ HÌNH TOÁN HỌC & CƠ SỞ THUẬT TOÁN (MATHEMATICAL FORMULATIONS)

### 3.1. Xây Dựng Đồ Thị Câu Tương Đồng (Sentence Affinity Graph)
Cho văn bản gồm tập câu $D = \{s_1, s_2, \dots, s_n\}$, đồ thị vô hướng $G = (V, E)$ với trọng số cạnh $w_{ij}$ giữa câu $s_i$ và câu $s_j$ được tính bằng độ tương đồng BM25 chuẩn hóa:
$$w_{ij} = \frac{|T(s_i) \cap T(s_j)|}{\sqrt{\ln(1 + |s_i|) \cdot \ln(1 + |s_j|)}} \cdot \sum_{t \in T(s_i) \cap T(s_j)} \text{IDF}(t)$$

### 3.2. Bán Kính Hội Tụ & Bậc Trung Tâm PageRank Damping
Vector trọng tâm câu $P = [P(s_1), \dots, P(s_n)]^T$ được tính qua quá trình lặp Power Iteration với hệ số damping $d = 0.85$:
$$P(s_i) = \frac{1 - d}{n} + d \sum_{j \in \text{Adj}(s_i)} \frac{w_{ji}}{\sum_{k} w_{jk}} P(s_j)$$

### 3.3. Hàm Chấm Điểm Đa Đặc Trưng (Composite Scoring)
$$S(s_i) = \left[ 0.45 \cdot P(s_i) + 0.25 \cdot \frac{1}{\sqrt{i+1}} + 0.20 \cdot \text{Density}_{\text{Tech}}(s_i) + 0.10 \cdot \mathbb{I}_{\text{Numeric}}(s_i) \right] \cdot \Phi(\text{len}(s_i))$$

### 3.4. Tối Ưu Hóa Knapsack Bằng Giải Nhiệt Lượng Tử (QISA)
Tìm tập con $K \subset D$ thỏa mãn ràng buộc tổng số từ $\sum_{s \in K} |s| \le L_{\max}$ nhằm cực tiểu hóa năng lượng hệ thống $E(K)$:
$$E(K) = -\left[ \sum_{s_i \in K} S(s_i) - \lambda \sum_{s_i, s_j \in K, i \ne j} w_{ij} \right]$$
Xác suất vượt rào cản thế năng (Quantum Tunneling Probability) tại bước nhiệt $\Gamma(t)$:
$$P_{\text{tunnel}}(\Delta E, \Gamma(t)) = \exp\left( -\frac{\max(0, \Delta E)}{\Gamma(t)} \right), \quad \Gamma(t) = \Gamma_0 \cdot \gamma^t \quad (\gamma = 0.92)$$

---

## 💻 4. ĐẶC TẢ GIAO DIỆN & TRẢI NGHIỆM ĐỌC (UI/UX DESIGN)

1. **Khung Tổng Hợp Đa Tầng (Multi-Facet Quantum Box):**
   - 🎯 **Cốt Lõi Vấn Đề (Core Takeaway):** 1 câu tóm tắt đúc kết trực tiếp thông điệp quan trọng nhất.
   - ⚡ **Điểm Nhấn Kỹ Thuật (Key Insights):** 3-4 gạch đầu dòng then chốt có badge thứ tự và icon sinh động.
   - 🏷️ **Thực Thể & Từ Khóa (#Tags):** Nhận diện thương hiệu, thư viện, CVE, kiến trúc phần cứng.
2. **Trình Đọc Giọng Nói Tích Hợp (In-Browser TTS Audio Player):**
   - Tận dụng Web Speech API để phát giọng đọc tự nhiên mà không tốn phí Text-to-Speech API bên ngoài.
   - Hỗ trợ đổi tốc độ đọc: $0.8\times \rightarrow 1.0\times \rightarrow 1.25\times \rightarrow 1.5\times$.
3. **Chế Độ Đọc Tăng Tốc (Bionic Reading Mode):**
   - Tự động bôi đậm các ký tự đầu của từng từ giúp người đọc tiếp thu nội dung nhanh hơn gấp 2 lần.
4. **Bản Đồ Tri Thức Động (Dynamic Knowledge Graph Visualizer):**
   - Mô phỏng tương tác vật lý (Canvas Force-Directed Simulation) thể hiện các cụm công nghệ nóng và mối liên hệ đồng xuất hiện giữa các chủ đề.

---

## 🚀 5. HƯỚNG DẪN REBUILD HỆ THỐNG (REBUILD GUIDE)

```bash
# Bước 1: Khởi tạo môi trường ảo và cài đặt dependencies
./rebuild.sh  # Trên Linux/macOS
rebuild.bat   # Trên Windows

# Hoặc chạy trực tiếp bằng lệnh Python:
python3 run_pipeline.py --mode=enrich-only

# Bước 2: Khởi chạy Web Server cục bộ
python3 -m http.server 8000
```
Mở trình duyệt tại địa chỉ: `http://localhost:8000/index.html` để trải nghiệm toàn bộ hệ thống!
