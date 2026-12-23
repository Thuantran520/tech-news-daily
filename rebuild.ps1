# ==============================================================================
# rebuild.ps1 — KỊCH BẢN TỰ ĐỘNG HÓA REBUILD TRÊN POWERSHELL (GRADUATION EDITION)
# ==============================================================================

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Write-Host "===========================================================================" -ForegroundColor Cyan
Write-Host "🎓 BẮT ĐẦU QUY TRÌNH REBUILD TECH NEWS DAILY (100% CỤC BỘ / ZERO-API)" -ForegroundColor Cyan
Write-Host "===========================================================================" -ForegroundColor Cyan

# 1. Tìm Python
$pyCmd = $null
if (Get-Command python -ErrorAction SilentlyContinue) {
    $pyCmd = "python"
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $pyCmd = "py -3"
}

if (-not $pyCmd) {
    Write-Host "[X] Lỗi: Không tìm thấy Python trên máy. Vui lòng cài đặt Python 3.10+." -ForegroundColor Red
    exit 1
}

Write-Host "[*] Đang sử dụng Python: $pyCmd" -ForegroundColor Green

# 2. Xử lý venv Windows (tránh xung đột với WSL venv)
$runPy = $pyCmd
if (Test-Path "venv\Scripts\python.exe") {
    Write-Host "[*] Kích hoạt môi trường ảo: venv..." -ForegroundColor Gray
    & ".\venv\Scripts\Activate.ps1"
    $runPy = "python"
} elseif (Test-Path "venv_win\Scripts\python.exe") {
    Write-Host "[*] Kích hoạt môi trường ảo: venv_win..." -ForegroundColor Gray
    & ".\venv_win\Scripts\Activate.ps1"
    $runPy = "python"
} else {
    Write-Host "[*] Khởi tạo môi trường ảo độc lập Windows: venv_win..." -ForegroundColor Gray
    & $pyCmd -m venv venv_win
    if (Test-Path "venv_win\Scripts\Activate.ps1") {
        & ".\venv_win\Scripts\Activate.ps1"
        $runPy = "python"
    }
}

# 3. Cài đặt dependencies
if (Test-Path "requirements.ci.txt") {
    Write-Host "[*] Cài đặt dependencies từ requirements.ci.txt..." -ForegroundColor Gray
    & $runPy -m pip install -q -r requirements.ci.txt
}

# 4. Chạy Quantum NLP Pipeline
Write-Host "[*] Khởi chạy Quantum NLP Graph Engine (Deduplication + Summary + Knowledge Graph)..." -ForegroundColor Yellow
& $runPy backend\run_pipeline.py --mode=enrich-only

Write-Host "===========================================================================" -ForegroundColor Cyan
Write-Host "🎉 REBUILD HOÀN TẤT XUẤT SẮC! MỞ FILE index.html ĐỂ TRẢI NGHIỆM GIAO DIỆN." -ForegroundColor Green
Write-Host "===========================================================================" -ForegroundColor Cyan
