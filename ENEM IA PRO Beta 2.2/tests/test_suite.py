import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import enem_core
import db as enem_db
import app as enem_app


BANNED_PHRASES = (
    "acorda para a vida",
    "burro",
    "idiota",
    "imbecil",
    "lixo",
    "merda",
    "porra",
    "caralho",
    "vergonha",
)

SAMPLE_ESSAY_WITH_ERRORS = (
    "Na atualidade, concerteza a educação digital é um tema urgente no Brasil. "
    "O governo, é responsável por garantir acesso à partir das escolas públicas mas muitos jovens ainda ficam sem internet.\n\n"
    "Além disso a tecnologia ajuda na aprendizagem, porém a gente precisa investir em formação docente. "
    "A tecnologia transforma a sala de aula porque a tecnologia aproxima conteúdos e a tecnologia amplia oportunidades.\n\n"
    "Portanto o Ministério da Educação deve ampliar laboratórios conectados por meio de parcerias públicas a fim de reduzir a desigualdade."
)

SAMPLE_ESSAY_CLEAN_3_PARAS = (
    "Na sociedade contemporânea, a democratização do acesso à leitura constitui um desafio estrutural no Brasil. "
    "De acordo com a Constituição Federal de 1988, a educação e a cultura são direitos sociais fundamentais.\n\n"
    "Nesse sentido, a falta de bibliotecas públicas equipadas limita a formação crítica de jovens em regiões periféricas. "
    "Ademais, a sobrecarga de informações superficiais nas redes sociais dificulta o hábito da leitura aprofundada.\n\n"
    "Portanto, cabe ao Ministério da Educação, por meio de investimentos diretos em acervos escolares e clubes de leitura, "
    "ampliar o acesso aos livros, a fim de formar cidadãos mais reflexivos e participativos."
)


class TestEnemCore(unittest.TestCase):
    def test_inep_rubric_and_sum_consistency(self):
        for essay in (SAMPLE_ESSAY_WITH_ERRORS, SAMPLE_ESSAY_CLEAN_3_PARAS, "A educação transforma o país e precisa de investimentos contínuos para todos."):
            res = enem_core.analyze_essay(essay, theme="Educação e tecnologia no Brasil")
            self.assertTrue(res["is_ai_estimate"])
            self.assertIn("estimativa", res["comment"].lower())
            self.assertEqual(len(res["competencies"]), 5)
            for comp in res["competencies"]:
                self.assertIn(comp["score"], enem_core.INEP_LEVELS)
                for key in (
                    "score",
                    "justification",
                    "positives",
                    "negatives",
                    "to_improve",
                    "examples_from_text",
                    "recommendations",
                ):
                    self.assertIn(key, comp)
            self.assertEqual(res["total"], sum(c["score"] for c in res["competencies"]))

    def test_paragraph_count_not_invented_and_not_forced_to_four(self):
        res_1 = enem_core.analyze_essay("Apenas um parágrafo único sobre a importância da ciência na sociedade.")
        self.assertEqual(res_1["paragraph_count"], 1)

        res_3 = enem_core.analyze_essay(SAMPLE_ESSAY_CLEAN_3_PARAS)
        self.assertEqual(res_3["paragraph_count"], 3)

        five_paras = "\n".join([f"Parágrafo {i} com conteúdo dissertativo." for i in range(1, 6)])
        res_5 = enem_core.analyze_essay(five_paras)
        self.assertEqual(res_5["paragraph_count"], 5)

    def test_linguistic_errors_anti_hallucination_and_fields(self):
        errors = enem_core.detect_linguistic_errors(SAMPLE_ESSAY_WITH_ERRORS)
        self.assertGreaterEqual(len(errors), 4)
        for err in errors:
            for field in ("category", "excerpt", "problem", "explanation", "correction", "grammar_rule"):
                self.assertTrue(err.get(field), f"Campo vazio: {field}")
            # Anti-alucinação: o trecho citado deve existir literalmente no texto original
            self.assertIn(err["excerpt"], SAMPLE_ESSAY_WITH_ERRORS)

    def test_calmo_and_rigido_age_gate_feedback(self):
        q0 = enem_core.DEFAULT_QUESTIONS[0]
        # Sem verificação 16+ e e-mail verificado, Rígido deve cair automaticamente para Calmo
        fb_no_age = enem_core.build_question_feedback(q0, "A", tone="rigido", age_verified_16=False, email_verified=True)
        self.assertEqual(fb_no_age["tone_used"], "calmo")

        fb_no_email = enem_core.build_question_feedback(q0, "A", tone="rigido", age_verified_16=True, email_verified=False)
        self.assertEqual(fb_no_email["tone_used"], "calmo")

        # Com verificação 16+ e e-mail verificado, Rígido elogia no acerto e cobra firme no erro
        fb_hit = enem_core.build_question_feedback(q0, q0["correct"], tone="rigido", age_verified_16=True, email_verified=True)
        self.assertEqual(fb_hit["tone_used"], "rigido")
        self.assertIn("mandou muito bem", fb_hit["feedback"].lower())

        wrong_opt = "A" if q0["correct"] != "A" else "B"
        fb_miss = enem_core.build_question_feedback(q0, wrong_opt, tone="rigido", age_verified_16=True, email_verified=True)
        self.assertEqual(fb_miss["tone_used"], "rigido")
        self.assertIn("vacilo", fb_miss["feedback"].lower())

        # Modo Calmo nunca usa linguagem ofensiva
        for q in enem_core.DEFAULT_QUESTIONS:
            for opt in ("A", "B", "C", "D"):
                fb = enem_core.build_question_feedback(q, opt, tone="calmo", age_verified_16=False, email_verified=False)
                low = fb["feedback"].lower()
                for banned in BANNED_PHRASES:
                    self.assertNotIn(banned, low)

    def test_essay_rigido_gate_and_fallback(self):
        res_unverified = enem_core.analyze_essay(
            SAMPLE_ESSAY_WITH_ERRORS,
            theme="Educação digital",
            tone="rigido",
            age_verified_16=False,
            email_verified=False,
        )
        self.assertEqual(res_unverified.get("tone_used"), "calmo")

        res_verified = enem_core.analyze_essay(
            SAMPLE_ESSAY_WITH_ERRORS,
            theme="Educação digital",
            tone="rigido",
            age_verified_16=True,
            email_verified=True,
        )
        self.assertEqual(res_verified.get("tone_used"), "rigido")

    def test_improve_essay_preserves_original_and_fixes_issues(self):
        res = enem_core.improve_essay(SAMPLE_ESSAY_WITH_ERRORS, theme="Educação digital")
        self.assertEqual(res["original"], SAMPLE_ESSAY_WITH_ERRORS)
        self.assertNotEqual(res["improved"], res["original"])
        self.assertIn("com certeza", res["improved"].lower())
        self.assertIn("a partir", res["improved"].lower())
        self.assertNotIn("concerteza", res["improved"].lower())

    def test_parse_exam_question_text_for_verification(self):
        raw = (
            "Um bloco de 5 kg recebe força de 20 N. Qual é a aceleração?\n"
            "A) 2 m/s²\n"
            "B) 4 m/s²\n"
            "C) 5 m/s²\n"
            "D) 10 m/s²\n"
        )
        parsed = enem_core.parse_exam_question_text(raw)
        self.assertTrue(parsed["has_alternatives"])
        self.assertIn("bloco de 5 kg", parsed["stem"])
        self.assertEqual(parsed["options"]["B"], "4 m/s²")

    def test_tts_normalization_and_cache(self):
        norm = enem_core.normalize_text_for_speech("Na C1, v = 10 m/s e ΔE = 2² kWh.")
        self.assertIn("Competência 1", norm)
        self.assertIn("metros por segundo", norm)
        self.assertIn("ao quadrado", norm)
        self.assertIn("quilowatt hora", norm)

        mp3_empty, prov_empty, _ = enem_core.synthesize_tts_mp3("   ")
        self.assertIsNone(mp3_empty)
        self.assertEqual(prov_empty, "none")

        enem_core.TTS_CACHE.clear()
        clean = enem_core.normalize_text_for_speech("Teste de cache de voz.")
        enem_core.TTS_CACHE[(clean, "female", "fem-francisca")] = (b"FAKE_MP3_BYTES", "edge-neural")
        mp3, prov, lat = enem_core.synthesize_tts_mp3("Teste de cache de voz.", gender="female", voice_name="fem-francisca")
        self.assertEqual(mp3, b"FAKE_MP3_BYTES")
        self.assertEqual(prov, "edge-neural-cache")
        self.assertGreaterEqual(lat, 0)

    def test_tts_provider_priority_mocked(self):
        with patch.object(enem_core, "synthesize_elevenlabs_mp3", return_value=b"ELEVEN_MP3"):
            mp3, prov, _ = enem_core.synthesize_tts_mp3("Olá estudante", eleven_key="sk_test_123")
            self.assertEqual(mp3, b"ELEVEN_MP3")
            self.assertEqual(prov, "elevenlabs")

        with patch.object(enem_core, "synthesize_openai_mp3", return_value=b"OPENAI_MP3"):
            mp3, prov, _ = enem_core.synthesize_tts_mp3("Olá estudante", openai_key="sk_openai_123")
            self.assertEqual(mp3, b"OPENAI_MP3")
            self.assertEqual(prov, "openai-tts")



    def test_user_registration_and_login_db(self):
        with tempfile.TemporaryDirectory() as td:
            db_file = os.path.join(td, "auth_test.db")
            enem_db.init_db(db_file)

            ok_reg, res_reg = enem_db.register_user(
                name="Kaio Teste",
                email="kaio.login@enem.br",
                password="segredo123",
                birth_year=2005,
                email_verified=True,
                db_path=db_file,
            )
            self.assertTrue(ok_reg)
            self.assertTrue(res_reg["age_verified_16"])

            ok_dup, _ = enem_db.register_user(
                name="Kaio Duplicado",
                email="kaio.login@enem.br",
                password="outra",
                birth_year=2005,
                db_path=db_file,
            )
            self.assertFalse(ok_dup)

            ok_bad_pw, _ = enem_db.authenticate_user("kaio.login@enem.br", "errada", db_path=db_file)
            self.assertFalse(ok_bad_pw)

            ok_login, user_data = enem_db.authenticate_user("kaio.login@enem.br", "segredo123", db_path=db_file)
            self.assertTrue(ok_login)
            self.assertEqual(user_data["name"], "Kaio Teste")
            self.assertTrue(user_data["email_verified"])


class TestEnemHTTPServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.TemporaryDirectory()
        cls.orig_secrets = enem_app.SECRETS_FILE
        cls.orig_history = enem_app.HISTORY_FILE
        enem_app.SECRETS_FILE = os.path.join(cls.tmpdir.name, ".enem_secrets.json")
        enem_app.HISTORY_FILE = os.path.join(cls.tmpdir.name, ".enem_data.json")
        cls.orig_db_path = enem_db.DB_PATH
        enem_db.DB_PATH = os.path.join(cls.tmpdir.name, "test_enem.db")
        enem_db.init_db(enem_db.DB_PATH)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), enem_app.EnemHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        enem_app.SECRETS_FILE = cls.orig_secrets
        enem_app.HISTORY_FILE = cls.orig_history
        enem_db.DB_PATH = cls.orig_db_path
        cls.tmpdir.cleanup()

    def _req(self, path: str, method: str = "GET", body: dict | None = None) -> tuple[int, dict | str]:
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if body is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                if "application/json" in resp.headers.get("Content-Type", ""):
                    return resp.status, json.loads(raw)
                return resp.status, raw
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8"))

    def test_index_and_questions(self):
        code, html = self._req("/")
        self.assertEqual(code, 200)
        self.assertIn("ENEM IA PRO", html)

        code_q, data_q = self._req("/api/questions")
        self.assertEqual(code_q, 200)
        self.assertEqual(len(data_q["questions"]), 20)

    def test_secrets_never_exposed_in_config_endpoint(self):
        code, res = self._req(
            "/api/config",
            method="POST",
            body={"gemini_key": "AIzaSecretTest123", "eleven_key": "el_secret_456", "openai_key": ""},
        )
        self.assertEqual(code, 200)
        self.assertTrue(res["has_gemini"])
        self.assertTrue(res["has_elevenlabs"])
        self.assertFalse(res["has_openai"])

        code_g, cfg = self._req("/api/config")
        self.assertEqual(code_g, 200)
        dumped = json.dumps(cfg)
        self.assertNotIn("AIzaSecretTest123", dumped)
        self.assertNotIn("el_secret_456", dumped)

    def test_user_history_isolation_and_guest_non_persistence(self):
        # Guest não grava no disco
        self._req(
            "/api/history",
            method="POST",
            body={"user_id": "guest", "questions_history": {"1": True}, "essays_history": [{"total": 720}]},
        )
        _, guest_loaded = self._req("/api/history?user_id=guest")
        self.assertEqual(guest_loaded["essays_history"], [])

        # Usuário autenticado grava isoladamente
        self._req(
            "/api/history",
            method="POST",
            body={"user_id": "aluno_felipe", "questions_history": {"1": True}, "essays_history": [{"total": 840}]},
        )
        _, felipe_loaded = self._req("/api/history?user_id=aluno_felipe")
        _, outro_loaded = self._req("/api/history?user_id=outro_aluno")
        self.assertEqual(len(felipe_loaded["essays_history"]), 1)
        self.assertEqual(felipe_loaded["essays_history"][0]["total"], 840)
        self.assertEqual(outro_loaded["essays_history"], [])

    def test_essay_improve_check_and_parse_endpoints(self):
        code_bad, _ = self._req("/api/essay", method="POST", body={"text": "curto"})
        self.assertEqual(code_bad, 400)

        code_e, res_e = self._req(
            "/api/essay",
            method="POST",
            body={"text": SAMPLE_ESSAY_WITH_ERRORS, "theme": "Educação digital"},
        )
        self.assertEqual(code_e, 200)
        self.assertEqual(res_e["total"], sum(c["score"] for c in res_e["competencies"]))

        code_i, res_i = self._req(
            "/api/improve-essay",
            method="POST",
            body={"text": SAMPLE_ESSAY_WITH_ERRORS, "theme": "Educação digital"},
        )
        self.assertEqual(code_i, 200)
        self.assertEqual(res_i["original"], SAMPLE_ESSAY_WITH_ERRORS)

        code_c, res_c = self._req(
            "/api/check",
            method="POST",
            body={"question_id": 1, "selected": "B", "tone": "didatico"},
        )
        self.assertEqual(code_c, 200)
        self.assertTrue(res_c["is_correct"])

        code_p, res_p = self._req(
            "/api/parse-file",
            method="POST",
            body={"file_type": "text", "text": "Qual a capital do Brasil?\nA) Rio\nB) Brasília"},
        )
        self.assertEqual(code_p, 200)
        self.assertTrue(res_p["parsed"]["has_alternatives"])

    def test_email_verification_flow(self):
        code_bad, _ = self._req("/api/send-email-code", method="POST", body={"email": "invalido"})
        self.assertEqual(code_bad, 400)

        code_s, res_s = self._req("/api/send-email-code", method="POST", body={"email": "kaio.teste@enem.br"})
        self.assertEqual(code_s, 200)
        demo_code = res_s.get("demo_code")
        self.assertTrue(demo_code and len(demo_code) == 6)

        code_wrong, res_wrong = self._req(
            "/api/verify-email-code",
            method="POST",
            body={"email": "kaio.teste@enem.br", "code": "000000"},
        )
        self.assertEqual(code_wrong, 400)
        self.assertFalse(res_wrong.get("verified"))

        code_ok, res_ok = self._req(
            "/api/verify-email-code",
            method="POST",
            body={"email": "kaio.teste@enem.br", "code": demo_code},
        )
        self.assertEqual(code_ok, 200)
        self.assertTrue(res_ok.get("verified"))

    def test_verify_age_by_birth_year_and_db_status(self):
        code_bad, _ = self._req("/api/verify-age", method="POST", body={"birth_year": "abc"})
        self.assertEqual(code_bad, 400)

        code_minor, res_minor = self._req(
            "/api/verify-age",
            method="POST",
            body={"birth_year": 2015, "email": "menor@enem.br", "name": "Aluno Menor"},
        )
        self.assertEqual(code_minor, 200)
        self.assertFalse(res_minor["age_verified_16"])

        code_adult, res_adult = self._req(
            "/api/verify-age",
            method="POST",
            body={"birth_year": 2005, "email": "kaio.teste@enem.br", "name": "Kaio"},
        )
        self.assertEqual(code_adult, 200)
        self.assertTrue(res_adult["age_verified_16"])

        code_db, res_db = self._req("/api/db-status")
        self.assertEqual(code_db, 200)
        self.assertGreaterEqual(res_db["users_count"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
