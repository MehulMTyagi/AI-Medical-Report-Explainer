# LabLens AI Architecture

## Product Boundary

LabLens AI is an educational health-tech project. It explains lab report terms, shows values against the reference ranges printed in reports, stores previous reports for comparison, and helps users prepare questions for doctors.

It must not provide diagnosis, prescriptions, or treatment instructions.

## Backend-First Modules

```text
client later
  |
FastAPI API
  |
  |-- auth routes
  |-- report routes
  |-- trend routes
  |
services
  |-- encrypted storage
  |-- PDF extraction and OCR fallback
  |-- lab marker parser with confidence scoring
  |-- educational explanation builder with optional AI provider
  |-- safety filter
  |-- audit logger
  |
PostgreSQL in production / SQLite in local dev
```

## Database Migrations

The backend uses Alembic for schema migrations.

Local migration:

```bash
cd backend
python -m alembic upgrade head
```

Production migration:

```bash
LABLENS_DATABASE_URL=postgresql+psycopg://... python -m alembic upgrade head
```

SQLite remains the default for local development, but production should use PostgreSQL with managed backups.

## Local Postgres

The root `docker-compose.yml` starts a local Postgres database with:

```text
postgresql+psycopg://lablens:lablens_dev_password@localhost:5432/lablens
```

Use `backend/.env.postgres.example` as the backend environment template when testing against Postgres.

## Security Design

No software is unhackable. LabLens AI uses layered controls to reduce risk and limit damage:

- Authentication required for report APIs
- Report ownership checks on every read, delete, and trend endpoint
- Password hashes use PBKDF2-HMAC-SHA256 with per-user salt
- Access tokens are signed and expire
- Uploaded report files are encrypted before local storage
- Extracted report text is encrypted before database storage
- Storage paths are resolved defensively to prevent path traversal
- Private storage is the default; no public report URLs
- File type and size validation happen before processing
- Login and upload endpoints are rate limited
- Audit logs record user registration, login, upload, and delete events
- Audit logs include request ids for traceability
- Security headers are added to API responses
- Safety filter blocks diagnostic or prescription-like phrasing

## Observability

The app uses request context middleware to attach a request id to every request. The id is returned as `X-Request-ID`, included in structured JSON request logs, and stored in audit logs for sensitive events.

Clients may provide their own `X-Request-ID` header for cross-system tracing. If omitted, the backend generates a UUID.

Structured request logs include:

- `request_id`
- `method`
- `path`
- `status_code`
- `duration_ms`
- `client_ip`

The current logger writes JSON to stdout/stderr, which works well for local development, containers, and hosted log collectors.

## Storage Providers

Report storage is behind a `ReportStorage` interface.

Providers:

- `local`: encrypted files under `LABLENS_STORAGE_DIR`, used for development
- `s3`: encrypted object upload to an S3-compatible private bucket

The route layer only calls `save`, `read`, and `delete`, so production storage can be swapped without changing report upload logic.

For production, configure:

```text
LABLENS_STORAGE_PROVIDER=s3
LABLENS_S3_BUCKET=...
LABLENS_S3_REGION=...
LABLENS_S3_ENDPOINT_URL=... # optional for S3-compatible providers
```

## Privacy Controls

The backend exposes account export, account deletion, and original-report download APIs.

Account deletion:

- Deletes stored report files through the storage provider
- Deletes the user and report rows
- Anonymizes existing audit rows by clearing `user_id`
- Records a final `user.deleted` audit event without a user id

Original report downloads are owner-checked, decrypted through the storage provider, and audit logged.

## Abuse Protection

The current rate limiter is intentionally small and in-memory. It protects:

- Login attempts by client IP plus email
- Report uploads by user id plus client IP

This is enough for local development and a single backend process. A production deployment should move this state to Redis, a managed API gateway, or an edge firewall so limits are shared across all backend instances.

## Extraction Pipeline

LabLens AI currently handles:

- Selectable-text PDFs through PyMuPDF
- Scanned PDFs through page rendering plus Tesseract OCR
- Image uploads through Tesseract OCR

If Tesseract is not installed, OCR-needed files return a clear `422` response instead of failing unpredictably.

The metadata extractor currently attempts to infer:

- Report date
- Lab or diagnostics center name

## Report Processing

The upload route now uses a processing service around the report lifecycle:

```text
uploaded -> processing -> processed
uploaded -> processing -> failed
```

Failed reports keep `processing_error`, which lets the frontend show useful retry/error states later. Processing is still synchronous for now, but the model is ready to move into a worker queue.

Parsed lab results store `confidence_score`, based on marker match quality, unit detection, reference range extraction, and status classification.

## Trend Intelligence

Trend APIs support:

- Single marker trend: `/api/reports/trends/{marker_name}`
- All marker trends: `/api/reports/trends`

The all-marker response groups each parsed marker across all non-deleted reports owned by the current user.

## Production Hardening Checklist

Before public deployment:

- Use PostgreSQL instead of SQLite
- Store secrets in a managed secret manager
- Set a strong `LABLENS_SECRET_KEY`
- Set a separate Fernet `LABLENS_ENCRYPTION_KEY`
- Use private object storage such as S3 or Supabase Storage
- Use short-lived signed download URLs if downloads are added
- Add malware scanning for uploaded files
- Add request rate limiting
- Add MFA support
- Add structured app logs and monitoring
- Add encrypted backups and restore testing
- Add a privacy policy and data retention policy

## AI Safety Rules

Allowed:

- "This value appears above the reference range shown in your report."
- "This marker is commonly reviewed when doctors assess liver function."
- "Ask your doctor whether follow-up testing is needed."

Blocked:

- "You have a disease."
- "Take this medicine."
- "Stop taking this medicine."
- "This will cure the issue."
- "This is definitely caused by..."

## AI Provider Strategy

The parser remains deterministic and extracts values before any AI call. The explanation provider can then use:

- `local`: deterministic educational text, always available
- `openai`: structured JSON educational output through the OpenAI Responses API when configured

All AI output still passes through the safety filter before being saved or displayed.
