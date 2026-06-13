# LabLens AI

LabLens AI is a privacy-first educational medical report explainer. Users can upload blood test reports, store previous reports securely, understand lab markers in simple language, compare trends over time, and prepare better questions for a doctor.

LabLens AI is not a diagnosis system, prescription system, or replacement for a licensed medical professional.

## Current Build Order

The project is being built backend-first:

1. FastAPI backend
2. Secure auth and report ownership
3. Encrypted report storage
4. PDF/image text extraction pipeline
5. Lab marker parser
6. Educational-only explanation engine with optional AI provider
7. Trend comparison APIs
8. Frontend last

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

## Backend Verification

```bash
cd backend
python -m pytest tests -q
python -m ruff check .
python -m compileall lablens_api tests
```

The current test suite covers auth, duplicate login protection, report upload, user-owned report access, delete behavior, trend filtering, OCR setup errors, parser behavior, metadata extraction, local explanation fallback, mocked AI-provider fallback, and educational safety filtering before AI text is saved.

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
