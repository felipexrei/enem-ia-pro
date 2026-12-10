# Versão Computador — Windows, macOS e Linux

Todos os scripts de geração para computador ficam nesta pasta `desktop/`:

- **Windows (`.exe`)**: dê dois cliques em `desktop/gerar_executavel.bat` para gerar `dist\ENEM_IA_PRO.exe` com o ícone oficial (`static/icon.ico`).
- **Linux / macOS**: execute `bash desktop/gerar_executavel_linux_mac.sh` para gerar o aplicativo em `dist/`.
- **GitHub Actions**: os jobs `build-windows-exe`, `build-linux` e `build-macos` em `.github/workflows/build_all.yml` compilam automaticamente os três sistemas na nuvem.
