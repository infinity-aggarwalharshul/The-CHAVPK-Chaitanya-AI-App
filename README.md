# CHAVPK Chaitanya 🇮🇳

<div align="center">

![Made in India](https://img.shields.io/badge/Made%20in-India%20🇮🇳-FF9933?style=for-the-badge)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=for-the-badge)
![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![SQLite3](https://img.shields.io/badge/SQLite3-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Offline-First PWA](https://img.shields.io/badge/Offline--First-PWA-5A0FC8?style=for-the-badge)
![Vanilla JS](https://img.shields.io/badge/Vanilla-JS-F7DF1E?style=for-the-badge&logo=javascript&logoColor=black)

**An independent, pre-registration AI ecosystem — not a registered company**

[🌐 Official Site](https://sites.google.com/view/infinityaggarwalharshul/home) · [💻 GitHub](https://github.com/infinity-aggarwalharshul) · [🔗 LinkedIn](https://in.linkedin.com/in/harshul-aggarwal-383729234)

</div>

---

> [!IMPORTANT]
> **Pre-Registration Venture Disclosure:** The ChitraHarshaVPK Ventures ("The CHAVPK") is an **independent, pre-registration deep-tech startup** founded solely by **Harshul Aggarwal**. It is **NOT** a registered Pvt Ltd company or any other formal corporate entity. All intellectual property rights belong to the founder.

---

## 📖 Table of Contents

- [About The Project](#about-the-project)
- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [API Reference](#api-reference)
- [Freemium Model](#freemium-model)
- [Payment & UPI QR](#payment--upi-qr)
- [Authentication System](#authentication-system)
- [Demo Accounts](#demo-accounts)
- [Tech Stack](#tech-stack)
- [Simulated Task Pipeline](#simulated-task-pipeline)
- [Multi-Language Support](#multi-language-support)
- [Deployment](#deployment)
- [Environment Variables](#environment-variables)
- [About the Founder](#about-the-founder)
- [License](#license)

---

## About The Project

**The CHAVPK — The ChitraHarsha Chaitanya** is an offline-first application prototype with a simulated task pipeline, local decision-support tools, and an optional SQLite API. The name is rooted in Indian Sanskrit heritage:

- 🎨 **Chitra** — Vision, creative intelligence
- 🌟 **Harsha** — Joyful innovation, boundless energy  
- ✨ **Chaitanya** — Unified consciousness, awakened intelligence

The single-page app includes simulated task previews, sample globe content, an FX display, a demo payment-reference form, and an explainable browser-local problem planner. The optional Python/SQLite API supports authentication and selected application data; these features are a prototype, not a production AI task service or enterprise subscription platform.

---

## Features

### 🤖 Simulated Task Preview
- The interface displays a staged task pipeline; it does not run a LangGraph agent or generate AI deliverables
- Task records and quotas are demo behavior, not proof of completed work or paid access

### 🌐 Virtual Client Globe (D3.js)
- Interactive 3D SVG globe with touch/click client nodes
- Sample client/profile content for demonstration; listings are not verified client leads or outreach

### 💱 Live FX Currency Gateway
- Real-time mid-market rates: USD, EUR, GBP, SGD, AUD, AED, JPY
- CHC is an illustrative in-app unit, not a verified or redeemable cryptocurrency
- INR treasury view gated behind Founder authentication
- Cross-currency converter with live historical sparklines

### 🎯 Freemium Task Mode Engine
| Tier | Tasks | Features |
|------|-------|----------|
| **Starter Freemium** | 3 demo task records | Custom Task Sandbox, simulated pipeline |
| **Task Pass demo** ₹799 ($9) | Reference flow only | Does not verify payment or grant paid credits |
| **Chaitanya Pro demo** ₹3,999 ($49/mo) | Reference flow only | Pro Suite workbenches preview in browser |

### 🛠️ Pro Suite AI Workbenches & ChitraFlow Turbo Mode
- **Code AI Studio:** Syntax/bug diagnostics, drag-and-drop file loading, full-screen workspace, GitHub sync, and **ChitraFlow Turbo Mode**
- **Marketing Canvas:** Custom aspect ratios, 1:1/4:5/9:16/16:9 templates, reel typography/subtitles, AI voiceover mastering, and PNG/CSV export
- **Sheets Studio:** Separate **Excel / CSV Sheets** and **Word Docs** sub-tabs with live auto-sum and `.csv`/`.doc` export
- **Conversational Voice AI:** 24/7 customer desk personas with 13-language speech synthesis and transcript logging
- **Scheduling Calendar:** Campaign scheduling, Google/Standard calendar connectors, and `.ics` calendar export
- **Rapid Prototyping Tool:** Online/offline prototype blueprints, API key manager, and GitHub push simulator
- **CHAVPK Scholar:** Deep research and novelty evaluation preview
- **ChitraFlow Autonomous Execution:** Local Machine Bridge & Turbo Auto-Pilot orchestration across studios (zero third-party trademarked branding)

### 🔗 ChitraFlow Automation Hub
- ChitraFlow stores workflows in the selected backend and can record manual or inbound-webhook runs; it does not run as a background scheduler or provide native provider connectors.
- The integrations catalog describes webhook-compatible external tools, not configured/verified connections. Compatible n8n workflow JSON can be imported/exported as an interoperability format; provider accounts, credentials, and execution remain external.
- Generated compatible workflows support webhook and hourly schedule triggers when imported and activated in a compatible external runner. Database-change triggers are not implemented. Configure `CHAVPK_PUBLIC_URL` to the public base URL before importing callbacks into hosted services.

### ⚡ Real-Time Database & Cloud Runtime Telemetry
- **Native Real-Time DB:** SQLite3 WAL mode with Change Data Capture (`realtime_records`, `realtime_events`) and **Server-Sent Events (`GET /api/v1/realtime/stream`)**
- **Offline Real-Time Sync:** Browser `BroadcastChannel('chavpk_realtime_db')` + IndexedDB v2 stores (`realtime_records`, `realtime_events`, `automation_workflows`, `automation_runs`); BroadcastChannel shares updates between tabs in the same browser profile, not across devices.
- **Cloud Server Console:** Reports the current app runtime, DB/WAL and SSE telemetry (`/api/v1/cloud/status`). `/api/v1/cloud/sync` stores region metadata and broadcasts a local CDC event; it does not provision servers, autoscale, purge caches, or connect Supabase/Firebase/Turso/Upstash. Qdrant is separately configurable for vector search. Deployment manifests are provided, but deployment and persistent storage must be configured with the hosting provider.

### 📦 Cloud Storage & Multimodal Vault
- Stores uploaded file bytes in the selected backend: browser IndexedDB in static mode or SQLite in server mode.
- Server uploads require a signed-in user and are isolated to that user's vault; files are limited to 1 MB each. Legacy metadata-only entries remain listed as unavailable for download.
- The app does not compress files, provide provider-backed cloud storage, or encrypt file content at the application layer. Browser vault data is local to the browser profile; server files use the server's SQLite database and its hosting/storage configuration.

### 🧭 Enterprise Problem-Solving Studio
- Evidence-led intake for the problem, desired outcome, impact, urgency, feasibility, deadline, and constraints
- Explainable weighted priority score, 3/6/9 action workstreams, 30/60/90-day decision gates, risk mitigations, and success metrics
- Light, Standard, and Heavy modes support a browser-local case board of up to 3, 10, or 25 active cases
- Export plans as JSON; case data stays in the current browser profile and is not shared with a team or backed up to the server
- This is deterministic decision support, not an AI model, financial forecast, or autonomous execution system

### Enterprise pilot pricing (proposed; sales-assisted)
| Package | Proposed price | Planning scope |
|---------|----------------|----------------|
| Enterprise Light Pilot | $1,000/month | Light mode; up to 3 active local cases |
| Enterprise Scale | $2,500/month | Standard mode; up to 10 active local cases |
| Enterprise Portfolio | $5,000+/month | Heavy mode; up to 25 active local cases; custom scope |

These are proposed prices, not active subscriptions. The project is pre-registration and has no billing provider, shared enterprise workspace, or contracted service levels. Contact the founder to discuss scope; confirm legal terms, deliverables, support, and payment verification before any purchase.

### 💳 Demo Payment Reference Form
- The UI displays a UPI QR code and destination; the app does not verify transfers or issue paid entitlements
- Do not use the demo form for real purchases
- Demo reference records and history; the app does not verify bank or crypto transfers and does not activate paid entitlements
- CHC Crypto alternative reference field (no blockchain verification)

### 🔐 Dual Auth Database
- **Primary**: Python SQLite3 server with PBKDF2-HMAC-SHA256 (100,000 iterations)
- **Fallback**: Browser IndexedDB with WebCrypto SHA-256
- URL-safe random session tokens, single-use OTP challenges
- 4 login modes: Company ID, Virtual ID, Founder, Guest

### 🏢 Enterprise Knowledge Search (Optional)
- Qdrant-backed vector storage with an OpenAI-compatible embeddings API
- Authenticated, chunked document upsert, semantic search, and deletion endpoints
- Results and writes are isolated to the authenticated account
- Disabled until vector-service environment variables are configured
- Document text is sent to the configured embedding service and stored in the configured Qdrant instance
- This API is separate from the simulated task pipeline; it does not claim generated answers are grounded in retrieved documents

### 📱 Multimodal Capabilities
- 📷 Camera (getUserMedia) — capture & upload
- 🎤 Microphone (SpeechRecognition API) — voice commands
- 📍 GPS (Geolocation API) — location context
- 📁 File upload (drag & drop, type-gated vault)

### 🌍 10-Language UI Options
Selected labels and messaging are translated into English · Hindi · Sanskrit · Tamil · Spanish · French · German · Japanese · Arabic · Chinese

### 📝 Content & Blogs
- 6 sample engineering blog posts
- Virtual Interview Timer with prep prompts
- Placement portal, social media links
- Contact ticket system with DB logging

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     index.html (Single Page App)                │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │  Task   │ │ FX Globe │ │Plans/Pay │ │  About   │  ... 8   │
│  │ Preview │ │   Tab    │ │   Tab    │ │   Tab    │   tabs   │
│  └────┬─────┘ └────┬─────┘ └────┬─────┘ └──────────┘          │
│       │             │             │                              │
│  ┌────▼─────────────▼─────────────▼──────────────────────────┐  │
│  │               Dual DB Adapter (db.js inline)               │  │
│  │  ┌──────────────────────┐  ┌───────────────────────────┐  │  │
│  │  │  fetch() → server.py │  │  IndexedDB + WebCrypto    │  │  │
│  │  │  (127.0.0.1:8000)    │  │  (offline fallback)       │  │  │
│  │  └──────────┬───────────┘  └───────────────────────────┘  │  │
│  └─────────────┼──────────────────────────────────────────────┘  │
└────────────────┼────────────────────────────────────────────────┘
                 │
  ┌──────────────▼───────────────────────────────┐
  │            server.py (Python stdlib only)     │
  │  ┌─────────────────────────────────────────┐  │
  │  │       SQLite3 WAL Database (13 tables)   │  │
  │  │ users · sessions · OTP/email verification │  │
  │  │ payments · tasks · vault · contacts       │  │
  │  │ realtime_records · realtime_events (CDC)  │  │
  │  │ automation_workflows · automation_runs    │  │
  │  │ vector_tenants (optional vector isolation)│  │
  │  └─────────────────────────────────────────┘  │
  │  REST + SSE (/api/v1/realtime/stream) + ChitraFlow │
  └───────────────────────────────────────────────┘
```

### Database Schema (13 Tables)

| Table | Purpose |
|-------|---------|
| `users` | Accounts with PBKDF2-SHA256 hashed passwords, roles, and task quotas |
| `sessions` | Active URL-safe random session tokens with expiry |
| `otp_challenges` | Single-use one-time passwords |
| `email_verifications` | Email verification state |
| `payments` | UPI/CHC transaction records with UTR duplicate guard |
| `task_executions` | Task execution records |
| `cloud_vault` | Authenticated per-user file contents and metadata (SQLite server mode) |
| `contact_messages` | Support tickets submitted by users |
| `vector_tenants` | Stable per-account Qdrant tenant isolation IDs |
| `realtime_records` | Real-time key/document store with version tracking (`UNIQUE(collection, record_key)`) |
| `realtime_events` | Append-only Change Data Capture (CDC) event stream for SSE replay |
| `automation_workflows` | ChitraFlow workflow metadata and optional compatible JSON definitions |
| `automation_runs` | Execution logs for manual triggers and inbound webhooks |

---

## Quick Start

### Option 1: Static Mode (file://)
```bash
# Just open index.html — IndexedDB auth fallback activates automatically
# No server needed for basic browsing
start index.html         # Windows
open index.html          # macOS
xdg-open index.html      # Linux
```

### Option 2: Server Mode (Full Auth + SQLite)
```bash
# Requirements: Python 3.11+ (stdlib only — no pip install needed)
git clone https://github.com/infinity-aggarwalharshul/The-CHAVPK-Chaitanya-AI-App.git
cd "The-CHAVPK-Chaitanya-AI-App"

# Start the server (auto-seeds demo accounts, creates DB)
python server.py

# Open in browser
# → http://127.0.0.1:8000
```

### Custom Options
```bash
# Custom host/port/DB path
python server.py --host 0.0.0.0 --port 9000 --db /path/to/my.db

# Override founder password via environment variable
set CHAVPK_FOUNDER_PASSWORD=MySecurePass2026
python server.py
```

---

## API Reference

Base URL: `http://127.0.0.1:8000`

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `GET` | `/api/v1/health` | None | Server health + DB counts |
| `POST` | `/api/v1/auth/register` | None | Register new user |
| `POST` | `/api/v1/auth/login` | None | Login (company, virtual ID, founder, guest) |
| `POST` | `/api/v1/auth/logout` | Token | Invalidate session |
| `GET` | `/api/v1/auth/me` | Token | Current user profile |
| `POST` | `/api/v1/auth/verify-email` | None | Mark email verified (demo flow) |
| `POST` | `/api/v1/auth/otp` | None | Generate demo OTP |
| `POST` | `/api/v1/payments/submit` | Optional | Record UPI/CHC payment reference |
| `POST` | `/api/v1/tasks/execute` | Optional | Record a simulated task execution |
| `GET` | `/api/v1/vault/list` | Token | List files in the signed-in user's vault |
| `POST` | `/api/v1/vault/upload` | Token | Store file content and metadata (maximum 1 MB) |
| `GET` | `/api/v1/vault/{id}/download` | Token | Download the signed-in user's stored file |
| `DELETE` | `/api/v1/vault/{id}` | Token | Delete the signed-in user's file |
| `POST` | `/api/v1/contact` | None | Submit support ticket |
| `GET` | `/api/v1/db/stats` | Founder token | Database counts and recent users |
| `GET` | `/api/v1/realtime/stream` | None | Live SSE real-time DB change stream (`?since=`, `?once=1`) |
| `GET` | `/api/v1/realtime/snapshot` | None | Real-time collections, records, and recent CDC events |
| `POST` | `/api/v1/realtime/publish` | Optional | Upsert/delete real-time document and broadcast via SSE |
| `GET` | `/api/v1/cloud/status` | None | Cloud Server runtime, DB WAL status, and adapters |
| `POST` | `/api/v1/cloud/sync` | None | Save region/autoscaling/cache-purge request metadata only |
| `GET/POST/DELETE` | `/api/v1/automation/workflows` | None | Manage ChitraFlow workflows; optional compatible JSON import/export |
| `POST` | `/api/v1/automation/trigger` | None | Execute workflow & optionally dispatch outbound webhook |
| `POST` | `/api/v1/automation/webhook/{id}` | None | Inbound webhook receiver for n8n, Make, Zapier, Activepieces |
| `POST` | `/api/v1/enterprise/vectors/{upsert,search,delete}` | Token | Qdrant-backed account-scoped retrieval |

See [docs/API.md](docs/API.md) for full request/response examples.

---

## Freemium Model

```
Starter Freemium (Free)
├── 3 simulated task records
├── Custom Task Sandbox
├── Globe browsing (read-only)
└── Basic chat + mic + camera

Task Pass ₹799 / $9 (demo reference only)
└── No payment verification or paid entitlement

Chaitanya Pro ₹3,999 / $49 mo (demo reference only)
└── No payment verification or paid entitlement

Enterprise Light Pilot — proposed $1,000/month
├── Explainable problem triage and action plans
└── Up to 3 active cases in the current browser

Enterprise Scale — proposed $2,500/month
└── Standard-mode plan generation; up to 10 active local cases

Enterprise Portfolio — proposed $5,000+/month
└── Heavy-mode plan generation; up to 25 active local cases
```

Enterprise plans are sales-assisted proposals, not checkout products. Shared workspaces, billing, team access control, and service levels are not implemented.

---

## Payment & UPI QR

The embedded demo QR references the following UPI destination; the app does not verify payment or issue an entitlement:

| Field | Value |
|-------|-------|
| **UPI ID** | `aggarwalharshul49-1@okhdfcbank` |
| **Payee Name** | Harshul Aggarwal (IAH) |
| **QR Code** | Embedded in app (Plans & Pay tab) |

**UPI Deep Link (demo destination):**
```
upi://pay?pa=aggarwalharshul49-1@okhdfcbank&pn=Harshul%20Aggarwal%20(IAH)&cu=INR
```

**Demo behavior:** The server checks reference format and uniqueness and records it as `Demo - Unverified`. It does not verify the payment with a bank or blockchain provider and does not grant paid entitlements. Do not use this flow for real transactions.

---

## Authentication System

### PBKDF2-SHA256 (Server Mode)
```
Password → PBKDF2-HMAC-SHA256 (100,000 iterations, 16-byte salt) → stored hash
```
- Session tokens: cryptographically random URL-safe tokens, stored in `sessions`
- OTP: 6-digit, single-use, 10-minute expiry
- Founder-only database statistics are enforced by the API; vault operations require a signed-in user and are scoped to that user

### IndexedDB Fallback (Offline / file://)
- WebCrypto SHA-256 password hashing
- Stored in browser's IndexedDB
- Activates automatically when server is unreachable

### Login Modes
| Mode | Identifier | Example |
|------|-----------|---------|
| Company ID | `PK-XXXXXX` | `PK-904128` |
| Virtual ID | email@domain | `aarav@chavpk.ai` |
| Founder | username | `harshul.founder` |
| Guest | auto | (auto-generated) |

---

## Demo Accounts

> [!WARNING]
> These are demo/seed accounts for testing only. Change passwords in production.

| Role | Username | Password | Virtual ID | Company ID |
|------|----------|----------|------------|------------|
| **Founder** | `harshul.founder` | `Founder@2026` | `harshulaggarwal004@gmail.com` | `PK-777001` |
| **Member** | `aarav.sharma` | `Chavpk@1` | `aarav.sharma@chavpk.demo` | `PK-904128` |

---

## Tech Stack

### Frontend
| Library | Version | Purpose |
|---------|---------|---------|
| Vanilla JavaScript | ES2022 | Core app logic |
| Tailwind CSS | CDN 3.x | Utility-first styling |
| D3.js | v7 | Virtual globe, charts |
| Chart.js | 4.x | FX rate sparklines |
| Lucide Icons | CDN | Icon set |
| Google Fonts | Orbitron, Inter | Display typography |

### Backend
| Technology | Purpose |
|-----------|---------|
| Python 3.11+ | HTTP server (stdlib `http.server`) |
| SQLite3 | Auth database (stdlib `sqlite3`) |
| PBKDF2-HMAC-SHA256 | Password hashing (stdlib `hashlib`) |
| `secrets.token_urlsafe` | Session tokens |
| JSON | API communication (stdlib `json`) |

**Zero external Python dependencies** — runs with any Python 3.11+ installation.

Enterprise vector search uses external Qdrant and embedding services over HTTPS; see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for configuration. Core server and browser features continue to run without these integrations.

---

## Simulated Task Pipeline

The app animates a five-stage task preview. It does not run LangGraph, call an LLM, or generate verified deliverables:

```
Input Query
     │
     ▼
┌─────────┐    ┌────────────┐    ┌─────────┐    ┌─────────┐    ┌───────────┐
│ Planner │───▶│ Researcher │───▶│  Coder  │───▶│  Critic │───▶│ Publisher │
└─────────┘    └────────────┘    └─────────┘    └─────────┘    └───────────┘
                                                                      │
                                                                      ▼
                                                               Deliverable Output
```

The preview UI routes demo interactions to:
- 💰 Payment / UPI queries → payment flow
- 🌐 Currency / FX queries → live rate fetcher
- 🤖 Task / coding queries → task executor
- 👤 Founder / about queries → About section
- 🔧 SQL / database queries → DB stats
- 🌍 Globe / client queries → globe navigator

---

## Multi-Language Support

The full UI is translated into 10 languages:

| Code | Language | Native Name |
|------|----------|-------------|
| `en` | English | English |
| `hi` | Hindi | हिन्दी |
| `sa` | Sanskrit | संस्कृतम् |
| `ta` | Tamil | தமிழ் |
| `es` | Spanish | Español |
| `fr` | French | Français |
| `de` | German | Deutsch |
| `ja` | Japanese | 日本語 |
| `ar` | Arabic | العربية (RTL) |
| `zh` | Chinese | 中文 |

RTL layout is automatically applied for Arabic.

---

## Deployment

### Static (GitHub Pages / Cloudflare Pages)
```bash
# Just push index.html + assets/
# Note: SQLite auth won't work; IndexedDB fallback activates
# Perfect for demo/showcase deployment
```

### Server Mode (VPS / Cloud)
```bash
# Install Python 3.11+
# Clone repo
git clone https://github.com/infinity-aggarwalharshul/The-CHAVPK-Chaitanya-AI-App.git
cd The-CHAVPK-Chaitanya-AI-App

# Run server
python server.py --host 0.0.0.0 --port 8000

# (Optional) Run behind Nginx/Apache reverse proxy for HTTPS
```

### Cloud Server & Containers
The frontend auto-detects `/api/v1/health` on any HTTP(S) host, so deploying `server.py` to a cloud host automatically connects the UI to the SQLite3 WAL + Real-Time SSE backend. Ready-to-use `Dockerfile`, `Procfile`, and `render.yaml` manifests are included for Docker, Railway, Render, Fly.io, and VPS deployments.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for detailed deployment guides.

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `CHAVPK_FOUNDER_PASSWORD` | `Founder@2026` | Override founder account password |
| `HOST` | `127.0.0.1` | Server bind host |
| `PORT` | `8000` | Server listen port |
| `CHAVPK_DB_PATH` | `./chavpk_auth.db` | SQLite database file path |
| `CHAVPK_QDRANT_URL` | (unset) | Qdrant base URL; enables enterprise vector endpoints |
| `CHAVPK_QDRANT_API_KEY` | (unset) | Qdrant API key, when required |
| `CHAVPK_QDRANT_COLLECTION` | `chavpk-enterprise` | Qdrant collection name |
| `CHAVPK_EMBEDDING_API_URL` | OpenAI embeddings URL | OpenAI-compatible embeddings endpoint |
| `CHAVPK_EMBEDDING_API_KEY` | (unset) | Embeddings provider API key |
| `CHAVPK_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model name |
| `CHAVPK_VECTOR_SIZE` | `1536` | Embedding and collection vector dimension |
| `CHAVPK_EMBEDDING_DIMENSIONS` | (unset) | Optional output dimension sent to compatible embedding APIs |

---

## About the Founder

<div align="center">

**Harshul Aggarwal**  
Full-Stack & Agentic AI Product Engineer  
Founder, The ChitraHarshaVPK Ventures (independent pre-registration venture)

</div>

Harshul Aggarwal is a passionate engineer with expertise across full-stack web development, agentic AI systems, and deep-tech product engineering. He has built 200+ live web applications and maintains an extensive portfolio of open-source projects.

**Education:** B.Tech in Engineering | Specialized in AI/ML systems and distributed architectures

**Skills:** Python · JavaScript · React · Node.js · SQLite · LangGraph · D3.js · AI/ML · Cloud Architecture

**Connect & Businesses:**
- 🌐 [Official Site](https://sites.google.com/view/infinityaggarwalharshul/home)
- 💻 [GitHub (156+ repos)](https://github.com/infinity-aggarwalharshul)
- 🔗 [LinkedIn](https://in.linkedin.com/in/harshul-aggarwal-383729234)
- 🏆 [CHAVPK Esports](https://chavpk-esports-app.pages.dev/)
- 🎮 [The IAH Esports](https://the-iah-esports-app.pages.dev/)
- 🚀 [CHAVPK Ventures](https://the-chitraharshavpk-ventures-pvt-ltd-website.pages.dev/) · [The IAH Creations](https://the-iah-creations.pages.dev/) · [The CHAVPK Sells](https://the-chitrasells-fashions-home-decor-goods.pages.dev/)
- 📧 chavpkchataniya@gmail.com

---

## License

MIT License — Copyright (c) 2026 **Harshul Aggarwal**

See [LICENSE](LICENSE) for full text.

---

> [!NOTE]
> **Pre-Registration Disclosure:** The ChitraHarshaVPK Ventures is an independent, pre-registration deep-tech startup. It is not a registered private limited company. All payments go directly to founder Harshul Aggarwal via UPI (`aggarwalharshul49-1@okhdfcbank`). This software is provided under the MIT License for educational and demonstration purposes.

<div align="center">

Made with ❤️ in India 🇮🇳 by [Harshul Aggarwal](https://sites.google.com/view/infinityaggarwalharshul/home)

</div>
