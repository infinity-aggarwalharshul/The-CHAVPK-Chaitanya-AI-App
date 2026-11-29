# The CHAVPK — API Reference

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
| `POST` | `/api/v1/tasks/execute-batch` | Required | Atomically record a batch of 1–10 tasks |
| `GET` | `/api/v1/tasks/history` | Optional | Read task history |
| `GET` | `/api/v1/vault/list` | Optional | Read vault metadata |
| `POST` | `/api/v1/vault/upload` | Optional | Record vault metadata (not file bytes) |
| `DELETE` | `/api/v1/vault/{id}` | Optional | Delete vault metadata |
| `POST` | `/api/v1/contact` | None | Submit a support message |
| `GET` | `/api/v1/db/stats` | None | Read aggregate counts and recent users |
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

Supported plans are `task_pass` and `pro`; payment methods are `upi_qr` and `chc_crypto`. The server checks the plan, reference length, and duplicate references, then records the payment as `Verified` and grants plan credits. **It does not verify a payment with a bank, UPI provider, or blockchain. Do not use this endpoint to grant real paid entitlements.**

### Execute task

`POST /api/v1/tasks/execute`

Accepts `title` (required), `bounty_id`, `tier`, `model`, `reward_usd`, `summary`, and optional `execution_mode` (`light`, `balanced`, or `heavy`; defaults to `light`). It records the task and applies the demo quota/credit rules. It does not call an LLM or return a generated deliverable; task output in the browser is simulated.

### Execute a task batch

`POST /api/v1/tasks/execute-batch` (valid session required)

```json
{
  "execution_mode": "heavy",
  "tier": "freemium",
  "model": "CHAVPK-Quantum-LLM-v4",
  "tasks": [
    {"title": "Analyze quarterly trends", "summary": "Finance: shared brief"},
    {"title": "Review data pipeline", "summary": "Engineering: shared brief"}
  ]
}
```

`tasks` must contain 1–10 objects. Each task needs a title of 1–200 characters; `summary` is optional and limited to 1,000 characters. `execution_mode` accepts `light` (1 worker slot), `balanced` (2), or `heavy` (4). The server records `batch_id`, `execution_mode`, and `worker_limit` on each task and returns the updated user. Freemium quota or Pro task credits are preflighted for the entire batch; if the full batch cannot be accepted, no tasks are inserted and no quota/credits are consumed. Pro accounts can submit batches within the 10-task limit. This mode is scheduling metadata only: the current executor records simulated tasks and does not run concurrent AI workers or generate task output.

## Vault and administrative routes

Vault upload accepts metadata fields `file_name`, `file_type`, `orig_mb`, and `comp_mb`; it does not upload or persist file contents.

The payment history, task history, vault list/upload/delete, and database statistics routes currently do not enforce user or founder authorization. Unauthenticated history calls may return global records. These routes must not be exposed to untrusted users in a production deployment without access-control changes. The contact route accepts `name`, `email`, and `message`.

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
