@echo off
chcp 65001 >nul
cd /d "%~dp0.."
if not exist "enem_app_native.py" cd /d "%~dp0"
if exist "desktop\Abrir ENEM IA PRO (Sem Janela CMD).vbs" (
  wscript.exe //nologo "desktop\Abrir ENEM IA PRO (Sem Janela CMD).vbs"
  exit /b 0
)
call "desktop\Abrir ENEM IA PRO (Sem Bloqueio).bat"
