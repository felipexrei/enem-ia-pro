@echo off
cd /d "%~dp0.."
echo [ENEM IA PRO] Instalando dependencias e PyInstaller...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
echo [ENEM IA PRO] Gerando executavel Windows com icone oficial...
python -m PyInstaller --noconfirm --onefile --windowed --icon="static\icon.ico" --name "ENEM_IA_PRO" --add-data "static;static" app.py
echo.
echo Pronto! Seu executavel esta em: dist\ENEM_IA_PRO.exe
pause
