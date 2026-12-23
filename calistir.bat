@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv" (
    echo [!] Sanal ortam bulunamadi. Once kur.bat calistirilmali.
    exit /b 1
)

call ".venv\Scripts\activate.bat"

if "%~1"=="" (
    rem Varsayilan: sadece plan (dry-run) raporu uret
    python main.py plan
) else (
    python main.py %*
)

endlocal
