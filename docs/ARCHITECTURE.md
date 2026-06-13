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
  |-- lab marker parser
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
- Audit logs record user registration, login, upload, and delete events
- Safety filter blocks diagnostic or prescription-like phrasing

## Extraction Pipeline

LabLens AI currently handles:

- Selectable-text PDFs through PyMuPDF
- Scanned PDFs through page rendering plus Tesseract OCR
- Image uploads through Tesseract OCR

If Tesseract is not installed, OCR-needed files return a clear `422` response instead of failing unpredictably.

The metadata extractor currently attempts to infer:

- Report date
- Lab or diagnostics center name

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
