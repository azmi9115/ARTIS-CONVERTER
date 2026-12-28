@echo off
setlocal
chcp 65001 >nul

echo ============================================================
echo  ARTISt Converter - Build Portable Version
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment .venv tidak ditemukan.
    echo Jalankan setup.bat terlebih dahulu.
    pause
    exit /b 1
)

if not exist "resources\icons\owl.ico" (
    echo [WARNING] File resources\icons\owl.ico tidak ditemukan.
    echo Aplikasi akan menggunakan ikon default Windows.
    echo.
)

call .venv\Scripts\activate.bat

echo [1/2] Membersihkan build sebelumnya...
if exist "build" rmdir /s /q "build"
if exist "dist" rmdir /s /q "dist"

echo [2/2] Memulai proses build dengan PyInstaller...
echo (Proses ini memakan waktu 1-3 menit, mohon tunggu)
echo.

pyinstaller --noconfirm --clean --windowed ^
    --name "ARTISt_Converter" ^
    --icon "resources\icons\owl.ico" ^
    --add-data "resources;resources" ^
    --hidden-import "PyQt5.sip" ^
    --exclude-module "tkinter" ^
    --exclude-module "matplotlib" ^
    --exclude-module "numpy" ^
    --exclude-module "pandas" ^
    --exclude-module "scipy" ^
    --exclude-module "jupyter" ^
    --exclude-module "IPython" ^
    --exclude-module "sqlite3" ^
    src\artist\main.py

if errorlevel 1 (
    echo.
    echo [ERROR] Build gagal. Periksa pesan error di atas.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  BUILD BERHASIL!
echo ============================================================
echo.
echo Aplikasi portable Anda ada di folder:
echo   dist\ARTISt_Converter\
echo.
echo Cara pakai:
echo   1. Copy seluruh isi folder "ARTISt_Converter" ke Flash Disk.
echo   2. Klik dua kali "ARTISt_Converter.exe" di komputer target.
echo.
pause