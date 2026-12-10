#!/bin/bash
cd "$(dirname "$0")"
if [ ! -f "app.py" ] && [ -f "../app.py" ]; then
  cd ..
fi
if [ -d "ENEM_IA_PRO.app" ]; then
  xattr -cr "ENEM_IA_PRO.app" 2>/dev/null || true
  open "ENEM_IA_PRO.app"
elif command -v python3 >/dev/null 2>&1; then
  python3 app.py
else
  echo "Python 3 nao encontrado. Instale em https://www.python.org/downloads/"
  read -p "Pressione Enter para sair..."
fi
