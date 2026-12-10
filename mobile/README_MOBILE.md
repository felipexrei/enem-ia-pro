# ENEM IA PRO Beta 2.2 — Mobile 100% Python (Sem HTML)

O aplicativo mobile agora roda **100% em Python nativo (Kivy + SQLite + voz nativa)**, sem WebView nem HTML:

## Android (APK Python + Buildozer)
- **Arquivo principal:** `mobile/android/main.py` (importa `enem_core.py` e `db.py`).
- **Voz da IA no celular:** usa o motor nativo **`android.speech.tts.TextToSpeech`** via `pyjnius` (`Locale("pt", "BR")`) — funciona offline e com fala automática ao responder questões, corrigir redações ou perguntar ao Professor IA — com fallback em `plyer.tts`.
- **Compilar localmente no Linux/WSL:**
```bash
cp enem_core.py db.py mobile/android/
cp static/icon.png mobile/android/icon.png
cd mobile/android
buildozer -v android debug
```
O `.apk` é gerado automaticamente pelo GitHub Actions no artifact **`Mobile-Android-APK`**.

## iOS (Xcode via `kivy-ios`)
- No macOS com Xcode instalado, execute `mobile/ios/build_ios_kivy.sh` para gerar o projeto `.xcodeproj` usando o mesmo `main.py`, `enem_core.py` e `db.py` em Python nativo.
