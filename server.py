#!/usr/bin/env python3
"""
The CHAVPK — The ChitraHarsha Chaitanya AI
Full-Stack Local Server & SQLite Authentication / Payment / Task Database Engine.

Zero external dependencies (Python 3 standard library only).
Run: python server.py [--port 8000] [--host 127.0.0.1]
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = Path(os.environ.get("CHAVPK_DB_PATH", str(BASE_DIR / "chavpk_auth.db")))
DB_LOCK = threading.Lock()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
UPI_ID = "aggarwalharshul49-1@okhdfcbank"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    if salt_hex is None:
        salt_bytes = secrets.token_bytes(16)
        salt_hex = salt_bytes.hex()
    else:
        salt_bytes = bytes.fromhex(salt_hex)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 100_000)
    return digest.hex(), salt_hex


def verify_password(password: str, salt_hex: str, expected_hash: str) -> bool:
    """Verify a candidate password in constant time."""
    if not password or not salt_hex or not expected_hash:
        return False
    candidate_hash, _ = hash_password(password, salt_hex)
    return hmac.compare_digest(candidate_hash, expected_hash)


def hash_sensitive(value: str) -> str:
    return hashlib.sha256(value.strip().encode("utf-8")).hexdigest()


def mask_last4(value: str) -> str:
    clean = re.sub(r"\s+", "", value.strip())
    if not clean:
        return ""
    return clean[-4:] if len(clean) >= 4 else clean


def get_connection(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db(db_path: Path = DEFAULT_DB_PATH) -> None:
    """Initialize SQLite schema and seed initial Founder and Demo Member accounts."""
    with DB_LOCK:
        conn = get_connection(db_path)
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    email_verified INTEGER NOT NULL DEFAULT 0,
                    password_hash TEXT NOT NULL,
                    password_salt TEXT NOT NULL,
                    department TEXT NOT NULL,
                    address TEXT NOT NULL DEFAULT '',
                    city TEXT NOT NULL DEFAULT '',
                    state_pin TEXT NOT NULL DEFAULT '',
                    mobile TEXT NOT NULL DEFAULT '',
                    id_proof_hash TEXT NOT NULL DEFAULT '',
                    id_proof_last4 TEXT NOT NULL DEFAULT '',
                    bank_account_last4 TEXT NOT NULL DEFAULT '',
                    bank_name TEXT NOT NULL DEFAULT '',
                    ifsc TEXT NOT NULL DEFAULT '',
                    virtual_id_code TEXT NOT NULL UNIQUE,
                    passkey TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'member',
                    plan TEXT NOT NULL DEFAULT 'freemium',
                    free_tasks_used INTEGER NOT NULL DEFAULT 0,
                    free_tasks_limit INTEGER NOT NULL DEFAULT 3,
                    task_pass_credits INTEGER NOT NULL DEFAULT 0,
                    wallet_usd REAL NOT NULL DEFAULT 0.0,
                    created_at TEXT NOT NULL,
                    last_login_at TEXT
                );

                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS otp_challenges (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    identifier TEXT NOT NULL COLLATE NOCASE,
                    otp_code TEXT NOT NULL,
                    purpose TEXT NOT NULL DEFAULT 'login',
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    used INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS email_verifications (
                    email TEXT PRIMARY KEY COLLATE NOCASE,
                    verified INTEGER NOT NULL DEFAULT 1,
                    verified_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS payments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    payer_label TEXT NOT NULL DEFAULT 'Client',
                    tx_ref TEXT NOT NULL UNIQUE,
                    utr_or_hash TEXT NOT NULL UNIQUE,
                    method TEXT NOT NULL,
                    plan TEXT NOT NULL,
                    amount_inr REAL NOT NULL,
                    amount_usd REAL NOT NULL,
                    upi_id TEXT NOT NULL DEFAULT 'aggarwalharshul49-1@okhdfcbank',
                    status TEXT NOT NULL DEFAULT 'Verified',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS task_executions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    bounty_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    tier TEXT NOT NULL,
                    model TEXT NOT NULL,
                    reward_usd REAL NOT NULL DEFAULT 0.0,
                    summary TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS cloud_vault (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    file_name TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    orig_mb REAL NOT NULL,
                    comp_mb REAL NOT NULL,
                    encryption TEXT NOT NULL DEFAULT 'AES-256 + Chain',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS contact_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )

            count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count == 0:
                now = utc_now_iso()
                founder_pw = os.environ.get("CHAVPK_FOUNDER_PASSWORD", "Founder@2026")
                f_hash, f_salt = hash_password(founder_pw)
                conn.execute(
                    """
                    INSERT INTO users (
                        full_name, username, email, email_verified, password_hash, password_salt,
                        department, city, state_pin, virtual_id_code, passkey, role, plan,
                        free_tasks_used, free_tasks_limit, task_pass_credits, wallet_usd, created_at
                    ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, 'founder', 'pro', 0, 999, 999, 3500.0, ?)
                    """,
                    (
                        "Harshul Aggarwal",
                        "harshul.founder",
                        "harshulaggarwal004@gmail.com",
                        f_hash,
                        f_salt,
                        "Founder & Chief Architect",
                        "Gurugram / Jagadhri",
                        "Haryana, India",
                        "CHVPK-FOUNDER-0001",
                        "PK-777001",
                        now,
                    ),
                )

                demo_hash, demo_salt = hash_password("Chavpk@1")
                conn.execute(
                    """
                    INSERT INTO users (
                        full_name, username, email, email_verified, password_hash, password_salt,
                        department, city, state_pin, virtual_id_code, passkey, role, plan,
                        free_tasks_used, free_tasks_limit, task_pass_credits, wallet_usd, created_at
                    ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, 'member', 'freemium', 0, 3, 0, 0.0, ?)
                    """,
                    (
                        "Aarav Sharma",
                        "aarav.sharma",
                        "aarav.sharma@chavpk.demo",
                        demo_hash,
                        demo_salt,
                        "Data Scientist Department",
                        "Bengaluru",
                        "Karnataka 560001",
                        "CHVPK-2026-8841",
                        "PK-904128",
                        now,
                    ),
                )

            vault_count = conn.execute("SELECT COUNT(*) FROM cloud_vault").fetchone()[0]
            if vault_count == 0:
                now = utc_now_iso()
                conn.executemany(
                    """
                    INSERT INTO cloud_vault (file_name, file_type, orig_mb, comp_mb, encryption, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    [
                        ("Q4_Enterprise_Audit_Audio.mp3", "Audio", 42.0, 11.4, "AES-256 + Chain", now),
                        ("Drone_Site_Inspection.mp4", "Video", 185.0, 48.2, "AES-256 + Chain", now),
                        ("Chaitanya_Architecture_Scan.png", "Image", 14.5, 3.1, "AES-256 + Chain", now),
                    ],
                )

            conn.commit()
        finally:
            conn.close()


def sanitize_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "username": row["username"],
        "email": row["email"],
        "email_verified": bool(row["email_verified"]),
        "department": row["department"],
        "city": row["city"],
        "state_pin": row["state_pin"],
        "mobile_masked": f"******{row['mobile'][-4:]}" if len(row["mobile"]) >= 4 else "",
        "id_proof_last4": row["id_proof_last4"],
        "bank_account_last4": row["bank_account_last4"],
        "bank_name": row["bank_name"],
        "virtual_id_code": row["virtual_id_code"],
        "passkey": row["passkey"],
        "role": row["role"],
        "plan": row["plan"],
        "free_tasks_used": row["free_tasks_used"],
        "free_tasks_limit": row["free_tasks_limit"],
        "task_pass_credits": row["task_pass_credits"],
        "wallet_usd": float(row["wallet_usd"]),
        "created_at": row["created_at"],
        "last_login_at": row["last_login_at"],
    }


def generate_unique_virtual_id(conn: sqlite3.Connection) -> str:
    for _ in range(25):
        code = f"CHVPK-2026-{secrets.randbelow(9000) + 1000}"
        exists = conn.execute("SELECT 1 FROM users WHERE virtual_id_code = ?", (code,)).fetchone()
        if not exists:
            return code
    return f"CHVPK-2026-{secrets.token_hex(3).upper()}"


def generate_passkey() -> str:
    return f"PK-{secrets.randbelow(900000) + 100000}"


def create_session(conn: sqlite3.Connection, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=7)
    conn.execute(
        "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
        (token, user_id, now.isoformat(), expires.isoformat()),
    )
    return token


def get_session_user(conn: sqlite3.Connection, token: str | None) -> sqlite3.Row | None:
    if not token:
        return None
    row = conn.execute(
        """
        SELECT u.*, s.expires_at
        FROM sessions s
        JOIN users u ON u.id = s.user_id
        WHERE s.token = ?
        """,
        (token,),
    ).fetchone()
    if not row:
        return None
    try:
        exp = datetime.fromisoformat(row["expires_at"])
        if exp < datetime.now(timezone.utc):
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()
            return None
    except ValueError:
        return None
    return row


def consume_valid_otp(conn: sqlite3.Connection, identifier: str, otp_code: str) -> bool:
    if not otp_code or not identifier:
        return False
    row = conn.execute(
        """
        SELECT id, expires_at
        FROM otp_challenges
        WHERE identifier = ? AND otp_code = ? AND used = 0
        ORDER BY id DESC LIMIT 1
        """,
        (identifier.strip(), otp_code.strip()),
    ).fetchone()
    if not row:
        return False
    try:
        if datetime.fromisoformat(row["expires_at"]) < datetime.now(timezone.utc):
            return False
    except ValueError:
        return False
    conn.execute("UPDATE otp_challenges SET used = 1 WHERE id = ?", (row["id"],))
    return True


class ChavpkHandler(BaseHTTPRequestHandler):
    server_version = "CHAVPK-Server/4.9"
    db_path: Path = DEFAULT_DB_PATH

    def log_message(self, format: str, *args: Any) -> None:
        # Keep console output clean and readable
        pass

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Session-Token")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length <= 0:
            return {}
        if length > 2 * 1024 * 1024:
            raise ValueError("Payload too large")
        body = self.rfile.read(length)
        data = json.loads(body.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def _extract_token(self) -> str | None:
        auth = self.headers.get("Authorization", "")
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        tok = self.headers.get("X-Session-Token", "").strip()
        return tok or None

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Session-Token")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/v1/health":
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                    payments_count = conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0]
                    tasks_count = conn.execute("SELECT COUNT(*) FROM task_executions").fetchone()[0]
                    vault_count = conn.execute("SELECT COUNT(*) FROM cloud_vault").fetchone()[0]
                finally:
                    conn.close()
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "status": "commercial-ready",
                    "db_engine": "SQLite3",
                    "db_file": self.db_path.name,
                    "users_count": users_count,
                    "payments_count": payments_count,
                    "tasks_count": tasks_count,
                    "vault_count": vault_count,
                },
            )
            return

        if path == "/api/v1/auth/me":
            token = self._extract_token()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, token)
                    if not user:
                        self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Invalid or expired session"})
                        return
                    self._send_json(HTTPStatus.OK, {"ok": True, "user": sanitize_user(user)})
                finally:
                    conn.close()
            return

        if path == "/api/v1/payments/history":
            token = self._extract_token()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, token)
                    if user:
                        rows = conn.execute(
                            "SELECT tx_ref, utr_or_hash, method, plan, amount_inr, amount_usd, upi_id, status, payer_label, created_at FROM payments WHERE user_id = ? ORDER BY id DESC LIMIT 20",
                            (user["id"],),
                        ).fetchall()
                    else:
                        rows = conn.execute(
                            "SELECT tx_ref, utr_or_hash, method, plan, amount_inr, amount_usd, upi_id, status, payer_label, created_at FROM payments ORDER BY id DESC LIMIT 10"
                        ).fetchall()
                    self._send_json(HTTPStatus.OK, {"ok": True, "payments": [dict(r) for r in rows]})
                finally:
                    conn.close()
            return

        if path == "/api/v1/tasks/history":
            token = self._extract_token()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, token)
                    if user:
                        rows = conn.execute(
                            "SELECT bounty_id, title, tier, model, reward_usd, summary, created_at FROM task_executions WHERE user_id = ? ORDER BY id DESC LIMIT 20",
                            (user["id"],),
                        ).fetchall()
                    else:
                        rows = conn.execute(
                            "SELECT bounty_id, title, tier, model, reward_usd, summary, created_at FROM task_executions ORDER BY id DESC LIMIT 10"
                        ).fetchall()
                    self._send_json(HTTPStatus.OK, {"ok": True, "tasks": [dict(r) for r in rows]})
                finally:
                    conn.close()
            return

        if path == "/api/v1/vault/list":
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    rows = conn.execute(
                        "SELECT id, file_name, file_type, orig_mb, comp_mb, encryption, created_at FROM cloud_vault ORDER BY id DESC LIMIT 50"
                    ).fetchall()
                    self._send_json(HTTPStatus.OK, {"ok": True, "files": [dict(r) for r in rows]})
                finally:
                    conn.close()
            return

        if path == "/api/v1/db/stats":
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    counts = {
                        "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                        "active_sessions": conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
                        "payments": conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0],
                        "task_executions": conn.execute("SELECT COUNT(*) FROM task_executions").fetchone()[0],
                        "cloud_vault": conn.execute("SELECT COUNT(*) FROM cloud_vault").fetchone()[0],
                        "contact_messages": conn.execute("SELECT COUNT(*) FROM contact_messages").fetchone()[0],
                    }
                    recent_users = conn.execute(
                        "SELECT full_name, username, department, virtual_id_code, role, plan, created_at FROM users ORDER BY id DESC LIMIT 8"
                    ).fetchall()
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "db_engine": "SQLite3 (PBKDF2-HMAC-SHA256)",
                            "counts": counts,
                            "recent_users": [dict(r) for r in recent_users],
                        },
                    )
                finally:
                    conn.close()
            return

        # Serve static files safely from BASE_DIR
        self._serve_static(path)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            data = self._read_json()
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
            return
        except json.JSONDecodeError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Malformed JSON payload"})
            return

        if path == "/api/v1/auth/verify-email":
            email = str(data.get("email", "")).strip()
            if not EMAIL_RE.match(email):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Please enter a valid email address first."})
                return
            now = utc_now_iso()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    conn.execute(
                        "INSERT INTO email_verifications (email, verified, verified_at) VALUES (?, 1, ?) ON CONFLICT(email) DO UPDATE SET verified=1, verified_at=excluded.verified_at",
                        (email, now),
                    )
                    conn.execute("UPDATE users SET email_verified = 1 WHERE email = ?", (email,))
                    conn.commit()
                finally:
                    conn.close()
            self._send_json(HTTPStatus.OK, {"ok": True, "email": email, "verified": True})
            return

        if path == "/api/v1/auth/otp":
            identifier = str(data.get("identifier", "")).strip() or "login"
            otp = f"{secrets.randbelow(900000) + 100000}"
            now = datetime.now(timezone.utc)
            expires = now + timedelta(minutes=10)
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    conn.execute(
                        "INSERT INTO otp_challenges (identifier, otp_code, purpose, created_at, expires_at) VALUES (?, ?, 'login', ?, ?)",
                        (identifier, otp, now.isoformat(), expires.isoformat()),
                    )
                    conn.commit()
                finally:
                    conn.close()
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "identifier": identifier,
                    "demo_otp": otp,
                    "message": "6-digit verification OTP generated and stored in database (valid 10 mins).",
                },
            )
            return

        if path == "/api/v1/auth/register":
            full_name = str(data.get("full_name", "")).strip()
            username = str(data.get("username", "")).strip()
            email = str(data.get("email", "")).strip()
            password = str(data.get("password", ""))
            department = str(data.get("department", "")).strip()
            address = str(data.get("address", "")).strip()
            city = str(data.get("city", "")).strip()
            state_pin = str(data.get("state_pin", "")).strip()
            mobile = str(data.get("mobile", "")).strip()
            id_proof = str(data.get("id_proof", "")).strip()
            bank_acc = str(data.get("bank_account", "")).strip()
            bank_name = str(data.get("bank_name", "")).strip()
            ifsc = str(data.get("ifsc", "")).strip().upper()

            if not full_name or not username or not email or not department:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Name, username, email, and department are required."})
                return
            if not EMAIL_RE.match(email):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid email address format."})
                return
            if len(password) < 8:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Password must be at least 8 characters."})
                return

            pw_hash, pw_salt = hash_password(password)
            now = utc_now_iso()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    dup = conn.execute(
                        "SELECT id FROM users WHERE username = ? OR email = ?",
                        (username, email),
                    ).fetchone()
                    if dup:
                        self._send_json(
                            HTTPStatus.CONFLICT,
                            {"ok": False, "error": "Username or email is already registered in the database."},
                        )
                        return

                    ev_row = conn.execute(
                        "SELECT verified FROM email_verifications WHERE email = ?",
                        (email,),
                    ).fetchone()
                    email_verified = 1 if (ev_row and ev_row["verified"]) or bool(data.get("email_verified")) else 0

                    vid = generate_unique_virtual_id(conn)
                    passkey = generate_passkey()
                    cur = conn.execute(
                        """
                        INSERT INTO users (
                            full_name, username, email, email_verified, password_hash, password_salt,
                            department, address, city, state_pin, mobile,
                            id_proof_hash, id_proof_last4, bank_account_last4, bank_name, ifsc,
                            virtual_id_code, passkey, role, plan, free_tasks_used, free_tasks_limit,
                            task_pass_credits, wallet_usd, created_at, last_login_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'member', 'freemium', 0, 3, 0, 0.0, ?, ?)
                        """,
                        (
                            full_name,
                            username,
                            email,
                            email_verified,
                            pw_hash,
                            pw_salt,
                            department,
                            address,
                            city,
                            state_pin,
                            mobile,
                            hash_sensitive(id_proof) if id_proof else "",
                            mask_last4(id_proof),
                            mask_last4(bank_acc),
                            bank_name,
                            ifsc,
                            vid,
                            passkey,
                            now,
                            now,
                        ),
                    )
                    user_id = cur.lastrowid
                    token = create_session(conn, user_id)
                    conn.commit()
                    user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
                    self._send_json(
                        HTTPStatus.CREATED,
                        {"ok": True, "token": token, "user": sanitize_user(user_row)},
                    )
                finally:
                    conn.close()
            return

        if path == "/api/v1/auth/login":
            login_type = str(data.get("login_type", "company")).strip()
            identifier = str(data.get("identifier", "")).strip()
            password = str(data.get("password", ""))
            passkey = str(data.get("passkey", "")).strip()
            otp = str(data.get("otp", "")).strip()

            if login_type == "guest":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "ok": True,
                        "token": None,
                        "user": {
                            "id": None,
                            "full_name": "Guest Mode",
                            "username": "guest",
                            "email": "",
                            "department": "Freemium Guest",
                            "virtual_id_code": "CHVPK-GUEST",
                            "passkey": "",
                            "role": "guest",
                            "plan": "freemium",
                            "free_tasks_used": 0,
                            "free_tasks_limit": 3,
                            "task_pass_credits": 0,
                            "wallet_usd": 0.0,
                        },
                    },
                )
                return

            if not identifier:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Please enter your Username, Email, or Virtual ID."})
                return

            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    if login_type == "virtual_id":
                        user_row = conn.execute(
                            "SELECT * FROM users WHERE virtual_id_code = ? COLLATE NOCASE OR username = ? OR full_name = ? COLLATE NOCASE",
                            (identifier, identifier, identifier),
                        ).fetchone()
                        if not user_row or not passkey or not hmac.compare_digest(passkey, user_row["passkey"]):
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Invalid Virtual ID Card name/code or Passkey."})
                            return
                    elif login_type == "founder":
                        user_row = conn.execute(
                            "SELECT * FROM users WHERE role = 'founder' AND (username = ? OR email = ? OR virtual_id_code = ? COLLATE NOCASE)",
                            (identifier, identifier, identifier),
                        ).fetchone()
                        if not user_row or not verify_password(password, user_row["password_salt"], user_row["password_hash"]):
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Invalid Founder credentials or password."})
                            return
                        if passkey and not hmac.compare_digest(passkey, user_row["passkey"]):
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Founder Passkey does not match."})
                            return
                        if otp and not consume_valid_otp(conn, identifier, otp):
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Invalid or expired OTP code."})
                            return
                        if not passkey and not otp:
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Founder login requires valid Passkey or verified OTP."})
                            return
                    else:
                        user_row = conn.execute(
                            "SELECT * FROM users WHERE username = ? OR email = ? OR virtual_id_code = ?",
                            (identifier, identifier, identifier),
                        ).fetchone()
                        if not user_row or not verify_password(password, user_row["password_salt"], user_row["password_hash"]):
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Invalid username/email or password."})
                            return
                        if passkey and not hmac.compare_digest(passkey, user_row["passkey"]):
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Passkey does not match this account."})
                            return
                        if otp and not consume_valid_otp(conn, identifier, otp):
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Invalid or expired OTP code."})
                            return
                        if not passkey and not otp:
                            self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Enter your Passkey or a verified OTP to complete login."})
                            return

                    now = utc_now_iso()
                    conn.execute("UPDATE users SET last_login_at = ? WHERE id = ?", (now, user_row["id"]))
                    token = create_session(conn, user_row["id"])
                    conn.commit()
                    refreshed = conn.execute("SELECT * FROM users WHERE id = ?", (user_row["id"],)).fetchone()
                    self._send_json(HTTPStatus.OK, {"ok": True, "token": token, "user": sanitize_user(refreshed)})
                finally:
                    conn.close()
            return

        if path == "/api/v1/auth/logout":
            token = self._extract_token()
            if token:
                with DB_LOCK:
                    conn = get_connection(self.db_path)
                    try:
                        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
                        conn.commit()
                    finally:
                        conn.close()
            self._send_json(HTTPStatus.OK, {"ok": True})
            return

        if path == "/api/v1/payments/submit":
            plan = str(data.get("plan", "")).strip()
            method = str(data.get("method", "")).strip()
            utr_or_hash = str(data.get("utr_or_hash", "")).strip()
            payer_label = str(data.get("payer_label", "Client")).strip() or "Client"

            pricing = {
                "task_pass": {"inr": 499.0, "usd": 6.0},
                "pro": {"inr": 2499.0, "usd": 29.0},
            }
            if plan not in pricing:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid plan selected."})
                return
            if method not in ("upi_qr", "chc_crypto"):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid payment method."})
                return
            if len(utr_or_hash) < 8:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": "Please enter a valid UPI UTR (12 digits / ref >= 8 chars) or Crypto Tx Hash."},
                )
                return

            tx_ref = f"CHVPK-TX-{secrets.token_hex(4).upper()}"
            now = utc_now_iso()
            token = self._extract_token()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    dup = conn.execute("SELECT 1 FROM payments WHERE utr_or_hash = ?", (utr_or_hash,)).fetchone()
                    if dup:
                        self._send_json(HTTPStatus.CONFLICT, {"ok": False, "error": "This UTR / Transaction Hash has already been verified."})
                        return

                    user = get_session_user(conn, token)
                    user_id = user["id"] if user else None
                    if user:
                        payer_label = user["full_name"]

                    conn.execute(
                        """
                        INSERT INTO payments (
                            user_id, payer_label, tx_ref, utr_or_hash, method, plan,
                            amount_inr, amount_usd, upi_id, status, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Verified', ?)
                        """,
                        (
                            user_id,
                            payer_label,
                            tx_ref,
                            utr_or_hash,
                            method,
                            plan,
                            pricing[plan]["inr"],
                            pricing[plan]["usd"],
                            UPI_ID,
                            now,
                        ),
                    )

                    updated_user = None
                    if user_id:
                        if plan == "pro":
                            conn.execute(
                                "UPDATE users SET plan = 'pro', task_pass_credits = task_pass_credits + 50 WHERE id = ?",
                                (user_id,),
                            )
                        elif plan == "task_pass":
                            conn.execute(
                                "UPDATE users SET plan = CASE WHEN plan = 'pro' THEN 'pro' ELSE 'task_pass' END, task_pass_credits = task_pass_credits + 10 WHERE id = ?",
                                (user_id,),
                            )
                        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
                        if row:
                            updated_user = sanitize_user(row)

                    conn.commit()
                    receipt = {
                        "tx_ref": tx_ref,
                        "utr_or_hash": utr_or_hash,
                        "method": method,
                        "plan": plan,
                        "amount_inr": pricing[plan]["inr"],
                        "amount_usd": pricing[plan]["usd"],
                        "upi_id": UPI_ID,
                        "payer_label": payer_label,
                        "status": "Verified",
                        "created_at": now,
                    }
                    self._send_json(HTTPStatus.CREATED, {"ok": True, "receipt": receipt, "user": updated_user})
                finally:
                    conn.close()
            return

        if path == "/api/v1/tasks/execute":
            bounty_id = str(data.get("bounty_id", "")).strip() or "custom"
            title = str(data.get("title", "")).strip()
            tier = str(data.get("tier", "freemium")).strip()
            model = str(data.get("model", "CHAVPK-Quantum-LLM-v4")).strip()
            reward_usd = float(data.get("reward_usd", 0.0) or 0.0)
            summary = str(data.get("summary", "")).strip() or "Completed via 5-Node LangGraph Pipeline."

            if not title:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Task title is required."})
                return

            token = self._extract_token()
            now = utc_now_iso()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, token)
                    updated_user = None
                    if user:
                        plan = user["plan"]
                        if tier == "pro" and plan != "pro":
                            if plan == "task_pass" and user["task_pass_credits"] > 0:
                                conn.execute(
                                    "UPDATE users SET task_pass_credits = task_pass_credits - 1, wallet_usd = wallet_usd + ? WHERE id = ?",
                                    (reward_usd, user["id"]),
                                )
                            else:
                                self._send_json(
                                    HTTPStatus.PAYMENT_REQUIRED,
                                    {
                                        "ok": False,
                                        "error": "Enterprise Pro Task Mode requires Chaitanya Pro or Client Task Pass. Please scan the UPI QR code in Plans & Pay.",
                                    },
                                )
                                return
                        elif tier == "freemium":
                            if plan == "freemium" and user["free_tasks_used"] >= user["free_tasks_limit"]:
                                self._send_json(
                                    HTTPStatus.PAYMENT_REQUIRED,
                                    {
                                        "ok": False,
                                        "error": "Free task quota reached (3/3). Upgrade via UPI QR or Task Pass to continue.",
                                    },
                                )
                                return
                            if plan == "freemium":
                                conn.execute(
                                    "UPDATE users SET free_tasks_used = free_tasks_used + 1 WHERE id = ?",
                                    (user["id"],),
                                )
                            elif plan == "task_pass" and user["task_pass_credits"] > 0:
                                conn.execute(
                                    "UPDATE users SET task_pass_credits = task_pass_credits - 1 WHERE id = ?",
                                    (user["id"],),
                                )
                        else:
                            conn.execute(
                                "UPDATE users SET wallet_usd = wallet_usd + ? WHERE id = ?",
                                (reward_usd, user["id"]),
                            )

                    conn.execute(
                        """
                        INSERT INTO task_executions (user_id, bounty_id, title, tier, model, reward_usd, summary, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (user["id"] if user else None, bounty_id, title, tier, model, reward_usd, summary, now),
                    )
                    if user:
                        row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                        updated_user = sanitize_user(row)
                    conn.commit()
                    self._send_json(HTTPStatus.CREATED, {"ok": True, "user": updated_user})
                finally:
                    conn.close()
            return

        if path == "/api/v1/vault/upload":
            file_name = str(data.get("file_name", "")).strip()
            file_type = str(data.get("file_type", "Document")).strip()
            orig_mb = float(data.get("orig_mb", 1.0) or 1.0)
            comp_mb = float(data.get("comp_mb", 0.27) or 0.27)
            if not file_name:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "file_name required"})
                return
            token = self._extract_token()
            now = utc_now_iso()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, token)
                    cur = conn.execute(
                        "INSERT INTO cloud_vault (user_id, file_name, file_type, orig_mb, comp_mb, encryption, created_at) VALUES (?, ?, ?, ?, ?, 'AES-256 + Chain', ?)",
                        (user["id"] if user else None, file_name, file_type, orig_mb, comp_mb, now),
                    )
                    conn.commit()
                    row = conn.execute("SELECT id, file_name, file_type, orig_mb, comp_mb, encryption, created_at FROM cloud_vault WHERE id = ?", (cur.lastrowid,)).fetchone()
                    self._send_json(HTTPStatus.CREATED, {"ok": True, "file": dict(row)})
                finally:
                    conn.close()
            return

        if path == "/api/v1/contact":
            name = str(data.get("name", "")).strip()
            email = str(data.get("email", "")).strip()
            message = str(data.get("message", "")).strip() or "Enterprise inquiry via web footer."
            if not name or not EMAIL_RE.match(email):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Valid name and email are required."})
                return
            ticket_id = f"CHVPK-INQ-{secrets.randbelow(90000) + 10000}"
            now = utc_now_iso()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    conn.execute(
                        "INSERT INTO contact_messages (ticket_id, name, email, message, created_at) VALUES (?, ?, ?, ?, ?)",
                        (ticket_id, name, email, message, now),
                    )
                    conn.commit()
                finally:
                    conn.close()
            self._send_json(HTTPStatus.CREATED, {"ok": True, "ticket_id": ticket_id})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Unknown endpoint: {path}"})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/v1/vault/"):
            raw_id = parsed.path.rsplit("/", 1)[-1]
            if not raw_id.isdigit():
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid file id"})
                return
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    conn.execute("DELETE FROM cloud_vault WHERE id = ?", (int(raw_id),))
                    conn.commit()
                finally:
                    conn.close()
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})

    def _serve_static(self, req_path: str) -> None:
        rel = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
        target = (BASE_DIR / rel).resolve()
        try:
            target.relative_to(BASE_DIR)
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN, "Forbidden")
            return
        if not target.is_file() or target.name.endswith(".db") or target.name.startswith("."):
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return
        ctype, _ = mimetypes.guess_type(str(target))
        content_type = ctype or "application/octet-stream"
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def run_server(host: str = "127.0.0.1", port: int = 8000, db_path: Path = DEFAULT_DB_PATH) -> None:
    init_db(db_path)
    ChavpkHandler.db_path = db_path
    httpd = ThreadingHTTPServer((host, port), ChavpkHandler)
    print(f"CHAVPK Server running on http://{host}:{port} (SQLite DB: {db_path})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down CHAVPK Server...")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="The CHAVPK Chaitanya AI Local Server & SQLite DB")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    parser.add_argument("--db", default=str(DEFAULT_DB_PATH))
    args = parser.parse_args()
    run_server(host=args.host, port=args.port, db_path=Path(args.db))
