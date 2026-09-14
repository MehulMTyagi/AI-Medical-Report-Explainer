# LabLens AI

LabLens AI is a privacy-first educational medical report explainer. Users can upload blood test reports, store previous reports securely, understand lab markers in simple language, compare trends over time, and prepare better questions for a doctor.

LabLens AI is not a diagnosis system, prescription system, or replacement for a licensed medical professional.

## Current Build Order

The project is being built backend-first:

1. FastAPI backend
2. Secure auth and report ownership
3. Encrypted report storage
4. PDF/image text extraction pipeline
5. Lab marker parser with confidence scoring
6. Educational-only explanation engine with optional AI provider
7. Trend comparison APIs
8. Patient-friendly report summary and PDF export
9. Processing status/retry APIs and marker catalog
10. Frontend last

## Backend Quick Start

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
copy .env.example .env
python -m lablens_api.db.init_db
uvicorn lablens_api.main:app --reload
```

API docs will be available at:

```text
http://127.0.0.1:8000/docs
```

For migration-based setup, prefer:

```bash
cd backend
python -m alembic upgrade head
```

`python -m lablens_api.db.init_db` is kept as a lightweight local helper, but Alembic is the production-ready path.

If you created a local SQLite database before Alembic was added and the tables already exist, stamp it once before upgrading:

```bash
cd backend
python -m alembic stamp 20260613_0001
python -m alembic upgrade head
```

## Local PostgreSQL

SQLite is the default for quick local development. To test closer to production, use the included Postgres service:

```bash
docker compose up -d postgres
cd backend
copy .env.postgres.example .env
python -m alembic upgrade head
python scripts/check_db.py
uvicorn lablens_api.main:app --reload
```

If Docker is not installed, install Docker Desktop first or keep using SQLite for local development.

## Docker API Stack

The root Compose file can run both the API and Postgres:

```bash
docker compose up --build
```

The API container runs migrations on startup and exposes:

```text
http://localhost:8000/docs
```

The backend image includes Tesseract OCR.

CI is configured in `.github/workflows/backend-ci.yml` to run migrations, lint, tests, compile checks, and preflight.

## Backend Verification

```bash
cd backend
python -m pytest tests -q
python -m ruff check .
python -m compileall lablens_api tests
python scripts/preflight.py
```

The current test suite covers auth, duplicate login protection, report upload, upload processing states, user-owned report access, summary/PDF export, delete behavior, single-marker and all-marker trend filtering, OCR setup errors, parser behavior, parser confidence scoring, metadata extraction, deep health checks, local explanation fallback, mocked AI-provider fallback, request IDs, security headers, audit traceability, and educational safety filtering before AI text is saved.

## Report Processing

Reports move through explicit backend statuses:

```text
uploaded -> processing -> processed
uploaded -> processing -> failed
```

If processing fails, the report keeps a `processing_error` for debugging and user-facing retry flows. The current implementation processes synchronously inside the API request, but the status model is ready for a background worker later.

## Trend Intelligence

Trend endpoints:

```text
GET /api/reports/trends
GET /api/reports/trends/{marker_name}
```

The all-marker endpoint groups every stored marker for the current user and returns points plus a simple educational trend summary.

## Marker Catalog

```text
GET /api/markers
```

Returns supported marker names and aliases. This is intended for frontend search, upload expectations, and help text.

## Retry Flow

```text
GET  /api/reports/{report_id}/status
POST /api/reports/{report_id}/retry
```

The retry endpoint reprocesses the encrypted stored report file and records a `report.retried` audit event. This is useful when OCR or parser configuration is fixed after an earlier failure.

## Privacy Controls

```text
POST   /api/auth/me/password
GET    /api/auth/me/export
DELETE /api/auth/me
GET    /api/reports/{report_id}/download
```

Users can change password, export account/report metadata, delete their account and stored report files, and download their original report file. Sensitive privacy actions are audit logged with request ids.

## Security Positioning

No app is truly unhackable. LabLens AI is designed with defense in depth:

- User-owned report access checks on every report endpoint
- Private encrypted file storage
- Encrypted extracted report text
- Passwords hashed with PBKDF2-HMAC-SHA256 and per-user salts
- Short-lived signed access tokens
- File type and size validation
- Audit logging for sensitive actions
- Educational-only AI safety guardrails
- No public report URLs

Production deployment should add managed secrets, cloud private buckets, malware scanning, HTTPS enforcement, MFA, monitoring, and backup encryption.

## Abuse Protection

The backend includes configurable in-memory rate limiting for login attempts and report uploads:

```text
LABLENS_RATE_LIMIT_ENABLED=true
LABLENS_LOGIN_RATE_LIMIT=8
LABLENS_LOGIN_RATE_LIMIT_WINDOW_SECONDS=300
LABLENS_UPLOAD_RATE_LIMIT=20
LABLENS_UPLOAD_RATE_LIMIT_WINDOW_SECONDS=3600
```

This protects local and single-instance deployments from brute-force login attempts and repeated upload abuse. Production multi-instance deployments should replace the in-memory limiter with Redis or a managed edge/API gateway rate limiter.

## Observability

Every request receives an `X-Request-ID` response header. If a client sends `X-Request-ID`, the API echoes it; otherwise the API generates one.

Request logs are emitted as JSON and include:

- request id
- method
- path
- status code
- duration
- client IP

Audit logs also store `request_id`, so sensitive events such as registration, login, report upload, and report deletion can be traced back to a request.

The API also sets conservative security headers such as `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, and `Cache-Control`.

## Storage Providers

Local development uses encrypted local file storage:

```text
LABLENS_STORAGE_PROVIDER=local
LABLENS_STORAGE_DIR=./data/private-reports
```

Production can use an S3-compatible private bucket:

```text
LABLENS_STORAGE_PROVIDER=s3
LABLENS_S3_BUCKET=...
LABLENS_S3_REGION=...
LABLENS_S3_ENDPOINT_URL=...
LABLENS_S3_ACCESS_KEY_ID=...
LABLENS_S3_SECRET_ACCESS_KEY=...
```

The app encrypts report bytes before writing them to either provider. S3 objects are also uploaded with server-side encryption enabled.

## OCR and AI Notes

PDFs with selectable text work locally through PyMuPDF.

Scanned PDFs and image reports use Tesseract OCR through `pytesseract`. Install the Tesseract system binary and set `LABLENS_TESSERACT_CMD` if it is not on your PATH.

The explanation layer defaults to `LABLENS_AI_PROVIDER=local`, which uses safe deterministic educational text. To enable the optional OpenAI-backed explanation provider, set:

```text
LABLENS_AI_PROVIDER=openai
LABLENS_OPENAI_API_KEY=...
LABLENS_OPENAI_MODEL=gpt-5-mini
```

If the AI provider fails or is not configured, LabLens AI automatically falls back to the local educational explanation engine.
