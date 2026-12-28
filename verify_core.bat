@echo off
setlocal
chcp 65001 >nul

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv tidak ditemukan. Jalankan setup.bat dulu.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo.
echo ============================================================
echo  Verifikasi Core Logic
echo ============================================================
echo.

python -m unittest tests.test_core -v

echo.
echo ============================================================
pauseveru