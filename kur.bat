@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [*] Sanal ortam (.venv) olusturuluyor...
if not exist ".venv" (
    python -m venv .venv
)

echo [*] Bagimliliklar kuruluyor...
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo.
echo [OK] Kurulum tamamlandi. Calistirmak icin: calistir.bat
endlocal
