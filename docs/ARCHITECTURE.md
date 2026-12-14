# CHAVPK Chaitanya — System Architecture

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
│  │                        index.html (4.8 MB)                           │    │
│  │                        problem_solver.js                              │    │
│  │                                                                      │    │
│  │  14 Interactive Front Views + Command Drawer Modules:                 │    │
│  │  Home · LangGraph AI · Code AI Studio · Marketing Canvas · Sheets     │    │
│  │  Voice AI · Calendar · Rapid Prototyper · Find Client · Currencies    │    │
│  │  Plans & Pay · Blogs · About Founder (+ Esports) · Login / DB         │    │
│  │                                                                      │    │
│  │  ┌────────────────────────────────────────────────────────────────┐  │    │
│  │  │               Dual DB + Real-Time Sync Adapter                  │  │    │
│  │  │                                                                  │  │    │
│  │  │  ┌──────────────────────┐      ┌──────────────────────────────┐ │  │    │
│  │  │  │  Server Adapter      │ ───► │  IndexedDB v2 + Broadcast    │ │  │    │
│  │  │  │  REST + EventSource  │(fail)│  WebCrypto SHA-256           │ │  │    │
│  │  │  │  Any HTTP(S) Host    │      │  Offline Real-Time Sync      │ │  │    │
│  │  │  └──────────────────────┘      └──────────────────────────────┘ │  │    │
│  │  └────────────────────────────────────────────────────────────────┘  │    │
│  │                                                                      │    │
│  │  External APIs: open.er-api.com (FX rates) · n8n/Webhook Bridges    │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
                              │ HTTP REST + SSE (JSON / text/event-stream)
                              ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       SERVER (Python 3.11+ stdlib only)                      │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                     server.py (ChavpkHTTPServer)                     │    │
│  │                                                                      │    │
│  │  http.server.ThreadingHTTPServer (allow_reuse_address, daemon)       │    │
│  │  ├── CORS headers & static file serving (dotfile/DB path hardened)   │    │
│  │  ├── Real-Time Hub: In-process thread-safe SSE pub/sub broadcaster   │    │
│  │  ├── Cloud & Automation API: /api/v1/cloud/*, /api/v1/automation/*   │    │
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
│  │                 SQLite3 WAL Database (chavpk_auth.db)                │    │
│  │                                                                      │    │
│  │  users · sessions · OTP/email verifications · payments · tasks      │    │
│  │  vault · contacts · vector_tenants · realtime_records               │    │
│  │  realtime_events (CDC) · automation_workflows · automation_runs      │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Database Schema

### Optional Enterprise Vector Search

Server mode can connect to Qdrant and an OpenAI-compatible embeddings API when configured. The SQLite database stores a stable random vector-tenant identifier per user; Qdrant payload filters apply that tenant to upsert, search, replacement, and deletion operations. Long documents are embedded as overlapping chunks. Without vector-service configuration, the core app continues to run and vector endpoints respond with `503 Service Unavailable`.

This is per-account isolation, not shared organization-level access. Vector search is an API capability and is not currently connected to the simulated task-generation pipeline.

The current SQLite schema is initialized in `server.py` and contains `users`, `sessions`, `otp_challenges`, `email_verifications`, `payments`, `task_executions`, `cloud_vault`, `contact_messages`, `vector_tenants`, `realtime_records`, `realtime_events`, `automation_workflows`, and `automation_runs`.

### Real-Time Database & ChitraFlow Automation Architecture
- **Change Data Capture (CDC) & SSE:** Mutations to `realtime_records`, `users`, `payments`, `task_executions`, `cloud_vault`, `contact_messages`, and `automation_*` append an immutable row to `realtime_events` (`seq`, `event_type`, `collection`, `record_key`, `payload_json`) and broadcast via `RealtimeHub` to active `/api/v1/realtime/stream` SSE connections.
- **Offline Real-Time Sync:** When running statically without `server.py`, `DB` uses IndexedDB v2 object stores plus `BroadcastChannel('chavpk_realtime_db')` for same-browser-profile multi-tab updates. It is not cross-device synchronization, and local tabs are not reported as SSE subscribers.
- **Automation compatibility:** ChitraFlow stores workflow metadata, records manual/inbound-webhook runs, and supports generic HTTP webhook exchange. Compatible n8n JSON is optional import/export interoperability only; imported workflow graphs are not executed by the app. It has no native connectors, background scheduler, or automatic database-change triggers.
- **Cloud/runtime metadata:** `/api/v1/cloud/status` reports the running app/server and database runtime. `/api/v1/cloud/sync` stores region and operation-request metadata and emits local events; neither route provisions infrastructure or configures an external cloud provider.
- **Vault storage:** Static mode stores file Blobs in browser IndexedDB. Server mode stores uploaded bytes in SQLite `cloud_vault` BLOBs, scopes access to the authenticated user, and supports download/delete. The app does not apply file encryption or compression; provider-backed object storage is not implemented. Legacy metadata-only records have no downloadable content.

---

## Dual DB Adapter

The frontend uses a **unified DB interface** that transparently switches between two backends:

```javascript
const DB = {
    // Primary: HTTP REST + EventSource SSE → server.py → SQLite3 WAL
    async login(payload) { ... },
    async register(payload) { ... },
    async publishRealtime(collection, record_key, data) { ... },
    async saveWorkflow(payload) { ... },
    async uploadVault(file) { ... },
    // ... plus IndexedDB v2 + BroadcastChannel fallback
};
```

**Selection logic:**
1. On page load over HTTP/HTTPS (both `localhost` and Cloud Server hosts), attempt `GET /api/v1/health` with JSON content-type verification
2. If valid JSON `ok: true` within 1400ms → use **Server Adapter** (SQLite3 WAL) + connect `EventSource('/api/v1/realtime/stream')`
3. If timeout, 404, or `file://` → use **IndexedDB v2 Adapter** + `BroadcastChannel('chavpk_realtime_db')`
4. Adapter selection is reflected live in the Login tab, Home KPIs, and Left Drawer status badge

---

## Simulated Task Pipeline

The five named stages below are a front-end animation only. They do not invoke LangGraph or an LLM, and the task preview is not a generated or verified deliverable.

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
- Reference submissions are stored as `Demo - Unverified`; they do not activate paid entitlements
- Proposed enterprise prices are sales-assisted display offers, not active subscriptions or checkout plans
- No credit card or sensitive financial data stored

### Enterprise Problem-Solving Studio
- `problem_solver.js` produces deterministic, explainable prioritization and action-plan data without sending case details to an external model or server
- Light, Standard, and Heavy modes produce 3, 6, or 9 action workstreams and cap the browser-local active case board at 3, 10, or 25 cases
- JSON export is available; local cases are not shared across browsers or team members and have no server backup
- The priority score is a decision-support aid, not a financial forecast or autonomous execution
- Enterprise monthly prices are proposed and sales-assisted; billing, team access control, and contracted service levels are not implemented

### Founder Gating
- `/api/v1/db/stats` requires an authenticated account with `role='founder'`; other founder-only UI controls are not substitutes for API authorization.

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
│   ├── #tab-agent — simulated task preview, chat interface, mic/camera/GPS
│   ├── #tab-globe — D3.js virtual globe, client cards, bounty listings
│   ├── #tab-currency — FX rate table, converter, CHC tracker
│   ├── #tab-pricing — Plans comparison, UPI QR, CHC payment, receipt
│   ├── #tab-blogs (#view-blogs) — Technical articles modal
│   ├── #tab-about (#view-about) — Founder profile, CHAVPK Esports & The IAH Esports buttons
│   ├── #tab-auth (#view-auth) — Login/register forms, Virtual ID QR, DB status
│   ├── #view-codestudio — Code AI Studio (ChitraFlow Turbo Mode + GitHub Sync)
│   ├── #view-studio — Marketing Canvas & Reels Typography/Audio Studio
│   ├── #view-voiceai — Conversational Voice AI (13-language Client Desk)
│   ├── #view-calendar — Scheduling Calendar (.ICS + Google/Standard sync)
│   ├── #view-prototype — Rapid Prototyping Tool (ChitraFlow Turbo + API Keys)
│   └── #view-sheetsdocs — Sheets Studio (Excel/CSV Sheets & Word Docs)
│
└── <script> (inline + problem_solver.js)
    ├── Constants (UPI_ID, state)
    ├── Dual DB + Real-Time Sync Adapter (Server SQLite WAL+SSE & IndexedDB v2)
    ├── Drawer Modules: cloudserver, realtimedb, automation (n8n.io), solver (problem_solver.js), enterprise, scholar, connectors, datascience, techsuite, blockchain, antitheft, storage, backend, autoupdate, owner, placements, social
    ├── Task-preview animation (animateLangGraph, synthesizeSmartAiReply)
    ├── Globe renderer (D3 geo, client node system)
    ├── FX Gateway (refreshLiveRates, renderFxTable)
    ├── Payment engine (updateCheckoutAmounts, submitClientPayment)
    ├── Problem-solving plans (problem_solver.js integrated into Solver Lab)
    ├── i18n engine (changeGlobalLanguage, 10 language dictionaries)
    ├── Audio synthesis (playShankhChime, Web Audio API)
    └── Init (DOMContentLoaded, DB.init, DB.connectRealtimeStream, Chart.js)
```
