#!/bin/bash
set -e
cd "$(dirname "$0")/.."
python3 -m pip install -r requirements.txt pyinstaller
if [ "$(uname)" = "Darwin" ]; then
  python3 -m PyInstaller --noconfirm --windowed --name "ENEM_IA_PRO" --hidden-import=db --hidden-import=enem_core --add-data "static:static" app.py
else
  python3 -m PyInstaller --noconfirm --onedir --name "ENEM_IA_PRO_Linux" --hidden-import=db --hidden-import=enem_core --add-data "static:static" app.py
fi
echo "Build concluido em dist/"
