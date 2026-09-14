import importlib.util
from pathlib import Path

from lablens_api.core.config import settings

PREFLIGHT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "preflight.py"
spec = importlib.util.spec_from_file_location("preflight", PREFLIGHT_PATH)
assert spec and spec.loader
preflight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preflight)


def test_preflight_passes_for_development_defaults(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(settings, "env", "development")
    monkeypatch.setattr(settings, "storage_provider", "local")
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    monkeypatch.setattr(settings, "ai_provider", "local")
    monkeypatch.setattr(settings, "encryption_key", None)

    preflight.main()


def test_preflight_requires_production_encryption_key(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(settings, "env", "production")
    monkeypatch.setattr(settings, "secret_key", "production-secret-that-is-long")
    monkeypatch.setattr(settings, "encryption_key", None)
    monkeypatch.setattr(settings, "storage_provider", "local")
    monkeypatch.setattr(settings, "storage_dir", tmp_path / "storage")
    monkeypatch.setattr(settings, "ai_provider", "local")
    monkeypatch.setattr(settings, "tesseract_cmd", "C:/definitely/missing/tesseract.exe")

    try:
        preflight.main()
    except SystemExit as exc:
        assert exc.code == 1
    else:
        raise AssertionError("Expected production preflight to fail without encryption key")
