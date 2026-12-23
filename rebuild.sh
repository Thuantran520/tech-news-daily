#!/usr/bin/env bash
# ==============================================================================
# rebuild.sh — KỊCH BẢN TỰ ĐỘNG HÓA REBUILD TOÀN TRÌNH (GRADUATION EDITION)
# Dự án: Tech News Daily — Nền tảng Tổng hợp Báo chí Công nghệ Quantum NLP
# ==============================================================================

set -e

echo "==========================================================================="
echo "🎓 BẮT ĐẦU QUY TRÌNH REBUILD HỆ THỐNG TECH NEWS DAILY (100% CỤC BỘ / ZERO-API)"
echo "==========================================================================="

# 1. Kiểm tra Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Lỗi: Không tìm thấy python3 trên máy. Vui lòng cài đặt Python 3.10+."
    exit 1
fi

echo "✅ Đang sử dụng Python: $(python3 --version)"

# 2. Tạo / Kích hoạt môi trường ảo
if [ ! -d "venv" ]; then
    echo "📦 Khởi tạo môi trường ảo độc lập (venv)..."
    python3 -m venv venv
fi

echo "🔌 Kích hoạt môi trường ảo..."
source venv/bin/activate 2>/dev/null || source venv/Scripts/activate 2>/dev/null || true

# 3. Cài đặt các thư viện mã nguồn mở cục bộ
if [ -f "requirements.ci.txt" ]; then
    echo "📚 Cài đặt thư viện dependencies..."
    pip install -q -r requirements.ci.txt || true
fi

# 4. Kích hoạt Quantum NLP Rebuild Pipeline
echo "⚛️ Khởi chạy Quantum NLP Graph Engine (Deduplication + Summary + Knowledge Graph)..."
python3 backend/run_pipeline.py --mode=enrich-only

echo "==========================================================================="
echo "🎉 REBUILD HOÀN TẤT XUẤT SẮC! BẠN CÓ THỂ MỞ INDEX.HTML ĐỂ TRẢI NGHIỆM."
echo "==========================================================================="
