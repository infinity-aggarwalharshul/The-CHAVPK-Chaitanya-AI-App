# The CHAVPK — Full API Documentation

**Base URL (server mode):** `http://127.0.0.1:8000`  
**Content-Type:** `application/json`  
**Authentication:** `Authorization: Bearer <session_token>` (where required)

---

## Table of Contents

1. [Health Check](#1-health-check)
2. [Register](#2-register)
3. [Login](#3-login)
4. [Logout](#4-logout)
5. [Current User (Me)](#5-current-user-me)
6. [Verify Email (Send OTP)](#6-verify-email-send-otp)
7. [Validate OTP](#7-validate-otp)
8. [Submit Payment](#8-submit-payment)
9. [Execute Task](#9-execute-task)
10. [Vault Operations](#10-vault-operations)
11. [Contact / Support Ticket](#11-contact--support-ticket)
12. [Database Stats (Founder Only)](#12-database-stats-founder-only)

---

## 1. Health Check

**`GET /api/health`**

Returns server status and SQLite database statistics.

**Response:**
```json
{
  "status": "ok",
  "version": "4.9.0",
  "db": {
    "users": 2,
    "sessions": 1,
    "payments": 0,
    "tasks": 0
  },
  "uptime_seconds": 42.5
}
```

---

## 2. Register

**`POST /api/register`**

Create a new user account.

**Request Body:**
```json
{
  "username": "john.doe",
  "email": "john@example.com",
  "password": "SecurePass@123",
  "full_name": "John Doe"
}
```

**Success (201):**
```json
{
  "success": true,
  "message": "Account created successfully",
  "user": {
    "id": "uuid-here",
    "username": "john.doe",
    "email": "john@example.com",
    "full_name": "John Doe",
    "virtual_id": "john@chavpk.ai",
    "company_id": "PK-123456",
    "role": "member",
    "plan": "freemium",
    "task_quota": 3
  }
}
```

**Error (409 — duplicate):**
```json
{
  "error": "Username or email already exists"
}
```

**Validation Rules:**
- `username`: 3–50 chars, alphanumeric + underscore/dot
- `password`: min 8 chars, must contain uppercase, lowercase, digit
- `email`: valid email format

---

## 3. Login

**`POST /api/login`**

Login with one of 4 modes.

**Request Body:**
```json
{
  "login_type": "virtual_id",
  "identifier": "john@chavpk.ai",
  "password": "SecurePass@123"
}
```

**`login_type` options:**

| Type | `identifier` field |
|------|-------------------|
| `virtual_id` | Email (e.g. `john@chavpk.ai`) |
| `company_id` | Company ID (e.g. `PK-123456`) |
| `founder` | Username (`harshul.founder`) |
| `guest` | Any string (creates temp session) |

**Success (200):**
```json
{
  "success": true,
  "token": "uuid-session-token",
  "user": {
    "id": "uuid",
    "username": "john.doe",
    "full_name": "John Doe",
    "role": "member",
    "plan": "freemium",
    "task_quota": 3,
    "task_quota_used": 0,
    "company_id": "PK-123456",
    "virtual_id": "john@chavpk.ai"
  }
}
```

**Error (401):**
```json
{
  "error": "Invalid credentials"
}
```

---

## 4. Logout

**`POST /api/logout`**  
**Auth Required:** Yes

**Request Body:** `{}` (empty)

**Success (200):**
```json
{
  "success": true,
  "message": "Logged out successfully"
}
```

---

## 5. Current User (Me)

**`GET /api/me`**  
**Auth Required:** Yes

**Success (200):**
```json
{
  "id": "uuid",
  "username": "john.doe",
  "email": "john@example.com",
  "full_name": "John Doe",
  "role": "member",
  "plan": "freemium",
  "task_quota": 3,
  "task_quota_used": 1,
  "company_id": "PK-123456",
  "virtual_id": "john@chavpk.ai",
  "created_at": "2026-11-26T08:00:00Z"
}
```

**Error (401):**
```json
{
  "error": "Invalid or expired session token"
}
```

---

## 6. Verify Email (Send OTP)

**`POST /api/verify-email`**  
**Auth Required:** Yes

Sends a 6-digit OTP to the user's email.

**Request Body:** `{}` (uses token to identify user)

**Success (200):**
```json
{
  "success": true,
  "message": "OTP sent to john@example.com",
  "otp_expires_in": 600
}
```

> **Note:** In the current implementation, the OTP is returned in the response for demo purposes. In production, it would be sent via email only.

---

## 7. Validate OTP

**`POST /api/otp`**

Validate a one-time password.

**Request Body:**
```json
{
  "email": "john@example.com",
  "otp": "482917"
}
```

**Success (200):**
```json
{
  "success": true,
  "message": "OTP verified successfully",
  "token": "new-session-token-if-applicable"
}
```

**Error (400 — expired/invalid):**
```json
{
  "error": "OTP is invalid or has expired"
}
```

---

## 8. Submit Payment

**`POST /api/payments/submit`**  
**Auth Required:** Yes

Record a UPI or CHC payment for plan activation.

**Request Body:**
```json
{
  "plan": "task_pass",
  "method": "upi",
  "utr": "UTR123456789012",
  "amount_inr": 499,
  "amount_usd": 6
}
```

| Field | Values |
|-------|--------|
| `plan` | `task_pass`, `pro` |
| `method` | `upi`, `chc` |
| `utr` | Transaction reference (12–20 chars) |
| `amount_inr` | Integer (499 for Task Pass, 2499 for Pro) |
| `amount_usd` | Integer (6 or 29) |

**Success (200):**
```json
{
  "success": true,
  "message": "Payment recorded. Plan activated: Task Pass",
  "receipt_id": "RCP-20261126-001",
  "plan": "task_pass",
  "task_credits_added": 10,
  "new_quota": 13,
  "timestamp": "2026-11-26T08:30:00Z"
}
```

**Error (409 — duplicate UTR):**
```json
{
  "error": "Duplicate UTR: this transaction has already been processed"
}
```

---

## 9. Execute Task

**`POST /api/tasks/execute`**  
**Auth Required:** Yes

Submit an AI task for processing.

**Request Body:**
```json
{
  "title": "Build a REST API in Python",
  "description": "Create a simple REST API with SQLite backend",
  "task_type": "custom",
  "priority": "normal"
}
```

| `task_type` | Description |
|-------------|-------------|
| `custom` | Custom client deliverable |
| `bounty` | Pro bounty ($1K–$5K, Pro plan only) |
| `analysis` | Data analysis task |
| `code` | Code generation task |

**Success (200):**
```json
{
  "success": true,
  "task_id": "TASK-20261126-042",
  "status": "completed",
  "result": "LangGraph Pipeline Result: ...",
  "quota_remaining": 2,
  "processing_time_ms": 1240
}
```

**Error (403 — quota exceeded):**
```json
{
  "error": "Freemium task quota exceeded. Upgrade to Task Pass (₹499) for +10 credits.",
  "quota_used": 3,
  "quota_limit": 3,
  "upgrade_url": "/api/payments/submit"
}
```

---

## 10. Vault Operations

**Auth Required:** Yes (Pro plan for uploads)

### List Vault Files

**`GET /api/vault/list`**

**Response:**
```json
{
  "files": [
    {
      "id": "FILE-001",
      "name": "report.pdf",
      "type": "application/pdf",
      "size": 204800,
      "uploaded_at": "2026-11-26T08:00:00Z"
    }
  ],
  "count": 1,
  "storage_used_bytes": 204800
}
```

### Upload File

**`POST /api/vault/upload`**

**Request Body:**
```json
{
  "filename": "report.pdf",
  "content_type": "application/pdf",
  "size": 204800,
  "data_base64": "JVBERi0xLjQg..."
}
```

**Success (201):**
```json
{
  "success": true,
  "file_id": "FILE-002",
  "message": "File uploaded to vault"
}
```

### Delete File

**`DELETE /api/vault/delete`**

**Request Body:**
```json
{
  "file_id": "FILE-001"
}
```

**Success (200):**
```json
{
  "success": true,
  "message": "File deleted from vault"
}
```

---

## 11. Contact / Support Ticket

**`POST /api/contact`**  
**Auth:** Optional

**Request Body:**
```json
{
  "name": "John Doe",
  "email": "john@example.com",
  "subject": "Payment not activated",
  "message": "I paid ₹499 via UPI but my Task Pass is not active yet.",
  "category": "payment"
}
```

**Success (200):**
```json
{
  "success": true,
  "ticket_id": "TKT-20261126-007",
  "message": "Support ticket submitted. Response within 24 hours.",
  "estimated_response": "2026-11-27T08:30:00Z"
}
```

---

## 12. Database Stats (Founder Only)

**`GET /api/db/stats`**  
**Auth Required:** Yes (Founder role only)

**Success (200):**
```json
{
  "tables": {
    "users": { "count": 15, "latest": "2026-11-26T08:00:00Z" },
    "sessions": { "count": 3, "active": 2 },
    "payments": { "count": 8, "total_inr": 4985 },
    "tasks": { "count": 42, "completed": 40, "failed": 2 },
    "vault": { "count": 7, "total_bytes": 1048576 },
    "contacts": { "count": 2, "unresolved": 1 },
    "otps": { "count": 5, "expired": 3 }
  },
  "server_uptime_seconds": 3600,
  "db_size_bytes": 81920
}
```

**Error (403 — not founder):**
```json
{
  "error": "Founder authentication required"
}
```

---

## Error Response Format

All errors follow this format:

```json
{
  "error": "Human-readable error message",
  "code": "ERROR_CODE",
  "details": {}
}
```

## HTTP Status Codes

| Code | Meaning |
|------|---------|
| 200 | Success |
| 201 | Created |
| 400 | Bad Request (validation error) |
| 401 | Unauthorized (no/invalid token) |
| 403 | Forbidden (insufficient permissions) |
| 404 | Not Found |
| 409 | Conflict (duplicate record) |
| 429 | Too Many Requests |
| 500 | Internal Server Error |
