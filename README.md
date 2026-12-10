# ENEM IA PRO Beta 2.2

Plataforma educacional multiplataforma (Windows, macOS, Linux, Android, iOS e PWA) para simulados ENEM (20 questões padrão), correção de redação pelas 5 competências do INEP, chat com Professor IA, análise de fotos/PDFs e voz neural automática PT-BR.

## Estrutura de Pastas
- `app.py` — Servidor HTTP local, rotas de API, verificação de e-mail/idade e inicialização em janela dedicada.
- `enem_core.py` — Motor de questões ENEM, corretor de redação INEP (C1–C5), detecção de desvios sem alucinação e TTS.
- `db.py` — Banco de dados SQLite local (`enem_ia_pro.db`) com tabelas `users`, `email_verifications` e `user_history`.
- `static/` — Interface responsiva (`index.html`), manifesto PWA (`manifest.json`), Service Worker (`sw.js`) e ícones oficiais.
- `desktop/` — Launchers seguros para Windows (`Iniciar ENEM IA PRO.bat`, `Desbloquear Windows.ps1`, `Instalar Atalho Windows.ps1`), macOS (`.command`) e Linux (`.desktop`).
- `mobile/` — Configurações Android (`android/`) e iOS Capacitor (`ios/`).
- `docs/` — Governança e conformidade LGPD (`LGPD_GOVERNANCA.md`).
- `tests/` — Suíte de testes automatizados (`test_suite.py`).
- `.github/workflows/build_all.yml` — Pipeline completo de testes e build automático para Windows, Linux, macOS, Android APK e iOS Xcode.

## Como Executar no Computador
- **Windows (recomendado contra bloqueio do Smart App Control):** extraia o `.zip` e abra `desktop/Iniciar ENEM IA PRO.bat`.
- **Linha de comando (Windows/macOS/Linux):**
```bash
pip install -r requirements.txt
python app.py
```

## Testes Automatizados
```bash
python -m py_compile db.py enem_core.py app.py tests/test_suite.py
python tests/test_suite.py
```

## Atualizações
Veja o resumo completo das mudanças em [ATUALIZACOES.md](ATUALIZACOES.md).
