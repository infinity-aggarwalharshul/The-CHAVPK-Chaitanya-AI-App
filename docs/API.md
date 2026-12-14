# CHAVPK Chaitanya — API Reference

**Base URL:** `http://127.0.0.1:8000`
**Content-Type:** `application/json`  
**Session authentication:** `Authorization: Bearer <session_token>`

The server implements the versioned `/api/v1/*` routes below. Some operations are demo implementations, not production payment, email, or LLM services. Optional authentication on several legacy routes does not make their data access safe for a public deployment; see the access notes below.

## Endpoints

| Method | Path | Authentication | Behavior |
|---|---|---|---|
| `GET` | `/api/v1/health` | None | Health and database counts |
| `POST` | `/api/v1/auth/register` | None | Create a user and session |
| `POST` | `/api/v1/auth/login` | None | Login or guest session |
| `POST` | `/api/v1/auth/logout` | Optional | Delete the supplied session |
| `GET` | `/api/v1/auth/me` | Required | Read current user |
| `POST` | `/api/v1/auth/verify-email` | None | Demo-only email verification flag |
| `POST` | `/api/v1/auth/otp` | None | Generate and return a demo OTP |
| `POST` | `/api/v1/payments/submit` | Optional | Record payment reference and grant plan |
| `GET` | `/api/v1/payments/history` | Optional | Read payment history |
| `POST` | `/api/v1/tasks/execute` | Optional | Record a simulated task execution |
| `GET` | `/api/v1/tasks/history` | Optional | Read task history |
| `GET` | `/api/v1/vault/list` | Required | List the signed-in user's vault files |
| `POST` | `/api/v1/vault/upload` | Required | Store a file and its metadata (maximum 1 MB) |
| `GET` | `/api/v1/vault/{id}/download` | Required | Download a file owned by the signed-in user |
| `DELETE` | `/api/v1/vault/{id}` | Required | Delete a file owned by the signed-in user |
| `POST` | `/api/v1/contact` | None | Submit a support message |
| `GET` | `/api/v1/db/stats` | Founder required | Read aggregate counts and recent users |
| `GET` | `/api/v1/realtime/stream` | None | Live SSE real-time DB stream (`text/event-stream`, `?since=`, `?once=1`) |
| `GET` | `/api/v1/realtime/snapshot` | None | Snapshot of `realtime_records`, `realtime_events`, and collections |
| `POST` | `/api/v1/realtime/publish` | Optional | Upsert or delete a real-time document and broadcast via SSE |
| `GET` | `/api/v1/cloud/status` | None | Cloud Server runtime, SQLite WAL status, SSE subscribers, and adapters |
| `POST` | `/api/v1/cloud/sync` | None | Sync cloud cluster nodes in `cloud_nodes` and broadcast CDC event |
| `GET` | `/api/v1/automation/workflows` | None | List automation workflows, execution runs, and supported tool catalog |
| `POST` | `/api/v1/automation/workflows` | None | Create a ChitraFlow record or import compatible JSON |
| `POST` | `/api/v1/automation/trigger` | None | Execute a workflow and optionally dispatch outbound webhook |
| `POST` | `/api/v1/automation/webhook/{workflow_uid}` | None | Inbound webhook receiver for n8n, Activepieces, Make, Zapier, etc. |
| `DELETE` | `/api/v1/automation/workflows/{workflow_uid}` | None | Delete an automation workflow |
| `POST` | `/api/v1/enterprise/vectors/upsert` | Required | Add or replace account-scoped text |
| `POST` | `/api/v1/enterprise/vectors/search` | Required | Search account-scoped text |
| `POST` | `/api/v1/enterprise/vectors/delete` | Required | Delete account-scoped text |

Protected calls accept a bearer token in the `Authorization` header. The server also accepts `X-Session-Token`.

## Authentication

### Register

`POST /api/v1/auth/register`

Required fields: `full_name`, `username`, `email`, `password`, and `department`. Optional profile fields include `address`, `city`, `state_pin`, `mobile`, `id_proof`, `bank_account`, `bank_name`, and `ifsc`. Passwords must be at least 8 characters. On success, the response includes `ok`, a session `token`, and a sanitized `user`.

### Login

`POST /api/v1/auth/login`

```json
{
  "login_type": "company",
  "identifier": "aarav.sharma",
  "password": "example",
  "passkey": "PK-904128"
}
```

Supported `login_type` values are `company` (default), `virtual_id`, `founder`, and `guest`. Company login accepts username, email, or virtual ID and requires a password plus either a passkey or a valid OTP. Virtual ID login uses the passkey. Founder login requires a password and a passkey or OTP. Guest login returns a guest profile without a persistent token.

### OTP and email verification (demo only)

- `POST /api/v1/auth/otp` with `{"identifier":"user@example.com"}` generates an OTP and returns it as `demo_otp`; it is not emailed.
- `POST /api/v1/auth/verify-email` with `{"email":"user@example.com"}` marks that email verified; it does not send or validate an email challenge.

These are demonstration flows and are not suitable for real identity verification.

## Payments and tasks (demo behavior)

### Submit payment

`POST /api/v1/payments/submit`

```json
{
  "plan": "task_pass",
  "method": "upi_qr",
  "utr_or_hash": "REFERENCE12345"
}
```

The demo API accepts plan keys `task_pass` (₹799 / $9), `pro` (₹3,999 / $49), `ent_1000` ($1,000), `ent_2500` ($2,500), and `ent_5000` ($5,000), and payment methods `upi_qr` and `chc_crypto`. It checks the reference format and duplicate references, then stores the record with status `Demo - Unverified`. It does not confirm a transfer or grant paid plan credits. **Do not use this endpoint for real payments or entitlements.**

### Execute task

`POST /api/v1/tasks/execute`

Accepts `title` (required), `bounty_id`, `tier`, `model`, `reward_usd`, and `summary`. It records the task and applies the demo quota/credit rules. It does not call an LLM or return a generated deliverable; task output in the browser is simulated.

## Enterprise Problem-Solving Studio

The browser loads `problem_solver.js` in static and server modes. It builds deterministic decision-support plans from the supplied problem, desired outcome, impact, urgency, feasibility, deadline, and constraints. The output includes a weighted priority score, mode-specific workstreams, 30/60/90-day decision gates, risks, mitigations, and measurement suggestions.

Light, Standard, and Heavy modes generate 3, 6, or 9 workstreams and set a 3, 10, or 25 active-case limit for the browser-local case board. Plans can be exported as JSON. Case content stays in the current browser profile; it is not sent to the server or shared with a team. The score is not an AI-generated answer, financial forecast, or autonomous action. The case board is not a contracted enterprise workspace.

Proposed sales-assisted monthly packages shown in the UI are $1,000, $2,500, and $5,000+; they are not available through checkout. Billing, subscription management, team workspaces, and service-level agreements are not implemented.

## Vault and administrative routes

Vault uploads require `file_name`, optional `file_type`, and `content_base64` containing the complete file bytes. Files must be non-empty and no larger than 1,000,000 bytes. File bytes are stored in SQLite as a BLOB with a SHA-256 digest; the app does not encrypt them at the application layer, compress them, or send them to a cloud storage provider.

All vault list, upload, download, and delete operations require a valid session and are scoped to that user. Existing metadata-only records are retained but cannot be downloaded. `/api/v1/db/stats` requires an authenticated founder account and returns aggregate counts plus limited profile fields for recent users. The payment and task history routes retain legacy optional-auth behavior and should not be exposed to untrusted users in a production deployment without further access-control changes. The contact route accepts `name`, `email`, and `message`.

## Real-Time Database & Cloud Server

### Snapshot & Publish
- `GET /api/v1/realtime/snapshot?collection=telemetry` returns live `records`, `events`, `collections`, `latest_seq`, and active SSE `subscribers`.
- `POST /api/v1/realtime/publish` accepts `{"collection":"telemetry","record_key":"node-1","data":{"ok":true},"action":"upsert"}` (`action`: `upsert` or `delete`), updates `realtime_records` atomically with version increment, logs to `realtime_events`, and broadcasts to all SSE clients.

### Live SSE Stream
- `GET /api/v1/realtime/stream` streams `text/event-stream` events (`sync`, `record.upserted`, `record.deleted`, `automation.executed`, `automation.webhook_received`, `payments.submitted`, `tasks.executed`, `vault.uploaded`, `users.registered`, `contact.created`). Supports `Last-Event-ID` or `?since=<seq>` replay and `?once=1` for single-frame diagnostics.

### Cloud Server Telemetry & Sync
- `GET /api/v1/cloud/status` returns server version, hostname, Python runtime, uptime, SQLite WAL journal status, DB size, active SSE subscribers, and adapter configuration indicators. Configured external adapter environment variables are not connectivity/health checks. Qdrant has separate optional vector endpoints.
- `POST /api/v1/cloud/sync` records requested region/autoscaling/cache-purge metadata in `cloud_nodes` and emits local CDC events. It does not provision cloud resources, autoscale compute, purge a provider cache, or contact cloud providers. The response exposes `resources_provisioned`, `autoscaling_performed`, and `cache_purge_performed` as false.

## ChitraFlow Automation & Webhooks

- `GET /api/v1/automation/workflows` returns saved ChitraFlow workflow records, recent `automation_runs`, and a catalog of webhook-compatible external platforms. These are not provider-specific native integrations.
- `POST /api/v1/automation/workflows` accepts structured metadata (`name`, `platform`, `pricing_tier`, `trigger_type`, `webhook_url`) or an imported `n8n_json` object containing a `nodes` array; n8n JSON is an interoperability format only.
- Generated workflows support `webhook` and `schedule` triggers (hourly default). They post callback results to this app's `/api/v1/automation/webhook/{workflow_uid}` endpoint, not to the configured outbound dispatch URL. Set `CHAVPK_PUBLIC_URL` to the publicly reachable app base URL before importing the generated workflow into hosted n8n; the default localhost URL is only suitable for a local setup.
- Database-change triggers are not generated or automatically dispatched. A schedule trigger runs in n8n after import/activation; it is not a CHAVPK background scheduler.
- `POST /api/v1/automation/trigger` records a manual run and, if `dispatch_live: true` and `webhook_url` is set, sends an HTTP POST to the external automation endpoint. It does not execute the imported workflow graph itself.
- `POST /api/v1/automation/webhook/{workflow_uid}` receives inbound JSON webhooks from n8n `HTTP Request` nodes or third-party automation platforms, stores payloads in `automation_runs` and `realtime_records` (`webhook_inbox`), and streams them over SSE.

## Enterprise vector search (optional)

Vector operations require a valid authenticated user session, Qdrant, and an embeddings endpoint that follows the OpenAI embeddings request/response format. The server creates the Qdrant collection on first use if it does not exist. Text is sent to the configured embedding service and stored in the configured Qdrant collection as overlapping chunks. Tenant IDs are stable random per-account IDs stored in the `vector_tenants` table; this is account isolation, not shared organization workspaces.

Configure:

| Variable | Default | Description |
|---|---|---|
| `CHAVPK_QDRANT_URL` | unset | Qdrant base URL; required to enable vectors |
| `CHAVPK_QDRANT_API_KEY` | unset | Qdrant API key, if required |
| `CHAVPK_QDRANT_COLLECTION` | `chavpk-enterprise` | Collection name |
| `CHAVPK_EMBEDDING_API_URL` | `https://api.openai.com/v1/embeddings` | OpenAI-compatible embeddings endpoint |
| `CHAVPK_EMBEDDING_API_KEY` | unset | Embedding provider credential |
| `CHAVPK_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `CHAVPK_VECTOR_SIZE` | `1536` | Model output dimension and Qdrant vector size |
| `CHAVPK_EMBEDDING_DIMENSIONS` | unset | Optional embedding API dimensions parameter; must match vector size |

### Upsert

`POST /api/v1/enterprise/vectors/upsert`

```json
{
  "document_id": "employee-handbook",
  "title": "Employee Handbook",
  "text": "The text to index...",
  "metadata": {"department": "people", "source": "handbook.pdf"}
}
```

`document_id` is required (maximum 256 characters) and stable per account. Upserting it replaces that account's previous chunks. `text` is required (maximum 50,000 characters), `title` is optional (maximum 300 characters), and `metadata` is an optional JSON object (maximum 8 KiB).

Success response: `{"ok":true,"document_id":"employee-handbook"}`.

### Search

`POST /api/v1/enterprise/vectors/search`

```json
{"query": "What is the annual leave policy?", "limit": 5}
```

`query` is required (maximum 50,000 characters); `limit` is an integer from 1 to 20 (default `5`). Results include matching text chunks, document metadata, chunk index, and similarity score. Only the authenticated account's points are returned. This retrieval API is not connected to the simulated task-generation pipeline.

### Delete

`POST /api/v1/enterprise/vectors/delete`

```json
{"document_id": "employee-handbook"}
```

Deletes all chunks for this document belonging to the authenticated account.

When vector integration is not configured, vector endpoints return `503`. Upstream errors return `502`; malformed requests return `400`; missing or expired sessions return `401`. Error responses use `{"ok":false,"error":"..."}`.

## Operational notes

- The backend uses SQLite and Python's standard library; Qdrant and embedding provider services are external optional integrations.
- Configure all provider credentials in the deployment secret manager. Use HTTPS for hosted services.
- The default development server is not production hardened. In particular, legacy routes listed above expose global history/statistics and demo payment/email behavior.
