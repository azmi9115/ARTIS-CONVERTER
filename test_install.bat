@echo off
setlocal
chcp 65001 >nul

echo.
echo ============================================================
echo  ARTISt Converter - Installation Test
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [FAIL] .venv tidak ditemukan.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo [1] Python version:
python --version
echo.

echo [2] Python executable location:
python -c "import sys; print(sys.executable)"
echo.

echo [3] PyQt5 version:
python -c "from PyQt5.QtCore import QT_VERSION_STR, PYQT_VERSION_STR; print(f'  Qt version  : {QT_VERSION_STR}'); print(f'  PyQt version: {PYQT_VERSION_STR}')"
echo.

echo [4] PyInstaller version:
python -c "import PyInstaller; print(f'  PyInstaller: {PyInstaller.__version__}')"
echo.

echo [5] Check Python bitness:
python -c "import struct; print(f'  Python bitness: {struct.calcsize(\"P\") * 8}-bit')"
echo.

echo [6] Test import PyQt5 widgets:
python -c "from PyQt5.QtWidgets import QApplication; print('  QApplication import: OK')"
echo.

echo [7] Check folder structure:
for %%D in (src resources config logs output docs tests) do (
    if exist "%%D" (
        echo   [OK]  %%D
    ) else (
        echo   [MISSING] %%D
    )
)
echo.

echo ============================================================
echo  Test selesai.
echo ============================================================
echo.
echo  Kalau ada [FAIL] atau [MISSING], jalankan setup.bat lagi.
echo.
pause