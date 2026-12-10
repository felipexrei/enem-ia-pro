@echo off
cd /d "%~dp0.."
echo Gerando ENEM_IA_PRO.exe (onedir)...
python -m pip install -r requirements.txt pyinstaller
python -m PyInstaller --noconfirm --onedir --windowed --icon="static/icon.ico" --version-file="desktop/version_info.txt" --name "ENEM_IA_PRO" --hidden-import=db --hidden-import=enem_core --add-data "static;static" app.py
echo Concluido! Pasta gerada em dist\ENEM_IA_PRO\
pause
