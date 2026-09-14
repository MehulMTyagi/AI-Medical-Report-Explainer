# Deployment

LabLens AI is backend-ready for local SQLite, local Postgres through Docker Compose, and production-style Postgres plus private object storage.

## Local Backend

```bash
cd backend
pip install -e ".[dev]"
copy .env.example .env
python -m alembic upgrade head
uvicorn lablens_api.main:app --reload
```

## Local Docker Stack

```bash
docker compose up --build
```

This starts:

- FastAPI backend on `http://localhost:8000`
- Postgres on `localhost:5432`
- Tesseract OCR inside the backend image

## Production Checklist

- Use `backend/.env.production.example` as the template.
- Set a long random `LABLENS_SECRET_KEY`.
- Set a valid Fernet `LABLENS_ENCRYPTION_KEY`.
- Use Postgres, not SQLite.
- Use private S3-compatible storage, not local disk.
- Run `python -m alembic upgrade head` before serving traffic.
- Run `python scripts/preflight.py`.
- Put the API behind HTTPS.
- Configure allowed frontend origins.
- Add Redis or edge/API gateway rate limiting for multi-instance deployments.
- Configure logs to a hosted collector.

## Preflight

```bash
cd backend
python scripts/preflight.py
```

Preflight checks secret configuration, encryption key, database connectivity, storage config, OCR availability, and AI-provider setup.

