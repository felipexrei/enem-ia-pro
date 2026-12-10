import json
import os
import random
import subprocess
import sys
import threading
import webbrowser

_CUR_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_CANDIDATE = os.path.abspath(os.path.join(_CUR_DIR, "..", ".."))
for _p in (_CUR_DIR, _ROOT_CANDIDATE):
    if _p not in sys.path and os.path.exists(os.path.join(_p, "enem_core.py")):
        sys.path.insert(0, _p)

import db
import enem_core

from kivy.animation import Animation
from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import platform

if platform == "win":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

if platform not in ("android", "ios"):
    Window.size = (1000, 740)
    _icon_png = os.path.join(getattr(db, "RESOURCE_DIR", db.BASE_DIR), "static", "icon.png")
    if os.path.exists(_icon_png):
        try:
            Window.set_icon(_icon_png)
        except Exception:
            pass
Window.clearcolor = (0.031, 0.047, 0.094, 1)

SECRETS_FILE = os.path.join(db.BASE_DIR, ".enem_secrets.json")

TERMS_TEXT = (
    "TERMOS DE USO E POLÍTICA DE PRIVACIDADE (LGPD) — ENEM IA PRO Beta 2.2\n\n"
    "1. Finalidade Educacional: O ENEM IA PRO é uma ferramenta de apoio aos estudos. "
    "As notas de redação (0–1000) e correções são estimativas educacionais e não substituem a banca oficial do INEP.\n\n"
    "2. Faixa Etária e Modos: Menores de 16 anos utilizam exclusivamente o Modo Calmo. "
    "O Modo Rígido exige 16 anos ou mais (confirmado pelo ano de nascimento) e e-mail verificado.\n\n"
    "3. Privacidade e Banco Local (LGPD): Seus dados de cadastro (nome, e-mail, ano de nascimento e senha criptografada) "
    "ficam armazenados localmente no banco SQLite enem_ia_pro.db no seu dispositivo.\n\n"
    "4. Responsabilidade: Ao criar sua conta ou entrar via acesso rápido (Google/GitHub), "
    "você concorda em utilizar a plataforma de forma ética e respeitosa."
)


def load_local_secrets() -> dict:
    if os.path.exists(SECRETS_FILE):
        try:
            with open(SECRETS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_local_secrets(updates: dict) -> None:
    cur = load_local_secrets()
    for k, v in updates.items():
        if isinstance(v, str) and v != "__KEEP__":
            cur[k] = v.strip()
    with open(SECRETS_FILE, "w", encoding="utf-8") as f:
        json.dump(cur, f, ensure_ascii=False, indent=2)


class HUDCard(BoxLayout):
    """Card HUD escuro com cantos arredondados e borda luminosa."""

    def __init__(self, bg_rgba=(0.06, 0.09, 0.17, 0.96), border_rgba=(0.13, 0.82, 0.93, 0.35), **kwargs):
        super().__init__(**kwargs)
        self._bg_rgba = bg_rgba
        self._border_rgba = border_rgba
        with self.canvas.before:
            self._bg_color = Color(*self._bg_rgba)
            self._bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(14)])
            self._bd_color = Color(*self._border_rgba)
            self._bd_line = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(14)), width=1.2)
        self.bind(pos=self._update_canvas, size=self._update_canvas)

    def _update_canvas(self, *_):
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._bd_line.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(14))


class NativeVoiceEngine:
    """Motor de voz nativo para Windows, macOS, Linux, Android (TextToSpeech) e iOS."""

    def __init__(self):
        self._android_tts = None
        self._android_ready = False
        self._TextToSpeech = None
        self._init_android_tts()

    def _init_android_tts(self):
        if platform != "android":
            return
        try:
            from jnius import PythonJavaClass, autoclass, java_method

            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            TextToSpeech = autoclass("android.speech.tts.TextToSpeech")
            Locale = autoclass("java.util.Locale")
            activity = PythonActivity.mActivity
            engine_ref = self

            class OnInitListener(PythonJavaClass):
                __javainterfaces__ = ["android/speech/tts/TextToSpeech$OnInitListener"]

                @java_method("(I)V")
                def onInit(self, status):
                    if status == TextToSpeech.SUCCESS:
                        try:
                            engine_ref._android_tts.setLanguage(Locale("pt", "BR"))
                            engine_ref._android_ready = True
                        except Exception:
                            engine_ref._android_ready = False

            self._listener = OnInitListener()
            self._android_tts = TextToSpeech(activity, self._listener)
            self._TextToSpeech = TextToSpeech
        except Exception as e:
            print(f"[TTS Android Init] {e}")

    def stop(self):
        if self._android_tts is not None:
            try:
                self._android_tts.stop()
            except Exception:
                pass

    def speak(self, text: str):
        clean = enem_core.normalize_text_for_speech(text or "")
        if not clean:
            return

        if platform == "android" and self._android_tts is not None and self._android_ready:
            try:
                self._android_tts.speak(
                    clean,
                    self._TextToSpeech.QUEUE_FLUSH,
                    None,
                    "enem_ia_pro_utterance",
                )
                return
            except Exception as e:
                print(f"[TTS Android Error] {e}")

        try:
            from plyer import tts as plyer_tts

            threading.Thread(target=lambda: plyer_tts.speak(clean), daemon=True).start()
            return
        except Exception:
            pass

        def _desktop_tts():
            try:
                if sys.platform.startswith("win"):
                    safe = clean.replace("'", " ").replace('"', " ")
                    subprocess.Popen(
                        [
                            "powershell",
                            "-NoProfile",
                            "-WindowStyle",
                            "Hidden",
                            "-Command",
                            f"Add-Type -AssemblyName System.Speech; "
                            f"(New-Object System.Speech.Synthesis.SpeechSynthesizer).Speak('{safe}')",
                        ]
                    )
                elif sys.platform == "darwin":
                    subprocess.Popen(["say", "-v", "Luciana", clean])
                else:
                    subprocess.Popen(["espeak", "-v", "pt-br", clean])
            except Exception:
                pass

        threading.Thread(target=_desktop_tts, daemon=True).start()


def make_btn(text, bg=(0.12, 0.16, 0.25, 1), height=44, bold=True, on_press=None):
    b = Button(
        text=text,
        size_hint_y=None,
        height=dp(height),
        background_normal="",
        background_color=bg,
        color=(1, 1, 1, 1),
        bold=bold,
        font_size="14sp",
    )

    def _animate_click(inst):
        orig = list(bg)
        flash = [min(1.0, orig[0] + 0.18), min(1.0, orig[1] + 0.18), min(1.0, orig[2] + 0.18), 1]
        anim = Animation(background_color=flash, duration=0.07) + Animation(background_color=orig, duration=0.14)
        anim.start(inst)

    b.bind(on_press=_animate_click)
    if on_press:
        b.bind(on_press=on_press)
    return b


def make_label(text, color=(0.92, 0.95, 1, 1), font_size="14sp", bold=False, height=None, halign="left"):
    lbl = Label(
        text=text,
        color=color,
        font_size=font_size,
        bold=bold,
        halign=halign,
        valign="top",
        size_hint_y=None,
    )
    lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (max(dp(40), w - dp(8)), None)))
    if height is None:
        lbl.bind(texture_size=lambda inst, ts: setattr(inst, "height", max(dp(24), ts[1] + dp(8))))
    else:
        lbl.height = dp(height)
    return lbl


def animate_fade_in(widget, duration=0.28):
    widget.opacity = 0
    Animation(opacity=1, duration=duration, t="out_quad").start(widget)


class EnemNativeApp(App):
    title = "ENEM IA PRO Beta 2.2"

    def build(self):
        icon_path = os.path.join(getattr(db, "RESOURCE_DIR", db.BASE_DIR), "static", "icon.png")
        if os.path.exists(icon_path):
            self.icon = icon_path

        db.init_db()
        self.voice = NativeVoiceEngine()
        self.auto_speak = True
        self.tone = "calmo"
        self.age_verified_16 = False
        self.email_verified = False
        self.user_name = "Visitante"
        self.user_email = ""
        self.gemini_key = load_local_secrets().get("gemini_key", "")
        self.q_index = 0
        self.questions = enem_core.DEFAULT_QUESTIONS
        self.active_tab = "questoes"
        self.auth_mode = "login"
        self.terms_accepted = False

        self.root_box = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        self.render_auth_screen()
        return self.root_box

    def show_msg(self, title: str, message: str):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(make_label(message))
        pop = Popup(title=title, content=box, size_hint=(0.88, 0.48))
        box.add_widget(make_btn("OK", bg=(0.88, 0.22, 0.35, 1), on_press=lambda *_: pop.dismiss()))
        pop.open()

    def show_terms_popup(self, on_accept=None):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        sc = ScrollView(size_hint=(1, 1))
        sc.add_widget(make_label(TERMS_TEXT, font_size="13sp"))
        box.add_widget(sc)
        row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(44), spacing=dp(8))
        pop = Popup(title="Termos de Uso — ENEM IA PRO", content=box, size_hint=(0.92, 0.72))

        def accept_now(*_):
            self.terms_accepted = True
            if hasattr(self, "terms_chk") and self.terms_chk is not None:
                self.terms_chk.active = True
            pop.dismiss()
            if on_accept:
                on_accept()

        row.add_widget(make_btn("Fechar", bg=(0.2, 0.25, 0.35, 1), on_press=lambda *_: pop.dismiss()))
        row.add_widget(make_btn("Li e Aceito os Termos", bg=(0.08, 0.6, 0.45, 1), on_press=accept_now))
        box.add_widget(row)
        pop.open()

    def speak_if_auto(self, text: str):
        if self.auto_speak and text:
            self.voice.speak(text)

    # ==========================================================
    # TELA INICIAL HUD ANIMADA: LOGIN / CADASTRO / GOOGLE / GITHUB
    # ==========================================================
    def render_auth_screen(self):
        self.root_box.clear_widgets()
        scroll = ScrollView(size_hint=(1, 1))
        outer = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12), padding=(0, dp(6)))
        outer.bind(minimum_height=outer.setter("height"))

        # HUD Banner Superior com pulso animado
        hero = HUDCard(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(14),
            spacing=dp(6),
            bg_rgba=(0.06, 0.1, 0.2, 0.96),
            border_rgba=(0.95, 0.25, 0.42, 0.55),
        )
        hero.bind(minimum_height=hero.setter("height"))

        badge = make_label(
            "● SISTEMA ONLINE  |  BETA 2.2  |  100% PYTHON NATIVO",
            color=(0.25, 0.92, 0.85, 1),
            font_size="11sp",
            bold=True,
        )
        pulse = Animation(opacity=0.45, duration=0.9) + Animation(opacity=1.0, duration=0.9)
        pulse.repeat = True
        pulse.start(badge)

        hero.add_widget(badge)
        hero.add_widget(make_label("ENEM IA PRO", color=(1, 1, 1, 1), font_size="24sp", bold=True))
        hero.add_widget(
            make_label(
                "Simulado ENEM (20 questões), Corretor INEP C1–C5, Professor IA e Voz Nativa.",
                color=(0.76, 0.84, 0.94, 1),
                font_size="13sp",
            )
        )
        outer.add_widget(hero)
        animate_fade_in(hero, 0.22)

        # Card de Acesso Rápido (Google / GitHub)
        quick_card = HUDCard(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(12),
            spacing=dp(8),
            bg_rgba=(0.05, 0.08, 0.16, 0.95),
            border_rgba=(0.22, 0.74, 0.97, 0.4),
        )
        quick_card.bind(minimum_height=quick_card.setter("height"))
        quick_card.add_widget(make_label("Acesso Rápido com Conta Externa", color=(0.45, 0.85, 0.98, 1), bold=True, font_size="13sp"))
        quick_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(44), spacing=dp(8))
        quick_row.add_widget(make_btn("Entrar com Google", bg=(0.82, 0.25, 0.22, 1), on_press=lambda *_: self._open_social_popup("google")))
        quick_row.add_widget(make_btn("Entrar com GitHub", bg=(0.18, 0.22, 0.28, 1), on_press=lambda *_: self._open_social_popup("github")))
        quick_card.add_widget(quick_row)
        outer.add_widget(quick_card)
        animate_fade_in(quick_card, 0.30)

        # Card Principal de Login / Cadastro
        auth_card = HUDCard(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(14),
            spacing=dp(9),
            bg_rgba=(0.06, 0.09, 0.18, 0.96),
            border_rgba=(0.55, 0.45, 0.95, 0.4),
        )
        auth_card.bind(minimum_height=auth_card.setter("height"))

        switch_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(44), spacing=dp(8))
        switch_row.add_widget(
            make_btn(
                "Entrar (Login)",
                bg=(0.88, 0.22, 0.35, 1) if self.auth_mode == "login" else (0.12, 0.16, 0.25, 1),
                on_press=lambda *_: self._set_auth_mode("login"),
            )
        )
        switch_row.add_widget(
            make_btn(
                "Criar Conta (Cadastrar)",
                bg=(0.88, 0.22, 0.35, 1) if self.auth_mode == "register" else (0.12, 0.16, 0.25, 1),
                on_press=lambda *_: self._set_auth_mode("register"),
            )
        )
        auth_card.add_widget(switch_row)

        if self.auth_mode == "login":
            self.login_email = TextInput(hint_text="Seu E-mail cadastrado", multiline=False, size_hint_y=None, height=dp(44))
            self.login_pass = TextInput(hint_text="Sua Senha", password=True, multiline=False, size_hint_y=None, height=dp(44))
            auth_card.add_widget(self.login_email)
            auth_card.add_widget(self.login_pass)
            auth_card.add_widget(make_btn("Entrar na Conta", bg=(0.08, 0.58, 0.45, 1), height=46, on_press=self._do_login))
        else:
            self.reg_name = TextInput(hint_text="Nome Completo", multiline=False, size_hint_y=None, height=dp(42))
            self.reg_email = TextInput(hint_text="Seu E-mail (ex: voce@gmail.com)", multiline=False, size_hint_y=None, height=dp(42))
            self.reg_pass = TextInput(hint_text="Crie uma Senha (mín. 4 caracteres)", password=True, multiline=False, size_hint_y=None, height=dp(42))
            self.reg_birth = TextInput(hint_text="Ano de Nascimento (ex: 2005)", input_filter="int", multiline=False, size_hint_y=None, height=dp(42))
            self.reg_code = TextInput(hint_text="Código de 6 dígitos recebido no e-mail", multiline=False, size_hint_y=None, height=dp(42))

            auth_card.add_widget(self.reg_name)
            auth_card.add_widget(self.reg_email)
            auth_card.add_widget(self.reg_pass)
            auth_card.add_widget(self.reg_birth)
            auth_card.add_widget(make_btn("1. Enviar Código de Verificação (6 dígitos)", bg=(0.22, 0.38, 0.72, 1), on_press=self._do_send_reg_code))
            auth_card.add_widget(self.reg_code)

            # Termos de Uso obrigatórios no cadastro
            terms_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(42), spacing=dp(8))
            self.terms_chk = CheckBox(active=self.terms_accepted, size_hint=(None, None), size=(dp(32), dp(42)))
            self.terms_chk.bind(active=lambda _, v: setattr(self, "terms_accepted", bool(v)))
            terms_row.add_widget(self.terms_chk)
            terms_row.add_widget(make_label("Aceito os Termos de Uso e LGPD", font_size="12sp", height=40))
            btn_read_terms = make_btn("Ler Termos", bg=(0.18, 0.26, 0.42, 1), height=36, on_press=lambda *_: self.show_terms_popup())
            btn_read_terms.size_hint_x = 0.42
            terms_row.add_widget(btn_read_terms)
            auth_card.add_widget(terms_row)

            auth_card.add_widget(make_btn("2. Aceitar Termos e Criar Conta", bg=(0.88, 0.22, 0.35, 1), height=48, on_press=self._do_register))

        auth_card.add_widget(
            make_btn(
                "Entrar como Visitante (Modo Calmo)",
                bg=(0.15, 0.2, 0.3, 1),
                height=40,
                on_press=lambda *_: self._enter_guest(),
            )
        )
        outer.add_widget(auth_card)
        animate_fade_in(auth_card, 0.38)

        stats = db.get_db_stats()
        outer.add_widget(
            make_label(
                f"Banco SQLite: {stats['database_path']} | Contas: {stats['users_count']} | Verificados: {stats['verified_emails_count']}",
                color=(0.55, 0.85, 0.72, 1),
                font_size="11sp",
            )
        )

        scroll.add_widget(outer)
        self.root_box.add_widget(scroll)

    def _open_social_popup(self, provider: str):
        label_prov = "Google" if provider == "google" else "GitHub"
        login_url = "https://accounts.google.com" if provider == "google" else "https://github.com/login"

        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        box.add_widget(
            make_label(
                f"Acesso Rápido via {label_prov}: confirme seus dados abaixo para salvar no banco SQLite e entrar.",
                font_size="12sp",
            )
        )
        box.add_widget(
            make_btn(
                f"Abrir login oficial do {label_prov} no navegador",
                bg=(0.2, 0.32, 0.55, 1),
                height=38,
                on_press=lambda *_: webbrowser.open(login_url),
            )
        )
        in_sname = TextInput(hint_text=f"Seu Nome ({label_prov})", multiline=False, size_hint_y=None, height=dp(40))
        in_semail = TextInput(hint_text=f"Seu E-mail {label_prov}", multiline=False, size_hint_y=None, height=dp(40))
        in_sbirth = TextInput(hint_text="Ano de Nascimento (ex: 2005)", input_filter="int", multiline=False, size_hint_y=None, height=dp(40))
        chk = CheckBox(active=True, size_hint=(None, None), size=(dp(30), dp(36)))
        t_row = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(36), spacing=dp(6))
        t_row.add_widget(chk)
        t_row.add_widget(make_label("Aceito os Termos de Uso e LGPD", font_size="12sp", height=36))

        box.add_widget(in_sname)
        box.add_widget(in_semail)
        box.add_widget(in_sbirth)
        box.add_widget(t_row)

        pop = Popup(title=f"Entrar com {label_prov}", content=box, size_hint=(0.9, 0.72))

        def confirm_social(*_):
            if not chk.active:
                self.show_msg("Termos de Uso", "Aceite os Termos de Uso para continuar.")
                return
            by_val = None
            if in_sbirth.text.strip():
                try:
                    by_val = int(in_sbirth.text.strip())
                except Exception:
                    self.show_msg("Ano Inválido", "Digite um ano de nascimento válido (ex: 2005).")
                    return
            ok, res = db.social_login_user(
                provider=provider,
                name=in_sname.text.strip(),
                email=in_semail.text.strip(),
                birth_year=by_val,
                terms_accepted=True,
            )
            if not ok:
                self.show_msg("Acesso Rápido", str(res))
                return
            pop.dismiss()
            self.user_name = res["name"]
            self.user_email = res["email"]
            self.age_verified_16 = bool(res["age_verified_16"])
            self.email_verified = True
            self.tone = "calmo"
            self.render_main_app()

        box.add_widget(make_btn(f"Confirmar e Entrar com {label_prov}", bg=(0.08, 0.58, 0.45, 1), height=44, on_press=confirm_social))
        pop.open()

    def _set_auth_mode(self, mode: str):
        self.auth_mode = mode
        self.render_auth_screen()

    def _enter_guest(self):
        self.user_name = "Visitante"
        self.user_email = ""
        self.age_verified_16 = False
        self.email_verified = False
        self.tone = "calmo"
        self.render_main_app()

    def _do_login(self, *_):
        ok, res = db.authenticate_user(self.login_email.text, self.login_pass.text)
        if not ok:
            self.show_msg("Falha no Login", str(res))
            return
        self.user_name = res["name"]
        self.user_email = res["email"]
        self.age_verified_16 = bool(res["age_verified_16"])
        self.email_verified = bool(res["email_verified"])
        self.tone = "calmo"
        self.render_main_app()

    def _do_send_reg_code(self, *_):
        em = self.reg_email.text.strip().lower()
        if "@" not in em or "." not in em:
            self.show_msg("E-mail inválido", "Informe um e-mail válido antes de enviar o código.")
            return
        code = str(random.randint(100000, 999999))
        sec = load_local_secrets()
        smtp_host = os.environ.get("SMTP_HOST") or sec.get("smtp_host", "")
        smtp_port = int(os.environ.get("SMTP_PORT") or sec.get("smtp_port") or 587)
        smtp_user = os.environ.get("SMTP_USER") or sec.get("smtp_user", "")
        smtp_pass = os.environ.get("SMTP_PASS") or sec.get("smtp_pass", "")

        sent, mode, err = db.send_verification_email(
            em,
            code,
            smtp_host=smtp_host,
            smtp_port=smtp_port,
            smtp_user=smtp_user,
            smtp_pass=smtp_pass,
        )
        if sent:
            self.show_msg("E-mail Enviado!", f"Código de 6 dígitos enviado para {em}. Confira sua caixa de entrada ou spam.")
        else:
            self.show_msg(
                "Código Gerado no Banco Local",
                f"SMTP não configurado ainda ({err}).\n"
                f"Para envio real ao Gmail/Outlook, configure SMTP em 'Conta/Banco'.\n\n"
                f"Seu código salvo no banco agora é: {code}",
            )

    def _do_register(self, *_):
        if not self.terms_accepted:
            self.show_msg("Termos de Uso Obrigatórios", "Você precisa ler e aceitar os Termos de Uso para concluir o cadastro.")
            return
        em = self.reg_email.text.strip().lower()
        cd = self.reg_code.text.strip()
        ok_code, err_code = db.verify_email_code(em, cd)
        if not ok_code:
            self.show_msg("Código de E-mail", err_code)
            return
        try:
            by = int(self.reg_birth.text.strip())
        except Exception:
            self.show_msg("Ano de Nascimento", "Informe seu ano de nascimento com 4 dígitos (ex: 2005).")
            return

        ok_reg, res = db.register_user(
            name=self.reg_name.text.strip(),
            email=em,
            password=self.reg_pass.text,
            birth_year=by,
            email_verified=True,
            terms_accepted=True,
        )
        if not ok_reg:
            self.show_msg("Erro no Cadastro", str(res))
            return

        self.user_name = res["name"]
        self.user_email = res["email"]
        self.age_verified_16 = bool(res["age_verified_16"])
        self.email_verified = True
        self.tone = "calmo"
        self.render_main_app()
        if not self.age_verified_16:
            self.show_msg("Conta Criada (Modo Calmo)", f"Idade calculada: {res['age']} anos. Menores de 16 anos usam apenas o Modo Calmo.")
        else:
            self.show_msg("Conta Criada!", f"Bem-vindo(a), {self.user_name}! Termos aceitos, e-mail verificado e Modo Rígido (+16) liberado.")

    # ==========================================================
    # TELA PRINCIPAL DO APLICATIVO
    # ==========================================================
    def render_main_app(self):
        self.root_box.clear_widgets()

        top = HUDCard(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(52),
            padding=(dp(10), dp(6)),
            spacing=dp(6),
            bg_rgba=(0.06, 0.09, 0.18, 0.96),
            border_rgba=(0.95, 0.25, 0.42, 0.45),
        )
        self.lbl_header = make_label(f"ENEM IA PRO • {self.user_name}", color=(0.98, 0.45, 0.55, 1), bold=True, height=40)
        self.btn_mode = make_btn(
            "Modo: Rígido (+16)" if self.tone == "rigido" else "Modo: Calmo",
            bg=(0.78, 0.16, 0.25, 1) if self.tone == "rigido" else (0.06, 0.45, 0.38, 1),
            height=38,
            on_press=lambda *_: self.toggle_mode(),
        )
        self.btn_mode.size_hint_x = 0.42
        btn_stop = make_btn("Parar Voz", bg=(0.35, 0.15, 0.22, 1), height=38, on_press=lambda *_: self.voice.stop())
        btn_stop.size_hint_x = 0.26
        btn_logout = make_btn("Sair", bg=(0.2, 0.24, 0.34, 1), height=38, on_press=lambda *_: self.render_auth_screen())
        btn_logout.size_hint_x = 0.2
        top.add_widget(self.lbl_header)
        top.add_widget(self.btn_mode)
        top.add_widget(btn_stop)
        top.add_widget(btn_logout)
        self.root_box.add_widget(top)

        nav = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(42), spacing=dp(6))
        self.nav_buttons = {}
        for key, label in [
            ("questoes", "Questões"),
            ("redacao", "Redação"),
            ("chat", "Professor IA"),
            ("config", "Conta/Banco"),
        ]:
            b = make_btn(label, height=40, on_press=lambda _, k=key: self.switch_tab(k))
            self.nav_buttons[key] = b
            nav.add_widget(b)
        self.root_box.add_widget(nav)

        self.scroll = ScrollView(size_hint=(1, 1))
        self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10), padding=(0, dp(4)))
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll.add_widget(self.content)
        self.root_box.add_widget(self.scroll)

        self.switch_tab("questoes")

    def toggle_mode(self):
        if self.tone == "calmo":
            if not (self.age_verified_16 and self.email_verified):
                self.show_msg(
                    "Modo Rígido Bloqueado",
                    "É necessário entrar com conta verificada (e-mail) e ter 16 anos ou mais.",
                )
                return
            self.tone = "rigido"
            self.btn_mode.text = "Modo: Rígido (+16)"
            self.btn_mode.background_color = (0.78, 0.16, 0.25, 1)
        else:
            self.tone = "calmo"
            self.btn_mode.text = "Modo: Calmo"
            self.btn_mode.background_color = (0.06, 0.45, 0.38, 1)

    def switch_tab(self, tab_key: str):
        self.active_tab = tab_key
        for k, b in self.nav_buttons.items():
            b.background_color = (0.88, 0.22, 0.35, 1) if k == tab_key else (0.12, 0.16, 0.25, 1)
        self.content.clear_widgets()
        if tab_key == "questoes":
            self.render_questoes()
        elif tab_key == "redacao":
            self.render_redacao()
        elif tab_key == "chat":
            self.render_chat()
        elif tab_key == "config":
            self.render_config()
        animate_fade_in(self.content, 0.22)

    def render_questoes(self):
        q = self.questions[self.q_index]
        card = HUDCard(orientation="vertical", size_hint_y=None, padding=dp(12), spacing=dp(8))
        card.bind(minimum_height=card.setter("height"))

        header = f"Questão {self.q_index + 1}/{len(self.questions)} • {q['subject']} ({q.get('difficulty', 'ENEM')})"
        card.add_widget(make_label(header, color=(0.45, 0.85, 0.98, 1), bold=True))
        card.add_widget(make_label(q["text"], font_size="15sp"))
        self.content.add_widget(card)

        self.q_feedback_lbl = make_label("Toque em uma alternativa para corrigir e ouvir a explicação da IA.", color=(0.75, 0.82, 0.9, 1))

        def on_pick(opt_letter):
            res = enem_core.build_question_feedback(
                q,
                opt_letter,
                tone=self.tone,
                age_verified_16=self.age_verified_16,
                email_verified=self.email_verified,
            )
            prefix = "ACERTOU!" if res["is_correct"] else f"ERROU! Correta: {res['correct']}"
            self.q_feedback_lbl.text = f"[{prefix}] ({res['tone_used'].upper()})\n{res['feedback']}"
            self.q_feedback_lbl.color = (0.3, 0.95, 0.6, 1) if res["is_correct"] else (0.98, 0.5, 0.5, 1)
            self.speak_if_auto(res["feedback"])

        for opt in ("A", "B", "C", "D"):
            btn = make_btn(f"{opt}) {q['options'][opt]}", bg=(0.14, 0.2, 0.32, 1), height=50, bold=False, on_press=lambda _, o=opt: on_pick(o))
            self.content.add_widget(btn)

        self.content.add_widget(self.q_feedback_lbl)
        nav_q = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(44), spacing=dp(8))
        nav_q.add_widget(make_btn("<< Anterior", height=42, on_press=lambda *_: self._move_q(-1)))
        nav_q.add_widget(make_btn("Ouvir Questão", bg=(0.15, 0.45, 0.65, 1), height=42, on_press=lambda *_: self.voice.speak(q["text"])))
        nav_q.add_widget(make_btn("Próxima >>", height=42, on_press=lambda *_: self._move_q(1)))
        self.content.add_widget(nav_q)

    def _move_q(self, delta: int):
        self.q_index = (self.q_index + delta) % len(self.questions)
        self.switch_tab("questoes")

    def render_redacao(self):
        self.content.add_widget(make_label("Corretor de Redação ENEM (5 Competências INEP)", color=(0.45, 0.85, 0.98, 1), bold=True))
        self.in_theme = TextInput(hint_text="Tema da redação (opcional)", multiline=False, size_hint_y=None, height=dp(42))
        self.in_essay = TextInput(hint_text="Escreva ou cole sua redação aqui (mín. 30 caracteres)...", multiline=True, size_hint_y=None, height=dp(210))
        self.essay_out = make_label("O resultado das 5 competências aparecerá aqui.", color=(0.85, 0.9, 0.96, 1))

        def grade(*_):
            txt = self.in_essay.text.strip()
            if len(txt) < 30:
                self.show_msg("Redação muito curta", "Escreva pelo menos 30 caracteres para corrigir.")
                return
            res = enem_core.analyze_essay(
                txt,
                theme=self.in_theme.text.strip(),
                tone=self.tone,
                api_key=self.gemini_key,
                age_verified_16=self.age_verified_16,
                email_verified=self.email_verified,
            )
            comps = "\n".join(f"- {c['id']}: {c['score']}/200" for c in res["competencies"])
            self.essay_out.text = f"Nota Estimada: {res['total']}/1000 ({res['tone_used'].upper()})\n{comps}\n\n{res['comment']}"
            self.speak_if_auto(res["comment"])

        self.content.add_widget(self.in_theme)
        self.content.add_widget(self.in_essay)
        self.content.add_widget(make_btn("Corrigir Redação e Ouvir IA", bg=(0.88, 0.22, 0.35, 1), on_press=grade))
        self.content.add_widget(self.essay_out)

    def render_chat(self):
        self.content.add_widget(make_label("Professor IA (Fala automática ativada)", color=(0.45, 0.85, 0.98, 1), bold=True))
        self.in_chat = TextInput(hint_text="Pergunte sobre qualquer matéria do ENEM...", multiline=True, size_hint_y=None, height=dp(110))
        self.chat_out = make_label("A resposta do Professor IA aparecerá aqui.", color=(0.88, 0.92, 0.98, 1))

        def ask_ai(*_):
            msg = self.in_chat.text.strip()
            if not msg:
                return
            eff_tone = "rigido" if (self.tone == "rigido" and self.age_verified_16 and self.email_verified) else "calmo"
            reply = None
            if self.gemini_key:
                reply = enem_core.call_gemini(f"Responda de forma clara para o ENEM sobre: {msg}", self.gemini_key, tone=eff_tone)
            if not reply:
                reply = (
                    f"Foco total! Sobre '{msg}': vá direto ao conceito central, resolva questões desse tema hoje e revise seus erros!"
                    if eff_tone == "rigido"
                    else f"Ótima pergunta sobre '{msg}'! Relacione o conceito ao contexto do ENEM e pratique no simulado."
                )
            self.chat_out.text = f"[{eff_tone.upper()}]\n{reply}"
            self.speak_if_auto(reply)

        self.content.add_widget(self.in_chat)
        self.content.add_widget(make_btn("Perguntar e Ouvir IA", bg=(0.15, 0.55, 0.72, 1), on_press=ask_ai))
        self.content.add_widget(self.chat_out)

    def render_config(self):
        stats = db.get_db_stats()
        sec = load_local_secrets()
        self.content.add_widget(make_label("Banco de Dados SQLite, E-mail Real (SMTP) & Voz", color=(0.45, 0.85, 0.98, 1), bold=True))
        self.content.add_widget(
            make_label(
                f"Arquivo do Banco: {stats['database_path']}\n"
                f"Usuários: {stats['users_count']} | Códigos gerados: {stats['verifications_count']} | E-mails verificados: {stats['verified_emails_count']}",
                color=(0.6, 0.9, 0.75, 1),
                font_size="12sp",
            )
        )

        self.cfg_gemini = TextInput(text=sec.get("gemini_key", ""), hint_text="Chave Gemini API (opcional)", password=True, multiline=False, size_hint_y=None, height=dp(42))
        self.cfg_smtp_host = TextInput(text=sec.get("smtp_host", "smtp.gmail.com"), hint_text="SMTP Host (ex: smtp.gmail.com)", multiline=False, size_hint_y=None, height=dp(42))
        self.cfg_smtp_port = TextInput(text=sec.get("smtp_port", "587"), hint_text="Porta SMTP (587)", input_filter="int", multiline=False, size_hint_y=None, height=dp(42))
        self.cfg_smtp_user = TextInput(text=sec.get("smtp_user", ""), hint_text="Seu e-mail remetente (ex: seuemail@gmail.com)", multiline=False, size_hint_y=None, height=dp(42))
        self.cfg_smtp_pass = TextInput(hint_text="Senha de App SMTP (Gmail/Outlook)", password=True, multiline=False, size_hint_y=None, height=dp(42))

        def save_cfg(*_):
            save_local_secrets(
                {
                    "gemini_key": self.cfg_gemini.text.strip() or "__KEEP__",
                    "smtp_host": self.cfg_smtp_host.text.strip() or "smtp.gmail.com",
                    "smtp_port": self.cfg_smtp_port.text.strip() or "587",
                    "smtp_user": self.cfg_smtp_user.text.strip() or "__KEEP__",
                    "smtp_pass": self.cfg_smtp_pass.text.strip() or "__KEEP__",
                }
            )
            self.gemini_key = load_local_secrets().get("gemini_key", "")
            self.show_msg("Salvo!", "Configurações de IA e envio real de e-mail SMTP salvas com sucesso.")

        self.content.add_widget(self.cfg_gemini)
        self.content.add_widget(self.cfg_smtp_host)
        self.content.add_widget(self.cfg_smtp_port)
        self.content.add_widget(self.cfg_smtp_user)
        self.content.add_widget(self.cfg_smtp_pass)
        self.content.add_widget(make_btn("Salvar Configurações (IA + SMTP)", bg=(0.88, 0.22, 0.35, 1), on_press=save_cfg))
        self.content.add_widget(make_btn("Ler Termos de Uso", bg=(0.2, 0.28, 0.44, 1), on_press=lambda *_: self.show_terms_popup()))
        self.content.add_widget(
            make_btn(
                "Testar Voz Nativa da IA",
                bg=(0.08, 0.5, 0.65, 1),
                on_press=lambda *_: self.voice.speak("Olá! A voz nativa em Python do ENEM IA PRO está funcionando perfeitamente."),
            )
        )


if __name__ == "__main__":
    try:
        EnemNativeApp().run()
    except Exception as _fatal_err:
        import traceback
        _log_path = os.path.join(db.BASE_DIR, "enem_error.log")
        try:
            with open(_log_path, "w", encoding="utf-8") as _lf:
                _lf.write(traceback.format_exc())
        except Exception:
            pass
        if platform == "win":
            try:
                import ctypes
                ctypes.windll.user32.MessageBoxW(
                    0,
                    f"Erro ao iniciar o ENEM IA PRO:\n{_fatal_err}\n\nDetalhes salvos em: {_log_path}",
                    "ENEM IA PRO Beta 2.2",
                    0x10,
                )
            except Exception:
                pass
        raise
