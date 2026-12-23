#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
precision_filter_engine.py
===============================================================================
Hệ Thống Trích Lọc & Xác Thực Nguồn Tin Nâng Cao (Precision & Credibility Engine)
Đồ Án Tốt Nghiệp: Hệ Thống Tổng Hợp & Phân Tích Tin Tức Công Nghệ Lượng Tử

Kiến trúc 100% Cục bộ / Zero-Cost / Self-Contained Edge Computing:
  1. Precision Fact & Metric Extraction (Trích xuất sự thật kỹ thuật định lượng).
  2. Noise & Clickbait Filter (Bộ lọc giật tít, rác quảng cáo & tin đồn).
  3. Cross-Source Verification & Consensus Engine (Đối chiếu xác thực chéo đa nguồn).
  4. Bayesian Adaptive Source Credibility Learning (Học máy thích ứng độ uy tín nguồn tin).
  5. Multi-Feature Precision Scoring (Chấm điểm độ chuẩn xác & tin cậy toàn diện).
===============================================================================
"""

import os
import re
import json
import math
import time
import random
from datetime import datetime, timezone
from collections import Counter, defaultdict
from typing import List, Dict, Tuple, Any, Optional

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DATA_DIR = os.path.join(BASE_DIR, "data")
CREDIBILITY_PATH = os.path.join(DATA_DIR, "source_credibility.json")
PRECISION_METRICS_PATH = os.path.join(DATA_DIR, "precision_metrics.json")
FEEDBACK_PATH = os.path.join(DATA_DIR, "heuristics_feedback.json")

# ─────────────────────────────────────────────────────────────────────────────
# 1. TỪ ĐIỂN MẪU GIẬT TÍT & RÁC QUẢNG CÁO (CLICKBAIT & NOISE PATTERNS)
# ─────────────────────────────────────────────────────────────────────────────

CLICKBAIT_PATTERNS = [
    # Tiếng Việt giật tít / phóng đại
    r'\b(?:sốc|choáng|ngã ngửa|không thể tin nổi|bật ngửa|kinh hoàng|chấn động|bí mật động trời)\b',
    r'\b(?:lộ diện sự thật|sự thật ngã ngửa|hé lộ chấn động|ai ngờ|không ai ngờ)\b',
    r'\b(?:cực sốc|rúng động|chết đứng|khóc thét|hóa ra là)\b',
    r'\b(?:đừng bỏ lỡ|bí quyết thần thánh|siêu đỉnh|thần kỳ)\b',
    r'\b(?:tin đồn chưa kiểm chứng|rò rỉ chưa xác thực|nghi vấn chấn động)\b',
    
    # Tiếng Anh clickbait
    r'\b(?:you won\'?t believe|shocking|jaw-?dropping|mind-?blowing|unbelievable)\b',
    r'\b(?:this changes everything|blows away|insane secret|exposed)\b',
    r'\b(?:what happens next|the truth about|huge mistake|secret revealed)\b',
]

PROMO_NOISE_PATTERNS = [
    # Tiếng Việt quảng cáo / spam
    r'\b(?:mua ngay|đặt hàng ngay|săn sale|giá cực hời|voucher|mã giảm giá|ưu đãi khủng)\b',
    r'\b(?:bấm vào link bên dưới|liên hệ hotline|tổng đài hỗ trợ|quý khách vui lòng)\b',
    r'\b(?:đăng ký kênh|hãy like và subscribe|ủng hộ chúng tôi|tài trợ bởi)\b',
    r'\b(?:bài viết được tài trợ|thông tin quảng cáo|quảng cáo)\b',
    
    # Tiếng Anh promo / boilerplate
    r'\b(?:buy now|order today|limited time offer|discount code|affiliate link)\b',
    r'\b(?:subscribe to our channel|hit the bell|sponsored post|advertisement)\b',
    r'\b(?:special promo|use code|sign up for free trial|shop the deal)\b',
]

COMPILED_CLICKBAIT = [re.compile(p, re.IGNORECASE) for p in CLICKBAIT_PATTERNS]
COMPILED_PROMO = [re.compile(p, re.IGNORECASE) for p in PROMO_NOISE_PATTERNS]

# Mẫu số liệu kỹ thuật thực tế (Factual Technical Anchors)
FACT_PATTERNS = [
    # CVE & Security Advisories
    r'\bCVE-\d{4}-\d{4,8}\b',
    r'\bCVSS(?:\s*v?\d(?:\.\d)?)?(?:\s*:\s*|\s+score\s+)?(\d+(?:\.\d+)?)\b',
    # Phiên bản phần mềm & kernel
    r'\b(?:v|ver|version|patch|release|build)\s*\d+(?:\.\d+)+(?:-[a-z0-9]+)?\b',
    # Định lượng phần cứng & hiệu năng
    r'\b\d+(?:[.,]\d+)?\s*(?:ghz|mhz|thz|tflops|petaflops|teraflops|tops|fps|ms|ns|μs|watt|kw|mw)\b',
    r'\b\d+(?:[.,]\d+)?\s*(?:gb|tb|pb|mb|kb|gbit\/s|tbit\/s|mbps|gbps|bytes|b)\b',
    r'\b\d+(?:[.,]\d+)?\s*(?:nm|nanometer|core|cores|threads|transistor|bóng bán dẫn)\b',
    # Phần trăm & tỷ lệ tăng trưởng
    r'\b\d+(?:[.,]\d+)?\s*(?:%|phần trăm|percent)\b',
    # Định lượng tài chính & quy mô dữ liệu
    r'\b\d+(?:[.,]\d+)?\s*(?:triệu|tỷ|nghìn|trăm|ngàn|k|m|b|billion|million|thousand|tr|ty)\s*(?:usd|đ|đồng|\$|eur|nhân dân tệ|người|tài khoản|thiết bị|lượt|bài|tệp|file|record|records)?\b',
    r'\b(?:\$|usd|eur|vnd|đ)\s*\d+(?:[.,]\d+)?(?:\s*(?:triệu|tỷ|nghìn|billion|million))?\b',
    # Mốc thời gian
    r'\b(?:202[0-9]|201[0-9])\b',
    # Các công ty & tổ chức công nghệ hàng đầu
    r'\b(?:google|microsoft|apple|meta|amazon|nvidia|intel|amd|tsmc|qualcomm|openai|anthropic|deepseek|mistral|bytedance|samsung|huawei|xiaomi|sony|ibm|oracle|cisco|cloudflare|crowdstrike|palo alto|fortinet|kaspersky|trend micro|wordfence|sophos|check point|fpt|viettel|vnpt|bkav)\b',
    # Nền tảng, giao thức & ngôn ngữ
    r'\b(?:android|ios|macos|windows|linux|ubuntu|debian|docker|kubernetes|aws|azure|gcp|github|gitlab|npm|wi-fi|wifi|bluetooth|5g|6g|http[s]?|api|sdk|sql|postgres|mysql|sqlite|redis|kafka|graphql|wasm)\b',
    # Thuật ngữ an ninh mạng & kỹ thuật
    r'\b(?:zero-day|0-day|rce|xss|sqli|ddos|malware|ransomware|trojan|backdoor|phishing|botnet|exploit|vulnerability|patch|lỗ hổng|mã độc|tấn công|tin tặc|chiếm quyền|leo thang đặc quyền|thực thi mã từ xa|rò rỉ dữ liệu|vi phạm dữ liệu|tường lửa|chứng chỉ số)\b',
    # AI & Mô hình lớn
    r'\b(?:llm|gpt|transformer|diffusion|agent|agentic|rag|fine-tuning|benchmark|tham số|parameters|\d+b|\d+m|token|tokens|băng thông)\b'
]
COMPILED_FACTS = [re.compile(p, re.IGNORECASE) for p in FACT_PATTERNS]

# ─────────────────────────────────────────────────────────────────────────────
# 1.5 TỪ ĐIỂN CHỌN LỌC CÔNG NGHỆ & LOẠI BỎ RÁC PHI CÔNG NGHỆ (TECH RELEVANCE & JUNK)
# ─────────────────────────────────────────────────────────────────────────────

TECH_CORE_PATTERNS = [
    # Công nghệ phần mềm, AI, Bán dẫn, An ninh mạng, Điện toán, Thiết bị
    r'\b(?:ai|artificial intelligence|trí tuệ nhân tạo|machine learning|học máy|deep learning|llm|gpt|transformer|neural network|mô hình ngôn ngữ|prompt|diffusion)\b',
    r'\b(?:semiconductor|bán dẫn|vi mạch|chip|gpu|cpu|tpu|npu|soc|transistor|wafer|fab|tsmc|nvidia|intel|amd|qualcomm|arm|geforce|radeon)\b',
    r'\b(?:cybersecurity|an ninh mạng|bảo mật|lỗ hổng|vulnerability|cve|malware|ransomware|tin tặc|hacker|tấn công mạng|rce|zero-day|0-day|phishing|botnet|trojan)\b',
    r'\b(?:software|phần mềm|ứng dụng|hệ điều hành|operating system|windows|linux|macos|android|ios|kernel|open source|mã nguồn mở|github|gitlab|api|sdk|source code)\b',
    r'\b(?:cloud|đám mây|aws|azure|gcp|datacenter|trung tâm dữ liệu|server|máy chủ|kubernetes|docker|devops|database|cơ sở dữ liệu|sql|nosql|sqlite|postgres|redis)\b',
    r'\b(?:internet|5g|6g|wifi|viễn thông|telecom|băng thông|cáp quang|vệ tinh|starlink|mạng không dây|giao thức|protocol|http|dns|tcp|broadband)\b',
    r'\b(?:robotics|robot|tự hành|autonomous|drone|xe điện|ev|pin|battery|quantum computing|máy tính lượng tử|biotech|công nghệ sinh học|vũ trụ|space tech)\b',
    r'\b(?:tech startup|kỳ lân công nghệ|big tech|công ty công nghệ|thung lũng silicon|silicon valley|chuyển đổi số|digital transformation)\b',
    r'\b(?:smartphone|điện thoại thông minh|laptop|máy tính bảng|tablet|smartwatch|đồng hồ thông minh|tai nghe|headphone|vr|ar|xr|metaverse|oled|microled)\b'
]

NON_TECH_REJECT_PATTERNS = [
    # Giải trí, Showbiz, Drama, Scandal, Hoa hậu
    r'\b(?:showbiz|sao việt|người mẫu|hoa hậu|á hậu|diễn viên|ca sĩ|bạn trai tin đồn|ly hôn|ngoại tình|váy áo|thảm đỏ|bóc phốt|scandal|hẹn hò|lộ ảnh|bầu bì|khoe của|hậu trường phim)\b',
    # Thể thao không liên quan công nghệ
    r'\b(?:bóng đá|v-league|ngoại hạng anh|champions league|premier league|world cup|euro|ghi bàn|trọng tài|đội tuyển quốc gia|chuyển nhượng cầu thủ|quần vợt|tennis|cầu lông|bóng rổ|bàn thắng)\b',
    # Pháp luật xã hội, Tai nạn, Án mạng, Cướp giật
    r'\b(?:vụ án mạng|đâm chém|tai nạn giao thông|xe máy va chạm|cướp giật|bắt sới bạc|đánh bạc truyền thống|cháy nhà dân|buôn lậu|ma túy đá|bắt tạm giam|truy nã|đánh ghen)\b',
    # Bất động sản, Giá vàng, Tử vi, Phong thủy, Giảm cân
    r'\b(?:giá vàng hôm nay|giá vàng sjc|sốt đất|đất nền|căn hộ chung cư|thị trường bất động sản|tử vi|chiêm tinh|phong thủy|cung hoàng đạo|xổ số|vietlott|lô đề|mỹ phẩm dưỡng da|giảm cân thần tốc|trị nám)\b'
]

BOILERPLATE_CLEANUP_PATTERNS = [
    # Dọn dẹp dòng chữ rác cuối bài
    r'(?i)(?:>>>\s*)?(?:xem thêm|đọc thêm|tin liên quan|bài viết liên quan|cùng chuyên mục|tin cùng chuyên mục|bài cùng chủ đề)[\s\S]*$',
    r'(?i)(?:theo dõi|follow|subscribe|đăng ký)\s+(?:kênh|fanpage|trang|chúng tôi|bản tin)[\s\S]*$',
    r'(?i)(?:mọi thắc mắc|ý kiến bạn đọc|bình luận|chia sẻ bài viết|nguồn:|theo\s+(?:reuters|bloomberg|afp|vnexpress|ttxvn|vietnamnet|tuổi trẻ|thanh niên))[\s\S]*$',
    r'(?i)(?:ảnh:\s*[\w\s,.-]+|nguồn ảnh:\s*[\w\s,.-]+|\(ảnh:\s*[\w\s,.-]+\)|\(nguồn:\s*[\w\s,.-]+\))',
    r'(?i)(?:disclaimer:?|affiliate disclosure:?|sponsored content:?|advertisement:?)[\s\S]*$',
    r'(?i)(?:read next:?|related stories:?|more from:?|trending now:?|sign up for our newsletter|join our discord)[\s\S]*$',
    r'(?i)(?:hà nội,\s*\d+[\/-]\d+|\bthành phố hồ chí minh,\s*\d+[\/-]\d+|\btp\.?hcm,\s*\d+[\/-]\d+|\bsan francisco,\s*[a-z]{2}\b|\bnew york,\s*[a-z]{2}\b)\s*[-—–]\s*',
    r'(?i)(?:we use cookies|by clicking accept|cookie consent|gdpr notice|privacy preference)[\s\S]*?(?:accept|close|agree)\b',
    r'!\[\s*\]\(\s*\)',
    r'\[\s*\]\(\s*\)'
]

JS_AND_INTERSTITIAL_PATTERNS = [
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

COMPILED_TECH_CORE = [re.compile(p, re.IGNORECASE) for p in TECH_CORE_PATTERNS]
COMPILED_NON_TECH_REJECT = [re.compile(p, re.IGNORECASE) for p in NON_TECH_REJECT_PATTERNS]
COMPILED_BOILERPLATES = [re.compile(p, re.IGNORECASE) for p in BOILERPLATE_CLEANUP_PATTERNS]
COMPILED_JS_INTERSTITIALS = [re.compile(p, re.IGNORECASE) for p in JS_AND_INTERSTITIAL_PATTERNS]


# ─────────────────────────────────────────────────────────────────────────────
# 2. BẢNG ĐỘ TIN CẬY BAN ĐẦU CỦA CÁC NGUỒN BÁO (SOURCE REPUTATION PRIORS)
# ─────────────────────────────────────────────────────────────────────────────

SOURCE_DEFAULT_PRIORS: Dict[str, Dict[str, Any]] = {
    # Nguồn quốc tế thẩm định kỹ thuật cao
    "CVE Feed": {"alpha": 19.0, "beta": 1.0, "tier": "A+", "type": "official_security"},
    "CVE": {"alpha": 19.0, "beta": 1.0, "tier": "A+", "type": "official_security"},
    "NIST NVD": {"alpha": 20.0, "beta": 1.0, "tier": "A+", "type": "official_security"},
    "BleepingComputer": {"alpha": 17.5, "beta": 1.5, "tier": "A+", "type": "security_news"},
    "The Hackers News": {"alpha": 16.5, "beta": 2.0, "tier": "A", "type": "security_news"},
    "The Hacker News": {"alpha": 16.5, "beta": 2.0, "tier": "A", "type": "security_news"},
    "Ars Technica": {"alpha": 17.0, "beta": 2.0, "tier": "A", "type": "tech_analysis"},
    "Hacker News Front Page": {"alpha": 16.0, "beta": 2.5, "tier": "A", "type": "community_curated"},
    "Hacker News": {"alpha": 16.0, "beta": 2.5, "tier": "A", "type": "community_curated"},
    "ScienceDaily": {"alpha": 18.0, "beta": 1.5, "tier": "A+", "type": "scientific_paper"},
    "MIT Tech Review": {"alpha": 18.5, "beta": 1.5, "tier": "A+", "type": "academic_review"},
    "TechCrunch": {"alpha": 15.0, "beta": 3.0, "tier": "B+", "type": "venture_startup"},
    "The Verge": {"alpha": 14.5, "beta": 3.5, "tier": "B+", "type": "consumer_tech"},
    "Wired": {"alpha": 15.0, "beta": 3.0, "tier": "B+", "type": "in_depth_journalism"},
    "Reddit Cybersecurity": {"alpha": 13.5, "beta": 3.5, "tier": "B", "type": "community_forum"},
    
    # Nguồn Việt Nam chính thống
    "VNExpress": {"alpha": 16.0, "beta": 2.5, "tier": "A", "type": "mainstream_news"},
    "Tuổi trẻ": {"alpha": 15.5, "beta": 2.5, "tier": "A", "type": "mainstream_news"},
    "Thanh niên": {"alpha": 15.0, "beta": 3.0, "tier": "B+", "type": "mainstream_news"},
    "VTV": {"alpha": 16.5, "beta": 2.0, "tier": "A", "type": "national_broadcast"},
    "GenK AI": {"alpha": 13.5, "beta": 3.5, "tier": "B", "type": "tech_portal"},
    "GenK": {"alpha": 13.0, "beta": 4.0, "tier": "B", "type": "tech_portal"},
    "Viettimes": {"alpha": 14.0, "beta": 3.0, "tier": "B+", "type": "business_tech"},
    "PUBG News": {"alpha": 11.0, "beta": 5.0, "tier": "C", "type": "gaming_alerts"},
}


# ─────────────────────────────────────────────────────────────────────────────
# 0. GIẢI THUẬT MINHASH & LOCALITY-SENSITIVE HASHING (O(1) LSH DEDUPLICATION)
# ─────────────────────────────────────────────────────────────────────────────

class MinHashLSH:
    """
    Hệ thống phát hiện trùng lặp sự kiện siêu nhanh với MinHash và Locality-Sensitive Hashing (LSH).
    Độ phức tạp tìm kiếm: O(1) trung bình (bỏ qua so khớp lồng nhau O(N)).
    """
    def __init__(self, num_hashes: int = 64, num_bands: int = 16):
        self.num_hashes = num_hashes
        self.num_bands = num_bands
        self.rows_per_band = num_hashes // num_bands
        # Hệ số hash ngẫu nhiên xác định (Universal Hashing Family: (a*x + b) % p)
        self.prime = 2147483647  # Mersenne Prime 2^31 - 1
        random.seed(42)
        self.hash_params = [
            (random.randint(1, self.prime - 1), random.randint(0, self.prime - 1))
            for _ in range(self.num_hashes)
        ]
        # Bảng băm LSH (Bands -> Bucket -> List[doc_id])
        self.buckets = [defaultdict(list) for _ in range(self.num_bands)]
        self.doc_signatures = {}
        self.doc_metadata = {}

    def _get_shingles(self, text: str, k: int = 3) -> set:
        """Tách k-shingles (chuỗi 3 từ liên tiếp)."""
        words = re.findall(r'\b[a-zA-Z0-9_À-ỹ]{2,}\b', (text or "").lower())
        if len(words) < k:
            return set(words)
        return { " ".join(words[i:i+k]) for i in range(len(words) - k + 1) }

    def compute_signature(self, text: str) -> List[int]:
        """Tạo chữ ký MinHash 64 chiều từ tập shingles."""
        shingles = self._get_shingles(text)
        if not shingles:
            return [0] * self.num_hashes

        signature = []
        # Chuyển chuỗi shingle thành mã băm 32-bit cơ sở
        hashed_shingles = [hash(s) & 0x7fffffff for s in shingles]

        for a, b in self.hash_params:
            min_val = self.prime
            for h in hashed_shingles:
                val = (a * h + b) % self.prime
                if val < min_val:
                    min_val = val
            signature.append(min_val)
        return signature

    def index_document(self, doc_id: str, text: str, metadata: dict = None):
        """Đưa bài viết vào chỉ mục LSH Banding."""
        sig = self.compute_signature(text)
        self.doc_signatures[doc_id] = sig
        if metadata:
            self.doc_metadata[doc_id] = metadata

        for b in range(self.num_bands):
            start = b * self.rows_per_band
            end = start + self.rows_per_band
            band_key = tuple(sig[start:end])
            self.buckets[b][band_key].append(doc_id)

    def query_duplicates(self, text: str, threshold: float = 0.45) -> List[Tuple[str, float]]:
        """
        Tìm kiếm các bài viết trùng lặp hoặc cận trùng trong thời gian O(1).
        Trả về: [(doc_id, estimated_jaccard_similarity)]
        """
        sig = self.compute_signature(text)
        candidates = set()

        for b in range(self.num_bands):
            start = b * self.rows_per_band
            end = start + self.rows_per_band
            band_key = tuple(sig[start:end])
            for match_id in self.buckets[b].get(band_key, []):
                candidates.add(match_id)

        results = []
        for match_id in candidates:
            other_sig = self.doc_signatures.get(match_id)
            if not other_sig:
                continue
            # Ước lượng độ tương đồng Jaccard qua tỷ lệ trùng khớp của chữ ký MinHash
            matches = sum(1 for i in range(self.num_hashes) if sig[i] == other_sig[i])
            jaccard = matches / self.num_hashes
            if jaccard >= threshold:
                results.append((match_id, round(jaccard, 3)))

        results.sort(key=lambda x: x[1], reverse=True)
        return results


# ─────────────────────────────────────────────────────────────────────────────
# 0.5 GIẢI THUẬT TÍNH ĐỘ HỖN LOẠN THÔNG TIN SHANNON ENTROPY & THÔNG SỐ ĐỊNH LƯỢNG
# ─────────────────────────────────────────────────────────────────────────────

class InformationDensityScorer:
    """
    Tính toán mật độ thông tin kỹ thuật bằng độ hỗn loạn Shannon Entropy H(X)
    kết hợp trọng số phân phối từ vựng chuyên ngành.
    """
    @staticmethod
    def calculate_shannon_entropy(text: str) -> float:
        """
        H(X) = - sum(p(x) * log2(p(x)))
        Văn bản chứa thuật ngữ đa dạng, thông số số liệu kỹ thuật sẽ có Entropy cao.
        Văn bản rác, giật tít, lặp từ quảng cáo sẽ có Entropy thấp.
        """
        words = re.findall(r'\b[a-zA-Z0-9_À-ỹ]{2,}\b', (text or "").lower())
        if not words:
            return 0.0
        n = len(words)
        freq = Counter(words)
        entropy = 0.0
        for count in freq.values():
            p = count / n
            entropy -= p * math.log2(p)
        return round(entropy, 3)

    @staticmethod
    def calculate_technical_salience(title: str, text: str) -> float:
        """
        Tính điểm Salience kết hợp độ dài hữu ích, số liệu định lượng và Shannon Entropy.
        """
        entropy = InformationDensityScorer.calculate_shannon_entropy(text)
        words = text.split()
        if len(words) < 20:
            return 20.0
        
        # Mức entropy thông thường của văn bản tự nhiên là 4.5 -> 7.5 bit
        entropy_factor = min(1.0, max(0.2, (entropy - 3.5) / 3.0))
        return round(entropy_factor * 100.0, 1)


# ─────────────────────────────────────────────────────────────────────────────
# 0.7 CẤU TRÚC MULTI-PATTERN SCANNER ĐƠN KỲ (SINGLE-PASS O(L) MATCHER)
# ─────────────────────────────────────────────────────────────────────────────

class FastMultiPatternMatcher:
    """
    Bộ quét từ vựng và mẫu quy tắc đơn kỳ O(L) cho hàng trăm mẫu đồng thời.
    """
    def __init__(self):
        self.patterns = {
            "tech": COMPILED_TECH_CORE,
            "facts": COMPILED_FACTS,
            "clickbait": COMPILED_CLICKBAIT,
            "promo": COMPILED_PROMO,
            "reject": COMPILED_NON_TECH_REJECT
        }

    def scan(self, text: str) -> Dict[str, List[str]]:
        results = { "tech": [], "facts": [], "clickbait": [], "promo": [], "reject": [] }
        if not text:
            return results

        for category, compiled_list in self.patterns.items():
            found_set = set()
            for pat in compiled_list:
                m = pat.findall(text)
                for item in m:
                    val = item.strip() if isinstance(item, str) else str(item)
                    if val and len(val) > 1 and val.lower() not in found_set:
                        found_set.add(val.lower())
                        results[category].append(val)
        return results


class PrecisionFilterEngine:
    """
    Bộ Máy Khai Phá & Trích Lọc Thông Tin Chuẩn Xác (Precision & Credibility Engine).
    Tích hợp MinHash LSH, Shannon Entropy, học máy Bayes, phát hiện giật tít, và đối chiếu chéo đa nguồn.
    """

    def __init__(self, data_dir: str = DATA_DIR):
        self.data_dir = data_dir
        os.makedirs(self.data_dir, exist_ok=True)
        self.credibility_file = os.path.join(self.data_dir, "source_credibility.json")
        self.metrics_file = os.path.join(self.data_dir, "precision_metrics.json")
        self.credibility_db = self._load_credibility_db()
        self.lsh_index = MinHashLSH(num_hashes=64, num_bands=16)
        self.pattern_matcher = FastMultiPatternMatcher()
        self.entropy_scorer = InformationDensityScorer()

    # ══════════════════════════════════════════════════════════════════════════
    # A. PHÁT HIỆN GIẬT TÍT & RÁC QUẢNG CÁO (NOISE & CLICKBAIT DETECTION)
    # ══════════════════════════════════════════════════════════════════════════

    def detect_noise_and_clickbait(self, title: str, text: str) -> Dict[str, Any]:
        """
        Phân tích tiêu đề và nội dung để phát hiện yếu tố giật tít, quảng cáo rác.
        Trả về điểm Noise Score (0.0 -> 1.0) và danh sách cờ cảnh báo.
        """
        flags = []
        noise_penalty = 0.0

        clean_title = title or ""
        clean_body = text or ""

        # 1. Kiểm tra dấu hiệu giật tít trên tiêu đề
        cb_matches = []
        for pat in COMPILED_CLICKBAIT:
            found = pat.findall(clean_title)
            if found:
                cb_matches.extend(found)

        if cb_matches:
            flags.append(f"Clickbait keywords in title: {', '.join(set(cb_matches[:3]))}")
            noise_penalty += min(0.40, 0.15 * len(cb_matches))

        # Dấu chấm than liên tiếp hoặc chữ HOA vô cớ
        if re.search(r'[!?]{2,}', clean_title):
            flags.append("Excessive exclamation / punctuation in title")
            noise_penalty += 0.15

        words = clean_title.split()
        if len(words) > 4:
            caps_count = sum(1 for w in words if w.isupper() and len(w) > 2 and not re.match(r'^(?:AI|LLM|GPU|CPU|CVE|NIST|NVIDIA|AMD|INTEL|VTV|TPU|NPU|RAM|SSD)$', w))
            if caps_count >= 2:
                flags.append("Shouting / excessive ALL-CAPS words")
                noise_penalty += 0.15

        # 2. Kiểm tra rác quảng cáo / promo boilerplate trong nội dung
        promo_matches = []
        for pat in COMPILED_PROMO:
            found = pat.findall(clean_body[:1500])
            if found:
                promo_matches.extend(found)

        if promo_matches:
            flags.append(f"Promotional spam patterns: {', '.join(set(promo_matches[:3]))}")
            noise_penalty += min(0.35, 0.10 * len(promo_matches))

        # 3. Phạt nội dung quá ngắn hoặc vô nghĩa
        body_words = clean_body.split()
        if len(body_words) < 25:
            flags.append("Extremely short content (< 25 words)")
            noise_penalty += 0.25

        noise_score = min(1.0, max(0.0, noise_penalty))
        is_clean = noise_score < 0.35

        return {
            "noise_score": round(noise_score, 3),
            "is_clean": is_clean,
            "flags": flags,
            "clickbait_detected": any("Clickbait" in f or "exclamation" in f for f in flags),
            "promo_detected": any("Promotional" in f for f in flags),
        }

    # ══════════════════════════════════════════════════════════════════════════
    # A0. CHỌN LỌC CHUYÊN SÂU & ĐÁNH GIÁ ĐỘ PHÙ HỢP CÔNG NGHỆ (TECH RELEVANCE GATE)
    # ══════════════════════════════════════════════════════════════════════════

    def evaluate_tech_relevance(self, title: str, text: str, source_name: str = "") -> Dict[str, Any]:
        """
        Đánh giá xem bài viết có thực sự thuộc lĩnh vực Công nghệ / Khoa học / An ninh mạng hay không.
        Tự động loại bỏ tin tức rác ngoài ngành (Showbiz, thể thao, tin giật gân, bất động sản...).
        """
        combined = f"{title or ''}\n{text or ''}".lower()
        
        # 1. Kiểm tra các mẫu từ chối trực tiếp (Negative Triggers)
        reject_matches = []
        for pat in COMPILED_NON_TECH_REJECT:
            found = pat.findall(combined)
            if found:
                reject_matches.extend(found)

        # 2. Kiểm tra các mẫu công nghệ cốt lõi (Positive Tech Triggers)
        tech_matches = []
        for pat in COMPILED_TECH_CORE:
            found = pat.findall(combined)
            if found:
                tech_matches.extend(found)

        # Kiểm tra thêm mẫu số liệu kỹ thuật (CVE, GPU, GHz,...)
        fact_matches = []
        for pat in COMPILED_FACTS:
            found = pat.findall(combined)
            if found:
                fact_matches.extend(found)

        tech_hit_count = len(tech_matches) + len(fact_matches)
        reject_hit_count = len(reject_matches)

        # Đối với nguồn chuyên biệt công nghệ (như CVE, BleepingComputer, Ars Technica) -> Luôn ưu tiên chấp nhận
        is_dedicated_tech_source = any(k.lower() in (source_name or '').lower() for k in [
            'cve', 'bleeping', 'hacker', 'arstechnica', 'ars technica', 'sciencedaily',
            'mit tech', 'techcrunch', 'wired', 'the verge', 'reddit cybersecurity'
        ])

        if is_dedicated_tech_source:
            is_relevant = True
            relevance_score = 95.0
            reject_reason = None
        else:
            # Đối với nguồn tin tổng hợp (VNExpress, Thanh Niên, Tuổi Trẻ, VTV...)
            if reject_hit_count >= 2 and tech_hit_count < 2:
                is_relevant = False
                relevance_score = 15.0
                reject_reason = f"Phát hiện nội dung phi công nghệ ({', '.join(set(reject_matches[:3]))})"
            elif tech_hit_count >= 2:
                is_relevant = True
                relevance_score = min(98.0, 60.0 + tech_hit_count * 5.0)
                reject_reason = None
            elif tech_hit_count == 1 and reject_hit_count == 0:
                is_relevant = True
                relevance_score = 65.0
                reject_reason = None
            else:
                is_relevant = False
                relevance_score = 30.0
                reject_reason = "Không tìm thấy đủ thực thể hoặc từ khóa công nghệ cốt lõi"

        return {
            "is_tech_relevant": is_relevant,
            "relevance_score": round(relevance_score, 1),
            "tech_hits": list(set(tech_matches[:5])),
            "reject_hits": list(set(reject_matches[:3])),
            "reject_reason": reject_reason
        }

    # ══════════════════════════════════════════════════════════════════════════
    # A1. DỌN DẸP RÁC BOILERPLATE & LIÊN KẾT THỪA (DEEP BOILERPLATE CLEANER)
    # ══════════════════════════════════════════════════════════════════════════

    @staticmethod
    def clean_article_boilerplate(text: str) -> str:
        """
        Lọc sạch sâu các câu rác điều hướng, lời kêu gọi like/share, liên kết đọc thêm,
        credit ảnh thừa, và chữ ký tác giả ở cuối bài viết.
        """
        if not text:
            return ""

        cleaned = text.strip()
        
        # Kiểm tra nếu toàn bộ nội dung là trang chặn JavaScript / Captcha / Cloudflare
        if any(pat.search(cleaned) for pat in COMPILED_JS_INTERSTITIALS):
            return ""

        # 1. Áp dụng các regex boilerplate
        for pat in COMPILED_BOILERPLATES:
            cleaned = pat.sub("", cleaned).strip()

        # 2. Xóa các dòng rác ngắn lẻ loi (như "Ảnh:", "Video:", "Tags:")
        lines = cleaned.split("\n")
        good_lines = []
        for line in lines:
            l_str = line.strip()
            if not l_str:
                continue
            # Bỏ qua dòng chỉ có tên tác giả hoặc nhãn tag ngắn ngủn
            if re.match(r'^(?:tác giả|nguồn|theo|ảnh|video|tags|chủ đề|chia sẻ|bình luận):?\s*[\w\s,.-]{0,30}$', l_str, re.IGNORECASE):
                continue
            if re.match(r'^(?:xem thêm|đọc tiếp|bài liên quan|tin cùng chuyên mục):?.*$', l_str, re.IGNORECASE):
                continue
            good_lines.append(l_str)

        cleaned_text = "\n\n".join(good_lines).strip()
        return cleaned_text

    # ══════════════════════════════════════════════════════════════════════════
    # A2. CHUẨN HÓA URL & PHÁT HIỆN TRÙNG LẶP SỰ KIỆN (CANONICAL & DEDUPLICATION)
    # ══════════════════════════════════════════════════════════════════════════

    @staticmethod
    def normalize_url_canonical(url: str) -> str:
        """
        Chuẩn hóa URL: Xóa các tham số UTM tracking, ref, amp để nhận diện link trùng lặp gốc.
        """
        if not url:
            return ""
        try:
            import urllib.parse
            parsed = urllib.parse.urlparse(url)
            # Giữ lại query params quan trọng, xóa các tracking params
            query_tuples = urllib.parse.parse_qsl(parsed.query)
            clean_queries = [
                (k, v) for k, v in query_tuples
                if not re.match(r'^(?:utm_|fbclid|gclid|_ga|_gl|ref|source|tracking)', k, re.IGNORECASE)
            ]
            new_query = urllib.parse.urlencode(clean_queries)
            clean_url = urllib.parse.urlunparse((
                parsed.scheme,
                parsed.netloc.lower(),
                parsed.path or '/',
                parsed.params,
                new_query,
                ''  # Xóa fragment #...
            ))
            return clean_url
        except Exception:
            return url.strip()

    def check_semantic_duplicate(self, item: dict, recent_articles: list, threshold_jaccard: float = 0.45, threshold_overlap: float = 0.70) -> Tuple[bool, Optional[str], float]:
        """
        Kiểm tra trùng lặp sự kiện đa nguồn kết hợp MinHash LSH O(1) và Heuristic Overlap Matrix.
        Trả về: (is_duplicate: bool, matched_title: str, similarity: float)
        """
        title = item.get("title", "")
        summary = item.get("summary", "")
        combined = f"{title} {summary}".lower()
        
        # 1. Kiểm tra nhanh qua MinHash LSH Bucket Index O(1)
        lsh_matches = self.lsh_index.query_duplicates(combined, threshold=threshold_jaccard)
        if lsh_matches:
            top_id, top_sim = lsh_matches[0]
            matched_title = self.lsh_index.doc_metadata.get(top_id, {}).get("title", "Bài viết cùng sự kiện")
            return True, matched_title, top_sim

        # 2. Kiểm tra tập từ khóa đặc trưng (loại stop words ngắn)
        words = set(re.findall(r'\b[a-zA-Z0-9_À-ỹ]{2,}\b', combined))
        stop_words = {'và', 'của', 'cho', 'trong', 'với', 'tại', 'được', 'the', 'and', 'for', 'with', 'that', 'this', 'có', 'thể', 'đã', 'sẽ', 'đang', 'là'}
        words = words - stop_words

        if len(words) < 6:
            return False, None, 0.0

        for other in recent_articles:
            o_title = other.get("title", "") if isinstance(other, dict) else (other[1] if len(other) > 1 else "")
            o_summary = other.get("summary", "") if isinstance(other, dict) else (other[2] if len(other) > 2 else "")
            o_combined = f"{o_title} {o_summary}".lower()
            o_words = set(re.findall(r'\b[a-zA-Z0-9_À-ỹ]{2,}\b', o_combined)) - stop_words

            if len(o_words) < 6:
                continue

            intersection = len(words.intersection(o_words))
            union = len(words.union(o_words))
            jaccard = intersection / union if union > 0 else 0.0
            overlap = intersection / min(len(words), len(o_words)) if min(len(words), len(o_words)) > 0 else 0.0

            # Kiểm tra xem có chung mã CVE không (ví dụ CVE-2026-1234)
            cves_in_new = set(re.findall(r'cve-\d{4}-\d+', combined))
            cves_in_other = set(re.findall(r'cve-\d{4}-\d+', o_combined))
            common_cves = cves_in_new.intersection(cves_in_other)

            if common_cves:
                return True, o_title, 1.0

            if jaccard >= threshold_jaccard or overlap >= threshold_overlap:
                return True, o_title, max(jaccard, overlap)

        # Đưa vào chỉ mục LSH cho các bài viết tiếp theo
        doc_id = item.get("id", str(hash(title)))
        self.lsh_index.index_document(doc_id, combined, metadata={"title": title})

        return False, None, 0.0

    # ══════════════════════════════════════════════════════════════════════════
    # B. TRÍCH XUẤT SỰ THẬT KỸ THUẬT & ĐỊNH LƯỢNG (FACT & METRIC EXTRACTION)
    # ══════════════════════════════════════════════════════════════════════════

    def extract_factual_elements(self, title: str, text: str) -> Dict[str, Any]:
        """
        Trích xuất các thực thể định lượng, số liệu xác thực, CVE, chỉ số benchmark.
        Tích hợp Shannon Entropy H(X) và Technical Salience Score.
        """
        combined = f"{title}\n{text}"
        extracted_facts = []
        fact_tokens = set()

        for pat in COMPILED_FACTS:
            matches = pat.findall(combined)
            for m in matches:
                val = m.strip() if isinstance(m, str) else str(m)
                if val and len(val) > 1 and val.lower() not in fact_tokens:
                    fact_tokens.add(val.lower())
                    extracted_facts.append(val)

        # Trích xuất các câu có mật độ thông tin kỹ thuật cao nhất (Anchor Sentences)
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if len(s.strip().split()) >= 6]
        factual_sentences = []

        for sent in sentences:
            # Đếm số lượng thực thể kỹ thuật có trong câu
            sent_hits = sum(1 for pat in COMPILED_FACTS if pat.search(sent))
            has_clickbait = any(pat.search(sent) for pat in COMPILED_CLICKBAIT)
            has_promo = any(pat.search(sent) for pat in COMPILED_PROMO)
            
            if sent_hits >= 1 and not has_clickbait and not has_promo:
                factual_sentences.append({
                    "sentence": sent,
                    "factual_hits": sent_hits,
                    "length": len(sent.split())
                })

        # Sắp xếp câu sự thật theo mức độ chứa thực thể & độ súc tích
        factual_sentences.sort(key=lambda x: (x["factual_hits"], -abs(x["length"] - 22)), reverse=True)
        top_verified_facts = [item["sentence"] for item in factual_sentences[:4]]

        word_count = max(15, len(text.split()) // 3)
        entity_count = len(extracted_facts)
        
        # Tính toán Shannon Entropy và Salience Index
        shannon_h = InformationDensityScorer.calculate_shannon_entropy(text)
        entropy_boost = min(12.0, max(0.0, (shannon_h - 4.2) * 4.0))

        # Mật độ sự thật kỹ thuật chuẩn hóa
        fact_density = min(1.0, (entity_count * 2.5) / word_count) if entity_count > 0 else 0.0
        factuality_score = round(min(99.0, 45.0 + fact_density * 40.0 + entropy_boost + (6.0 if top_verified_facts else 0.0)), 1) if entity_count > 0 else 38.0

        return {
            "factuality_score": factuality_score,
            "fact_density": round(fact_density, 3),
            "shannon_entropy": shannon_h,
            "fact_tokens": list(fact_tokens)[:35],
            "verified_facts": top_verified_facts,
            "total_facts_count": len(extracted_facts)
        }

    # ══════════════════════════════════════════════════════════════════════════
    # C. ĐỐI CHIẾU XÁC THỰC CHÉO ĐA NGUỒN (CROSS-SOURCE CONSENSUS VERIFICATION)
    # ══════════════════════════════════════════════════════════════════════════

    def verify_articles_corpus(self, articles: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Phân tích toàn bộ kho bài viết để xây dựng Ma Trận Đồng Thuận (Consensus Matrix).
        Xác thực chéo các tin tức được đưa bởi nhiều nguồn báo khác nhau.
        """
        # 1. Nhóm các bài viết theo cụm thực thể & từ khóa cốt lõi
        entity_to_articles = defaultdict(list)
        cve_to_articles = defaultdict(list)

        for idx, art in enumerate(articles):
            facts_meta = art.get("_precision_facts")
            if not facts_meta:
                title = art.get("title", "")
                content = art.get("content") or art.get("original_content") or ""
                facts_meta = self.extract_factual_elements(title, content)
                art["_precision_facts"] = facts_meta

            tokens = facts_meta.get("fact_tokens", [])
            for tok in tokens:
                tok_lower = tok.lower()
                if tok_lower.startswith("cve-"):
                    cve_to_articles[tok_lower].append(idx)
                elif len(tok_lower) >= 3:
                    entity_to_articles[tok_lower].append(idx)

        # 2. Tính toán xác thực chéo cho từng bài báo
        enriched_articles = []
        for idx, art in enumerate(articles):
            source = art.get("source", "Unknown")
            facts_meta = art.get("_precision_facts", {})
            noise_meta = art.get("_precision_noise", {})
            if not noise_meta:
                title = art.get("title", "")
                content = art.get("content") or art.get("original_content") or ""
                noise_meta = self.detect_noise_and_clickbait(title, content)
                art["_precision_noise"] = noise_meta

            # Tìm các bài báo từ nguồn khác có cùng thực thể
            corroborating_sources = set()
            tokens = facts_meta.get("fact_tokens", [])
            
            for tok in tokens:
                tok_lower = tok.lower()
                related_indices = cve_to_articles.get(tok_lower, []) if tok_lower.startswith("cve-") else entity_to_articles.get(tok_lower, [])
                for rel_idx in related_indices:
                    if rel_idx != idx:
                        rel_source = articles[rel_idx].get("source", "Unknown")
                        if rel_source != source:
                            corroborating_sources.add(rel_source)

            corroborating_list = sorted(list(corroborating_sources))
            corroborating_count = len(corroborating_list)

            # Lấy độ uy tín Bayes của nguồn báo này
            source_cred = self.get_source_credibility(source)
            source_trust_score = source_cred.get("trust_score", 75.0)
            source_tier = source_cred.get("tier", "B")

            # Xác định trạng thái Xác Thực (Verification Status)
            if source_cred.get("type") == "official_security" or any(t.startswith("cve-") for t in tokens):
                if corroborating_count >= 1:
                    status = "cross_verified"
                    badge_label = "🛡️ Xác Thực Chéo Bảo Mật"
                    consensus_confidence = 98.5
                else:
                    status = "primary_source"
                    badge_label = "🏛️ Nguồn Gốc Chính Thống"
                    consensus_confidence = 94.0
            elif corroborating_count >= 2:
                status = "cross_verified"
                badge_label = f"⚡ Xác Thực Chéo ({corroborating_count} Nguồn Độc Lập)"
                consensus_confidence = min(99.0, 85.0 + corroborating_count * 4.5)
            elif corroborating_count == 1:
                status = "multi_source"
                badge_label = f"🔗 Đối Chiếu 2 Nguồn ({corroborating_list[0]})"
                consensus_confidence = 88.0
            elif source_trust_score >= 82.0 and noise_meta.get("is_clean", True):
                status = "verified_authority"
                badge_label = "✅ Nguồn Uy Tín Cao"
                consensus_confidence = source_trust_score
            elif noise_meta.get("clickbait_detected"):
                status = "clickbait_warning"
                badge_label = "⚠️ Cảnh Báo Tiêu Đề Phóng Đại"
                consensus_confidence = max(35.0, source_trust_score - 30.0)
            else:
                status = "single_source"
                badge_label = "ℹ️ Đơn Nguồn Đang Khai Phá"
                consensus_confidence = source_trust_score * 0.90

            # Tính Composite Precision Score (0.0 -> 100.0)
            factuality = facts_meta.get("factuality_score", 70.0)
            noise_penalty = noise_meta.get("noise_score", 0.0) * 100.0
            
            # Trọng số: 35% Factuality + 30% Source Credibility + 20% Consensus + 15% Noise Cleanliness
            cleanliness_score = max(0.0, 100.0 - noise_penalty)
            precision_score = round(
                0.35 * factuality +
                0.30 * source_trust_score +
                0.20 * consensus_confidence +
                0.15 * cleanliness_score,
                1
            )
            precision_score = min(99.9, max(20.0, precision_score))

            # Gán metadata chuẩn xác vào bài viết
            art["precision_score"] = precision_score
            art["factuality_score"] = factuality
            art["source_credibility_score"] = source_trust_score
            art["source_tier"] = source_tier
            art["cross_verification"] = {
                "status": status,
                "badge_label": badge_label,
                "confidence": round(consensus_confidence, 1),
                "corroborating_sources": corroborating_list[:5],
                "corroborating_count": corroborating_count,
            }
            art["verified_facts"] = facts_meta.get("verified_facts", [])
            art["noise_filter_applied"] = not noise_meta.get("is_clean", True)
            art["filter_flags"] = noise_meta.get("flags", [])

            # Dọn dẹp internal keys
            art.pop("_precision_facts", None)
            art.pop("_precision_noise", None)

            enriched_articles.append(art)

        return enriched_articles

    # ══════════════════════════════════════════════════════════════════════════
    # D. BAYESIAN SOURCE CREDIBILITY LEARNING (HỌC ĐỘ UY TÍN NGUỒN THEO BAYES)
    # ══════════════════════════════════════════════════════════════════════════

    def _load_credibility_db(self) -> Dict[str, Dict[str, Any]]:
        """Nạp CSDL độ uy tín của nguồn tin. Tự khởi tạo priors nếu chưa có."""
        if os.path.exists(self.credibility_file):
            try:
                with open(self.credibility_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "sources" in data:
                        return data["sources"]
            except Exception as e:
                print(f"[PrecisionEngine] ⚠️ Lỗi đọc {self.credibility_file}: {e}")

        # Khởi tạo mặc định từ priors
        initial_db = {}
        for src, meta in SOURCE_DEFAULT_PRIORS.items():
            alpha = meta["alpha"]
            beta = meta["beta"]
            trust_score = round((alpha / (alpha + beta)) * 100, 1)
            initial_db[src] = {
                "alpha": alpha,
                "beta": beta,
                "trust_score": trust_score,
                "tier": meta["tier"],
                "type": meta["type"],
                "articles_evaluated": 0,
                "fact_ratio_avg": 0.75,
                "last_updated": datetime.now(timezone.utc).isoformat()
            }
        return initial_db

    def save_credibility_db(self):
        """Lưu trữ CSDL độ uy tín nguồn tin xuống file JSON."""
        output = {
            "version": "2.0-precision",
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "total_sources_tracked": len(self.credibility_db),
            "sources": self.credibility_db
        }
        try:
            with open(self.credibility_file, "w", encoding="utf-8") as f:
                json.dump(output, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[PrecisionEngine] ⚠️ Lỗi ghi {self.credibility_file}: {e}")

    def get_source_credibility(self, source_name: str) -> Dict[str, Any]:
        """Lấy thông tin uy tín của một nguồn báo cụ thể."""
        if not source_name:
            return {"trust_score": 70.0, "tier": "B", "type": "unknown"}

        # Tìm match chính xác hoặc gần đúng
        if source_name in self.credibility_db:
            return self.credibility_db[source_name]

        for k, v in self.credibility_db.items():
            if k.lower() in source_name.lower() or source_name.lower() in k.lower():
                return v

        # Nếu là nguồn mới tinh, tạo Beta prior trung tính (alpha=10, beta=3)
        new_entry = {
            "alpha": 10.0,
            "beta": 3.0,
            "trust_score": 76.9,
            "tier": "B",
            "type": "general_rss",
            "articles_evaluated": 0,
            "fact_ratio_avg": 0.70,
            "last_updated": datetime.now(timezone.utc).isoformat()
        }
        self.credibility_db[source_name] = new_entry
        return new_entry

    def update_from_feedback_and_corpus(self, articles: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Cập nhật phân phối Bayes cho tất cả các nguồn tin dựa trên:
          1. Tỉ lệ sự thật vs giật tít trong các bài báo vừa cào
          2. Số lần được xác thực chéo
          3. Phản hồi thực tế từ heuristics_feedback.json
        """
        source_stats = defaultdict(lambda: {"facts": [], "noise": [], "cross": 0, "count": 0})

        for art in articles:
            src = art.get("source", "Unknown")
            fact_score = art.get("factuality_score", 70.0)
            noise_flag = art.get("noise_filter_applied", False)
            cross_cnt = art.get("cross_verification", {}).get("corroborating_count", 0)

            source_stats[src]["facts"].append(fact_score)
            source_stats[src]["noise"].append(1 if noise_flag else 0)
            source_stats[src]["cross"] += cross_cnt
            source_stats[src]["count"] += 1

        # Cập nhật Bayes
        updates_made = 0
        for src, stats in source_stats.items():
            entry = self.get_source_credibility(src)
            cnt = stats["count"]
            if cnt == 0:
                continue

            avg_fact = sum(stats["facts"]) / cnt
            noise_rate = sum(stats["noise"]) / cnt
            avg_cross = stats["cross"] / cnt

            # Thưởng alpha nếu mật độ sự thật cao và xác thực chéo tốt
            alpha_gain = (avg_fact / 100.0) * 1.5 * cnt + (0.5 * avg_cross)
            # Phạt beta nếu có giật tít hoặc rác quảng cáo
            beta_gain = noise_rate * 2.5 * cnt

            entry["alpha"] = round(entry.get("alpha", 10.0) + alpha_gain, 2)
            entry["beta"] = round(entry.get("beta", 2.0) + beta_gain, 2)
            entry["articles_evaluated"] = entry.get("articles_evaluated", 0) + cnt
            entry["fact_ratio_avg"] = round(avg_fact / 100.0, 3)

            # Tính lại trust score và tier
            a, b = entry["alpha"], entry["beta"]
            new_trust = round((a / (a + b)) * 100.0, 1)
            entry["trust_score"] = new_trust
            
            if new_trust >= 92.0:
                entry["tier"] = "A+"
            elif new_trust >= 84.0:
                entry["tier"] = "A"
            elif new_trust >= 75.0:
                entry["tier"] = "B+"
            elif new_trust >= 65.0:
                entry["tier"] = "B"
            else:
                entry["tier"] = "C"

            entry["last_updated"] = datetime.now(timezone.utc).isoformat()
            self.credibility_db[src] = entry
            updates_made += 1

        self.save_credibility_db()
        return {"updated_sources": updates_made, "total_sources": len(self.credibility_db)}

    # ══════════════════════════════════════════════════════════════════════════
    # E. TỔNG HỢP BÁO CÁO CHỈ SỐ CHUẨN XÁC (PRECISION ANALYTICS REPORT)
    # ══════════════════════════════════════════════════════════════════════════

    def generate_precision_report(self, articles: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Tạo báo cáo số liệu chuyên sâu về độ chuẩn xác để hiển thị lên Dashboard."""
        if not articles:
            return {}

        total = len(articles)
        avg_precision = sum(a.get("precision_score", 0) for a in articles) / total
        avg_factuality = sum(a.get("factuality_score", 0) for a in articles) / total
        verified_count = sum(1 for a in articles if a.get("cross_verification", {}).get("status") in ["cross_verified", "primary_source", "verified_authority"])
        noise_filtered_count = sum(1 for a in articles if a.get("noise_filter_applied", False))

        # Phân phối theo Tier
        tier_counts = Counter(a.get("source_tier", "B") for a in articles)

        # Top 10 nguồn tin uy tín nhất
        sorted_sources = sorted(
            [{"name": k, **v} for k, v in self.credibility_db.items()],
            key=lambda x: (x.get("trust_score", 0), x.get("articles_evaluated", 0)),
            reverse=True
        )[:12]

        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_articles_analyzed": total,
            "overall_precision_index": round(avg_precision, 1),
            "average_factuality_score": round(avg_factuality, 1),
            "cross_verified_percentage": round((verified_count / total) * 100, 1),
            "noise_filtered_percentage": round((noise_filtered_count / total) * 100, 1),
            "verified_articles_count": verified_count,
            "noise_filtered_count": noise_filtered_count,
            "tier_distribution": dict(tier_counts),
            "top_credible_sources": sorted_sources,
            "precision_engine_version": "2.5-quantum-precision",
        }

        try:
            with open(self.metrics_file, "w", encoding="utf-8") as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[PrecisionEngine] ⚠️ Lỗi ghi {self.metrics_file}: {e}")

        return report


# Helper Function cho toàn bộ Pipeline
def run_precision_extraction_pipeline(articles: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Hàm entry point duy nhất tích hợp trích lọc chuẩn xác, đối chiếu chéo và học máy thích ứng.
    """
    engine = PrecisionFilterEngine()
    print(f"\n[PrecisionEngine] 🛡️ Bắt đầu trích lọc chuẩn xác & đối chiếu chéo {len(articles)} bài viết...")
    start_t = time.time()
    
    # 1. Thực hiện lọc giật tít, trích xuất sự thật, đối chiếu chéo
    enriched = engine.verify_articles_corpus(articles)
    
    # 2. Cập nhật học thích ứng Bayes cho các nguồn tin
    engine.update_from_feedback_and_corpus(enriched)
    
    # 3. Xuất bản báo cáo chỉ số chuẩn xác
    metrics = engine.generate_precision_report(enriched)
    
    elapsed = time.time() - start_t
    print(f"[PrecisionEngine] ✅ Hoàn tất trong {elapsed:.2f}s! Độ chuẩn xác trung bình: {metrics.get('overall_precision_index')}% | Xác thực chéo: {metrics.get('cross_verified_percentage')}%")
    
    return enriched, metrics


if __name__ == "__main__":
    import sys
    print("=== TEST CHẠY THỬ HỆ THỐNG TRÍCH LỌC CHUẨN XÁC PRECISION FILTER ENGINE ===")
    demo_articles = [
        {
            "id": "test-1",
            "title": "NVIDIA ra mắt kiến trúc chip Blackwell B200 với 208 tỷ bóng bán dẫn đạt 20 Petaflops",
            "source": "Ars Technica",
            "content": "Tại hội nghị GTC, NVIDIA đã công bố GPU Blackwell B200 với 208 tỷ transistor, mang lại hiệu năng suy luận 20 Petaflops và tiết kiệm 25 lần năng lượng.",
            "region": "intl"
        },
        {
            "id": "test-2",
            "title": "CỰC SỐC!!! NVIDIA tung đòn hủy diệt thị trường chip AI khiến mọi đối thủ bật ngửa",
            "source": "PUBG News",
            "content": "Bí mật động trời đã lộ diện sự thật! Bạn sẽ không thể tin nổi NVIDIA vừa làm gì! Hãy mua ngay cổ phiếu hôm nay ưu đãi giảm giá!",
            "region": "vn"
        },
        {
            "id": "test-3",
            "title": "Cảnh báo lỗ hổng nghiêm trọng CVE-2026-3819 trên WordPress điểm CVSS 9.8",
            "source": "BleepingComputer",
            "content": "Các chuyên gia bảo mật vừa phát hiện lỗ hổng nghiêm trọng CVE-2026-3819 cho phép thực thi mã từ xa không cần xác thực.",
            "region": "intl"
        }
    ]
    
    enriched, report = run_precision_extraction_pipeline(demo_articles)
    print("\n--- KẾT QUẢ XỬ LÝ BÀI BÁO ---")
    for a in enriched:
        print(f"[{a['source']}] {a['title'][:55]}...")
        print(f"  -> Precision Score: {a['precision_score']}% | Factuality: {a['factuality_score']}% | Noise Penalty: {a['noise_filter_applied']}")
        print(f"  -> Badge: {a['cross_verification']['badge_label']}")
        if a['verified_facts']:
            print(f"  -> Factual Highlights: {a['verified_facts'][0]}")
        print()
    print("--- BÁO CÁO CHỈ SỐ ---")
    print(json.dumps(report, ensure_ascii=False, indent=2))
