@echo off
REM ==============================================================================
REM rebuild.bat — KỊCH BẢN TỰ ĐỘNG HÓA REBUILD TRÊN WINDOWS (GRADUATION EDITION)
REM Tương thích 100% khi chạy từ Windows CMD / PowerShell (kể cả khi có venv WSL)
REM ==============================================================================

chcp 65001 >nul
echo ===========================================================================
echo 🎓 BẮT ĐẦU QUY TRÌNH REBUILD TECH NEWS DAILY (100%% CỤC BỘ / ZERO-API)
echo ===========================================================================

REM 1. Tìm trình thông dịch Python trên Windows (python hoặc py)
set "PY_CMD="
where python >nul 2>&1
if %errorlevel% equ 0 (
    set "PY_CMD=python"
) else (
    where py >nul 2>&1
    if %errorlevel% equ 0 (
        set "PY_CMD=py -3"
    )
)

if "%PY_CMD%"=="" (
    echo [X] Lỗi: Không tìm thấy Python trên Windows.
    echo     Vui lòng cài đặt Python 3.10+ từ https://www.python.org hoặc Microsoft Store.
    pause
    exit /b 1
)

echo [*] Đang sử dụng Python Windows: %PY_CMD%

REM 2. Kiểm tra môi trường ảo venv Windows riêng biệt (tránh xung đột venv Linux/WSL)
if exist "venv\Scripts\python.exe" (
    echo [*] Kích hoạt môi trường ảo Windows: venv...
    call venv\Scripts\activate.bat
    set "RUN_PY=python"
) else if exist "venv_win\Scripts\python.exe" (
    echo [*] Kích hoạt môi trường ảo Windows: venv_win...
    call venv_win\Scripts\activate.bat
    set "RUN_PY=python"
) else (
    echo [*] Không tìm thấy venv Windows hợp lệ (hoặc venv hiện tại được tạo bởi WSL/Linux).
    echo [*] Đang khởi tạo môi trường ảo mới venv_win...
    %PY_CMD% -m venv venv_win
    if exist "venv_win\Scripts\python.exe" (
        call venv_win\Scripts\activate.bat
        set "RUN_PY=python"
    ) else (
        echo [!] Không tạo được venv_win, chạy trực tiếp bằng: %PY_CMD%
        set "RUN_PY=%PY_CMD%"
    )
)

REM 3. Cài đặt các thư viện mã nguồn mở cục bộ
if exist "requirements.ci.txt" (
    echo [*] Đang kiểm tra và cài đặt dependencies...
    %RUN_PY% -m pip install -q -r requirements.ci.txt 2>nul
)

REM 4. Khởi chạy Quantum NLP Rebuild Pipeline
echo [*] Khởi chạy Quantum NLP Graph Engine (Deduplication + Summary + Knowledge Graph)...
%RUN_PY% backend\run_pipeline.py --mode=enrich-only

echo ===========================================================================
echo [V] REBUILD HOÀN TẤT XUẤT SẮC! MỞ FILE index.html ĐỂ TRẢI NGHIỆM GIAO DIỆN.
echo ===========================================================================
pause
