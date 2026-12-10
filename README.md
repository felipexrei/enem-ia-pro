# ENEM IA PRO (Projeto Python Completo)

Projeto em Python para corrigir provas do ENEM (A, B, C, D), analisar fotos e PDFs, corrigir redações (vírgulas, pontuação, crase, ortografia e 5 competências), responder no chat com pesquisa livre e falar com voz feminina ou masculina sem travamentos.

## 1. Como rodar no Computador / Notebook
```bash
pip install -r requirements.txt
python app.py
```
O servidor abre automaticamente em `http://localhost:8080` com a interface responsiva para celular, computador e notebook.

## 2. Voz Neural em Python (sem travar)
Com `edge-tts` instalado (`pip install edge-tts`), o endpoint `/api/tts` gera áudio MP3 em português brasileiro com vozes neurais (`pt-BR-FranciscaNeural` feminina e `pt-BR-AntonioNeural` masculina).

## 3. Como publicar em Site e gerar APK para Celular
- **Site:** Suba esta pasta para serviços compatíveis com Python (Render, Railway, Fly.io ou VPS) usando `python app.py`.
- **APK Android:** Na pasta `mobile_apk/`, coloque a URL do seu site em `SITE_URL` dentro de `main.py` e compile no Linux/WSL ou Google Colab com:
```bash
pip install buildozer
cd mobile_apk
buildozer -v android debug
```
