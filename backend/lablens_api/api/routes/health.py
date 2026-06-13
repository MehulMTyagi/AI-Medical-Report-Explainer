from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi import Depends
from pathlib import Path
from shutil import which

from lablens_api.core.config import settings
from lablens_api.db.session import get_db

router = APIRouter()


@router.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name, "environment": settings.env}


@router.get("/health/deep")
def deep_health_check(db: Session = Depends(get_db)) -> dict[str, object]:
    checks: dict[str, object] = {
        "service": settings.app_name,
        "environment": settings.env,
        "database": _database_check(db),
        "storage": _storage_check(),
        "ocr": _ocr_check(),
        "ai": _ai_check(),
    }
    checks["status"] = "ok" if all(
        check.get("status") == "ok" for key, check in checks.items() if isinstance(check, dict)
    ) else "degraded"
    return checks


def _database_check(db: Session) -> dict[str, str]:
    try:
        db.execute(text("select 1")).scalar_one()
        return {"status": "ok"}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


def _storage_check() -> dict[str, str]:
    if settings.storage_provider == "local":
        return {"status": "ok", "provider": "local", "path": str(settings.storage_dir)}
    if settings.storage_provider == "s3" and settings.s3_bucket:
        return {"status": "ok", "provider": "s3", "bucket": settings.s3_bucket}
    return {"status": "error", "provider": settings.storage_provider}


def _ocr_check() -> dict[str, str]:
    if settings.tesseract_cmd and Path(settings.tesseract_cmd).exists():
        return {"status": "ok", "provider": "tesseract", "path": settings.tesseract_cmd}
    discovered = which("tesseract")
    if discovered:
        return {"status": "ok", "provider": "tesseract", "path": discovered}
    return {"status": "degraded", "provider": "tesseract", "detail": "Tesseract not configured"}


def _ai_check() -> dict[str, str]:
    if settings.ai_provider == "local":
        return {"status": "ok", "provider": "local"}
    if settings.ai_provider == "openai" and settings.openai_api_key:
        return {"status": "ok", "provider": "openai", "model": settings.openai_model}
    return {"status": "degraded", "provider": settings.ai_provider}
