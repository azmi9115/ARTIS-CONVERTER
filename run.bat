@echo off
setlocal
chcp 65001 >nul

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo [ERROR] Virtual environment tidak ditemukan.
    echo         Jalankan setup.bat terlebih dahulu.
    echo.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

if "%1"=="--debug" (
    echo [DEBUG MODE] Console tetap terbuka
    python src\artist\main.py
) else (
    start "" pythonw src\artist\main.py
)

endlocal