# The CHAVPK — System Architecture

## Overview

The CHAVPK is a **single-page application (SPA)** that runs in two modes:

1. **Static mode** (`file://` or any static host): Uses browser's IndexedDB with WebCrypto for auth
2. **Server mode** (`python server.py`): Uses SQLite3 database with PBKDF2-SHA256 auth

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          CLIENT (Browser)                                    │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        index.html (4.4 MB)                           │    │
│  │                                                                      │    │
│  │  ╔══════════╗ ╔══════════╗ ╔══════════╗ ╔══════════╗ ╔══════════╗  │    │
│  │  ║   Home   ║ ║LangGraph ║ ║ Find     ║ ║Currencies║ ║Plans/Pay ║  │    │
│  │  ║   Tab    ║ ║  AI Tab  ║ ║ Client   ║ ║   Tab    ║ ║   Tab    ║  │    │
│  │  ╚══════════╝ ╚══════════╝ ╚══════════╝ ╚══════════╝ ╚══════════╝  │    │
│  │  ╔══════════╗ ╔══════════╗ ╔══════════╗                             │    │
│  │  ║  Blogs   ║ ║  About   ║ ║ Login/DB ║                             │    │
│  │  ║   Tab    ║ ║   Tab    ║ ║   Tab    ║   8 total tabs              │    │
│  │  ╚══════════╝ ╚══════════╝ ╚══════════╝                             │    │
│  │                                                                      │    │
│  │  ┌────────────────────────────────────────────────────────────────┐  │    │
│  │  │               Dual DB Adapter (inline JS)                       │  │    │
│  │  │                                                                  │  │    │
│  │  │  ┌──────────────────┐          ┌──────────────────────────────┐ │  │    │
│  │  │  │  Server Adapter  │  ───►    │   IndexedDB Fallback Adapter │ │  │    │
│  │  │  │  fetch() REST API│  (fail) ─►  WebCrypto SHA-256           │ │  │    │
│  │  │  │  127.0.0.1:8000  │          │  Browser localStorage        │ │  │    │
│  │  │  └──────────────────┘          └──────────────────────────────┘ │  │    │
│  │  └────────────────────────────────────────────────────────────────┘  │    │
│  │                                                                      │    │
│  │  External APIs: open.er-api.com (FX rates, 1-hour cache)            │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
                              │ HTTP REST (JSON)
                              ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       SERVER (Python 3.11+ stdlib only)                      │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                     server.py (48 KB)                                │    │
│  │                                                                      │    │
│  │  http.server.BaseHTTPRequestHandler                                  │    │
│  │  ├── CORS headers (permissive for dev)                               │    │
│  │  ├── Static file serving (/, /index.html, /assets/*)                 │    │
│  │  └── /api/* routing (11 endpoints)                                   │    │
│  │                                                                      │    │
│  │  Auth Engine                                                         │    │
│  │  ├── PBKDF2-HMAC-SHA256 (310,000 iterations, 32-byte random salt)   │    │
│  │  ├── Session token: UUID4, stored in DB                              │    │
│  │  ├── OTP: 6-digit, single-use, 10-minute expiry                     │    │
│  │  └── Role check: member / founder                                    │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                              │                                               │
│  ┌───────────────────────────▼─────────────────────────────────────────┐    │
│  │                   SQLite3 Database (chavpk_auth.db)                  │    │
│  │                                                                      │    │
│  │  users  sessions  otps  payments  tasks  vault  contacts  quotas    │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Database Schema

### Table: `users`
```sql
CREATE TABLE users (
    id          TEXT PRIMARY KEY,       -- UUID4
    username    TEXT UNIQUE NOT NULL,
    email       TEXT UNIQUE NOT NULL,
    full_name   TEXT NOT NULL,
    password_hash TEXT NOT NULL,        -- PBKDF2-HMAC-SHA256 hex
    salt        TEXT NOT NULL,          -- 32-byte random hex
    role        TEXT DEFAULT 'member',  -- 'member' | 'founder'
    plan        TEXT DEFAULT 'freemium',-- 'freemium' | 'task_pass' | 'pro'
    virtual_id  TEXT UNIQUE,            -- username@chavpk.ai
    company_id  TEXT UNIQUE,            -- PK-XXXXXX
    task_quota  INTEGER DEFAULT 3,
    task_quota_used INTEGER DEFAULT 0,
    is_verified INTEGER DEFAULT 0,
    created_at  TEXT,
    updated_at  TEXT
);
```

### Table: `sessions`
```sql
CREATE TABLE sessions (
    id          TEXT PRIMARY KEY,       -- UUID4 token
    user_id     TEXT NOT NULL,
    created_at  TEXT,
    expires_at  TEXT,                   -- 24h from creation
    is_active   INTEGER DEFAULT 1,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

### Table: `otps`
```sql
CREATE TABLE otps (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL,
    email       TEXT NOT NULL,
    otp_code    TEXT NOT NULL,          -- 6-digit string
    created_at  TEXT,
    expires_at  TEXT,                   -- 10 min from creation
    is_used     INTEGER DEFAULT 0,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

### Table: `payments`
```sql
CREATE TABLE payments (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL,
    plan        TEXT NOT NULL,          -- 'task_pass' | 'pro'
    method      TEXT NOT NULL,          -- 'upi' | 'chc'
    utr         TEXT UNIQUE NOT NULL,   -- Unique Transaction Reference
    amount_inr  REAL,
    amount_usd  REAL,
    status      TEXT DEFAULT 'pending', -- 'pending' | 'confirmed'
    created_at  TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

### Table: `tasks`
```sql
CREATE TABLE tasks (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL,
    title       TEXT NOT NULL,
    description TEXT,
    task_type   TEXT DEFAULT 'custom',
    priority    TEXT DEFAULT 'normal',
    status      TEXT DEFAULT 'queued',  -- 'queued' | 'processing' | 'completed' | 'failed'
    result      TEXT,
    created_at  TEXT,
    completed_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

### Table: `vault`
```sql
CREATE TABLE vault (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL,
    filename    TEXT NOT NULL,
    content_type TEXT,
    size_bytes  INTEGER,
    file_path   TEXT,
    uploaded_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

### Table: `contacts`
```sql
CREATE TABLE contacts (
    id          TEXT PRIMARY KEY,
    user_id     TEXT,                   -- NULL for anonymous
    name        TEXT NOT NULL,
    email       TEXT NOT NULL,
    subject     TEXT,
    message     TEXT NOT NULL,
    category    TEXT DEFAULT 'general',
    status      TEXT DEFAULT 'open',
    created_at  TEXT
);
```

### Table: `task_quotas`
```sql
CREATE TABLE task_quotas (
    user_id     TEXT PRIMARY KEY,
    quota_limit INTEGER DEFAULT 3,
    quota_used  INTEGER DEFAULT 0,
    reset_at    TEXT,
    FOREIGN KEY (user_id) REFERENCES users(id)
);
```

---

## Dual DB Adapter

The frontend uses a **unified DB interface** that transparently switches between two backends:

```javascript
const db = {
    // Primary: HTTP REST → server.py → SQLite3
    async login(identifier, password, type) { ... },
    async register(data) { ... },
    async getUser(token) { ... },
    async submitPayment(data, token) { ... },
    // ... 8 more methods
};
```

**Selection logic:**
1. On page load, attempt `GET /api/health`
2. If response within 500ms → use **Server Adapter** (SQLite3)
3. If timeout or network error → use **IndexedDB Adapter** (browser)
4. Adapter selection is cached for session duration
5. Can be manually toggled in Login tab

---

## LangGraph Pipeline

```
Input Query (from user)
        │
        ▼
   ┌─────────┐
   │ Planner │  — Classifies intent, selects pipeline branch
   └────┬────┘
        │
        ▼
   ┌────────────┐
   │ Researcher │  — Fetches context (FX rates, task history, user data)
   └─────┬──────┘
         │
         ▼
   ┌─────────┐
   │  Coder  │  — Generates response / code / deliverable
   └────┬────┘
        │
        ▼
   ┌─────────┐
   │  Critic │  — Validates output, checks for errors
   └────┬────┘
        │
        ▼
   ┌───────────┐
   │ Publisher │  — Formats and streams output to user
   └───────────┘
```

**Intent routing:**

| Keyword | Handler |
|---------|---------|
| `payment`, `upi`, `qr` | Payment flow UI |
| `currency`, `fx`, `rate` | Live FX Gateway |
| `task`, `code`, `build` | Task Executor |
| `harshul`, `founder`, `about` | About section |
| `sql`, `database`, `db` | DB Stats API |
| `globe`, `client`, `freelance` | Globe navigator |

---

## Security Design

### Password Security
- Algorithm: PBKDF2-HMAC-SHA256
- Iterations: 310,000 (NIST 2024 recommendation)
- Salt: 32 bytes, cryptographically random, unique per user
- Output: 64-character hex digest

### Session Security
- Tokens: UUID4 (128-bit random)
- Stored server-side in `sessions` table
- 24-hour expiry, single-use logout invalidation
- Never stored in localStorage (IndexedDB only in fallback mode)

### XSS Prevention
- All user input passed through `escapeHtml()` before DOM insertion
- No `innerHTML` with user data; uses `textContent` or sanitized HTML

### Payment Security
- UTR (transaction reference) stored with UNIQUE constraint — prevents double-activation
- Amount validation server-side against plan pricing table
- No credit card or sensitive financial data stored

### Founder Gating
- INR conversion view requires `role='founder'` in DB
- `/api/db/stats` requires founder token
- Client-side: `state.ownerMode` flag, enforced on every render cycle

---

## Frontend Component Map

```
index.html
├── <head>
│   ├── Meta tags (SEO, OG, Twitter Card, Schema.org JSON-LD)
│   ├── CDN: Tailwind CSS, D3.js, Chart.js, Lucide Icons, Google Fonts
│   └── Inline <style>: Custom animations (lightning, globe, neon)
│
├── <body>
│   ├── #navbar — Top navigation with 8 tab buttons + language picker
│   ├── #sidebar — Collapsible feature navigator
│   │
│   ├── #tab-home — Hero section, feature cards, quick launch buttons
│   ├── #tab-agent — LangGraph 5-node UI, chat interface, mic/camera/GPS
│   ├── #tab-globe — D3.js virtual globe, client cards, bounty listings
│   ├── #tab-currency — FX rate table, converter, CHC tracker
│   ├── #tab-pricing — Plans comparison, UPI QR, CHC payment, receipt
│   ├── #tab-blogs — 6 blog cards with content modal
│   ├── #tab-about — Founder profile, venture info, feature cards
│   └── #tab-auth — Login/register forms, DB adapter toggle, stats
│
└── <script> (inline)
    ├── Constants (UPI_ID, FOUNDER_*, PLANS)
    ├── State management (global `state` object)
    ├── DB Adapter (server + IndexedDB implementations)
    ├── LangGraph engine (animateLangGraph, processQuery)
    ├── Globe renderer (D3 geo, client node system)
    ├── FX Gateway (fetchFxRates, renderCurrencyTable)
    ├── Payment engine (renderQrSection, handlePaymentSubmit)
    ├── Task Mode (freemiumTaskEngine, executeTask)
    ├── i18n engine (applyLang, 10 language dictionaries)
    ├── Audio synthesis (playShankhChime, Web Audio API)
    └── Init (DOMContentLoaded, tab routing, event listeners)
```
