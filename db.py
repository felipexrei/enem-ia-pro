import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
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
                    birth_year INTEGER,
                    age INTEGER,
                    age_verified_16 INTEGER NOT NULL DEFAULT 0,
                    email_verified INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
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

            conn.execute(
                "UPDATE email_verifications SET verified = 1 WHERE id = ?",
                (row["id"],),
            )
            existing = conn.execute(
                "SELECT email FROM users WHERE email = ?",
                (norm_email,),
            ).fetchone()
            if existing:
                conn.execute(
                    "UPDATE users SET email_verified = 1, updated_at = ? WHERE email = ?",
                    (now_iso, norm_email),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO users (email, name, birth_year, age, age_verified_16, email_verified, created_at, updated_at)
                    VALUES (?, '', NULL, NULL, 0, 1, ?, ?)
                    """,
                    (norm_email, now_iso, now_iso),
                )
            conn.commit()
            return True, ""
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
                existing = conn.execute(
                    "SELECT email, name FROM users WHERE email = ?",
                    (norm_email,),
                ).fetchone()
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
                        INSERT INTO users (email, name, birth_year, age, age_verified_16, email_verified, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, 0, ?, ?)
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
                "users_count": int(u_cnt),
                "verifications_count": int(v_cnt),
                "verified_emails_count": int(verified_cnt),
            }
        finally:
            conn.close()
