@echo off
chcp 65001 >nul
title ENEM IA PRO Beta 2.2
cd /d "%~dp0"
if not exist "enem_app_native.py" (
  if exist "..\enem_app_native.py" cd /d "%~dp0.."
)

echo =========================================================
echo   ENEM IA PRO Beta 2.2 - App Python Nativo (Sem HTML)
echo =========================================================
echo.

where python >nul 2>nul
if %errorlevel%==0 (
  python -c "import kivy" >nul 2>nul
  if %errorlevel%==0 (
    python enem_app_native.py
    goto :eof
  )
)

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -c "import kivy" >nul 2>nul
  if %errorlevel%==0 (
    py -3 enem_app_native.py
    goto :eof
  )
)

if exist "ENEM_IA_PRO\ENEM_IA_PRO.exe" (
  start "" "ENEM_IA_PRO\ENEM_IA_PRO.exe"
  goto :eof
)

echo Instalando Kivy e iniciando ENEM IA PRO em Python nativo...
python -m pip install -r requirements.txt
python enem_app_native.py
pause
