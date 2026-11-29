# The CHAVPK — The ChitraHarsha Chaitanya AI App 🇮🇳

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
- [LangGraph AI Agent](#langgraph-ai-agent)
- [Multi-Language Support](#multi-language-support)
- [Deployment](#deployment)
- [Environment Variables](#environment-variables)
- [About the Founder](#about-the-founder)
- [License](#license)

---

## About The Project

**The CHAVPK — The ChitraHarsha Chaitanya** is a full-stack, offline-first, agentic AI web application ecosystem. The name is rooted in Indian Sanskrit heritage:

- 🎨 **Chitra** — Vision, creative intelligence
- 🌟 **Harsha** — Joyful innovation, boundless energy  
- ✨ **Chaitanya** — Unified consciousness, awakened intelligence

The platform combines a **LangGraph 5-node multi-agent AI system**, **virtual client globe**, **live FX currency gateway**, **CHC cryptocurrency**, **UPI QR checkout**, **Freemium Task Mode**, and a **SQLite3 auth database** with IndexedDB fallback — all running from a single Python file and one HTML file, with zero external Python dependencies.

---

## Features

### 🤖 LangGraph Multi-Agent AI
- 5-node animated pipeline: Planner → Researcher → Coder → Critic → Publisher
- Context-aware responses to task queries, UPI payments, SQL, currencies, and founder info
- Real-time streaming simulation with node highlighting

### 🌐 Virtual Client Globe (D3.js)
- Interactive 3D SVG globe with touch/click client nodes
- 150+ virtual client profiles across 6 continents
- Pro bounty leads ($1K–$5K), recruiter contacts, hackathon listings

### 💱 Live FX Currency Gateway
- Real-time mid-market rates: USD, EUR, GBP, SGD, AUD, AED, JPY
- CHC Cryptocurrency (1 CHC = $12.50 USD)
- INR treasury view gated behind Founder authentication
- Cross-currency converter with live historical sparklines

### 🎯 Freemium Task Mode Engine
| Tier | Tasks | Features |
|------|-------|----------|
| **Starter Freemium** | 3 free AI tasks | Custom Task Sandbox, LangGraph access |
| **Task Pass** ₹499 ($6) | +10 Pro credits | Custom deliverables, priority processing |
| **Chaitanya Pro** ₹2,499 ($29/mo) | Unlimited | Pro bounties $1K–$5K, INR gateway, vault |

Custom enterprise tasks can also be submitted as an atomic batch of up to 10 titles with a shared brief. Choose Light (1 worker slot), Balanced (2), or Heavy (4); the mode and worker limit are recorded per task, and the server applies quota/credit checks to the entire batch before saving it. The current task executor is simulated and does not provision real parallel workers or run an LLM.

### 💳 UPI QR Checkout
- Actual UPI QR code (IAH — Infinity Aggarwal Harshul)
- UPI deep link: `upi://pay?pa=aggarwalharshul49-1@okhdfcbank`
- UTR duplicate guard, receipt generation, payment history
- CHC Crypto alternative payment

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

### 🌍 10-Language i18n
Full UI translations: English · Hindi · Sanskrit · Tamil · Spanish · French · German · Japanese · Arabic · Chinese

### 📝 Content & Blogs
- 6 AI-generated engineering blog posts
- Virtual Interview Timer with prep prompts
- Placement portal, social media links
- Contact ticket system with DB logging

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     index.html (Single Page App)                │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐          │
│  │ LangGraph│ │ FX Globe │ │Plans/QR  │ │  About   │  ... 8   │
│  │  AI Tab  │ │   Tab    │ │   Tab    │ │   Tab    │   tabs   │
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
  │  │        SQLite3 Database (9 tables)       │  │
  │  │ users · sessions · OTP/email verification │  │
  │  │ payments · tasks · vault · contacts       │  │
  │  │ vector_tenants (optional vector isolation)│  │
  │  └─────────────────────────────────────────┘  │
  │  11 REST endpoints (health, auth, tasks…)      │
  └───────────────────────────────────────────────┘
```

### Database Schema (9 Tables)

| Table | Purpose |
|-------|---------|
| `users` | Accounts with PBKDF2-SHA256 hashed passwords, roles, and task quotas |
| `sessions` | Active URL-safe random session tokens with expiry |
| `otp_challenges` | Single-use one-time passwords |
| `email_verifications` | Email verification state |
| `payments` | UPI/CHC transaction records with UTR duplicate guard |
| `task_executions` | Task execution records |
| `cloud_vault` | Uploaded file metadata |
| `contact_messages` | Support tickets submitted by users |
| `vector_tenants` | Stable per-account Qdrant tenant isolation IDs |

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
| `POST` | `/api/v1/tasks/execute-batch` | Required | Atomically record 1–10 tasks with Light/Balanced/Heavy execution metadata |
| `GET/POST/DELETE` | `/api/v1/vault/*` | Optional | Vault metadata operations |
| `POST` | `/api/v1/contact` | None | Submit support ticket |
| `GET` | `/api/v1/db/stats` | None | Database counts and recent users |
| `POST` | `/api/v1/enterprise/vectors/{upsert,search,delete}` | Token | Qdrant-backed account-scoped retrieval |

See [docs/API.md](docs/API.md) for full request/response examples.

---

## Freemium Model

```
Starter Freemium (Free)
├── 3 AI client tasks (LangGraph processed)
├── Custom Task Sandbox
├── Globe browsing (read-only)
└── Basic chat + mic + camera

Task Pass ₹499 / $6 (One-time)
├── +10 Pro task credits
├── Custom deliverable pipeline
├── Priority processing
└── Receipt + history

Chaitanya Pro ₹2,499 / $29 per month
├── Unlimited tasks
├── Pro bounties ($1K–$5K)
├── Founder INR Gateway
├── Vault access
└── Full API access
```

---

## Payment & UPI QR

Payments go directly to the founder's verified UPI:

| Field | Value |
|-------|-------|
| **UPI ID** | `aggarwalharshul49-1@okhdfcbank` |
| **Payee Name** | Harshul Aggarwal (IAH) |
| **QR Code** | Embedded in app (Plans & Pay tab) |

**UPI Deep Link:**
```
upi://pay?pa=aggarwalharshul49-1@okhdfcbank&pn=Harshul%20Aggarwal%20(IAH)&cu=INR
```

**Demo behavior:** Enter a transaction reference in the app. The server checks its format and uniqueness, then grants the plan; it does not verify the payment with a bank or blockchain provider. Do not use this flow for real paid entitlements.

---

## Authentication System

### PBKDF2-SHA256 (Server Mode)
```
Password → PBKDF2-HMAC-SHA256 (100,000 iterations, 16-byte salt) → stored hash
```
- Session tokens: cryptographically random URL-safe tokens, stored in `sessions`
- OTP: 6-digit, single-use, 10-minute expiry
- Founder role checks are performed for founder-only UI sections; not all API endpoints enforce the role server-side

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
| **Member** | `aarav.sharma` | `Chavpk@1` | `aarav.sharma@chavpk.ai` | `PK-904128` |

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

## LangGraph AI Agent

The app simulates a 5-node LangGraph pipeline:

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

**Context-aware routing** handles:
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

### Cloudflare Workers / Serverless
The frontend works as a pure static site. For server features, deploy `server.py` on any Python-capable host (Railway, Render, PythonAnywhere, etc.).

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

**Connect:**
- 🌐 [Official Site](https://sites.google.com/view/infinityaggarwalharshul/home)
- 💻 [GitHub (156+ repos)](https://github.com/infinity-aggarwalharshul)
- 🔗 [LinkedIn](https://in.linkedin.com/in/harshul-aggarwal-383729234)
- 📧 harshulaggarwal004@gmail.com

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
