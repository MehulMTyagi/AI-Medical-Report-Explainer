from __future__ import annotations

import sys
from pathlib import Path
from shutil import which

from cryptography.fernet import Fernet

from lablens_api.core.config import settings
from lablens_api.db.session import engine


def main() -> None:
    checks = [
        _check_secret_key(),
        _check_encryption_key(),
        _check_database(),
        _check_storage(),
        _check_ocr(),
        _check_ai(),
    ]
    for ok, message in checks:
        print(("OK   " if ok else "FAIL ") + message)
    if not all(ok for ok, _message in checks):
        raise SystemExit(1)


def _check_secret_key() -> tuple[bool, str]:
    if settings.env == "production" and settings.secret_key == "change-this-development-secret":
        return False, "LABLENS_SECRET_KEY must be changed in production"
    return True, "secret key configured"


def _check_encryption_key() -> tuple[bool, str]:
    if not settings.encryption_key:
        if settings.env == "production":
            return False, "LABLENS_ENCRYPTION_KEY is required in production"
        return True, "development encryption key fallback active"
    try:
        Fernet(settings.encryption_key.encode("utf-8"))
    except Exception:
        return False, "LABLENS_ENCRYPTION_KEY must be a valid Fernet key"
    return True, "encryption key configured"


def _check_database() -> tuple[bool, str]:
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("select 1").scalar_one()
    except Exception as exc:
        return False, f"database connection failed: {exc}"
    return True, "database connection ok"


def _check_storage() -> tuple[bool, str]:
    if settings.storage_provider == "local":
        settings.storage_dir.mkdir(parents=True, exist_ok=True)
        return True, f"local storage directory ready: {settings.storage_dir}"
    if settings.storage_provider == "s3":
        if not settings.s3_bucket:
            return False, "LABLENS_S3_BUCKET is required for S3 storage"
        return True, "S3 storage configuration present"
    return False, f"unsupported storage provider: {settings.storage_provider}"


def _check_ocr() -> tuple[bool, str]:
    if settings.tesseract_cmd and Path(settings.tesseract_cmd).exists():
        return True, f"Tesseract configured: {settings.tesseract_cmd}"
    discovered = which("tesseract")
    if discovered:
        return True, f"Tesseract found on PATH: {discovered}"
    if settings.env == "production":
        return False, "Tesseract is required for OCR in production"
    return True, "Tesseract not configured; OCR image uploads may fail"


def _check_ai() -> tuple[bool, str]:
    if settings.ai_provider == "local":
        return True, "local explanation provider active"
    if settings.ai_provider == "openai" and settings.openai_api_key:
        return True, "OpenAI provider configured"
    return False, f"AI provider misconfigured: {settings.ai_provider}"


if __name__ == "__main__":
    sys.exit(main())
