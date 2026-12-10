import base64
import json
import random
import smtplib
import time
from datetime import datetime
import db
from email.message import EmailMessage
import os
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def ensure_dependencies():
    for pkg, mod in [("edge-tts", "edge_tts"), ("gTTS", "gtts"), ("pypdf", "pypdf")]:
        try:
            __import__(mod)
        except ImportError:
            print(f"[ENEM IA PRO] Instalando {pkg} automaticamente...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
            except Exception as e:
                print(f"[AVISO] Nao foi possivel instalar {pkg}: {e}")


if not getattr(sys, "frozen", False):
    ensure_dependencies()

from enem_core import (
    DEFAULT_QUESTIONS,
    analyze_essay,
    build_question_feedback,
    call_gemini,
    extract_pdf_text,
    improve_essay,
    parse_exam_question_text,
    search_wikipedia_pt,
    synthesize_tts_mp3,
)

BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
STATIC_HTML = os.path.join(BASE_DIR, "static", "index.html")
SECRETS_FILE = os.path.join(DATA_DIR, ".enem_secrets.json")
HISTORY_FILE = os.path.join(DATA_DIR, ".enem_data.json")
CONSENTS_FILE = os.path.join(DATA_DIR, ".enem_consents.json")
EMAIL_CODES: dict[str, tuple[str, float]] = {}
PORT = int(os.environ.get("PORT", "8080"))


def load_secrets() -> dict:
    secrets = {
        "gemini_key": os.environ.get("GEMINI_API_KEY", ""),
        "eleven_key": os.environ.get("ELEVENLABS_API_KEY", ""),
        "openai_key": os.environ.get("OPENAI_API_KEY", ""),
    }
    if os.path.exists(SECRETS_FILE):
        try:
            with open(SECRETS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            for k in ("gemini_key", "eleven_key", "openai_key", "smtp_host", "smtp_port", "smtp_user", "smtp_pass"):
                if saved.get(k):
                    secrets[k] = saved[k]
        except Exception:
            pass
    return secrets


def save_secrets(new_data: dict):
    current = load_secrets()
    for k in ("gemini_key", "eleven_key", "openai_key"):
        if k in new_data and isinstance(new_data[k], str):
            val = new_data[k].strip()
            if val != "__KEEP__":
                current[k] = val
    with open(SECRETS_FILE, "w", encoding="utf-8") as f:
        json.dump(current, f, ensure_ascii=False, indent=2)


def load_user_history(user_id: str) -> dict:
    uid = (user_id or "guest").strip().lower()
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                all_data = json.load(f)
            if uid in all_data:
                return all_data[uid]
        except Exception:
            pass
    return {"questions_history": {}, "essays_history": []}


def save_user_history(user_id: str, payload: dict):
    uid = (user_id or "guest").strip().lower()
    if uid == "guest":
        # Modo visitante não persiste em disco no servidor (apenas sessão local)
        return
    all_data = {}
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                all_data = json.load(f)
        except Exception:
            all_data = {}
    all_data[uid] = {
        "questions_history": payload.get("questions_history", {}),
        "essays_history": payload.get("essays_history", []),
    }
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)




def delete_user_history(user_id: str) -> bool:
    uid = (user_id or "").strip().lower()
    if not uid or uid == "guest" or not os.path.exists(HISTORY_FILE):
        return False
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            all_data = json.load(f)
        if uid in all_data:
            del all_data[uid]
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(all_data, f, ensure_ascii=False, indent=2)
            return True
    except Exception:
        pass
    return False


def record_consent_log(entry: dict):
    logs = []
    if os.path.exists(CONSENTS_FILE):
        try:
            with open(CONSENTS_FILE, "r", encoding="utf-8") as f:
                logs = json.load(f)
        except Exception:
            logs = []
    logs.append(entry)
    with open(CONSENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(logs[-500:], f, ensure_ascii=False, indent=2)


class EnemHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            if not os.path.exists(STATIC_HTML):
                self._send_json({"error": "static/index.html não encontrado"}, 404)
                return
            with open(STATIC_HTML, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if path in ("/manifest.json", "/icon.svg", "/icon.png", "/icon.ico", "/sw.js"):
            fname = path.lstrip("/")
            fpath = os.path.join(BASE_DIR, "static", fname)
            if os.path.exists(fpath):
                with open(fpath, "rb") as f:
                    data = f.read()
                if fname.endswith(".json"):
                    ctype = "application/manifest+json"
                elif fname.endswith(".svg"):
                    ctype = "image/svg+xml"
                elif fname.endswith(".ico"):
                    ctype = "image/x-icon"
                elif fname.endswith(".js"):
                    ctype = "application/javascript; charset=utf-8"
                else:
                    ctype = "image/png"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

        if path == "/api/questions":
            self._send_json({"questions": DEFAULT_QUESTIONS})
            return

        if path == "/api/config":
            sec = load_secrets()
            has_smtp = bool(
                (os.environ.get("SMTP_HOST") or sec.get("smtp_host"))
                and (os.environ.get("SMTP_USER") or sec.get("smtp_user"))
                and (os.environ.get("SMTP_PASS") or sec.get("smtp_pass"))
            )
            self._send_json({
                "has_gemini": bool(sec.get("gemini_key")),
                "has_elevenlabs": bool(sec.get("eleven_key")),
                "has_openai": bool(sec.get("openai_key")),
                "has_smtp": has_smtp,
                "smtp_host": sec.get("smtp_host", ""),
                "smtp_port": sec.get("smtp_port", "587"),
                "smtp_user": sec.get("smtp_user", ""),
            })
            return

        if path == "/api/db-status":
            sec = load_secrets()
            has_smtp = bool(
                (os.environ.get("SMTP_HOST") or sec.get("smtp_host"))
                and (os.environ.get("SMTP_USER") or sec.get("smtp_user"))
                and (os.environ.get("SMTP_PASS") or sec.get("smtp_pass"))
            )
            stats = db.get_db_stats()
            stats["has_smtp"] = has_smtp
            self._send_json(stats)
            return

        if path == "/api/history":
            qs = urllib.parse.parse_qs(parsed.query)
            uid = qs.get("user_id", ["guest"])[0]
            self._send_json(load_user_history(uid))
            return

        if path == "/api/export-data":
            qs = urllib.parse.parse_qs(parsed.query)
            uid = qs.get("user_id", ["guest"])[0]
            self._send_json({"user_id": uid, "exported_at": __import__("datetime").datetime.utcnow().isoformat() + "Z", "data": load_user_history(uid)})
            return

        if path in ("/privacidade", "/termos"):
            title = "Política de Privacidade — ENEM IA PRO" if path == "/privacidade" else "Termos de Uso — ENEM IA PRO"
            body_html = (
                "<h1>Política de Privacidade (LGPD)</h1>"
                "<p>Coletamos apenas nome, e-mail e histórico educacional para funcionamento da conta. "
                "Base legal: execução de serviço educacional (Art. 7º, V da LGPD). Menores de 18 anos devem contar com consentimento dos responsáveis (Art. 14).</p>"
                "<p>Encarregado (DPO): dpo@enemiapro.com.br · Prazo de resposta aos direitos do titular: até 15 dias.</p>"
                if path == "/privacidade"
                else "<h1>Termos de Uso</h1>"
                "<p>O ENEM IA PRO 2.0 é uma plataforma educacional gratuita. As notas de redação são estimativas geradas por IA e não substituem a banca oficial do INEP.</p>"
                "<p>O usuário pode suspender ou excluir sua conta e dados a qualquer momento dentro do aplicativo.</p>"
            )
            page = f"<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'><title>{title}</title><style>body{{font-family:sans-serif;background:#050814;color:#e2e8f0;max-width:760px;margin:40px auto;padding:24px;line-height:1.6}}h1{{color:#38bdf8}}</style></head><body>{body_html}</body></html>".encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)
            return

        self._send_json({"error": "Rota não encontrada"}, 404)

    def do_POST(self):
        try:
            data = self._read_json_body()
        except Exception:
            self._send_json({"error": "JSON inválido"}, 400)
            return

        secrets = load_secrets()

        if self.path == "/api/config":
            save_secrets(data)
            sec = load_secrets()
            has_smtp = bool(
                (os.environ.get("SMTP_HOST") or sec.get("smtp_host"))
                and (os.environ.get("SMTP_USER") or sec.get("smtp_user"))
                and (os.environ.get("SMTP_PASS") or sec.get("smtp_pass"))
            )
            self._send_json({
                "ok": True,
                "has_gemini": bool(sec.get("gemini_key")),
                "has_elevenlabs": bool(sec.get("eleven_key")),
                "has_openai": bool(sec.get("openai_key")),
                "has_smtp": has_smtp,
            })
            return

        if self.path == "/api/send-email-code":
            email = (data.get("email") or "").strip().lower()
            if "@" not in email or "." not in email:
                self._send_json({"error": "Informe um e-mail válido."}, 400)
                return
            code_str = str(random.randint(100000, 999999))
            sec = load_secrets()
            smtp_host = os.environ.get("SMTP_HOST") or sec.get("smtp_host", "")
            smtp_port = int(os.environ.get("SMTP_PORT") or sec.get("smtp_port") or 587)
            smtp_user = os.environ.get("SMTP_USER") or sec.get("smtp_user", "")
            smtp_pass = os.environ.get("SMTP_PASS") or sec.get("smtp_pass", "")

            if smtp_host and smtp_user and smtp_pass:
                try:
                    msg = EmailMessage()
                    msg["Subject"] = "Código de Verificação — ENEM IA PRO"
                    msg["From"] = smtp_user
                    msg["To"] = email
                    msg.set_content(
                        f"Seu código de verificação no ENEM IA PRO é: {code_str}\n"
                        f"Este código expira em 10 minutos."
                    )
                    with smtplib.SMTP(smtp_host, smtp_port, timeout=12) as server:
                        server.starttls()
                        server.login(smtp_user, smtp_pass)
                        server.send_message(msg)
                    db.save_email_code(email, code_str, ttl_seconds=600, delivery_mode="smtp")
                    self._send_json({"ok": True, "delivery": "smtp", "database": "enem_ia_pro.db"})
                    return
                except Exception as e:
                    print(f"[SMTP ERROR] {e}")

            db.save_email_code(email, code_str, ttl_seconds=600, delivery_mode="local_db_demo")
            self._send_json({
                "ok": True,
                "delivery": "local_db_demo",
                "demo_code": code_str,
                "database": "enem_ia_pro.db",
            })
            return

        if self.path == "/api/verify-email-code":
            email = (data.get("email") or "").strip().lower()
            user_code = (data.get("code") or "").strip()
            ok, err_msg = db.verify_email_code(email, user_code)
            if not ok:
                self._send_json({"verified": False, "error": err_msg}, 400)
                return
            self._send_json({"verified": True, "database": "enem_ia_pro.db"})
            return

        if self.path == "/api/verify-age":
            try:
                birth_year = int(data.get("birth_year"))
            except (TypeError, ValueError):
                self._send_json({"error": "Informe um ano de nascimento válido (ex.: 2005)."}, 400)
                return
            cur_year = datetime.now().year
            if birth_year < 1920 or birth_year > cur_year:
                self._send_json({"error": f"Ano de nascimento deve estar entre 1920 e {cur_year}."}, 400)
                return
            email = (data.get("email") or "").strip().lower()
            name = (data.get("name") or "").strip()
            res = db.upsert_user_age(birth_year, email=email, name=name, current_year=cur_year)
            self._send_json({"ok": True, **res, "database": "enem_ia_pro.db"})
            return

        if self.path == "/api/history":
            uid = data.get("user_id", "guest")
            save_user_history(uid, data)
            self._send_json({"ok": True})
            return

        if self.path == "/api/delete-account":
            uid = data.get("user_id", "")
            deleted = delete_user_history(uid)
            self._send_json({"ok": True, "deleted": deleted})
            return

        if self.path == "/api/consent":
            entry = {
                "timestamp": __import__("datetime").datetime.utcnow().isoformat() + "Z",
                "ip": self.client_address[0] if self.client_address else "unknown",
                "banner_version": data.get("banner_version", "2.0"),
                "categories": data.get("categories", {"essential": True, "preferences": False, "analytics": False}),
                "action": data.get("action", "custom"),
            }
            record_consent_log(entry)
            self._send_json({"ok": True, "recorded_at": entry["timestamp"]})
            return

        if self.path == "/api/check":
            q_id = data.get("question_id")
            selected = data.get("selected")
            tone = data.get("tone", "didatico")
            q = next((item for item in DEFAULT_QUESTIONS if item["id"] == q_id), None)
            if not q and isinstance(data.get("question"), dict):
                cand = data["question"]
                if cand.get("correct") in ("A", "B", "C", "D") and isinstance(cand.get("options"), dict):
                    q = cand
            if not q or selected not in ("A", "B", "C", "D"):
                self._send_json({"error": "Questão ou alternativa inválida"}, 400)
                return
            age_ok = bool(data.get("age_verified_16", False))
            email_ok = bool(data.get("email_verified", False))
            self._send_json(build_question_feedback(q, selected, tone, age_verified_16=age_ok, email_verified=email_ok))
            return

        if self.path == "/api/essay":
            text = data.get("text", "")
            theme = data.get("theme", "")
            tone = data.get("tone", "calmo")
            age_ok = bool(data.get("age_verified_16", False))
            email_ok = bool(data.get("email_verified", False))
            if len(text.strip()) < 20:
                self._send_json({"error": "Escreva pelo menos algumas frases antes de corrigir."}, 400)
                return
            self._send_json(analyze_essay(text, theme=theme, tone=tone, api_key=secrets.get("gemini_key", ""), age_verified_16=age_ok, email_verified=email_ok))
            return

        if self.path == "/api/improve-essay":
            text = data.get("text", "")
            theme = data.get("theme", "")
            if len(text.strip()) < 20:
                self._send_json({"error": "Texto muito curto para revisão."}, 400)
                return
            self._send_json(improve_essay(text, theme=theme, api_key=secrets.get("gemini_key", "")))
            return

        if self.path == "/api/parse-file":
            file_type = data.get("file_type", "text")
            file_b64 = data.get("file_base64", "")
            mime_type = data.get("mime_type", "image/jpeg")
            extracted = data.get("text", "")

            if file_type == "pdf" and file_b64:
                extracted = extract_pdf_text(base64.b64decode(file_b64))
            elif file_type == "image" and file_b64 and secrets.get("gemini_key"):
                ocr_prompt = "Transcreva fielmente o enunciado da questão e as alternativas (A, B, C, D, E) desta imagem, sem resolver ainda."
                ocr_text = call_gemini(ocr_prompt, secrets["gemini_key"], image_b64=file_b64, mime_type=mime_type)
                if ocr_text:
                    extracted = ocr_text

            parsed = parse_exam_question_text(extracted)
            self._send_json({"extracted_text": extracted, "parsed": parsed})
            return

        if self.path == "/api/analyze-file":
            file_type = data.get("file_type", "text")
            file_b64 = data.get("file_base64", "")
            mime_type = data.get("mime_type", "image/jpeg")
            subject = data.get("subject", "Geral")
            marked = data.get("marked", "Nenhuma")
            verified_text = data.get("text", "").strip()

            marked_info = (
                "O estudante não informou alternativa marcada."
                if marked == "Nenhuma"
                else f"O estudante marcou a alternativa {marked}."
            )
            prompt = (
                f"Você é um professor do ENEM. Matéria: {subject}. {marked_info}\n"
                f"Identifique: 1) Questão e assunto; 2) Alternativa correta; 3) Motivo do erro (se marcada incorretamente); "
                f"4) Explicação passo a passo.\n\nTexto conferido pelo estudante:\n{verified_text}"
            )
            ai_reply = call_gemini(
                prompt,
                secrets.get("gemini_key", ""),
                image_b64=(file_b64 if file_type == "image" and file_b64 else None),
                mime_type=mime_type,
            )
            if not ai_reply:
                parsed = parse_exam_question_text(verified_text)
                wiki = search_wikipedia_pt(parsed["stem"][:80]) if parsed["stem"] else None
                ai_reply = (
                    f"Questão identificada ({subject}): {parsed['stem'][:300]}\n"
                    f"Alternativa informada por você: {marked}.\n"
                    + (f"\nConceito relacionado ({wiki['title']}): {wiki['extract']}" if wiki else "\nConecte uma chave Gemini nas Configurações do servidor para resolução passo a passo automática de fotos e questões inéditas.")
                )
            self._send_json({"analysis": ai_reply})
            return

        if self.path == "/api/chat":
            prompt = data.get("prompt", "")
            mode = data.get("mode", "explicar")
            mode_prefix = {
                "explicar": "Explique o conceito de forma clara e didática, sem enrolação:",
                "passo_a_passo": "Resolva passo a passo explicando cada etapa:",
                "formulas": "Apresente as fórmulas envolvidas, o significado de cada variável e um exemplo numérico:",
                "exercicio": "Crie 1 exercício estilo ENEM (alternativas A, B, C, D) sobre o tema e aguarde ou apresente a resolução:",
                "plano": "Monte um plano de estudos objetivo por tópicos prioritários para o ENEM:",
            }.get(mode, "Responda como professor particular do ENEM:")

            tone = data.get("tone", "calmo")
            age_ok = bool(data.get("age_verified_16", False))
            email_ok = bool(data.get("email_verified", False))
            eff_tone = "rigido" if (tone == "rigido" and age_ok and email_ok) else "calmo"
            reply = call_gemini(f"{mode_prefix}\n\n{prompt}", secrets.get("gemini_key", ""), tone=eff_tone)
            source = "Professor IA (Gemini)"
            if not reply:
                wiki = search_wikipedia_pt(prompt)
                if wiki:
                    reply = f"Sobre {wiki['title']}:\n\n{wiki['extract']}"
                    source = f"Wikipédia ({wiki['title']})"
                else:
                    reply = "Envie um tema específico do ENEM (ex.: Funções do 2º grau, Leis de Newton, Crase, Era Vargas) para explicação imediata."
                    source = "Tutor Local"
            self._send_json({"reply": reply, "source": source})
            return

        if self.path == "/api/tts":
            text = data.get("text", "")
            gender = data.get("gender", "female")
            voice_name = data.get("voice_name", "")
            mp3, provider, latency_ms = synthesize_tts_mp3(
                text,
                gender=gender,
                voice_name=voice_name,
                eleven_key=secrets.get("eleven_key", ""),
                openai_key=secrets.get("openai_key", ""),
            )
            if not mp3:
                self._send_json({"error": "TTS indisponível", "provider": provider, "latency_ms": latency_ms}, 501)
                return
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Content-Length", str(len(mp3)))
            self.send_header("X-TTS-Provider", provider)
            self.send_header("X-TTS-Latency-Ms", str(latency_ms))
            self.send_header("Access-Control-Expose-Headers", "X-TTS-Provider, X-TTS-Latency-Ms")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(mp3)
            return

        self._send_json({"error": "Endpoint desconhecido"}, 404)


ThreadingHTTPServer.allow_reuse_address = True


def run_server():
    port = PORT
    server = None
    for candidate in range(PORT, PORT + 10):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), EnemHandler)
            port = candidate
            break
        except OSError:
            continue
    if server is None:
        raise RuntimeError("Nenhuma porta disponivel entre 8080 e 8089.")
    url = f"http://127.0.0.1:{port}"
    srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
    srv_thread.start()

    try:
        import webview
        webview.create_window(
            "ENEM IA PRO",
            url,
            width=1240,
            height=820,
            min_size=(380, 640),
            background_color="#0b1120",
        )
        webview.start()
        server.shutdown()
    except Exception:
        print(f"ENEM IA PRO rodando em {url}")
        opened_app = False
        try:
            import shutil
            if sys.platform.startswith("win"):
                candidates = [
                    os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
                    os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
                    os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
                    os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe"),
                ]
                for exe in candidates:
                    if exe and os.path.exists(exe):
                        subprocess.Popen([exe, f"--app={url}", "--window-size=1240,820"])
                        opened_app = True
                        break
            else:
                for cmd in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
                    exe = shutil.which(cmd)
                    if exe:
                        subprocess.Popen([exe, f"--app={url}", "--window-size=1240,820"])
                        opened_app = True
                        break
        except Exception:
            opened_app = False
        if not opened_app:
            webbrowser.open(url)
        try:
            srv_thread.join()
        except KeyboardInterrupt:
            server.shutdown()


db.init_db()

if __name__ == "__main__":
    run_server()
