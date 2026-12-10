@echo off
chcp 65001 >nul
title ENEM IA PRO Beta 2.2
cd /d "%~dp0"
if not exist "app.py" (
  if exist "..\app.py" cd /d "%~dp0.."
)

echo ==================================================
echo   ENEM IA PRO Beta 2.2 - Modo Seguro Windows
echo   (Compativel com Controle Inteligente de Apps)
echo ==================================================
echo.

where python >nul 2>nul
if %errorlevel%==0 (
  python app.py
  goto :eof
)

where py >nul 2>nul
if %errorlevel%==0 (
  py -3 app.py
  goto :eof
)

if exist "ENEM_IA_PRO\ENEM_IA_PRO.exe" (
  start "" "ENEM_IA_PRO\ENEM_IA_PRO.exe"
  goto :eof
)

if exist "ENEM_IA_PRO.exe" (
  start "" "ENEM_IA_PRO.exe"
  goto :eof
)

echo [AVISO] Python nao encontrado no sistema.
echo Instale o Python 3.11+ em https://www.python.org/downloads/ ou use o app web/mobile.
pause
