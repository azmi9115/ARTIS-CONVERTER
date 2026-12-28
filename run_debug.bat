@echo off
setlocal
chcp 65001 >nul

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv tidak ditemukan.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo.
echo ============================================================
echo  ARTISt Converter - DEBUG MODE
echo ============================================================
echo  Console tetap terbuka untuk melihat log & error
echo.
echo  Tutup window GUI atau tekan Ctrl+C untuk keluar
echo ============================================================
echo.

python src\artist\main.py

echo.
echo [INFO] Aplikasi ditutup dengan exit code: %errorlevel%
echo.
pausepython 