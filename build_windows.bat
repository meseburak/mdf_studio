@echo off
setlocal

REM ====== AYARLAR ======
set "PROJECT_DIR=%~dp0"
set "VENV_DIR=%PROJECT_DIR%\.venv"

echo Proje dizini: %PROJECT_DIR%

REM ====== PYTHON KONTROLÜ ======
where python >nul 2>nul
if errorlevel 1 (
  echo Python bulunamadi. Lutfen Python 3.11/3.12 kurun ve PATH'e ekleyin.
  echo https://www.python.org/downloads/windows/
  pause
  exit /b 1
)

REM ====== VENV ======
python -m venv "%VENV_DIR%"
if errorlevel 1 (
  echo Venv olusurken hata.
  pause
  exit /b 1
)

call "%VENV_DIR%\Scripts\activate.bat"

REM ====== GEREKLI PAKETLER ======
pip install --upgrade pip
pip install pyqt6 pandas openpyxl pyinstaller

REM ====== EXE URET ======
pyinstaller --noconsole --onefile --add-data "database;database" app.py
if errorlevel 1 (
  echo PyInstaller hata verdi.
  pause
  exit /b 1
)

echo.
echo Bitti. Olusan exe: %PROJECT_DIR%\dist\app.exe
echo Bu exe'yi diger Windows bilgisayarlara kopyalayip calistirabilirsiniz (Python gerekmez).
pause

