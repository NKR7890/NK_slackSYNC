"""SQLite database initialization and strictly user-isolated repository layer."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .crypto import decrypt_secret, encrypt_secret, hash_password, verify_password
from .email_otp import validate_otp_email

DEFAULT_SUBJECTS: tuple[tuple[str, str], ...] = (
    ("Mathematics", "#818cf8"),
    ("Programming", "#22d3ee"),
    ("Data Structures", "#34d399"),
    ("Computer Science", "#a78bfa"),
    ("Electronics", "#f59e0b"),
)

DEFAULT_CLUBS: tuple[tuple[str, str], ...] = (
    ("Robotics Club", "#fb7185"),
    ("Coding Club", "#38bdf8"),
    ("Gaming Club", "#c084fc"),
    ("Technical Club", "#2dd4bf"),
    ("Cultural Club", "#fbbf24"),
)

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    otp_email TEXT NOT NULL DEFAULT '',
    onboarding_completed INTEGER NOT NULL DEFAULT 0,
    theme TEXT NOT NULL DEFAULT 'dark',
    calendar_pref TEXT NOT NULL DEFAULT 'month',
    reminder_lead_days INTEGER NOT NULL DEFAULT 1,
    browser_notifications INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    remember_me INTEGER NOT NULL DEFAULT 0,
    session_days INTEGER NOT NULL DEFAULT 1,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS otp_challenges (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    code_hash TEXT NOT NULL,
    remember_me INTEGER NOT NULL DEFAULT 0,
    delivery_mode TEXT NOT NULL,
    delivery_target TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS oauth_states (
    state TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS slack_connections (
    id TEXT PRIMARY KEY,
    user_id TEXT UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    team_id TEXT NOT NULL,
    team_name TEXT NOT NULL,
    slack_user_id TEXT NOT NULL,
    slack_user_name TEXT NOT NULL,
    scopes TEXT NOT NULL,
    encrypted_token TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'disconnected',
    last_error TEXT DEFAULT '',
    last_synced_at TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK(kind IN ('subject', 'club', 'project')),
    name TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#6366f1',
    is_default INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, kind, name)
);

CREATE TABLE IF NOT EXISTS slack_conversations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    channel_id TEXT NOT NULL,
    channel_name TEXT NOT NULL,
    message_ts TEXT NOT NULL,
    thread_ts TEXT DEFAULT '',
    sender_name TEXT NOT NULL,
    raw_text TEXT NOT NULL,
    slack_permalink TEXT NOT NULL,
    message_date TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, channel_id, message_ts)
);

CREATE TABLE IF NOT EXISTS ai_summaries (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    conversation_id TEXT REFERENCES slack_conversations(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    short_summary TEXT NOT NULL,
    bullets_json TEXT NOT NULL,
    decisions_json TEXT NOT NULL,
    instructions_json TEXT NOT NULL,
    assigned_tasks_json TEXT NOT NULL,
    deadlines_json TEXT NOT NULL,
    suggested_category_kind TEXT NOT NULL DEFAULT 'subject',
    suggested_category_name TEXT NOT NULL DEFAULT 'General',
    is_announcement INTEGER NOT NULL DEFAULT 0,
    engine_used TEXT NOT NULL DEFAULT 'Local Extraction',
    slack_permalink TEXT NOT NULL DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    bullets_json TEXT NOT NULL,
    category_kind TEXT NOT NULL DEFAULT 'subject',
    category_name TEXT NOT NULL DEFAULT 'General',
    assigned_person TEXT NOT NULL DEFAULT 'Not specified',
    creation_date TEXT NOT NULL,
    deadline TEXT DEFAULT '',
    deadline_label TEXT NOT NULL DEFAULT 'Not specified',
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK(priority IN ('High', 'Medium', 'Low')),
    status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending', 'In Progress', 'Completed', 'Overdue')),
    slack_permalink TEXT NOT NULL DEFAULT '',
    related_docs_json TEXT NOT NULL DEFAULT '[]',
    source_summary_id TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    file_type TEXT NOT NULL,
    category_kind TEXT NOT NULL DEFAULT 'subject',
    category_name TEXT NOT NULL DEFAULT 'General',
    task_id TEXT DEFAULT '',
    task_title TEXT DEFAULT '',
    conversation_id TEXT DEFAULT '',
    conversation_label TEXT DEFAULT '',
    slack_permalink TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL,
    upload_date TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reminders (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    task_id TEXT DEFAULT '',
    title TEXT NOT NULL,
    remind_at TEXT NOT NULL,
    offset_label TEXT NOT NULL DEFAULT '1 day before',
    status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending', 'Completed', 'Dismissed')),
    channel TEXT NOT NULL DEFAULT 'in_app',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS calendar_events (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    event_type TEXT NOT NULL CHECK(event_type IN ('deadline', 'meeting', 'assignment', 'club_event', 'reminder', 'announcement')),
    event_date TEXT NOT NULL,
    event_time TEXT NOT NULL DEFAULT 'All day',
    description TEXT NOT NULL DEFAULT '',
    category_kind TEXT NOT NULL DEFAULT 'subject',
    category_name TEXT NOT NULL DEFAULT 'General',
    task_id TEXT DEFAULT '',
    slack_permalink TEXT NOT NULL DEFAULT '',
    related_docs_json TEXT NOT NULL DEFAULT '[]',
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'info',
    is_read INTEGER NOT NULL DEFAULT 0,
    link_section TEXT NOT NULL DEFAULT 'overview',
    created_at TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def today_iso() -> str:
    return date.today().isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(8)}"


def open_connection(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = open_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        # Safe forward-compatible migrations for existing databases
        user_cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "otp_email" not in user_cols:
            conn.execute("ALTER TABLE users ADD COLUMN otp_email TEXT NOT NULL DEFAULT ''")
        sess_cols = {r["name"] for r in conn.execute("PRAGMA table_info(sessions)").fetchall()}
        if "remember_me" not in sess_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN remember_me INTEGER NOT NULL DEFAULT 0")
        if "session_days" not in sess_cols:
            conn.execute("ALTER TABLE sessions ADD COLUMN session_days INTEGER NOT NULL DEFAULT 1")
        conn.commit()
    finally:
        conn.close()
    try:
        os.chmod(db_path, 0o600)
    except OSError:
        pass


class DatabaseManager:
    """Top-level DB manager for auth & provisioning strictly isolated UserScopedRepo instances."""

    def __init__(self, db_path: Path, secret_key: bytes) -> None:
        self.db_path = db_path
        self.secret_key = secret_key
        init_db(db_path)

    def _conn(self) -> sqlite3.Connection:
        return open_connection(self.db_path)

    def create_user(self, email: str, name: str, password: str) -> dict[str, Any]:
        clean_email = email.strip().lower()
        clean_name = name.strip() or clean_email.split("@")[0]
        if "@" not in clean_email or len(clean_email) < 4:
            raise ValueError("Please provide a valid email address.")
        pw_hash = hash_password(password)
        user_id = new_id("usr")
        ts = now_iso()

        conn = self._conn()
        try:
            existing = conn.execute(
                "SELECT id FROM users WHERE email = ?", (clean_email,)
            ).fetchone()
            if existing:
                raise ValueError("An account with this email already exists.")
            conn.execute(
                """
                INSERT INTO users (id, email, name, password_hash, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, clean_email, clean_name, pw_hash, ts),
            )
            for name_sub, color in DEFAULT_SUBJECTS:
                conn.execute(
                    """
                    INSERT INTO categories (id, user_id, kind, name, color, is_default, created_at)
                    VALUES (?, ?, 'subject', ?, ?, 1, ?)
                    """,
                    (new_id("cat"), user_id, name_sub, color, ts),
                )
            for name_club, color in DEFAULT_CLUBS:
                conn.execute(
                    """
                    INSERT INTO categories (id, user_id, kind, name, color, is_default, created_at)
                    VALUES (?, ?, 'club', ?, ?, 1, ?)
                    """,
                    (new_id("cat"), user_id, name_club, color, ts),
                )
            conn.commit()
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return self._sanitize_user(row)
        finally:
            conn.close()

    def authenticate_user(self, email: str, password: str) -> dict[str, Any] | None:
        clean_email = email.strip().lower()
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?", (clean_email,)
            ).fetchone()
            if not row or not verify_password(password, row["password_hash"]):
                return None
            return self._sanitize_user(row)
        finally:
            conn.close()

    def create_session(self, user_id: str, remember_me: bool = False, days: int | None = None) -> tuple[str, str, int]:
        session_days = days if days is not None else (60 if remember_me else 1)
        session_id = new_id("sess")
        csrf_token = secrets.token_hex(24)
        created = datetime.now(timezone.utc)
        expires = created + timedelta(days=session_days)
        conn = self._conn()
        try:
            conn.execute(
                """
                INSERT INTO sessions (id, user_id, csrf_token, remember_me, session_days, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, user_id, csrf_token, 1 if remember_me else 0, session_days, expires.isoformat(), created.isoformat()),
            )
            conn.commit()
            return session_id, csrf_token, session_days
        finally:
            conn.close()

    def _hash_otp(self, challenge_id: str, otp_code: str) -> str:
        return hmac.new(
            self.secret_key, f"{challenge_id}:{otp_code.strip()}".encode("utf-8"), hashlib.sha256
        ).hexdigest()

    def create_otp_challenge(
        self,
        user_id: str,
        otp_code: str,
        remember_me: bool,
        delivery_mode: str,
        delivery_target: str,
        ttl_minutes: int = 5,
    ) -> dict[str, Any]:
        challenge_id = new_id("otp")
        created = datetime.now(timezone.utc)
        expires = created + timedelta(minutes=ttl_minutes)
        code_hash = self._hash_otp(challenge_id, otp_code)
        conn = self._conn()
        try:
            conn.execute("DELETE FROM otp_challenges WHERE user_id = ?", (user_id,))
            conn.execute(
                """
                INSERT INTO otp_challenges (
                    id, user_id, code_hash, remember_me, delivery_mode, delivery_target, attempts, expires_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    challenge_id,
                    user_id,
                    code_hash,
                    1 if remember_me else 0,
                    delivery_mode,
                    delivery_target,
                    expires.isoformat(),
                    created.isoformat(),
                ),
            )
            conn.commit()
            return {
                "challenge_id": challenge_id,
                "expires_at": expires.isoformat(),
                "expires_in_seconds": ttl_minutes * 60,
                "remember_me": remember_me,
            }
        finally:
            conn.close()

    def get_otp_challenge_meta(self, challenge_id: str) -> dict[str, Any] | None:
        conn = self._conn()
        try:
            row = conn.execute(
                """
                SELECT c.*, u.email, u.name, u.otp_email
                FROM otp_challenges c
                JOIN users u ON u.id = c.user_id
                WHERE c.id = ?
                """,
                (challenge_id,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def verify_otp_challenge(self, challenge_id: str, otp_code: str) -> dict[str, Any]:
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT * FROM otp_challenges WHERE id = ?", (challenge_id,)
            ).fetchone()
            if not row:
                raise ValueError("OTP challenge not found or already used. Please log in again.")
            if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
                conn.execute("DELETE FROM otp_challenges WHERE id = ?", (challenge_id,))
                conn.commit()
                raise ValueError("Gmail OTP code has expired. Please request a new code.")
            if row["attempts"] >= 5:
                conn.execute("DELETE FROM otp_challenges WHERE id = ?", (challenge_id,))
                conn.commit()
                raise ValueError("Too many invalid OTP attempts. Please log in again.")

            expected = row["code_hash"]
            candidate = self._hash_otp(challenge_id, otp_code)
            if not hmac.compare_digest(expected, candidate):
                new_attempts = row["attempts"] + 1
                if new_attempts >= 5:
                    conn.execute("DELETE FROM otp_challenges WHERE id = ?", (challenge_id,))
                    conn.commit()
                    raise ValueError("Too many invalid OTP attempts. Please log in again.")
                conn.execute(
                    "UPDATE otp_challenges SET attempts = ? WHERE id = ?",
                    (new_attempts, challenge_id),
                )
                conn.commit()
                raise ValueError(f"Invalid Gmail OTP code ({5 - new_attempts} attempts remaining).")

            conn.execute("DELETE FROM otp_challenges WHERE id = ?", (challenge_id,))
            conn.commit()
            return {"user_id": row["user_id"], "remember_me": bool(row["remember_me"])}
        finally:
            conn.close()

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        conn = self._conn()
        try:
            row = conn.execute(
                """
                SELECT s.id AS session_id, s.user_id, s.csrf_token, s.remember_me, s.session_days, s.expires_at,
                       u.email, u.name, u.onboarding_completed, u.theme,
                       u.calendar_pref, u.reminder_lead_days, u.browser_notifications
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.id = ?
                """,
                (session_id,),
            ).fetchone()
            if not row:
                return None
            if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
                conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
                conn.commit()
                return None
            return dict(row)
        finally:
            conn.close()

    def revoke_session(self, session_id: str) -> None:
        conn = self._conn()
        try:
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            conn.commit()
        finally:
            conn.close()

    def create_oauth_state(self, user_id: str) -> str:
        state = secrets.token_urlsafe(24)
        created = datetime.now(timezone.utc)
        expires = created + timedelta(minutes=15)
        conn = self._conn()
        try:
            conn.execute(
                "INSERT INTO oauth_states (state, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (state, user_id, expires.isoformat(), created.isoformat()),
            )
            conn.commit()
            return state
        finally:
            conn.close()

    def consume_oauth_state(self, state: str, expected_user_id: str) -> bool:
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT * FROM oauth_states WHERE state = ? AND user_id = ?",
                (state, expected_user_id),
            ).fetchone()
            if not row:
                return False
            conn.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
            conn.commit()
            return datetime.fromisoformat(row["expires_at"]) >= datetime.now(timezone.utc)
        finally:
            conn.close()

    def for_user(self, user_id: str) -> "UserScopedRepo":
        return UserScopedRepo(self.db_path, user_id, self.secret_key)

    @staticmethod
    def _sanitize_user(row: sqlite3.Row) -> dict[str, Any]:
        keys = row.keys()
        otp_email = row["otp_email"] if "otp_email" in keys else ""
        return {
            "id": row["id"],
            "email": row["email"],
            "name": row["name"],
            "onboarding_completed": bool(row["onboarding_completed"]),
            "theme": row["theme"],
            "calendar_pref": row["calendar_pref"],
            "reminder_lead_days": row["reminder_lead_days"],
            "browser_notifications": bool(row["browser_notifications"]),
            "otp_email": otp_email or row["email"],
            "created_at": row["created_at"],
        }


class UserScopedRepo:
    """Strictly user-isolated database access. Every query binds self.user_id."""

    def __init__(self, db_path: Path, user_id: str, secret_key: bytes) -> None:
        if not user_id:
            raise ValueError("Authenticated user_id is required.")
        self.db_path = db_path
        self.user_id = user_id
        self.secret_key = secret_key

    def _conn(self) -> sqlite3.Connection:
        return open_connection(self.db_path)

    # ---- Profile & Settings ----
    def get_profile(self) -> dict[str, Any] | None:
        conn = self._conn()
        try:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (self.user_id,)).fetchone()
            return DatabaseManager._sanitize_user(row) if row else None
        finally:
            conn.close()

    def set_otp_email(self, otp_email: str) -> dict[str, Any] | None:
        clean = validate_otp_email(otp_email)
        conn = self._conn()
        try:
            conn.execute(
                "UPDATE users SET otp_email = ? WHERE id = ?",
                (clean, self.user_id),
            )
            conn.commit()
            return self.get_profile()
        finally:
            conn.close()

    def get_effective_otp_email(self) -> str:
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT email, otp_email FROM users WHERE id = ?", (self.user_id,)
            ).fetchone()
            if not row:
                return ""
            return (row["otp_email"] or "").strip() or row["email"]
        finally:
            conn.close()

    def update_preferences(self, data: dict[str, Any]) -> dict[str, Any] | None:
        allowed_themes = {"dark", "light"}
        allowed_cal = {"day", "week", "month", "agenda"}
        updates: list[str] = []
        params: list[Any] = []

        if "name" in data and str(data["name"]).strip():
            updates.append("name = ?")
            params.append(str(data["name"]).strip()[:80])
        if "theme" in data and data["theme"] in allowed_themes:
            updates.append("theme = ?")
            params.append(data["theme"])
        if "calendar_pref" in data and data["calendar_pref"] in allowed_cal:
            updates.append("calendar_pref = ?")
            params.append(data["calendar_pref"])
        if "reminder_lead_days" in data:
            try:
                days = max(0, min(30, int(data["reminder_lead_days"])))
                updates.append("reminder_lead_days = ?")
                params.append(days)
            except (TypeError, ValueError):
                pass
        if "browser_notifications" in data:
            updates.append("browser_notifications = ?")
            params.append(1 if data["browser_notifications"] else 0)
        if "onboarding_completed" in data:
            updates.append("onboarding_completed = ?")
            params.append(1 if data["onboarding_completed"] else 0)

        if not updates:
            return self.get_profile()

        params.append(self.user_id)
        conn = self._conn()
        try:
            conn.execute(
                f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params
            )
            conn.commit()
            return self.get_profile()
        finally:
            conn.close()

    # ---- Slack Connection (Encrypted Token Never Returned) ----
    def get_slack_connection_public(self) -> dict[str, Any]:
        conn = self._conn()
        try:
            row = conn.execute(
                """
                SELECT id, team_id, team_name, slack_user_id, slack_user_name,
                       scopes, status, last_error, last_synced_at, created_at
                FROM slack_connections
                WHERE user_id = ?
                """,
                (self.user_id,),
            ).fetchone()
            if not row:
                return {
                    "connected": False,
                    "status": "disconnected",
                    "team_name": "",
                    "slack_user_name": "",
                    "scopes": [],
                    "last_error": "",
                    "last_synced_at": "",
                }
            return {
                "connected": row["status"] == "connected",
                "status": row["status"],
                "team_id": row["team_id"],
                "team_name": row["team_name"],
                "slack_user_id": row["slack_user_id"],
                "slack_user_name": row["slack_user_name"],
                "scopes": [s for s in row["scopes"].split(",") if s],
                "last_error": row["last_error"] or "",
                "last_synced_at": row["last_synced_at"] or "",
                "created_at": row["created_at"],
            }
        finally:
            conn.close()

    def save_slack_connection(
        self,
        team_id: str,
        team_name: str,
        slack_user_id: str,
        slack_user_name: str,
        scopes: list[str],
        access_token: str,
    ) -> dict[str, Any]:
        encrypted = encrypt_secret(access_token, self.secret_key)
        ts = now_iso()
        conn = self._conn()
        try:
            conn.execute(
                """
                INSERT INTO slack_connections (
                    id, user_id, team_id, team_name, slack_user_id, slack_user_name,
                    scopes, encrypted_token, status, last_error, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'connected', '', ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    team_id = excluded.team_id,
                    team_name = excluded.team_name,
                    slack_user_id = excluded.slack_user_id,
                    slack_user_name = excluded.slack_user_name,
                    scopes = excluded.scopes,
                    encrypted_token = excluded.encrypted_token,
                    status = 'connected',
                    last_error = ''
                """,
                (
                    new_id("slk"),
                    self.user_id,
                    team_id,
                    team_name,
                    slack_user_id,
                    slack_user_name,
                    ",".join(scopes),
                    encrypted,
                    ts,
                ),
            )
            conn.commit()
            return self.get_slack_connection_public()
        finally:
            conn.close()

    def get_decrypted_slack_token(self) -> str | None:
        conn = self._conn()
        try:
            row = conn.execute(
                "SELECT encrypted_token, status FROM slack_connections WHERE user_id = ?",
                (self.user_id,),
            ).fetchone()
            if not row or not row["encrypted_token"]:
                return None
            return decrypt_secret(row["encrypted_token"], self.secret_key)
        finally:
            conn.close()

    def update_slack_status(self, status: str, last_error: str = "", synced: bool = False) -> None:
        conn = self._conn()
        try:
            if synced:
                conn.execute(
                    """
                    UPDATE slack_connections
                    SET status = ?, last_error = ?, last_synced_at = ?
                    WHERE user_id = ?
                    """,
                    (status, last_error, now_iso(), self.user_id),
                )
            else:
                conn.execute(
                    "UPDATE slack_connections SET status = ?, last_error = ? WHERE user_id = ?",
                    (status, last_error, self.user_id),
                )
            conn.commit()
        finally:
            conn.close()

    def disconnect_slack(self) -> None:
        conn = self._conn()
        try:
            conn.execute("DELETE FROM slack_connections WHERE user_id = ?", (self.user_id,))
            conn.commit()
        finally:
            conn.close()

    # ---- Categories (Subjects, Clubs, Projects) ----
    def list_categories(self) -> list[dict[str, Any]]:
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT * FROM categories WHERE user_id = ? ORDER BY kind, is_default DESC, name ASC",
                (self.user_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def create_category(self, kind: str, name: str, color: str = "#6366f1") -> dict[str, Any]:
        if kind not in ("subject", "club", "project"):
            raise ValueError("Invalid category type.")
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Category name cannot be empty.")
        cat_id = new_id("cat")
        conn = self._conn()
        try:
            conn.execute(
                """
                INSERT INTO categories (id, user_id, kind, name, color, is_default, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                (cat_id, self.user_id, kind, clean_name[:60], color, now_iso()),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM categories WHERE id = ? AND user_id = ?",
                (cat_id, self.user_id),
            ).fetchone()
            return dict(row)
        except sqlite3.IntegrityError:
            raise ValueError(f"{clean_name} already exists in {kind}s.")
        finally:
            conn.close()

    def delete_category(self, category_id: str) -> bool:
        conn = self._conn()
        try:
            cur = conn.execute(
                "DELETE FROM categories WHERE id = ? AND user_id = ?",
                (category_id, self.user_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

    # ---- Conversations & AI Summaries ----
    def upsert_conversation(
        self,
        channel_id: str,
        channel_name: str,
        message_ts: str,
        sender_name: str,
        raw_text: str,
        slack_permalink: str,
        message_date: str,
        thread_ts: str = "",
        is_demo: bool = False,
    ) -> str:
        conn = self._conn()
        try:
            existing = conn.execute(
                """
                SELECT id FROM slack_conversations
                WHERE user_id = ? AND channel_id = ? AND message_ts = ?
                """,
                (self.user_id, channel_id, message_ts),
            ).fetchone()
            if existing:
                return existing["id"]
            conv_id = new_id("conv")
            conn.execute(
                """
                INSERT INTO slack_conversations (
                    id, user_id, channel_id, channel_name, message_ts, thread_ts,
                    sender_name, raw_text, slack_permalink, message_date, is_demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    conv_id,
                    self.user_id,
                    channel_id,
                    channel_name,
                    message_ts,
                    thread_ts,
                    sender_name,
                    raw_text,
                    slack_permalink,
                    message_date,
                    1 if is_demo else 0,
                    now_iso(),
                ),
            )
            conn.commit()
            return conv_id
        finally:
            conn.close()

    def save_ai_summary(self, summary: dict[str, Any], conversation_id: str, is_demo: bool = False) -> str:
        conn = self._conn()
        try:
            existing = conn.execute(
                "SELECT id FROM ai_summaries WHERE user_id = ? AND conversation_id = ?",
                (self.user_id, conversation_id),
            ).fetchone()
            if existing:
                return existing["id"]
            sum_id = new_id("sum")
            conn.execute(
                """
                INSERT INTO ai_summaries (
                    id, user_id, conversation_id, title, short_summary, bullets_json,
                    decisions_json, instructions_json, assigned_tasks_json, deadlines_json,
                    suggested_category_kind, suggested_category_name, is_announcement,
                    engine_used, slack_permalink, is_demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sum_id,
                    self.user_id,
                    conversation_id,
                    summary["title"],
                    summary["short_summary"],
                    json.dumps(summary.get("bullets", [])),
                    json.dumps(summary.get("decisions", [])),
                    json.dumps(summary.get("instructions", [])),
                    json.dumps(summary.get("assigned_tasks", [])),
                    json.dumps(summary.get("deadlines", [])),
                    summary.get("suggested_category_kind", "subject"),
                    summary.get("suggested_category_name", "General"),
                    1 if summary.get("is_announcement") else 0,
                    summary.get("engine_used", "Local Extraction"),
                    summary.get("slack_permalink", ""),
                    1 if is_demo else 0,
                    now_iso(),
                ),
            )
            conn.commit()
            return sum_id
        finally:
            conn.close()

    def list_summaries(self) -> list[dict[str, Any]]:
        conn = self._conn()
        try:
            rows = conn.execute(
                """
                SELECT s.*, c.channel_name, c.sender_name, c.raw_text, c.message_date
                FROM ai_summaries s
                LEFT JOIN slack_conversations c
                    ON c.id = s.conversation_id AND c.user_id = s.user_id
                WHERE s.user_id = ?
                ORDER BY COALESCE(c.message_date, s.created_at) DESC
                """,
                (self.user_id,),
            ).fetchall()
            out = []
            for r in rows:
                item = dict(r)
                item["bullets"] = json.loads(item.pop("bullets_json") or "[]")
                item["decisions"] = json.loads(item.pop("decisions_json") or "[]")
                item["instructions"] = json.loads(item.pop("instructions_json") or "[]")
                item["assigned_tasks"] = json.loads(item.pop("assigned_tasks_json") or "[]")
                item["deadlines"] = json.loads(item.pop("deadlines_json") or "[]")
                item["is_announcement"] = bool(item["is_announcement"])
                item["is_demo"] = bool(item["is_demo"])
                out.append(item)
            return out
        finally:
            conn.close()

    # ---- Tasks ----
    def refresh_overdue_statuses(self) -> None:
        today = today_iso()
        conn = self._conn()
        try:
            conn.execute(
                """
                UPDATE tasks
                SET status = 'Overdue', updated_at = ?
                WHERE user_id = ?
                  AND status IN ('Pending', 'In Progress')
                  AND deadline != ''
                  AND deadline < ?
                """,
                (now_iso(), self.user_id, today),
            )
            conn.commit()
        finally:
            conn.close()

    def list_tasks(self) -> list[dict[str, Any]]:
        self.refresh_overdue_statuses()
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE user_id = ? ORDER BY CASE status WHEN 'Overdue' THEN 0 WHEN 'In Progress' THEN 1 WHEN 'Pending' THEN 2 ELSE 3 END, CASE WHEN deadline = '' THEN '9999-12-31' ELSE deadline END ASC",
                (self.user_id,),
            ).fetchall()
            return [self._deserialize_task(r) for r in rows]
        finally:
            conn.close()

    def create_task(self, data: dict[str, Any]) -> dict[str, Any]:
        title = str(data.get("title", "")).strip()
        if not title:
            raise ValueError("Task title is required.")
        bullets = data.get("bullets", [])
        if isinstance(bullets, str):
            bullets = [b.strip(" -•") for b in bullets.splitlines() if b.strip()]
        deadline = str(data.get("deadline", "") or "").strip()
        deadline_label = str(data.get("deadline_label", "") or (deadline if deadline else "Not specified"))
        priority = data.get("priority", "Medium")
        if priority not in ("High", "Medium", "Low"):
            priority = "Medium"
        status = data.get("status", "Pending")
        if status not in ("Pending", "In Progress", "Completed", "Overdue"):
            status = "Pending"
        if deadline and deadline < today_iso() and status != "Completed":
            status = "Overdue"

        task_id = new_id("tsk")
        ts = now_iso()
        creation_date = str(data.get("creation_date") or today_iso())
        is_demo = 1 if data.get("is_demo") else 0

        conn = self._conn()
        try:
            conn.execute(
                """
                INSERT INTO tasks (
                    id, user_id, title, bullets_json, category_kind, category_name,
                    assigned_person, creation_date, deadline, deadline_label, priority,
                    status, slack_permalink, related_docs_json, source_summary_id,
                    is_demo, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_id,
                    self.user_id,
                    title[:180],
                    json.dumps(bullets),
                    data.get("category_kind", "subject"),
                    data.get("category_name", "General"),
                    str(data.get("assigned_person") or "Not specified"),
                    creation_date,
                    deadline,
                    deadline_label,
                    priority,
                    status,
                    str(data.get("slack_permalink") or ""),
                    json.dumps(data.get("related_docs", [])),
                    str(data.get("source_summary_id") or ""),
                    is_demo,
                    ts,
                    ts,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, self.user_id),
            ).fetchone()
            task_obj = self._deserialize_task(row)
        finally:
            conn.close()

        # Auto-create calendar event and reminder when explicit ISO deadline exists
        if deadline and len(deadline) == 10 and not data.get("skip_auto_events"):
            self.create_calendar_event(
                {
                    "title": f"Deadline: {title}",
                    "event_type": "deadline",
                    "event_date": deadline,
                    "event_time": "Due",
                    "description": "\n".join(bullets) if bullets else title,
                    "category_kind": task_obj["category_kind"],
                    "category_name": task_obj["category_name"],
                    "task_id": task_id,
                    "slack_permalink": task_obj["slack_permalink"],
                    "related_docs": task_obj["related_docs"],
                    "is_demo": bool(is_demo),
                }
            )
            self._create_auto_reminder_for_task(task_obj)

        return task_obj

    def _create_auto_reminder_for_task(self, task: dict[str, Any]) -> None:
        if not task.get("deadline"):
            return
        profile = self.get_profile()
        lead_days = profile["reminder_lead_days"] if profile else 1
        try:
            due = date.fromisoformat(task["deadline"])
        except ValueError:
            return
        remind_day = max(date.today(), due - timedelta(days=lead_days))
        label = "On deadline day" if lead_days == 0 else (f"{lead_days} day before" if lead_days == 1 else f"{lead_days} days before")
        self.create_reminder(
            {
                "task_id": task["id"],
                "title": f"Upcoming deadline: {task['title']} (Due {task['deadline']})",
                "remind_at": remind_day.isoformat(),
                "offset_label": label,
                "is_demo": task.get("is_demo", False),
            }
        )

    def update_task(self, task_id: str, data: dict[str, Any]) -> dict[str, Any] | None:
        conn = self._conn()
        try:
            existing = conn.execute(
                "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, self.user_id),
            ).fetchone()
            if not existing:
                return None

            fields: list[str] = ["updated_at = ?"]
            params: list[Any] = [now_iso()]

            if "title" in data and str(data["title"]).strip():
                fields.append("title = ?")
                params.append(str(data["title"]).strip()[:180])
            if "bullets" in data:
                bullets = data["bullets"]
                if isinstance(bullets, str):
                    bullets = [b.strip(" -•") for b in bullets.splitlines() if b.strip()]
                fields.append("bullets_json = ?")
                params.append(json.dumps(bullets))
            if "category_kind" in data:
                fields.append("category_kind = ?")
                params.append(str(data["category_kind"]))
            if "category_name" in data:
                fields.append("category_name = ?")
                params.append(str(data["category_name"]))
            if "assigned_person" in data:
                fields.append("assigned_person = ?")
                params.append(str(data["assigned_person"]) or "Not specified")
            if "deadline" in data:
                dl = str(data["deadline"] or "").strip()
                fields.append("deadline = ?")
                params.append(dl)
                fields.append("deadline_label = ?")
                params.append(str(data.get("deadline_label") or (dl if dl else "Not specified")))
            if "priority" in data and data["priority"] in ("High", "Medium", "Low"):
                fields.append("priority = ?")
                params.append(data["priority"])
            if "status" in data and data["status"] in ("Pending", "In Progress", "Completed", "Overdue"):
                fields.append("status = ?")
                params.append(data["status"])

            params.extend([task_id, self.user_id])
            conn.execute(
                f"UPDATE tasks SET {', '.join(fields)} WHERE id = ? AND user_id = ?",
                params,
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ? AND user_id = ?",
                (task_id, self.user_id),
            ).fetchone()
            return self._deserialize_task(row)
        finally:
            conn.close()

    def delete_task(self, task_id: str) -> bool:
        conn = self._conn()
        try:
            conn.execute("DELETE FROM reminders WHERE task_id = ? AND user_id = ?", (task_id, self.user_id))
            conn.execute("DELETE FROM calendar_events WHERE task_id = ? AND user_id = ?", (task_id, self.user_id))
            cur = conn.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, self.user_id))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

    @staticmethod
    def _deserialize_task(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["bullets"] = json.loads(item.pop("bullets_json") or "[]")
        item["related_docs"] = json.loads(item.pop("related_docs_json") or "[]")
        item["is_demo"] = bool(item["is_demo"])
        return item

    # ---- Documents ----
    def create_document(self, data: dict[str, Any]) -> dict[str, Any]:
        doc_id = new_id("doc")
        conn = self._conn()
        try:
            # Avoid duplicate identical URL+name entries for the same user
            existing = conn.execute(
                "SELECT * FROM documents WHERE user_id = ? AND url = ? AND name = ?",
                (self.user_id, str(data["url"]), str(data["name"])),
            ).fetchone()
            if existing:
                res = dict(existing)
                res["is_demo"] = bool(res["is_demo"])
                return res
            conn.execute(
                """
                INSERT INTO documents (
                    id, user_id, name, file_type, category_kind, category_name,
                    task_id, task_title, conversation_id, conversation_label,
                    slack_permalink, url, upload_date, is_demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc_id,
                    self.user_id,
                    str(data["name"])[:180],
                    str(data.get("file_type", "Website Link")),
                    str(data.get("category_kind", "subject")),
                    str(data.get("category_name", "General")),
                    str(data.get("task_id", "")),
                    str(data.get("task_title", "")),
                    str(data.get("conversation_id", "")),
                    str(data.get("conversation_label", "")),
                    str(data.get("slack_permalink", "")),
                    str(data["url"]),
                    str(data.get("upload_date") or today_iso()),
                    1 if data.get("is_demo") else 0,
                    now_iso(),
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM documents WHERE id = ? AND user_id = ?",
                (doc_id, self.user_id),
            ).fetchone()
            res = dict(row)
            res["is_demo"] = bool(res["is_demo"])
            return res
        finally:
            conn.close()

    def list_documents(self) -> list[dict[str, Any]]:
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT * FROM documents WHERE user_id = ? ORDER BY upload_date DESC, created_at DESC",
                (self.user_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["is_demo"] = bool(d["is_demo"])
                out.append(d)
            return out
        finally:
            conn.close()

    def delete_document(self, doc_id: str) -> bool:
        conn = self._conn()
        try:
            cur = conn.execute(
                "DELETE FROM documents WHERE id = ? AND user_id = ?",
                (doc_id, self.user_id),
            )
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

    # ---- Reminders & Notifications ----
    def create_reminder(self, data: dict[str, Any]) -> dict[str, Any]:
        rem_id = new_id("rem")
        title = str(data.get("title", "")).strip()
        if not title:
            raise ValueError("Reminder title is required.")
        remind_at = str(data.get("remind_at") or today_iso())
        offset_label = str(data.get("offset_label") or "Custom")
        is_demo = 1 if data.get("is_demo") else 0

        conn = self._conn()
        try:
            conn.execute(
                """
                INSERT INTO reminders (
                    id, user_id, task_id, title, remind_at, offset_label,
                    status, channel, is_demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?, ?)
                """,
                (
                    rem_id,
                    self.user_id,
                    str(data.get("task_id", "")),
                    title[:180],
                    remind_at,
                    offset_label,
                    str(data.get("channel", "in_app")),
                    is_demo,
                    now_iso(),
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM reminders WHERE id = ? AND user_id = ?",
                (rem_id, self.user_id),
            ).fetchone()
            res = dict(row)
            res["is_demo"] = bool(res["is_demo"])
            return res
        finally:
            conn.close()

    def list_reminders(self) -> list[dict[str, Any]]:
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT * FROM reminders WHERE user_id = ? ORDER BY CASE status WHEN 'Pending' THEN 0 ELSE 1 END, remind_at ASC",
                (self.user_id,),
            ).fetchall()
            out = []
            for r in rows:
                item = dict(r)
                item["is_demo"] = bool(item["is_demo"])
                out.append(item)
            return out
        finally:
            conn.close()

    def update_reminder_status(self, reminder_id: str, status: str) -> dict[str, Any] | None:
        if status not in ("Pending", "Completed", "Dismissed"):
            raise ValueError("Invalid reminder status.")
        conn = self._conn()
        try:
            conn.execute(
                "UPDATE reminders SET status = ? WHERE id = ? AND user_id = ?",
                (status, reminder_id, self.user_id),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM reminders WHERE id = ? AND user_id = ?",
                (reminder_id, self.user_id),
            ).fetchone()
            if not row:
                return None
            res = dict(row)
            res["is_demo"] = bool(res["is_demo"])
            return res
        finally:
            conn.close()

    # ---- Calendar Events ----
    def create_calendar_event(self, data: dict[str, Any]) -> dict[str, Any]:
        ev_id = new_id("evt")
        ev_type = data.get("event_type", "deadline")
        if ev_type not in ("deadline", "meeting", "assignment", "club_event", "reminder", "announcement"):
            ev_type = "deadline"
        conn = self._conn()
        try:
            conn.execute(
                """
                INSERT INTO calendar_events (
                    id, user_id, title, event_type, event_date, event_time,
                    description, category_kind, category_name, task_id,
                    slack_permalink, related_docs_json, is_demo, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev_id,
                    self.user_id,
                    str(data["title"])[:180],
                    ev_type,
                    str(data["event_date"]),
                    str(data.get("event_time") or "All day"),
                    str(data.get("description") or ""),
                    str(data.get("category_kind") or "subject"),
                    str(data.get("category_name") or "General"),
                    str(data.get("task_id") or ""),
                    str(data.get("slack_permalink") or ""),
                    json.dumps(data.get("related_docs", [])),
                    1 if data.get("is_demo") else 0,
                    now_iso(),
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM calendar_events WHERE id = ? AND user_id = ?",
                (ev_id, self.user_id),
            ).fetchone()
            return self._deserialize_event(row)
        finally:
            conn.close()

    def list_calendar_events(self) -> list[dict[str, Any]]:
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT * FROM calendar_events WHERE user_id = ? ORDER BY event_date ASC, event_time ASC",
                (self.user_id,),
            ).fetchall()
            return [self._deserialize_event(r) for r in rows]
        finally:
            conn.close()

    @staticmethod
    def _deserialize_event(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["related_docs"] = json.loads(item.pop("related_docs_json") or "[]")
        item["is_demo"] = bool(item["is_demo"])
        return item

    # ---- Notifications ----
    def push_notification(self, title: str, body: str, kind: str = "info", link_section: str = "overview") -> None:
        conn = self._conn()
        try:
            conn.execute(
                """
                INSERT INTO notifications (id, user_id, title, body, kind, is_read, link_section, created_at)
                VALUES (?, ?, ?, ?, ?, 0, ?, ?)
                """,
                (new_id("ntf"), self.user_id, title, body, kind, link_section, now_iso()),
            )
            conn.commit()
        finally:
            conn.close()

    def list_notifications(self) -> list[dict[str, Any]]:
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 30",
                (self.user_id,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["is_read"] = bool(d["is_read"])
                out.append(d)
            return out
        finally:
            conn.close()

    def mark_notifications_read(self) -> None:
        conn = self._conn()
        try:
            conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (self.user_id,))
            conn.commit()
        finally:
            conn.close()

    # ---- Data Purge & Deletion ----
    def clear_demo_data(self) -> None:
        conn = self._conn()
        try:
            for table in ("calendar_events", "reminders", "documents", "tasks", "ai_summaries", "slack_conversations"):
                conn.execute(f"DELETE FROM {table} WHERE user_id = ? AND is_demo = 1", (self.user_id,))
            conn.commit()
        finally:
            conn.close()

    def purge_all_synced_data(self) -> None:
        conn = self._conn()
        try:
            for table in (
                "notifications",
                "calendar_events",
                "reminders",
                "documents",
                "tasks",
                "ai_summaries",
                "slack_conversations",
                "slack_connections",
                "otp_challenges",
            ):
                conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (self.user_id,))
            conn.execute("DELETE FROM categories WHERE user_id = ? AND is_default = 0", (self.user_id,))
            conn.commit()
        finally:
            conn.close()

    def revoke_all_user_sessions(self) -> None:
        conn = self._conn()
        try:
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (self.user_id,))
            conn.commit()
        finally:
            conn.close()

    def delete_account_permanently(self) -> None:
        conn = self._conn()
        try:
            conn.execute("DELETE FROM users WHERE id = ?", (self.user_id,))
            conn.commit()
        finally:
            conn.close()
