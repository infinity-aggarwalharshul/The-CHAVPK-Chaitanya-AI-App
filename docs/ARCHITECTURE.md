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
│  │  └── Versioned /api/v1/* routing                                     │    │
│  │                                                                      │    │
│  │  Auth Engine                                                         │    │
│  │  ├── PBKDF2-HMAC-SHA256 (100,000 iterations, 16-byte random salt)   │    │
│  │  ├── Session token: secrets.token_urlsafe, stored in DB              │    │
│  │  ├── OTP: 6-digit, single-use, 10-minute expiry                     │    │
│  │  └── Role check: member / founder                                    │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                              │                                               │
│  ┌───────────────────────────▼─────────────────────────────────────────┐    │
│  │                   SQLite3 Database (chavpk_auth.db)                  │    │
│  │                                                                      │    │
│  │  users · sessions · OTP/email verifications · payments · tasks      │    │
│  │  vault · contacts · vector_tenants                                  │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Database Schema

### Optional Enterprise Vector Search

Server mode can connect to Qdrant and an OpenAI-compatible embeddings API when configured. The SQLite database stores a stable random vector-tenant identifier per user; Qdrant payload filters apply that tenant to upsert, search, replacement, and deletion operations. Long documents are embedded as overlapping chunks. Without vector-service configuration, the core app continues to run and vector endpoints respond with `503 Service Unavailable`.

This is per-account isolation, not shared organization-level access. Vector search is an API capability and is not currently connected to the simulated task-generation pipeline.

The current SQLite schema is initialized in `server.py` and contains `users`, `sessions`, `otp_challenges`, `email_verifications`, `payments`, `task_executions`, `cloud_vault`, `contact_messages`, and `vector_tenants`. Task quota counters live on each user row; they are not stored in a separate quota table. `task_executions` records optional `batch_id` and an `execution_mode`/`worker_limit` pair (`light`/1, `balanced`/2, `heavy`/4). Existing databases are migrated with a `light` default. The batch API validates quota/credits and writes each task and usage update in one SQLite transaction. The current executor is simulated; the worker limit is metadata, not a running worker pool.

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
1. On page load, attempt `GET /api/v1/health`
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
- Iterations: 100,000
- Salt: 16 bytes, cryptographically random, unique per user
- Output: 64-character hex digest

### Session Security
- Tokens: `secrets.token_urlsafe(32)`
- Stored server-side in `sessions` table
- 7-day expiry; logout deletes the session
- Browser stores the current session token in localStorage

### XSS Prevention
- All user input passed through `escapeHtml()` before DOM insertion
- No `innerHTML` with user data; uses `textContent` or sanitized HTML

### Payment Security
- UTR/reference stored with UNIQUE constraint — prevents duplicate references
- Server selects plan pricing, but does not verify payment with a provider
- No credit card or sensitive financial data stored

### Founder Gating
- INR conversion view requires `role='founder'` in DB
- Founder-only views are intended to be gated in the UI; `/api/v1/db/stats` itself currently has no server-side role check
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
