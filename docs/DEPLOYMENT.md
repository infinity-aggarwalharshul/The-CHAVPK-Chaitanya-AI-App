# The CHAVPK — Deployment Guide

## Deployment Options

| Option | Auth | DB | Difficulty | Best For |
|--------|------|----|-----------|---------|
| Static (file://) | IndexedDB | Browser | ⭐ Easy | Local demo |
| GitHub Pages | IndexedDB | Browser | ⭐⭐ Easy | Public showcase |
| Cloudflare Pages | IndexedDB | Browser | ⭐⭐ Easy | CDN-backed demo |
| VPS + Python | SQLite3 | Server | ⭐⭐⭐ Medium | Full features |
| Cloud (Railway/Render) | SQLite3 | Server | ⭐⭐⭐ Medium | Production demo |

---

## Option 1: Static Deployment (Simplest)

No server needed. IndexedDB auth fallback activates automatically.

### GitHub Pages

1. Push `index.html` and `assets/` to `main` branch
2. Go to **Settings → Pages → Source: Deploy from branch (main)**
3. URL: `https://infinity-aggarwalharshul.github.io/The-CHAVPK-Chaitanya-AI-App/`

> **Note:** `server.py` and SQLite auth won't work on GitHub Pages. Users will use the browser-side IndexedDB auth fallback.

### Cloudflare Pages

1. Connect your GitHub repo to Cloudflare Pages
2. Build command: (leave empty — static HTML)
3. Build output directory: `/` (root)
4. Deploy

### Direct File Open
```bash
# Windows
start index.html

# macOS
open index.html

# Linux
xdg-open index.html
```

---

## Option 2: Python Server Mode (Full Features)

Requires Python 3.11+ — **no pip install needed** (stdlib only).

### Local Development

```bash
git clone https://github.com/infinity-aggarwalharshul/The-CHAVPK-Chaitanya-AI-App.git
cd The-CHAVPK-Chaitanya-AI-App

# Default: http://127.0.0.1:8000
python server.py

# Custom host/port
python server.py --host 0.0.0.0 --port 9000

# Custom DB path
python server.py --db /data/chavpk.db

# Override founder password
set CHAVPK_FOUNDER_PASSWORD=YourSecurePass2026    # Windows
export CHAVPK_FOUNDER_PASSWORD=YourSecurePass2026  # Linux/macOS
python server.py
```

The server:
- Auto-creates `chavpk_auth.db` on first run
- Seeds 2 demo accounts (founder + member)
- Logs requests to stdout
- Serves `index.html` and `assets/` as static files

### VPS Deployment (Linux)

```bash
# Install Python 3.11 (Ubuntu/Debian)
sudo apt update && sudo apt install python3.11 python3.11-dev

# Clone repo
git clone https://github.com/infinity-aggarwalharshul/The-CHAVPK-Chaitanya-AI-App.git
cd The-CHAVPK-Chaitanya-AI-App

# Run as systemd service
sudo tee /etc/systemd/system/chavpk.service > /dev/null <<EOF
[Unit]
Description=CHAVPK AI App Server
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/chavpk
ExecStart=/usr/bin/python3.11 server.py --host 127.0.0.1 --port 8000
Restart=always
RestartSec=5
Environment=CHAVPK_FOUNDER_PASSWORD=YourSecurePass2026
Environment=CHAVPK_DB_PATH=/data/chavpk_auth.db

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl enable chavpk
sudo systemctl start chavpk
sudo systemctl status chavpk
```

### Nginx Reverse Proxy (Optional, for HTTPS)

```nginx
server {
    listen 80;
    server_name yourdomain.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name yourdomain.com;

    ssl_certificate /etc/letsencrypt/live/yourdomain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/yourdomain.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_cache off;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## Option 3: Cloud Platforms & Containers

The repository includes `Dockerfile`, `Procfile`, and `render.yaml` as deployment starting points (zero third-party Python packages required). Deploying `server.py` provides the SQLite WAL, SSE, and HTTP webhook APIs. It does not provision cloud nodes, enable autoscaling, purge caches, or configure external database adapters. On ephemeral hosting plans, SQLite data is not durable unless you configure persistent storage.

### Docker (Any Cloud / VPS / Cloud Run / Fly.io)
```bash
docker build -t chavpk-chaitanya-ai .
docker run -d -p 8000:8000 -v chavpk_data:/data \
  -e CHAVPK_DB_PATH=/data/chavpk_auth.db \
  -e CHAVPK_FOUNDER_PASSWORD=YourSecurePass2026 \
  chavpk-chaitanya-ai
```

### Railway (Recommended for quick cloud deployment)

1. Create a new project on [Railway](https://railway.app)
2. Connect your GitHub repo (`Procfile` runs `python server.py --host 0.0.0.0 --port $PORT`)
3. Add environment variables:
   - `CHAVPK_FOUNDER_PASSWORD` = your secure password
   - `HOST` = `0.0.0.0` (Railway injects `$PORT` automatically, and `server.py` reads both `HOST` and `PORT`)
4. Attach a persistent volume at `/data` and set `CHAVPK_DB_PATH=/data/chavpk_auth.db`

### Render

1. Connect your GitHub repo using the included `render.yaml` Blueprint (or create a Python Web Service manually)
2. Build Command: (leave empty)
3. Start Command: `python server.py --host 0.0.0.0 --port $PORT`
4. Health Check Path: `/api/v1/health`
5. Environment variables: `CHAVPK_FOUNDER_PASSWORD`, `HOST=0.0.0.0`
6. For generated n8n callbacks, set `CHAVPK_PUBLIC_URL` to the publicly reachable HTTPS base URL of this app (no trailing slash). The default callback address is localhost and is only suitable for local testing.

### PythonAnywhere

1. Upload all files via the Files tab
2. Go to **Web → Add a new web app → Manual configuration → Python 3.11**
3. Set WSGI configuration to point to your `server.py`
4. The SQLite DB will persist in your home directory

---

## Environment Variables Reference

| Variable | Default | Description |
|----------|---------|-------------|
| `CHAVPK_FOUNDER_PASSWORD` | `Founder@2026` | Founder account password at DB seeding |
| `HOST` | `127.0.0.1` | Server bind address |
| `PORT` | `8000` | Server listen port |
| `CHAVPK_DB_PATH` | `./chavpk_auth.db` | SQLite database file path |
| `CHAVPK_PUBLIC_URL` | `http://127.0.0.1:8000` | Public base URL used in generated n8n callback workflows; set to the deployed HTTPS origin for hosted use |
| `CHAVPK_QDRANT_URL` | unset | Qdrant base URL; enables enterprise vector endpoints |
| `CHAVPK_QDRANT_API_KEY` | unset | Qdrant API key, if required by the deployment |
| `CHAVPK_QDRANT_COLLECTION` | `chavpk-enterprise` | Qdrant collection name |
| `CHAVPK_EMBEDDING_API_URL` | `https://api.openai.com/v1/embeddings` | OpenAI-compatible embeddings endpoint |
| `CHAVPK_EMBEDDING_API_KEY` | unset | Embeddings provider credential |
| `CHAVPK_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model identifier |
| `CHAVPK_VECTOR_SIZE` | `1536` | Vector dimension; must match the embedding model |
| `CHAVPK_EMBEDDING_DIMENSIONS` | unset | Optional embedding API dimensions parameter; must match vector size |

Enterprise vector search is optional and available only in Python server mode. Configure the Qdrant and embeddings URLs/credentials before enabling it. For production, keep credentials in the hosting provider's secret manager, use HTTPS, and set vector dimensions to the selected model's output. Document text is sent to the configured embedding provider and stored in the configured Qdrant collection as overlapping chunks with account-scoped payload filters. The current task pipeline is simulated and does not automatically use vector search to generate task responses.

---

## Security Checklist for Production

- [ ] Change `CHAVPK_FOUNDER_PASSWORD` from default `Founder@2026`
- [ ] Run behind HTTPS (nginx + Let's Encrypt / Cloudflare)
- [ ] Set `HOST=127.0.0.1` if behind reverse proxy (not `0.0.0.0`)
- [ ] Store `chavpk_auth.db` outside the web root
- [ ] Regularly backup the SQLite DB: `cp chavpk_auth.db chavpk_auth.db.bak`
- [ ] Never commit `chavpk_auth.db` to git (it's in `.gitignore`)
- [ ] Review CORS settings in `server.py` for production use

---

## Troubleshooting

### Server won't start
```bash
# Check Python version (needs 3.11+)
python --version

# Check port availability
netstat -an | grep 8000      # Linux/macOS
netstat -an | findstr 8000   # Windows

# Run with explicit Python path
python3.11 server.py
```

### Database errors
```bash
# Delete and recreate (dev only — loses all data)
del chavpk_auth.db    # Windows
rm chavpk_auth.db     # Linux/macOS
python server.py      # Auto-recreates with seed data
```

### Auth not working in browser
- Ensure server is running: `curl http://127.0.0.1:8000/api/v1/health`
- If server unreachable, IndexedDB fallback activates — check Login tab for adapter indicator
- Clear browser cache/IndexedDB: DevTools → Application → IndexedDB → Delete

### FX rates not loading
- The app fetches from `open.er-api.com` — requires internet connection
- Rates are cached for 1 hour in `state.fxRatesPerUsd`
- If offline, cached rates from last session are used
