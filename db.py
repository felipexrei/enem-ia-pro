import hashlib
import os
import secrets
import smtplib
import sqlite3
import sys
import threading
import time
from datetime import datetime, timezone
from email.message import EmailMessage

def _resolve_dirs() -> tuple[str, str]:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    if getattr(sys, "frozen", False):
        resource_dir = getattr(sys, "_MEIPASS", script_dir)
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        try:
            probe = os.path.join(exe_dir, ".write_test")
            with open(probe, "w", encoding="utf-8") as f:
                f.write("ok")
            os.remove(probe)
            return exe_dir, resource_dir
        except Exception:
            local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
            data_dir = os.path.join(local_app, "ENEM_IA_PRO")
            os.makedirs(data_dir, exist_ok=True)
            return data_dir, resource_dir
    return script_dir, script_dir

BASE_DIR, RESOURCE_DIR = _resolve_dirs()
DB_PATH = os.environ.get("ENEM_DB_PATH", os.path.join(BASE_DIR, "enem_ia_pro.db"))
_DB_LOCK = threading.Lock()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or DB_PATH
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | None = None) -> None:
    with _DB_LOCK:
        conn = get_connection(db_path)
        try:
            cur = conn.cursor()
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    email TEXT PRIMARY KEY,
                    name TEXT NOT NULL DEFAULT '',
                    password_hash TEXT NOT NULL DEFAULT '',
                    password_salt TEXT NOT NULL DEFAULT '',
                    birth_year INTEGER,
                    age INTEGER,
                    age_verified_16 INTEGER NOT NULL DEFAULT 0,
                    email_verified INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            # Migração segura caso exista tabela antiga sem password_hash/password_salt
            cols = {r["name"] for r in cur.execute("PRAGMA table_info(users)").fetchall()}
            if "password_hash" not in cols:
                cur.execute("ALTER TABLE users ADD COLUMN password_hash TEXT NOT NULL DEFAULT ''")
            if "password_salt" not in cols:
                cur.execute("ALTER TABLE users ADD COLUMN password_salt TEXT NOT NULL DEFAULT ''")
            if "auth_provider" not in cols:
                cur.execute("ALTER TABLE users ADD COLUMN auth_provider TEXT NOT NULL DEFAULT 'local'")
            if "terms_accepted" not in cols:
                cur.execute("ALTER TABLE users ADD COLUMN terms_accepted INTEGER NOT NULL DEFAULT 0")
            if "terms_accepted_at" not in cols:
                cur.execute("ALTER TABLE users ADD COLUMN terms_accepted_at TEXT NOT NULL DEFAULT ''")

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS email_verifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL,
                    code TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    delivery_mode TEXT NOT NULL DEFAULT 'local_db_demo',
                    created_at TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_email_verif_email
                ON email_verifications (email, id DESC)
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS user_history (
                    user_id TEXT PRIMARY KEY,
                    questions_json TEXT NOT NULL DEFAULT '{}',
                    essays_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            conn.close()


def _hash_password(password: str, salt: str | None = None) -> tuple[str, str]:
    use_salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), use_salt.encode("utf-8"), 120_000)
    return dk.hex(), use_salt


def save_email_code(
    email: str,
    code: str,
    ttl_seconds: int = 600,
    delivery_mode: str = "local_db_demo",
    db_path: str | None = None,
) -> None:
    norm_email = (email or "").strip().lower()
    now_iso = _utc_now_iso()
    exp_ts = time.time() + ttl_seconds
    with _DB_LOCK:
        conn = get_connection(db_path)
        try:
            conn.execute(
                """
                INSERT INTO email_verifications (email, code, expires_at, verified, delivery_mode, created_at)
                VALUES (?, ?, ?, 0, ?, ?)
                """,
                (norm_email, code, exp_ts, delivery_mode, now_iso),
            )
            conn.commit()
        finally:
            conn.close()


def send_verification_email(
    email: str,
    code: str,
    smtp_host: str = "",
    smtp_port: int = 587,
    smtp_user: str = "",
    smtp_pass: str = "",
    db_path: str | None = None,
) -> tuple[bool, str, str]:
    """Tenta enviar e-mail real via SMTP; se não configurado ou falhar, salva no SQLite em modo local."""
    norm_email = (email or "").strip().lower()
    if smtp_host and smtp_user and smtp_pass:
        try:
            msg = EmailMessage()
            msg["Subject"] = "Código de Verificação — ENEM IA PRO"
            msg["From"] = smtp_user
            msg["To"] = norm_email
            msg.set_content(
                f"Olá!\n\nSeu código de verificação no ENEM IA PRO é: {code}\n"
                f"Este código expira em 10 minutos."
            )
            with smtplib.SMTP(smtp_host, int(smtp_port or 587), timeout=12) as server:
                server.starttls()
                server.login(smtp_user, smtp_pass)
                server.send_message(msg)
            save_email_code(norm_email, code, ttl_seconds=600, delivery_mode="smtp", db_path=db_path)
            return True, "smtp", ""
        except Exception as e:
            save_email_code(norm_email, code, ttl_seconds=600, delivery_mode="local_db_demo", db_path=db_path)
            return False, "local_db_demo", str(e)

    save_email_code(norm_email, code, ttl_seconds=600, delivery_mode="local_db_demo", db_path=db_path)
    return False, "local_db_demo", "SMTP não configurado."


def verify_email_code(email: str, user_code: str, db_path: str | None = None) -> tuple[bool, str]:
    norm_email = (email or "").strip().lower()
    code_clean = (user_code or "").strip()
    now_ts = time.time()
    now_iso = _utc_now_iso()
    with _DB_LOCK:
        conn = get_connection(db_path)
        try:
            row = conn.execute(
                """
                SELECT id, code, expires_at, verified
                FROM email_verifications
                WHERE email = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (norm_email,),
            ).fetchone()
            if not row:
                return False, "Solicite um código primeiro."
            if now_ts > float(row["expires_at"]):
                return False, "Código expirado. Solicite um novo."
            if code_clean != str(row["code"]):
                return False, "Código incorreto."

            conn.execute("UPDATE email_verifications SET verified = 1 WHERE id = ?", (row["id"],))
            existing = conn.execute("SELECT email FROM users WHERE email = ?", (norm_email,)).fetchone()
            if existing:
                conn.execute(
                    "UPDATE users SET email_verified = 1, updated_at = ? WHERE email = ?",
                    (now_iso, norm_email),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO users (email, name, password_hash, password_salt, birth_year, age, age_verified_16, email_verified, created_at, updated_at)
                    VALUES (?, '', '', '', NULL, NULL, 0, 1, ?, ?)
                    """,
                    (norm_email, now_iso, now_iso),
                )
            conn.commit()
            return True, ""
        finally:
            conn.close()


def register_user(
    name: str,
    email: str,
    password: str,
    birth_year: int,
    email_verified: bool = False,
    terms_accepted: bool = True,
    current_year: int | None = None,
    db_path: str | None = None,
) -> tuple[bool, dict | str]:
    norm_email = (email or "").strip().lower()
    clean_name = (name or "").strip()
    if "@" not in norm_email or "." not in norm_email:
        return False, "Informe um e-mail válido."
    if len(password or "") < 4:
        return False, "A senha deve ter pelo menos 4 caracteres."
    ref_year = current_year or datetime.now().year
    age = ref_year - int(birth_year)
    if birth_year < 1920 or birth_year > ref_year:
        return False, f"Ano de nascimento deve estar entre 1920 e {ref_year}."
    age_16 = age >= 16
    pw_hash, pw_salt = _hash_password(password)
    now_iso = _utc_now_iso()

    with _DB_LOCK:
        conn = get_connection(db_path)
        try:
            existing = conn.execute("SELECT email, password_hash, email_verified FROM users WHERE email = ?", (norm_email,)).fetchone()
            if existing and existing["password_hash"]:
                return False, "Este e-mail já possui conta cadastrada. Faça login."
            final_verified = 1 if (email_verified or (existing and existing["email_verified"])) else 0
            if existing:
                conn.execute(
                    """
                    UPDATE users
                    SET name = ?, password_hash = ?, password_salt = ?, birth_year = ?, age = ?, age_verified_16 = ?, email_verified = ?, auth_provider = 'local', terms_accepted = ?, terms_accepted_at = ?, updated_at = ?
                    WHERE email = ?
                    """,
                    (clean_name, pw_hash, pw_salt, int(birth_year), age, 1 if age_16 else 0, final_verified, 1 if terms_accepted else 0, now_iso if terms_accepted else '', now_iso, norm_email),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO users (email, name, password_hash, password_salt, birth_year, age, age_verified_16, email_verified, auth_provider, terms_accepted, terms_accepted_at, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'local', ?, ?, ?, ?)
                    """,
                    (norm_email, clean_name, pw_hash, pw_salt, int(birth_year), age, 1 if age_16 else 0, final_verified, 1 if terms_accepted else 0, now_iso if terms_accepted else '', now_iso, now_iso),
                )
            conn.commit()
        finally:
            conn.close()

    return True, {
        "name": clean_name,
        "email": norm_email,
        "birth_year": int(birth_year),
        "age": age,
        "age_verified_16": age_16,
        "email_verified": bool(final_verified),
    }


def authenticate_user(email: str, password: str, db_path: str | None = None) -> tuple[bool, dict | str]:
    norm_email = (email or "").strip().lower()
    with _DB_LOCK:
        conn = get_connection(db_path)
        try:
            row = conn.execute("SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
            if not row or not row["password_hash"]:
                return False, "Conta não encontrada. Clique em Criar Conta primeiro."
            check_hash, _ = _hash_password(password or "", row["password_salt"])
            if check_hash != row["password_hash"]:
                return False, "Senha incorreta."
            return True, {
                "name": row["name"] or "Estudante",
                "email": row["email"],
                "birth_year": row["birth_year"],
                "age": row["age"],
                "age_verified_16": bool(row["age_verified_16"]),
                "email_verified": bool(row["email_verified"]),
            }
        finally:
            conn.close()


def upsert_user_age(
    birth_year: int,
    email: str = "",
    name: str = "",
    current_year: int | None = None,
    db_path: str | None = None,
) -> dict:
    ref_year = current_year or datetime.now().year
    age = ref_year - int(birth_year)
    age_16 = age >= 16
    norm_email = (email or "").strip().lower()
    clean_name = (name or "").strip()
    now_iso = _utc_now_iso()

    if norm_email:
        with _DB_LOCK:
            conn = get_connection(db_path)
            try:
                existing = conn.execute("SELECT email, name FROM users WHERE email = ?", (norm_email,)).fetchone()
                if existing:
                    final_name = clean_name or existing["name"]
                    conn.execute(
                        """
                        UPDATE users
                        SET name = ?, birth_year = ?, age = ?, age_verified_16 = ?, updated_at = ?
                        WHERE email = ?
                        """,
                        (final_name, int(birth_year), age, 1 if age_16 else 0, now_iso, norm_email),
                    )
                else:
                    conn.execute(
                        """
                        INSERT INTO users (email, name, password_hash, password_salt, birth_year, age, age_verified_16, email_verified, created_at, updated_at)
                        VALUES (?, ?, '', '', ?, ?, ?, 0, ?, ?)
                        """,
                        (norm_email, clean_name, int(birth_year), age, 1 if age_16 else 0, now_iso, now_iso),
                    )
                conn.commit()
            finally:
                conn.close()

    return {
        "birth_year": int(birth_year),
        "age": age,
        "age_verified_16": age_16,
    }


def get_db_stats(db_path: str | None = None) -> dict:
    path = db_path or DB_PATH
    with _DB_LOCK:
        conn = get_connection(path)
        try:
            u_cnt = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
            v_cnt = conn.execute("SELECT COUNT(*) AS c FROM email_verifications").fetchone()["c"]
            verified_cnt = conn.execute("SELECT COUNT(*) AS c FROM email_verifications WHERE verified = 1").fetchone()["c"]
            return {
                "database_file": os.path.basename(path),
                "database_path": path,
                "users_count": int(u_cnt),
                "verifications_count": int(v_cnt),
                "verified_emails_count": int(verified_cnt),
            }
        finally:
            conn.close()


def social_login_user(
    provider: str,
    name: str,
    email: str,
    birth_year: int | None = None,
    terms_accepted: bool = True,
    current_year: int | None = None,
    db_path: str | None = None,
) -> tuple[bool, dict | str]:
    prov = (provider or "google").strip().lower()
    if prov not in ("google", "github"):
        prov = "google"
    norm_email = (email or "").strip().lower()
    clean_name = (name or "").strip() or f"Usuário {prov.title()}"
    if "@" not in norm_email or "." not in norm_email:
        return False, "Informe um e-mail válido da sua conta."
    ref_year = current_year or datetime.now().year
    age = (ref_year - int(birth_year)) if birth_year else None
    age_16 = bool(age is not None and age >= 16)
    now_iso = _utc_now_iso()

    with _DB_LOCK:
        conn = get_connection(db_path)
        try:
            existing = conn.execute("SELECT * FROM users WHERE email = ?", (norm_email,)).fetchone()
            if existing:
                final_age_16 = bool(existing["age_verified_16"]) or age_16
                final_by = existing["birth_year"] or birth_year
                final_age = existing["age"] if existing["age"] is not None else age
                conn.execute(
                    "UPDATE users SET name = ?, auth_provider = ?, email_verified = 1, birth_year = ?, age = ?, age_verified_16 = ?, terms_accepted = 1, updated_at = ? WHERE email = ?",
                    (clean_name, prov, final_by, final_age, 1 if final_age_16 else 0, now_iso, norm_email),
                )
            else:
                conn.execute(
                    "INSERT INTO users (email, name, password_hash, password_salt, birth_year, age, age_verified_16, email_verified, auth_provider, terms_accepted, terms_accepted_at, created_at, updated_at) VALUES (?, ?, '', '', ?, ?, ?, 1, ?, ?, ?, ?, ?)",
                    (norm_email, clean_name, birth_year, age, 1 if age_16 else 0, prov, 1 if terms_accepted else 0, now_iso, now_iso, now_iso),
                )
            conn.commit()
        finally:
            conn.close()

    return True, {
        "name": clean_name,
        "email": norm_email,
        "auth_provider": prov,
        "birth_year": birth_year,
        "age": age,
        "age_verified_16": age_16,
        "email_verified": True,
    }
