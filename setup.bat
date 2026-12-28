@echo off
setlocal enabledelayedexpansion
chcp 65001 >nul

echo.
echo ============================================================
echo  ARTISt Converter - Setup v2
echo ============================================================
echo.

REM ============================================================
REM Check Python
REM ============================================================
where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python tidak ditemukan di PATH.
    echo Silakan install Python 3.8.10 dulu.
    pause
    exit /b 1
)

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYVER=%%i
echo [INFO] Python: %PYVER%
echo.

REM ============================================================
REM Create folder structure
REM ============================================================
echo [1/4] Creating folder structure...

set FOLDERS=^
src\artist\core ^
src\artist\ui\pages ^
src\artist\ui\widgets ^
src\artist\ui\style ^
src\artist\workers ^
src\artist\utils ^
resources\icons ^
resources\parameters ^
resources\theme ^
config ^
logs ^
output ^
docs ^
tests

for %%F in (%FOLDERS%) do (
    if not exist "%%F" mkdir "%%F" >nul 2>&1
)

set INIT_FILES=^
src\artist\__init__.py ^
src\artist\core\__init__.py ^
src\artist\ui\__init__.py ^
src\artist\ui\pages\__init__.py ^
src\artist\ui\widgets\__init__.py ^
src\artist\workers\__init__.py ^
src\artist\utils\__init__.py ^
tests\__init__.py

for %%F in (%INIT_FILES%) do (
    if not exist "%%F" type nul > "%%F"
)

for %%D in (config logs output) do (
    if not exist "%%D\.gitkeep" type nul > "%%D\.gitkeep"
)

echo   Done.
echo.

REM ============================================================
REM Create virtual environment
REM ============================================================
echo [2/4] Creating virtual environment...

if exist ".venv" (
    echo   .venv sudah ada, skip.
) else (
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Gagal buat .venv
        pause
        exit /b 1
    )
    echo   Created: .venv
)
echo.

REM ============================================================
REM Upgrade pip + set timeout
REM ============================================================
echo [3/4] Upgrading pip + configuring timeout...

call .venv\Scripts\activate.bat

python -m pip install --upgrade pip --quiet

REM Set global timeout & retry
pip config set global.timeout 120
pip config set global.retries 10

echo   Done.
echo.

REM ============================================================
REM Install PyQt5 (dengan multiple mirror fallback)
REM ============================================================
echo [4/4] Installing PyQt5 + PyInstaller...
echo.
echo   Catatan: PyQt5-Qt5 berukuran ~50 MB.
echo   Kalau koneksi lambat, proses bisa 5-15 menit.
echo.

REM Mirror list (dicoba berurutan)
set MIRRORS[1]=https://pypi.tuna.tsinghua.edu.cn/simple
set MIRRORS[2]=https://mirrors.aliyun.com/pypi/simple
set MIRRORS[3]=https://pypi.mirrors.ustc.edu.cn/simple
set MIRRORS[4]=https://pypi.org/simple

set INSTALLED=0

for /L %%i in (1,1,4) do (
    if !INSTALLED!==0 (
        echo.
        echo   --- Attempt %%i: !MIRRORS[%%i]! ---
        echo.

        call pip install ^
            PyQt5==5.15.4 ^
            PyQt5-Qt5==5.15.2 ^
            PyQt5-sip==12.11.0 ^
            pyinstaller==4.10 ^
            --index-url !MIRRORS[%%i]! ^
            --timeout 120 ^
            --retries 10 ^
            --no-cache-dir

        if !errorlevel!==0 (
            set INSTALLED=1
            echo.
            echo   [OK] Berhasil install dari mirror %%i
        ) else (
            echo.
            echo   [FAIL] Mirror %%i gagal, coba mirror berikutnya...
        )
    )
)

if !INSTALLED!==0 (
    echo.
    echo ============================================================
    echo  [ERROR] Semua mirror gagal.
    echo ============================================================
    echo.
    echo  Coba langkah manual berikut:
    echo.
    echo    1. Test koneksi internet: ping google.com
    echo    2. Coba buka di browser: https://pypi.org/simple/pyqt5/
    echo    3. Kalau masih gagal, download manual:
    echo       - PyQt5-5.15.4-cp36.cp37.cp38.cp39-none-win_amd64.whl
    echo       - PyQt5_Qt5-5.15.2-py3-none-win_amd64.whl
    echo       - PyQt5_sip-12.11.0-cp38-cp38-win_amd64.whl
    echo       dari https://pypi.org/project/PyQt5/#files
    echo.
    echo    4. Simpan semua .whl ke folder "wheels/"
    echo    5. Jalankan: pip install wheels\*.whl
    echo.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  SETUP SELESAI
echo ============================================================
echo.
echo  Verifikasi dengan: test_install.bat
echo  Jalankan dengan:   run.bat
echo.
pause