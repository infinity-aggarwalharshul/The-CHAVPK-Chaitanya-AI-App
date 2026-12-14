#!/usr/bin/env python3
"""
The CHAVPK — The ChitraHarsha Chaitanya AI
Full-Stack Local Server & SQLite Authentication / Payment / Task Database Engine.

Zero external dependencies (Python 3 standard library only).
Run: python server.py [--port 8000] [--host 127.0.0.1]
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import hmac
import ipaddress
import json
import math
import mimetypes
import os
import platform
import queue
import re
import secrets
import socket
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlparse
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = Path(os.environ.get("CHAVPK_DB_PATH", str(BASE_DIR / "chavpk_auth.db")))
DB_LOCK = threading.Lock()
SERVER_STARTED_AT = time.monotonic()

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
COLLECTION_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
WORKFLOW_UID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
UPI_ID = "aggarwalharshul49-1@okhdfcbank"
VECTOR_NAMESPACE = uuid.UUID("c1c81bcc-4262-4e16-a4cc-b75df748f51a")
VECTOR_REQUEST_TIMEOUT_SECONDS = 20
MAX_VECTOR_DOCUMENT_CHARS = 50_000
MAX_VECTOR_METADATA_BYTES = 8_192
MAX_VAULT_FILE_BYTES = 1_000_000
VECTOR_CHUNK_CHARS = 6_000
VECTOR_CHUNK_OVERLAP_CHARS = 400
MAX_REALTIME_PAYLOAD_BYTES = 32_768
WEBHOOK_TIMEOUT_SECONDS = 5

AUTOMATION_TOOLS_CATALOG = [
    {"id": "n8n", "name": "n8n", "url": "https://n8n.io/", "tier": "Fair-code: Free Self-Hosted / Paid Cloud", "pricing_tier": "free_oss", "protocol": "Webhook + n8n JSON Nodes", "open_source": False, "license_label": "Fair-code"},
    {"id": "activepieces", "name": "Activepieces", "url": "https://www.activepieces.com/", "tier": "Free Open-Source (MIT) / Cloud", "pricing_tier": "free_oss", "protocol": "Webhook + REST Pieces", "open_source": True},
    {"id": "windmill", "name": "Windmill", "url": "https://www.windmill.dev/", "tier": "Free Open-Source / Enterprise", "pricing_tier": "free_oss", "protocol": "Python/TS Scripts + Webhook", "open_source": True},
    {"id": "kestra", "name": "Kestra", "url": "https://kestra.io/", "tier": "Free Open-Source / Enterprise", "pricing_tier": "free_oss", "protocol": "YAML DAG + Webhook Trigger", "open_source": True},
    {"id": "nodered", "name": "Node-RED", "url": "https://nodered.org/", "tier": "Free Open-Source (JS)", "pricing_tier": "free_oss", "protocol": "HTTP / SSE / IoT Flow", "open_source": True},
    {"id": "make", "name": "Make (Integromat)", "url": "https://www.make.com/", "tier": "Freemium / Paid SaaS", "pricing_tier": "freemium_paid", "protocol": "Custom Webhook + JSON", "open_source": False},
    {"id": "zapier", "name": "Zapier", "url": "https://zapier.com/", "tier": "Freemium / Paid SaaS", "pricing_tier": "freemium_paid", "protocol": "Webhooks by Zapier", "open_source": False},
    {"id": "pipedream", "name": "Pipedream", "url": "https://pipedream.com/", "tier": "Freemium / Paid Serverless", "pricing_tier": "freemium_paid", "protocol": "HTTP Trigger + Python/Node", "open_source": False},
    {"id": "ifttt", "name": "IFTTT", "url": "https://ifttt.com/", "tier": "Free / Pro Paid", "pricing_tier": "freemium_paid", "protocol": "Maker Webhooks", "open_source": False},
    {"id": "power_automate", "name": "Microsoft Power Automate", "url": "https://make.powerautomate.com/", "tier": "Paid M365 / Enterprise", "pricing_tier": "paid_enterprise", "protocol": "HTTP Webhook Connector", "open_source": False},
    {"id": "workato", "name": "Workato", "url": "https://www.workato.com/", "tier": "Enterprise Paid iPaaS", "pricing_tier": "paid_enterprise", "protocol": "Recipe Webhook / API", "open_source": False},
]


class RealtimeHub:
    """Thread-safe in-process pub/sub hub backing SSE real-time database streams."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._subscribers: set[queue.Queue[dict[str, Any]]] = set()

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=128)
        with self._lock:
            self._subscribers.add(q)
        return q

    def unsubscribe(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            self._subscribers.discard(q)

    def subscriber_count(self) -> int:
        with self._lock:
            return len(self._subscribers)

    def broadcast(self, event: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait(event)
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(event)
                except (queue.Empty, queue.Full):
                    pass


REALTIME_HUB = RealtimeHub()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_n8n_workflow_json(
    name: str,
    workflow_uid: str,
    trigger_type: str = "webhook",
    callback_url: str = "",
) -> dict[str, Any]:
    """Build an n8n.io-compatible workflow JSON definition."""
    is_schedule = trigger_type == "schedule"
    trigger_name = "CHAVPK Schedule Trigger" if is_schedule else "CHAVPK Webhook Trigger"
    trigger_node = {
        "id": "chavpk-trigger-1",
        "name": trigger_name,
        "type": "n8n-nodes-base.scheduleTrigger" if is_schedule else "n8n-nodes-base.webhook",
        "typeVersion": 1.4 if is_schedule else 2.3,
        "position": [240, 300],
        "parameters": (
            {"rule": {"interval": [{"field": "hours", "hoursInterval": 1}]}}
            if is_schedule
            else {
                "path": f"chavpk/{workflow_uid}",
                "httpMethod": "POST",
                "responseMode": "onReceived",
            }
        ),
    }
    transform_node = {
        "id": "chavpk-set-2",
        "name": "ChitraFlow Normalize Payload",
        "type": "n8n-nodes-base.set",
        "typeVersion": 3.5,
        "position": [520, 300],
        "parameters": {
            "mode": "manual",
            "includeOtherFields": True,
            "assignments": {
                "assignments": [
                    {"id": "a1", "name": "source", "value": "CHAVPK-Chaitanya-AI", "type": "string"},
                    {"id": "a2", "name": "workflow_uid", "value": workflow_uid, "type": "string"},
                ]
            },
        },
    }
    action_node = {
        "id": "chavpk-http-3",
        "name": "Publish to CHAVPK Real-Time DB",
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.5,
        "position": [800, 300],
        "parameters": {
            "method": "POST",
            "url": callback_url or _chavpk_webhook_callback_url(workflow_uid),
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": "={{ $json }}",
        },
    }
    return {
        "name": name,
        "nodes": [trigger_node, transform_node, action_node],
        "connections": {
            trigger_node["name"]: {"main": [[{"node": transform_node["name"], "type": "main", "index": 0}]]},
            transform_node["name"]: {"main": [[{"node": action_node["name"], "type": "main", "index": 0}]]},
        },
        "active": True,
        "settings": {"executionOrder": "v1"},
        "pinData": {},
        "meta": {"templateCredsSetupCompleted": False, "chavpkCompatible": True},
    }


def record_realtime_event(
    conn: sqlite3.Connection,
    event_type: str,
    collection: str,
    record_key: str,
    payload: Any,
    source: str = "server",
) -> dict[str, Any]:
    """Persist a CDC real-time event row; caller must broadcast after commit."""
    now = utc_now_iso()
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    cur = conn.execute(
        """
        INSERT INTO realtime_events (event_type, collection, record_key, payload_json, source, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (event_type, collection, record_key, encoded, source, now),
    )
    return {
        "seq": cur.lastrowid,
        "event_type": event_type,
        "collection": collection,
        "record_key": record_key,
        "payload": payload,
        "source": source,
        "created_at": now,
    }


def upsert_realtime_record(
    conn: sqlite3.Connection,
    collection: str,
    record_key: str,
    data: Any,
    updated_by: str = "system",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Upsert a real-time document record and log a corresponding CDC event."""
    now = utc_now_iso()
    encoded = json.dumps(data, ensure_ascii=False, allow_nan=False)
    conn.execute(
        """
        INSERT INTO realtime_records (collection, record_key, data_json, version, updated_by, updated_at)
        VALUES (?, ?, ?, 1, ?, ?)
        ON CONFLICT(collection, record_key) DO UPDATE SET
            data_json = excluded.data_json,
            version = realtime_records.version + 1,
            updated_by = excluded.updated_by,
            updated_at = excluded.updated_at
        """,
        (collection, record_key, encoded, updated_by, now),
    )
    row = conn.execute(
        "SELECT id, collection, record_key, data_json, version, updated_by, updated_at FROM realtime_records WHERE collection = ? AND record_key = ?",
        (collection, record_key),
    ).fetchone()
    record = {
        "id": row["id"],
        "collection": row["collection"],
        "record_key": row["record_key"],
        "data": json.loads(row["data_json"]),
        "version": row["version"],
        "updated_by": row["updated_by"],
        "updated_at": row["updated_at"],
    }
    event = record_realtime_event(conn, "record.upserted", collection, record_key, record, source=updated_by)
    return record, event


def _validate_webhook_url(raw_url: str) -> str:
    url = raw_url.strip()
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not parsed.hostname:
        raise ValueError("webhook_url must be a valid HTTP or HTTPS URL.")
    host = parsed.hostname.lower()
    if host in ("169.254.169.254", "metadata.google.internal"):
        raise ValueError("Blocked metadata host in webhook_url.")
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_link_local or ip.is_unspecified:
            raise ValueError("Disallowed link-local or unspecified IP in webhook_url.")
    except ValueError as exc:
        if "Disallowed" in str(exc):
            raise
    return url


def _chavpk_webhook_callback_url(workflow_uid: str) -> str:
    base_url = os.environ.get("CHAVPK_PUBLIC_URL", "").strip().rstrip("/") or "http://127.0.0.1:8000"
    return f"{_validate_webhook_url(base_url)}/api/v1/automation/webhook/{workflow_uid}"


def _dispatch_outbound_webhook(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    req = Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", "User-Agent": "CHAVPK-Automation-Bridge/5.1"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=WEBHOOK_TIMEOUT_SECONDS) as resp:
            raw = resp.read(4096).decode("utf-8", errors="replace")
            return {"dispatched": True, "http_status": resp.status, "response_preview": raw[:400]}
    except HTTPError as exc:
        return {"dispatched": False, "http_status": exc.code, "error": f"Remote webhook HTTP {exc.code}"}
    except (URLError, TimeoutError) as exc:
        return {"dispatched": False, "http_status": 0, "error": str(exc)}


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
                    status TEXT NOT NULL DEFAULT 'Demo - Unverified',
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
                    encryption TEXT NOT NULL DEFAULT 'Not encrypted at application layer',
                    content_blob BLOB,
                    content_sha256 TEXT NOT NULL DEFAULT '',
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

                CREATE TABLE IF NOT EXISTS vector_tenants (
                    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    tenant_id TEXT NOT NULL UNIQUE
                );

                CREATE TABLE IF NOT EXISTS realtime_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    collection TEXT NOT NULL,
                    record_key TEXT NOT NULL,
                    data_json TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    updated_by TEXT NOT NULL DEFAULT 'system',
                    updated_at TEXT NOT NULL,
                    UNIQUE(collection, record_key)
                );

                CREATE TABLE IF NOT EXISTS realtime_events (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    collection TEXT NOT NULL,
                    record_key TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'server',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS automation_workflows (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workflow_uid TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    platform TEXT NOT NULL DEFAULT 'n8n',
                    pricing_tier TEXT NOT NULL DEFAULT 'free_oss',
                    trigger_type TEXT NOT NULL DEFAULT 'webhook',
                    webhook_url TEXT NOT NULL DEFAULT '',
                    definition_json TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1,
                    run_count INTEGER NOT NULL DEFAULT 0,
                    last_run_at TEXT,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS automation_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    workflow_uid TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    trigger_source TEXT NOT NULL,
                    status TEXT NOT NULL,
                    request_json TEXT NOT NULL DEFAULT '{}',
                    response_json TEXT NOT NULL DEFAULT '{}',
                    duration_ms INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )

            vault_columns = {
                row["name"] for row in conn.execute("PRAGMA table_info(cloud_vault)").fetchall()
            }
            if "content_blob" not in vault_columns:
                conn.execute("ALTER TABLE cloud_vault ADD COLUMN content_blob BLOB")
            if "content_sha256" not in vault_columns:
                conn.execute("ALTER TABLE cloud_vault ADD COLUMN content_sha256 TEXT NOT NULL DEFAULT ''")
            conn.execute(
                "UPDATE cloud_vault SET encryption = 'Not encrypted at application layer' "
                "WHERE encryption = 'AES-256 + Chain'"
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


class VectorServiceError(Exception):
    """A configuration or upstream error while using the vector service."""


class VectorConfigurationError(VectorServiceError):
    """The enterprise vector service is not configured correctly."""


def _vector_config() -> tuple[str, str, str, str, str, int, str | None]:
    qdrant_url = os.environ.get("CHAVPK_QDRANT_URL", "").strip().rstrip("/")
    embedding_url = os.environ.get(
        "CHAVPK_EMBEDDING_API_URL",
        "https://api.openai.com/v1/embeddings",
    ).strip()
    collection = os.environ.get("CHAVPK_QDRANT_COLLECTION", "chavpk-enterprise").strip()
    model = os.environ.get("CHAVPK_EMBEDDING_MODEL", "text-embedding-3-small").strip()
    qdrant_api_key = os.environ.get("CHAVPK_QDRANT_API_KEY", "").strip()
    embedding_api_key = os.environ.get("CHAVPK_EMBEDDING_API_KEY", "").strip()
    try:
        vector_size = int(os.environ.get("CHAVPK_VECTOR_SIZE", "1536"))
    except ValueError as exc:
        raise VectorConfigurationError("CHAVPK_VECTOR_SIZE must be a positive integer.") from exc

    qdrant_parsed = urlparse(qdrant_url)
    embedding_parsed = urlparse(embedding_url)
    if qdrant_parsed.scheme not in ("http", "https") or not qdrant_parsed.netloc:
        raise VectorConfigurationError("Enterprise vector search is not configured: set CHAVPK_QDRANT_URL.")
    if embedding_parsed.scheme not in ("http", "https") or not embedding_parsed.netloc:
        raise VectorConfigurationError("CHAVPK_EMBEDDING_API_URL must be an HTTP(S) URL.")
    if not collection or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", collection):
        raise VectorConfigurationError("CHAVPK_QDRANT_COLLECTION must be a valid collection name.")
    if not model or vector_size <= 0:
        raise VectorConfigurationError("Embedding model and vector size must be configured.")
    dimensions = os.environ.get("CHAVPK_EMBEDDING_DIMENSIONS", "").strip()
    if dimensions:
        try:
            if int(dimensions) != vector_size:
                raise VectorConfigurationError("CHAVPK_EMBEDDING_DIMENSIONS must match CHAVPK_VECTOR_SIZE.")
        except ValueError as exc:
            raise VectorConfigurationError("CHAVPK_EMBEDDING_DIMENSIONS must be a positive integer.") from exc
        if int(dimensions) <= 0:
            raise VectorConfigurationError("CHAVPK_EMBEDDING_DIMENSIONS must be a positive integer.")

    return qdrant_url, embedding_url, collection, model, qdrant_api_key, vector_size, embedding_api_key


def _vector_http_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    allow_not_found: bool = False,
) -> dict[str, Any] | None:
    request_headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        request_headers["Content-Type"] = "application/json"
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if headers:
        request_headers.update(headers)
    request = Request(url, data=body, headers=request_headers, method=method)
    try:
        with urlopen(request, timeout=VECTOR_REQUEST_TIMEOUT_SECONDS) as response:
            decoded = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        exc.close()
        if allow_not_found and exc.code == HTTPStatus.NOT_FOUND:
            return None
        raise VectorServiceError(f"Vector service returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError) as exc:
        raise VectorServiceError("Could not connect to the configured vector service.") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise VectorServiceError("Vector service returned an invalid JSON response.") from exc
    if not isinstance(decoded, dict):
        raise VectorServiceError("Vector service returned an unexpected response.")
    return decoded


def _chunk_vector_text(text: str) -> list[str]:
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + VECTOR_CHUNK_CHARS, len(text))
        if end < len(text):
            boundary = text.rfind(" ", start + VECTOR_CHUNK_CHARS // 2, end)
            if boundary > start:
                end = boundary
        chunks.append(text[start:end])
        if end == len(text):
            break
        start = max(start + 1, end - VECTOR_CHUNK_OVERLAP_CHARS)
    return chunks


def _get_embeddings(texts: list[str], config: tuple[str, str, str, str, str, int, str | None]) -> list[list[float]]:
    _, embedding_url, _, model, _, vector_size, embedding_api_key = config
    payload: dict[str, Any] = {"model": model, "input": texts}
    dimensions = os.environ.get("CHAVPK_EMBEDDING_DIMENSIONS", "").strip()
    if dimensions:
        payload["dimensions"] = int(dimensions)
    headers = {"Authorization": f"Bearer {embedding_api_key}"} if embedding_api_key else {}
    response = _vector_http_json("POST", embedding_url, payload, headers)
    if not response or not isinstance(response.get("data"), list):
        raise VectorServiceError("Embedding service returned invalid vectors.")
    try:
        data = response["data"]
        if not all(isinstance(item, dict) and isinstance(item.get("embedding"), list) for item in data):
            raise VectorServiceError("Embedding service returned invalid vectors.")
        indexed_vectors = [
            (int(item.get("index", index)), [float(value) for value in item["embedding"]])
            for index, item in enumerate(data)
        ]
        indexed_vectors.sort(key=lambda item: item[0])
        if [index for index, _ in indexed_vectors] != list(range(len(texts))):
            raise VectorServiceError("Embedding service returned incomplete or duplicate vectors.")
        vectors = [vector for _, vector in indexed_vectors]
    except VectorServiceError:
        raise
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise VectorServiceError("Embedding service returned invalid vectors.") from exc
    if len(vectors) != len(texts) or any(
        len(vector) != vector_size or not all(math.isfinite(value) for value in vector)
        for vector in vectors
    ):
        raise VectorServiceError("Embedding service vector size does not match CHAVPK_VECTOR_SIZE.")
    return vectors


def _qdrant_request(
    config: tuple[str, str, str, str, str, int, str | None],
    method: str,
    path: str,
    payload: dict[str, Any] | None = None,
    allow_not_found: bool = False,
) -> dict[str, Any] | None:
    qdrant_url, _, collection, _, qdrant_api_key, _, _ = config
    headers = {"api-key": qdrant_api_key} if qdrant_api_key else {}
    url = f"{qdrant_url}/collections/{quote(collection, safe='')}{path}"
    return _vector_http_json(method, url, payload, headers, allow_not_found)


def _ensure_qdrant_collection(config: tuple[str, str, str, str, str, int, str | None]) -> None:
    collection = _qdrant_request(config, "GET", "", allow_not_found=True)
    if collection is None:
        try:
            _qdrant_request(
                config,
                "PUT",
                "",
                {"vectors": {"size": config[5], "distance": "Cosine"}},
            )
        except VectorServiceError as exc:
            if str(exc) != "Vector service returned HTTP 409.":
                raise
            if _qdrant_request(config, "GET", "", allow_not_found=True) is None:
                raise


def _vector_point_id(tenant_id: str, document_id: str) -> str:
    return str(uuid.uuid5(VECTOR_NAMESPACE, f"{tenant_id}:{document_id}"))


class ChavpkHandler(BaseHTTPRequestHandler):
    server_version = "CHAVPK-Server/5.1"
    db_path: Path = DEFAULT_DB_PATH

    def _cloud_status_payload(self, conn: sqlite3.Connection) -> dict[str, Any]:
        uptime_sec = round(time.monotonic() - SERVER_STARTED_AT, 2)
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
        rt_records = conn.execute("SELECT COUNT(*) FROM realtime_records").fetchone()[0]
        rt_events = conn.execute("SELECT COUNT(*) FROM realtime_events").fetchone()[0]
        wf_count = conn.execute("SELECT COUNT(*) FROM automation_workflows").fetchone()[0]
        node_rows = conn.execute(
            "SELECT record_key, data_json, version, updated_at FROM realtime_records WHERE collection = 'cloud_nodes' ORDER BY id ASC"
        ).fetchall()
        nodes = [
            {
                "node_id": r["record_key"],
                "version": r["version"],
                "updated_at": r["updated_at"],
                **json.loads(r["data_json"]),
            }
            for r in node_rows
        ]
        qdrant_configured = bool(os.environ.get("CHAVPK_QDRANT_URL", "").strip())
        return {
            "ok": True,
            "server": self.server_version,
            "cloud_ready": True,
            "cloud_mode": "single-process-demo",
            "cloud_resources_provisioned": False,
            "cloud_sync_mode": "metadata-only",
            "autoscaling_supported": False,
            "edge_cache_purge_supported": False,
            "hostname": socket.gethostname(),
            "platform": f"{platform.system()} {platform.release()}",
            "python_version": platform.python_version(),
            "uptime_seconds": uptime_sec,
            "db_engine": f"SQLite3 ({str(journal_mode).upper()}) + Real-Time SSE CDC",
            "db_file": self.db_path.name,
            "db_size_bytes": db_size,
            "realtime": {
                "subscribers": REALTIME_HUB.subscriber_count(),
                "records_count": rt_records,
                "events_count": rt_events,
                "stream_endpoint": "/api/v1/realtime/stream",
            },
            "automation": {
                "workflows_count": wf_count,
                "n8n_compatible": True,
                "webhook_prefix": "/api/v1/automation/webhook/{workflow_uid}",
            },
            "qdrant_configured": qdrant_configured,
            "nodes": nodes,
            "cloud_adapters": [
                {"name": "CHAVPK SQLite WAL + SSE", "status": "Active", "mode": "Native Real-Time DB"},
                {"name": "Supabase Realtime (Postgres)", "status": "Configured (not tested)" if os.environ.get("SUPABASE_URL") else "Not configured", "mode": "Cloud Postgres CDC"},
                {"name": "Firebase RTDB / Firestore", "status": "Configured (not tested)" if os.environ.get("FIREBASE_DATABASE_URL") else "Not configured", "mode": "Cloud NoSQL Sync"},
                {"name": "Turso / LibSQL Edge", "status": "Configured (not tested)" if os.environ.get("TURSO_DATABASE_URL") else "Not configured", "mode": "Distributed Edge SQLite"},
                {"name": "Upstash Redis Pub/Sub", "status": "Configured (not tested)" if os.environ.get("UPSTASH_REDIS_REST_URL") else "Not configured", "mode": "In-Memory Real-Time"},
                {"name": "Qdrant Vector Cloud", "status": "Configured (not tested)" if qdrant_configured else "Not configured (optional)", "mode": "Enterprise Vector DB"},
            ],
        }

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

    def _authenticated_tenant_id(self) -> str | None:
        token = self._extract_token()
        if not token:
            return None
        with DB_LOCK:
            conn = get_connection(self.db_path)
            try:
                user = get_session_user(conn, token)
                if not user:
                    return None
                tenant = conn.execute(
                    "SELECT tenant_id FROM vector_tenants WHERE user_id = ?",
                    (user["id"],),
                ).fetchone()
                if tenant:
                    return str(tenant["tenant_id"])
                tenant_id = str(uuid.uuid4())
                conn.execute(
                    "INSERT INTO vector_tenants (user_id, tenant_id) VALUES (?, ?)",
                    (user["id"], tenant_id),
                )
                conn.commit()
                return tenant_id
            finally:
                conn.close()

    def _vector_document_id(self, data: dict[str, Any]) -> str | None:
        document_id = data.get("document_id", "")
        if not isinstance(document_id, str):
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": "document_id is required and must be a string."},
            )
            return None
        document_id = document_id.strip()
        if not document_id or len(document_id) > 256:
            self._send_json(
                HTTPStatus.BAD_REQUEST,
                {"ok": False, "error": "document_id is required and must be at most 256 characters."},
            )
            return None
        return document_id

    def _vector_error(self, exc: VectorServiceError) -> None:
        status = HTTPStatus.SERVICE_UNAVAILABLE if isinstance(exc, VectorConfigurationError) else HTTPStatus.BAD_GATEWAY
        self._send_json(status, {"ok": False, "error": str(exc)})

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
                    rt_events_count = conn.execute("SELECT COUNT(*) FROM realtime_events").fetchone()[0]
                    workflows_count = conn.execute("SELECT COUNT(*) FROM automation_workflows").fetchone()[0]
                finally:
                    conn.close()
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "status": "commercial-ready",
                    "db_engine": "SQLite3",
                    "realtime_engine": "SQLite3 WAL + SSE CDC",
                    "db_file": self.db_path.name,
                    "users_count": users_count,
                    "payments_count": payments_count,
                    "tasks_count": tasks_count,
                    "vault_count": vault_count,
                    "realtime_events_count": rt_events_count,
                    "workflows_count": workflows_count,
                    "realtime_subscribers": REALTIME_HUB.subscriber_count(),
                },
            )
            return

        if path == "/api/v1/cloud/status":
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    payload = self._cloud_status_payload(conn)
                finally:
                    conn.close()
            self._send_json(HTTPStatus.OK, payload)
            return

        if path == "/api/v1/realtime/snapshot":
            qs = parse_qs(parsed.query)
            collection = (qs.get("collection", [""])[0] or "").strip()
            if collection and not COLLECTION_RE.match(collection):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid collection name."})
                return
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    if collection:
                        rec_rows = conn.execute(
                            "SELECT id, collection, record_key, data_json, version, updated_by, updated_at FROM realtime_records WHERE collection = ? ORDER BY updated_at DESC LIMIT 50",
                            (collection,),
                        ).fetchall()
                        ev_rows = conn.execute(
                            "SELECT seq, event_type, collection, record_key, payload_json, source, created_at FROM realtime_events WHERE collection = ? ORDER BY seq DESC LIMIT 30",
                            (collection,),
                        ).fetchall()
                    else:
                        rec_rows = conn.execute(
                            "SELECT id, collection, record_key, data_json, version, updated_by, updated_at FROM realtime_records ORDER BY updated_at DESC LIMIT 50"
                        ).fetchall()
                        ev_rows = conn.execute(
                            "SELECT seq, event_type, collection, record_key, payload_json, source, created_at FROM realtime_events ORDER BY seq DESC LIMIT 30"
                        ).fetchall()
                    col_rows = conn.execute(
                        "SELECT collection, COUNT(*) AS cnt FROM realtime_records GROUP BY collection ORDER BY collection"
                    ).fetchall()
                    latest_seq = conn.execute("SELECT COALESCE(MAX(seq), 0) FROM realtime_events").fetchone()[0]
                finally:
                    conn.close()
            records = [
                {
                    "id": r["id"],
                    "collection": r["collection"],
                    "record_key": r["record_key"],
                    "data": json.loads(r["data_json"]),
                    "version": r["version"],
                    "updated_by": r["updated_by"],
                    "updated_at": r["updated_at"],
                }
                for r in rec_rows
            ]
            events = [
                {
                    "seq": r["seq"],
                    "event_type": r["event_type"],
                    "collection": r["collection"],
                    "record_key": r["record_key"],
                    "payload": json.loads(r["payload_json"]),
                    "source": r["source"],
                    "created_at": r["created_at"],
                }
                for r in ev_rows
            ]
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "db_engine": "SQLite3 WAL + Real-Time SSE CDC",
                    "subscribers": REALTIME_HUB.subscriber_count(),
                    "latest_seq": latest_seq,
                    "collections": {r["collection"]: r["cnt"] for r in col_rows},
                    "records": records,
                    "events": events,
                },
            )
            return

        if path == "/api/v1/realtime/stream":
            qs = parse_qs(parsed.query)
            once = qs.get("once", ["0"])[0] == "1"
            raw_since = self.headers.get("Last-Event-ID") or qs.get("since", ["0"])[0]
            try:
                since_seq = max(0, int(raw_since or "0"))
            except ValueError:
                since_seq = 0
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    missed = conn.execute(
                        "SELECT seq, event_type, collection, record_key, payload_json, source, created_at FROM realtime_events WHERE seq > ? ORDER BY seq ASC LIMIT 50",
                        (since_seq,),
                    ).fetchall()
                    latest_seq = conn.execute("SELECT COALESCE(MAX(seq), 0) FROM realtime_events").fetchone()[0]
                finally:
                    conn.close()

            sub_q = REALTIME_HUB.subscribe()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-store")
            self.send_header("Connection", "close" if once else "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            if once:
                self.close_connection = True
            try:
                sync_payload = json.dumps({"ok": True, "latest_seq": latest_seq, "subscribers": REALTIME_HUB.subscriber_count()})
                self.wfile.write(f"id: {latest_seq}\nevent: sync\ndata: {sync_payload}\n\n".encode("utf-8"))
                for r in missed:
                    ev = {
                        "seq": r["seq"],
                        "event_type": r["event_type"],
                        "collection": r["collection"],
                        "record_key": r["record_key"],
                        "payload": json.loads(r["payload_json"]),
                        "source": r["source"],
                        "created_at": r["created_at"],
                    }
                    self.wfile.write(f"id: {r['seq']}\nevent: {r['event_type']}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.flush()
                if once:
                    return
                while not getattr(self.server, "_BaseServer__shutdown_request", False):
                    try:
                        ev = sub_q.get(timeout=2.0)
                        msg = f"id: {ev['seq']}\nevent: {ev['event_type']}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"
                        self.wfile.write(msg.encode("utf-8"))
                        self.wfile.flush()
                    except queue.Empty:
                        self.wfile.write(b": heartbeat\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                REALTIME_HUB.unsubscribe(sub_q)
            return

        if path == "/api/v1/automation/workflows":
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    wf_rows = conn.execute(
                        "SELECT workflow_uid, name, platform, pricing_tier, trigger_type, webhook_url, definition_json, active, run_count, last_run_at, created_at FROM automation_workflows ORDER BY id DESC LIMIT 50"
                    ).fetchall()
                    run_rows = conn.execute(
                        "SELECT id, workflow_uid, platform, trigger_source, status, request_json, response_json, duration_ms, created_at FROM automation_runs ORDER BY id DESC LIMIT 25"
                    ).fetchall()
                finally:
                    conn.close()
            workflows = [
                {
                    "workflow_uid": r["workflow_uid"],
                    "name": r["name"],
                    "platform": r["platform"],
                    "pricing_tier": r["pricing_tier"],
                    "trigger_type": r["trigger_type"],
                    "webhook_url": r["webhook_url"],
                    "definition": json.loads(r["definition_json"]),
                    "active": bool(r["active"]),
                    "run_count": r["run_count"],
                    "last_run_at": r["last_run_at"],
                    "created_at": r["created_at"],
                }
                for r in wf_rows
            ]
            runs = [
                {
                    "id": r["id"],
                    "workflow_uid": r["workflow_uid"],
                    "platform": r["platform"],
                    "trigger_source": r["trigger_source"],
                    "status": r["status"],
                    "request": json.loads(r["request_json"]),
                    "response": json.loads(r["response_json"]),
                    "duration_ms": r["duration_ms"],
                    "created_at": r["created_at"],
                }
                for r in run_rows
            ]
            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": True,
                    "n8n_compatible": True,
                    "catalog": AUTOMATION_TOOLS_CATALOG,
                    "workflows": workflows,
                    "recent_runs": runs,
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
                    user = get_session_user(conn, self._extract_token())
                    if user is None:
                        self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Sign in to access your vault."})
                        return
                    rows = conn.execute(
                        """
                        SELECT id, file_name, file_type, orig_mb, comp_mb, encryption,
                               content_blob IS NOT NULL AS has_content,
                               length(content_blob) AS content_bytes, content_sha256, created_at
                        FROM cloud_vault WHERE user_id = ? ORDER BY id DESC LIMIT 50
                        """,
                        (user["id"],),
                    ).fetchall()
                    self._send_json(HTTPStatus.OK, {"ok": True, "files": [dict(r) for r in rows]})
                finally:
                    conn.close()
            return

        if path.startswith("/api/v1/vault/") and path.endswith("/download"):
            raw_id = path.removeprefix("/api/v1/vault/").removesuffix("/download").strip("/")
            if not raw_id.isdigit():
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid file id"})
                return
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, self._extract_token())
                    if user is None:
                        self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Sign in to download vault files."})
                        return
                    row = conn.execute(
                        "SELECT file_name, file_type, content_blob FROM cloud_vault WHERE id = ? AND user_id = ?",
                        (int(raw_id), user["id"]),
                    ).fetchone()
                finally:
                    conn.close()
            if row is None or row["content_blob"] is None:
                self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "File content is unavailable."})
                return
            filename = str(row["file_name"])
            content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
            fallback_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename) or "download"
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", content_type)
            self.send_header(
                "Content-Disposition",
                f"attachment; filename=\"{fallback_name}\"; filename*=UTF-8''{quote(filename)}",
            )
            self.send_header("Content-Length", str(len(row["content_blob"])))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(row["content_blob"])
            return

        if path == "/api/v1/db/stats":
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, self._extract_token())
                    if user is None:
                        self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Sign in as the founder to inspect database records."})
                        return
                    if user["role"] != "founder":
                        self._send_json(HTTPStatus.FORBIDDEN, {"ok": False, "error": "Founder access is required."})
                        return
                    counts = {
                        "users": conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
                        "active_sessions": conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],
                        "payments": conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0],
                        "task_executions": conn.execute("SELECT COUNT(*) FROM task_executions").fetchone()[0],
                        "cloud_vault": conn.execute("SELECT COUNT(*) FROM cloud_vault").fetchone()[0],
                        "contact_messages": conn.execute("SELECT COUNT(*) FROM contact_messages").fetchone()[0],
                        "realtime_records": conn.execute("SELECT COUNT(*) FROM realtime_records").fetchone()[0],
                        "realtime_events": conn.execute("SELECT COUNT(*) FROM realtime_events").fetchone()[0],
                        "automation_workflows": conn.execute("SELECT COUNT(*) FROM automation_workflows").fetchone()[0],
                        "automation_runs": conn.execute("SELECT COUNT(*) FROM automation_runs").fetchone()[0],
                    }
                    recent_users = conn.execute(
                        "SELECT full_name, username, department, virtual_id_code, role, plan, created_at FROM users ORDER BY id DESC LIMIT 8"
                    ).fetchall()
                    self._send_json(
                        HTTPStatus.OK,
                        {
                            "ok": True,
                            "db_engine": "SQLite3 WAL (PBKDF2-HMAC-SHA256 + Real-Time SSE)",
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
                    user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
                    sanitized = sanitize_user(user_row)
                    ev = record_realtime_event(
                        conn,
                        "users.registered",
                        "users",
                        sanitized["virtual_id_code"],
                        {"username": sanitized["username"], "department": sanitized["department"], "plan": sanitized["plan"]},
                        source="auth",
                    )
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                    self._send_json(
                        HTTPStatus.CREATED,
                        {"ok": True, "token": token, "user": sanitized},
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
                "task_pass": {"inr": 799.0, "usd": 9.0},
                "pro": {"inr": 3999.0, "usd": 49.0},
                "ent_1000": {"inr": 92260.0, "usd": 1000.0},
                "ent_2500": {"inr": 230650.0, "usd": 2500.0},
                "ent_5000": {"inr": 461300.0, "usd": 5000.0},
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
                        self._send_json(HTTPStatus.CONFLICT, {"ok": False, "error": "This UTR / Transaction Hash has already been recorded."})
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
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Demo - Unverified', ?)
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

                    updated_user = sanitize_user(user) if user else None

                    receipt = {
                        "tx_ref": tx_ref,
                        "utr_or_hash": utr_or_hash,
                        "method": method,
                        "plan": plan,
                        "amount_inr": pricing[plan]["inr"],
                        "amount_usd": pricing[plan]["usd"],
                        "upi_id": UPI_ID,
                        "payer_label": payer_label,
                        "status": "Demo - Unverified",
                        "created_at": now,
                    }
                    ev = record_realtime_event(conn, "payments.submitted", "payments", tx_ref, receipt, source=payer_label)
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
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
            if tier not in ("freemium", "pro"):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "tier must be freemium or pro."})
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
                        if tier == "pro" and plan not in ("pro", "ent_1000", "ent_2500", "ent_5000"):
                            if plan == "task_pass" and user["task_pass_credits"] > 0:
                                conn.execute(
                                    "UPDATE users SET task_pass_credits = task_pass_credits - 1 WHERE id = ?",
                                    (user["id"],),
                                )
                            else:
                                self._send_json(
                                    HTTPStatus.PAYMENT_REQUIRED,
                                    {
                                        "ok": False,
                                        "error": "Pro task preview requires an existing Pro plan or demo task credits.",
                                    },
                                )
                                return
                        elif tier == "freemium":
                            if plan == "freemium" and user["free_tasks_used"] >= user["free_tasks_limit"]:
                                self._send_json(
                                    HTTPStatus.PAYMENT_REQUIRED,
                                    {
                                        "ok": False,
                                        "error": "Free task-preview quota reached (3/3). Demo checkout does not grant paid access.",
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
                    ev = record_realtime_event(
                        conn,
                        "tasks.executed",
                        "task_executions",
                        bounty_id,
                        {"bounty_id": bounty_id, "title": title, "tier": tier, "model": model},
                        source=updated_user["username"] if updated_user else "guest",
                    )
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                    self._send_json(HTTPStatus.CREATED, {"ok": True, "user": updated_user})
                finally:
                    conn.close()
            return

        if path in (
            "/api/v1/enterprise/vectors/upsert",
            "/api/v1/enterprise/vectors/search",
            "/api/v1/enterprise/vectors/delete",
        ):
            tenant_id = self._authenticated_tenant_id()
            if tenant_id is None:
                self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Valid authentication is required."})
                return

            try:
                if path == "/api/v1/enterprise/vectors/upsert":
                    document_id = self._vector_document_id(data)
                    text_value = data.get("text", "")
                    title_value = data.get("title", "")
                    metadata = data.get("metadata", {})
                    if document_id is None:
                        return
                    if not isinstance(text_value, str) or not text_value.strip() or len(text_value) > MAX_VECTOR_DOCUMENT_CHARS:
                        self._send_json(
                            HTTPStatus.BAD_REQUEST,
                            {"ok": False, "error": f"text is required and must be at most {MAX_VECTOR_DOCUMENT_CHARS} characters."},
                        )
                        return
                    if not isinstance(title_value, str):
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "title must be a string."})
                        return
                    text = text_value.strip()
                    title = title_value.strip()
                    if len(title) > 300 or not isinstance(metadata, dict):
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "title must be at most 300 characters and metadata must be an object."})
                        return
                    try:
                        metadata_size = len(json.dumps(metadata, ensure_ascii=False, allow_nan=False).encode("utf-8"))
                    except (TypeError, ValueError):
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "metadata must contain valid JSON values."})
                        return
                    if metadata_size > MAX_VECTOR_METADATA_BYTES:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "metadata must be at most 8192 bytes."})
                        return
                    config = _vector_config()
                    _ensure_qdrant_collection(config)
                    chunks = _chunk_vector_text(text)
                    vectors = _get_embeddings(chunks, config)
                    version_id = str(uuid.uuid4())
                    _qdrant_request(
                        config,
                        "PUT",
                        "/points?wait=true",
                        {
                            "points": [
                                {
                                    "id": _vector_point_id(tenant_id, f"{document_id}:{version_id}:{index}"),
                                    "vector": vector,
                                    "payload": {
                                        "tenant_id": tenant_id,
                                        "document_id": document_id,
                                        "version_id": version_id,
                                        "chunk_index": index,
                                        "title": title,
                                        "text": chunk,
                                        "metadata": metadata,
                                    },
                                }
                                for index, (chunk, vector) in enumerate(zip(chunks, vectors))
                            ]
                        },
                    )
                    _qdrant_request(
                        config,
                        "POST",
                        "/points/delete?wait=true",
                        {
                            "filter": {
                                "must": [
                                    {"key": "tenant_id", "match": {"value": tenant_id}},
                                    {"key": "document_id", "match": {"value": document_id}},
                                ],
                                "must_not": [{"key": "version_id", "match": {"value": version_id}}],
                            }
                        },
                    )
                    self._send_json(HTTPStatus.OK, {"ok": True, "document_id": document_id})
                    return

                if path == "/api/v1/enterprise/vectors/search":
                    query_value = data.get("query", "")
                    limit = data.get("limit", 5)
                    if not isinstance(query_value, str) or not query_value.strip() or len(query_value) > MAX_VECTOR_DOCUMENT_CHARS:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "query is required and must be at most 50000 characters."})
                        return
                    query = query_value.strip()
                    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 20:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "limit must be an integer from 1 to 20."})
                        return
                    config = _vector_config()
                    _ensure_qdrant_collection(config)
                    matches = _qdrant_request(
                        config,
                        "POST",
                        "/points/search",
                        {
                            "vector": _get_embeddings([query], config)[0],
                            "limit": limit,
                            "with_payload": True,
                            "filter": {"must": [{"key": "tenant_id", "match": {"value": tenant_id}}]},
                        },
                    )
                    results = []
                    raw_results = (matches or {}).get("result")
                    if not isinstance(raw_results, list):
                        raise VectorServiceError("Vector database returned invalid search results.")
                    for point in raw_results:
                        if not isinstance(point, dict) or not isinstance(point.get("payload"), dict):
                            raise VectorServiceError("Vector database returned invalid search results.")
                        payload = point["payload"]
                        if payload.get("tenant_id") != tenant_id:
                            continue
                        results.append(
                            {
                                "document_id": payload.get("document_id"),
                                "title": payload.get("title", ""),
                                "text": payload.get("text", ""),
                                "metadata": payload.get("metadata", {}),
                                "chunk_index": payload.get("chunk_index", 0),
                                "score": point.get("score"),
                            }
                        )
                    self._send_json(HTTPStatus.OK, {"ok": True, "results": results})
                    return

                document_id = self._vector_document_id(data)
                if document_id is None:
                    return
                config = _vector_config()
                _ensure_qdrant_collection(config)
                _qdrant_request(
                    config,
                    "POST",
                    "/points/delete?wait=true",
                    {
                        "filter": {
                            "must": [
                                {"key": "tenant_id", "match": {"value": tenant_id}},
                                {"key": "document_id", "match": {"value": document_id}},
                            ]
                        }
                    },
                )
                self._send_json(HTTPStatus.OK, {"ok": True, "document_id": document_id})
            except VectorServiceError as exc:
                self._vector_error(exc)
            except (TypeError, ValueError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid vector request: {exc}"})
            return

        if path == "/api/v1/vault/upload":
            raw_file_name = str(data.get("file_name", "")).strip()
            file_name = Path(raw_file_name.replace("\\", "/")).name
            file_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", file_name)[:255].strip()
            file_type = str(data.get("file_type", "application/octet-stream")).strip()[:255]
            encoded_content = data.get("content_base64")
            if not file_name or not isinstance(encoded_content, str):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "file_name and content_base64 are required."})
                return
            try:
                content = base64.b64decode(encoded_content, validate=True)
            except (ValueError, binascii.Error):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "content_base64 must contain valid Base64 data."})
                return
            if not content:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Empty files cannot be uploaded."})
                return
            if len(content) > MAX_VAULT_FILE_BYTES:
                self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"ok": False, "error": f"Files must be {MAX_VAULT_FILE_BYTES // 1000} KB or smaller."})
                return
            token = self._extract_token()
            now = utc_now_iso()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, token)
                    if user is None:
                        self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Sign in to upload files to your vault."})
                        return
                    file_size_mb = len(content) / (1024 * 1024)
                    content_sha256 = hashlib.sha256(content).hexdigest()
                    cur = conn.execute(
                        """
                        INSERT INTO cloud_vault (
                            user_id, file_name, file_type, orig_mb, comp_mb, encryption,
                            content_blob, content_sha256, created_at
                        ) VALUES (?, ?, ?, ?, ?, 'Not encrypted at application layer', ?, ?, ?)
                        """,
                        (user["id"], file_name, file_type or "application/octet-stream",
                         file_size_mb, file_size_mb, content, content_sha256, now),
                    )
                    row = conn.execute(
                        """
                        SELECT id, file_name, file_type, orig_mb, comp_mb, encryption,
                               1 AS has_content, length(content_blob) AS content_bytes,
                               content_sha256, created_at
                        FROM cloud_vault WHERE id = ?
                        """,
                        (cur.lastrowid,),
                    ).fetchone()
                    file_dict = dict(row)
                    ev = record_realtime_event(conn, "vault.uploaded", "cloud_vault", str(file_dict["id"]), file_dict, source=user["username"])
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                    self._send_json(HTTPStatus.CREATED, {"ok": True, "file": file_dict})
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
                    ev = record_realtime_event(conn, "contact.created", "contact_messages", ticket_id, {"ticket_id": ticket_id, "name": name}, source=name)
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                finally:
                    conn.close()
            self._send_json(HTTPStatus.CREATED, {"ok": True, "ticket_id": ticket_id})
            return

        if path == "/api/v1/realtime/publish":
            collection = str(data.get("collection", "")).strip()
            record_key = str(data.get("record_key", "")).strip()
            action = str(data.get("action", "upsert")).strip().lower()
            payload_data = data.get("data", {})
            updated_by = str(data.get("updated_by", "")).strip() or "client"
            if not COLLECTION_RE.match(collection):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "collection must be 1-64 alphanumeric/._- characters."})
                return
            if not record_key or len(record_key) > 128:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "record_key is required and at most 128 characters."})
                return
            if action not in ("upsert", "delete"):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "action must be upsert or delete."})
                return
            try:
                encoded_size = len(json.dumps(payload_data, ensure_ascii=False, allow_nan=False).encode("utf-8"))
            except (TypeError, ValueError):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "data must contain valid JSON values."})
                return
            if encoded_size > MAX_REALTIME_PAYLOAD_BYTES:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"data exceeds {MAX_REALTIME_PAYLOAD_BYTES} bytes."})
                return

            token = self._extract_token()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    user = get_session_user(conn, token)
                    actor = user["username"] if user else updated_by
                    if action == "delete":
                        conn.execute(
                            "DELETE FROM realtime_records WHERE collection = ? AND record_key = ?",
                            (collection, record_key),
                        )
                        ev = record_realtime_event(conn, "record.deleted", collection, record_key, {"collection": collection, "record_key": record_key}, source=actor)
                        conn.commit()
                        REALTIME_HUB.broadcast(ev)
                        self._send_json(HTTPStatus.OK, {"ok": True, "action": "delete", "event": ev})
                        return
                    rec, ev = upsert_realtime_record(conn, collection, record_key, payload_data, updated_by=actor)
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                    self._send_json(HTTPStatus.CREATED, {"ok": True, "action": "upsert", "record": rec, "event": ev})
                finally:
                    conn.close()
            return

        if path == "/api/v1/cloud/sync":
            region = str(data.get("region", "All Global Regions")).strip() or "All Global Regions"
            auto_scale = bool(data.get("auto_scale", True))
            purge_cache = bool(data.get("purge_cache", False))
            node_map = {
                "Mumbai (ap-south-1)": "mumbai-ap-south-1",
                "US-East (us-east-1)": "us-east-1",
                "EU-Central (Frankfurt)": "eu-central-1",
                "Cloudflare Global Edge": "cloudflare-edge",
            }
            targets = list(node_map.items()) if region == "All Global Regions" else [
                (region, node_map.get(region, re.sub(r"[^a-z0-9]+", "-", region.lower()).strip("-") or "custom-node"))
            ]
            events: list[dict[str, Any]] = []
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    for reg_label, node_key in targets:
                        _, ev = upsert_realtime_record(
                            conn,
                            "cloud_nodes",
                            node_key,
                            {
                                "region": reg_label,
                                "status": "configured",
                                "auto_scale": auto_scale,
                                "auto_scale_requested": auto_scale,
                                "cache_purge_requested": purge_cache,
                                "wal_sync": "active",
                            },
                            updated_by="cloud-console",
                        )
                        events.append(ev)
                    conn.commit()
                    for ev in events:
                        REALTIME_HUB.broadcast(ev)
                    status_payload = self._cloud_status_payload(conn)
                finally:
                    conn.close()
            status_payload["synced_region"] = region
            status_payload["purge_cache"] = purge_cache
            status_payload["cache_purge_performed"] = False
            status_payload["autoscaling_performed"] = False
            status_payload["resources_provisioned"] = False
            status_payload["operations_performed"] = ["local cloud-node metadata update", "SQLite CDC event broadcast"]
            self._send_json(HTTPStatus.OK, status_payload)
            return

        if path == "/api/v1/automation/workflows":
            raw_n8n = data.get("n8n_json")
            if isinstance(raw_n8n, str) and raw_n8n.strip():
                try:
                    raw_n8n = json.loads(raw_n8n)
                except json.JSONDecodeError:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "n8n_json must be valid JSON."})
                    return
            if raw_n8n is not None and not isinstance(raw_n8n, dict):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "n8n_json must be a JSON object."})
                return

            name = str(data.get("name") or (raw_n8n.get("name") if isinstance(raw_n8n, dict) else "") or "").strip()
            platform_name = str(data.get("platform", "n8n")).strip().lower() or "n8n"
            pricing_tier = str(data.get("pricing_tier", "free_oss")).strip() or "free_oss"
            trigger_type = str(data.get("trigger_type", "webhook")).strip() or "webhook"
            if raw_n8n is None and trigger_type not in {"webhook", "schedule"}:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"ok": False, "error": "Generated workflows support only webhook or schedule triggers."},
                )
                return
            try:
                webhook_url = _validate_webhook_url(str(data.get("webhook_url", "")))
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": str(exc)})
                return

            if not name:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Workflow name is required."})
                return
            if len(name) > 160:
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Workflow name must be at most 160 characters."})
                return

            workflow_uid = str(data.get("workflow_uid", "")).strip() or f"wf-{platform_name}-{secrets.token_hex(3)}"
            if not WORKFLOW_UID_RE.match(workflow_uid):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid workflow_uid."})
                return

            if isinstance(raw_n8n, dict):
                if not isinstance(raw_n8n.get("nodes"), list):
                    self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Imported n8n_json must include a nodes array."})
                    return
                definition = raw_n8n
                definition.setdefault("name", name)
                definition.setdefault("connections", {})
            else:
                try:
                    callback_url = _chavpk_webhook_callback_url(workflow_uid)
                except ValueError as exc:
                    self._send_json(
                        HTTPStatus.INTERNAL_SERVER_ERROR,
                        {"ok": False, "error": f"Invalid CHAVPK_PUBLIC_URL configuration: {exc}"},
                    )
                    return
                definition = build_n8n_workflow_json(
                    name,
                    workflow_uid,
                    trigger_type=trigger_type,
                    callback_url=callback_url,
                )

            now = utc_now_iso()
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    conn.execute(
                        """
                        INSERT INTO automation_workflows (
                            workflow_uid, name, platform, pricing_tier, trigger_type,
                            webhook_url, definition_json, active, run_count, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, 1, 0, ?)
                        ON CONFLICT(workflow_uid) DO UPDATE SET
                            name = excluded.name,
                            platform = excluded.platform,
                            pricing_tier = excluded.pricing_tier,
                            trigger_type = excluded.trigger_type,
                            webhook_url = excluded.webhook_url,
                            definition_json = excluded.definition_json
                        """,
                        (
                            workflow_uid,
                            name,
                            platform_name,
                            pricing_tier,
                            trigger_type,
                            webhook_url,
                            json.dumps(definition, ensure_ascii=False),
                            now,
                        ),
                    )
                    ev = record_realtime_event(
                        conn,
                        "automation.created",
                        "automation_workflows",
                        workflow_uid,
                        {"workflow_uid": workflow_uid, "name": name, "platform": platform_name, "pricing_tier": pricing_tier},
                        source="automation-hub",
                    )
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                finally:
                    conn.close()
            self._send_json(
                HTTPStatus.CREATED,
                {
                    "ok": True,
                    "workflow": {
                        "workflow_uid": workflow_uid,
                        "name": name,
                        "platform": platform_name,
                        "pricing_tier": pricing_tier,
                        "trigger_type": trigger_type,
                        "webhook_url": webhook_url,
                        "definition": definition,
                        "active": True,
                        "run_count": 0,
                        "created_at": now,
                    },
                },
            )
            return

        if path == "/api/v1/automation/trigger" or path.startswith("/api/v1/automation/webhook/"):
            is_inbound_webhook = path.startswith("/api/v1/automation/webhook/")
            workflow_uid = path.rsplit("/", 1)[-1].strip() if is_inbound_webhook else str(data.get("workflow_uid", "")).strip()
            if not workflow_uid or not WORKFLOW_UID_RE.match(workflow_uid):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Valid workflow_uid is required."})
                return
            payload_obj = data if is_inbound_webhook else data.get("payload", {})
            if not isinstance(payload_obj, dict):
                payload_obj = {"value": payload_obj}
            dispatch_live = bool(data.get("dispatch_live", False)) and not is_inbound_webhook
            started = time.monotonic()
            now = utc_now_iso()

            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    wf = conn.execute(
                        "SELECT * FROM automation_workflows WHERE workflow_uid = ?",
                        (workflow_uid,),
                    ).fetchone()
                    if not wf and not is_inbound_webhook:
                        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Workflow not found: {workflow_uid}"})
                        return
                    platform_name = wf["platform"] if wf else "n8n"
                    webhook_url = wf["webhook_url"] if wf else ""
                finally:
                    conn.close()

            dispatch_info: dict[str, Any] = {"dispatched": False, "mode": "inbound_webhook" if is_inbound_webhook else "local_pipeline"}
            run_status = "Succeeded"
            if dispatch_live and webhook_url:
                dispatch_info = _dispatch_outbound_webhook(
                    webhook_url,
                    {
                        "source": "CHAVPK-Chaitanya-AI",
                        "workflow_uid": workflow_uid,
                        "platform": platform_name,
                        "timestamp": now,
                        "payload": payload_obj,
                    },
                )
                if not dispatch_info.get("dispatched"):
                    run_status = "Webhook Error"

            duration_ms = max(1, int((time.monotonic() - started) * 1000))
            trigger_source = "inbound-webhook" if is_inbound_webhook else "manual-trigger"

            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    if wf:
                        conn.execute(
                            "UPDATE automation_workflows SET run_count = run_count + 1, last_run_at = ? WHERE workflow_uid = ?",
                            (now, workflow_uid),
                        )
                    cur = conn.execute(
                        """
                        INSERT INTO automation_runs (
                            workflow_uid, platform, trigger_source, status,
                            request_json, response_json, duration_ms, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            workflow_uid,
                            platform_name,
                            trigger_source,
                            run_status,
                            json.dumps(payload_obj, ensure_ascii=False),
                            json.dumps(dispatch_info, ensure_ascii=False),
                            duration_ms,
                            now,
                        ),
                    )
                    if is_inbound_webhook:
                        upsert_realtime_record(
                            conn,
                            "webhook_inbox",
                            f"{workflow_uid}:{cur.lastrowid}",
                            {"workflow_uid": workflow_uid, "payload": payload_obj, "received_at": now},
                            updated_by="n8n-webhook",
                        )
                    ev = record_realtime_event(
                        conn,
                        "automation.webhook_received" if is_inbound_webhook else "automation.executed",
                        "automation_runs",
                        workflow_uid,
                        {
                            "run_id": cur.lastrowid,
                            "workflow_uid": workflow_uid,
                            "platform": platform_name,
                            "status": run_status,
                            "duration_ms": duration_ms,
                            "dispatch": dispatch_info,
                        },
                        source=trigger_source,
                    )
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                finally:
                    conn.close()

            self._send_json(
                HTTPStatus.OK,
                {
                    "ok": run_status == "Succeeded",
                    "run": {
                        "id": cur.lastrowid,
                        "workflow_uid": workflow_uid,
                        "platform": platform_name,
                        "trigger_source": trigger_source,
                        "status": run_status,
                        "duration_ms": duration_ms,
                        "response": dispatch_info,
                        "created_at": now,
                    },
                },
            )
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
                    user = get_session_user(conn, self._extract_token())
                    if user is None:
                        self._send_json(HTTPStatus.UNAUTHORIZED, {"ok": False, "error": "Sign in to delete vault files."})
                        return
                    cur = conn.execute(
                        "DELETE FROM cloud_vault WHERE id = ? AND user_id = ?",
                        (int(raw_id), user["id"]),
                    )
                    if cur.rowcount == 0:
                        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "File not found."})
                        return
                    ev = record_realtime_event(conn, "vault.deleted", "cloud_vault", raw_id, {"id": int(raw_id)}, source="vault")
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                finally:
                    conn.close()
            self._send_json(HTTPStatus.OK, {"ok": True})
            return
        if parsed.path.startswith("/api/v1/automation/workflows/"):
            workflow_uid = parsed.path.rsplit("/", 1)[-1].strip()
            if not workflow_uid or not WORKFLOW_UID_RE.match(workflow_uid):
                self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": "Invalid workflow_uid"})
                return
            with DB_LOCK:
                conn = get_connection(self.db_path)
                try:
                    cur = conn.execute("DELETE FROM automation_workflows WHERE workflow_uid = ?", (workflow_uid,))
                    if cur.rowcount == 0:
                        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Workflow not found"})
                        return
                    ev = record_realtime_event(conn, "automation.deleted", "automation_workflows", workflow_uid, {"workflow_uid": workflow_uid}, source="automation-hub")
                    conn.commit()
                    REALTIME_HUB.broadcast(ev)
                finally:
                    conn.close()
            self._send_json(HTTPStatus.OK, {"ok": True, "workflow_uid": workflow_uid})
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": "Not found"})

    def _serve_static(self, req_path: str) -> None:
        clean_path = unquote(req_path)
        rel = "index.html" if clean_path in ("/", "") else clean_path.lstrip("/")
        target = (BASE_DIR / rel).resolve()
        try:
            rel_parts = target.relative_to(BASE_DIR).parts
        except ValueError:
            self.send_error(HTTPStatus.FORBIDDEN, "Forbidden")
            return
        if (
            not target.is_file()
            or any(part.startswith(".") for part in rel_parts)
            or "__pycache__" in rel_parts
            or target.suffix.lower() in (".db", ".sqlite", ".sqlite3", ".pyc")
        ):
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


class ChavpkHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def run_server(host: str = "127.0.0.1", port: int = 8000, db_path: Path = DEFAULT_DB_PATH) -> None:
    init_db(db_path)
    ChavpkHandler.db_path = db_path
    httpd = ChavpkHTTPServer((host, port), ChavpkHandler)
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
