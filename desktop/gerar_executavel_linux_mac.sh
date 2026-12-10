#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt pyinstaller
python3 -m PyInstaller --noconfirm --onefile --windowed --icon="static/icon.png" --name "ENEM_IA_PRO" --add-data "static:static" app.py
echo "Concluido! Binario gerado em dist/ENEM_IA_PRO"
