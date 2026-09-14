from collections.abc import Generator
from pathlib import Path

import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from lablens_api.api.routes import auth, reports
from lablens_api.db.base import Base
from lablens_api.db.session import get_db
from lablens_api.main import app
from lablens_api.services.rate_limit import rate_limiter
from lablens_api.services.storage import LocalEncryptedStorage


@pytest.fixture(autouse=True)
def reset_rate_limiter() -> Generator[None, None, None]:
    rate_limiter.reset()
    yield
    rate_limiter.reset()


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(
        reports,
        "storage",
        LocalEncryptedStorage(base_dir=tmp_path / "private-reports"),
    )
    monkeypatch.setattr(
        auth,
        "storage",
        LocalEncryptedStorage(base_dir=tmp_path / "private-reports"),
    )
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        test_client.app.state.testing_session_factory = TestingSessionLocal
        yield test_client

    app.dependency_overrides.clear()
    if hasattr(app.state, "testing_session_factory"):
        delattr(app.state, "testing_session_factory")
    Base.metadata.drop_all(bind=engine)


def register_user(client: TestClient, email: str = "user@example.com") -> str:
    response = client.post(
        "/api/auth/register",
        json={"name": "Test User", "email": email, "password": "StrongPass123"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def make_pdf_report(*, hba1c: str = "6.2", hdl: str = "48") -> bytes:
    document = fitz.open()
    page = document.new_page()
    page.insert_text(
        (72, 72),
        "\n".join(
            [
                "Lab: City Diagnostics",
                "Report Date: 12/06/2026",
                f"HbA1c {hba1c} % Reference Range 4.0-5.6 High",
                f"HDL Cholesterol {hdl} mg/dL Range 40-60",
            ]
        ),
    )
    pdf_bytes = document.tobytes()
    document.close()
    return pdf_bytes


def upload_pdf_report(client: TestClient, token: str, *, hba1c: str = "6.2") -> dict:
    response = client.post(
        "/api/reports",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("report.pdf", make_pdf_report(hba1c=hba1c), "application/pdf")},
    )
    assert response.status_code == 201
    return response.json()
