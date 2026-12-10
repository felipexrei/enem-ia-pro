# Versão Mobile — Android (.APK) e iOS (iPhone / iPad)

Todos os arquivos voltados para celular ficam centralizados nesta pasta `mobile/`:

## 1. Android (`mobile/android/`)
- **Via GitHub Actions (Automático)**: o workflow `.github/workflows/build_all.yml` compila o **APK** usando Capacitor + Gradle e disponibiliza `ENEM_IA_PRO-Android-APK` nos Artifacts.
- **Via Buildozer**: os arquivos `mobile/android/buildozer.spec` e `mobile/android/main.py` também estão prontos para empacotamento nativo Python/Kivy.

## 2. iOS (`mobile/ios/`)
- **Via GitHub Actions / Mac (Xcode + Capacitor)**:
  1. `npx cap add ios` usando a pasta `static/` e a configuração em `mobile/ios/capacitor.config.json`.
  2. Copie o ícone `static/icon.png` para o `AppIcon` no Xcode e inclua as permissões de `mobile/ios/Info.plist.snippet`.
  3. O workflow `build-ios` em `.github/workflows/build_all.yml` gera o projeto iOS (`ENEM_IA_PRO-iOS-Project`) em `macos-latest` pronto para assinar e exportar o `.ipa` no Xcode.
- **Instalação imediata no iPhone (PWA)**: abra o servidor no Safari do iPhone e toque em **Compartilhar -> Adicionar à Tela de Início** para usar com o ícone oficial do ENEM IA PRO.
