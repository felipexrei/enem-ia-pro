# Atualizações — Beta 2.2

- **App 100% Python nativo (Kivy)**: interface unificada para Windows, macOS, Linux, Android e iOS sem execução HTML no aplicativo (`enem_app_native.py` e `mobile/android/main.py`).
- **Banco SQLite visível (`enem_ia_pro.db`)**: tabelas `users`, `email_verifications` e `user_history` com senha criptografada (`PBKDF2-SHA256`) e painel na aba `Conta/Banco`.
- **Acesso rápido, cadastro e Termos de Uso**: login/cadastro por e-mail e senha, verificação de 6 dígitos (com suporte SMTP), atalhos Google/GitHub, validação de ano de nascimento (`Modo Rígido` +16) e leitura obrigatória dos Termos de Uso.
- **HUD animado e voz nativa**: cartões HUD escuros com transições, captura de erro em `enem_error.log` no Windows e TTS nativo (`android.speech.tts.TextToSpeech` / `plyer` / fala do SO).
- **CI/CD e empacotamento (`Beta 2.2`)**: workflow renomeado para `Beta 2.2`, spec do PyInstaller limpo para Kivy 2.3+, suporte a `ENEM_IA_PRO_Setup.exe`, `KIVY_GL_BACKEND=angle_sdl2` no runner Windows e `build-tools 33.0.2` no Android.
