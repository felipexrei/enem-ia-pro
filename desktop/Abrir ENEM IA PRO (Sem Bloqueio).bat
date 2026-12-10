@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if not exist "enem_app_native.py" cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "desktop\Desbloquear Windows.ps1" >nul 2>nul
where python >nul 2>nul
if %errorlevel%==0 (
  python -c "import kivy" >nul 2>nul
  if %errorlevel%==0 (
    start "" pythonw enem_app_native.py
    exit /b 0
  )
)
if exist "ENEM_IA_PRO\ENEM_IA_PRO.exe" (
  start "" "ENEM_IA_PRO\ENEM_IA_PRO.exe"
  exit /b 0
)
echo Execute: python -m pip install -r requirements.txt && python enem_app_native.py
pause
