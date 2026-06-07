@echo off
chcp 65001 >nul 2>&1
echo ====================================================
echo   ALAMOZIA RADIO STREAMER - Setup
echo ====================================================
echo.

echo [1/4] Checking Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python tidak ditemukan!
    echo Download dari: https://www.python.org/downloads/
    echo Centang "Add Python to PATH" saat install.
    echo.
    pause
    exit /b 1
) else (
    python --version
    echo [OK] Python ditemukan.
)
echo.

echo [2/4] Installing Python dependencies...
pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo [ERROR] Gagal install dependencies!
    echo Coba jalankan manual: pip install yt-dlp
    pause
    exit /b 1
)
echo [OK] Dependencies terinstall.
echo.

echo [3/4] Checking ffmpeg...
ffmpeg -version >nul 2>&1
if %errorlevel% neq 0 (
    echo [WARNING] ffmpeg tidak ditemukan!
    echo.
    echo Install dengan salah satu cara:
    echo   1. winget install ffmpeg
    echo   2. choco install ffmpeg
    echo   3. Download manual dari https://github.com/BtbN/FFmpeg-Builds/releases
    echo.
    echo Setelah install, restart terminal dan jalankan setup lagi.
    echo.
) else (
    echo [OK] ffmpeg ditemukan.
)
echo.

echo [4/4] Checking playlist...
findstr /v /r "^#" playlist.txt >nul 2>&1
if %errorlevel% neq 0 (
    echo [WARNING] playlist.txt kosong!
    echo Edit playlist.txt dan tambahkan URL YouTube.
    echo.
) else (
    echo [OK] playlist.txt memiliki isi.
)
echo.

echo ====================================================
echo   Setup selesai!
echo ====================================================
echo.
echo Cara menjalankan:
echo   python streamer.py
echo.
echo Baca INSTALL.txt untuk panduan lengkap.
echo.
pause
