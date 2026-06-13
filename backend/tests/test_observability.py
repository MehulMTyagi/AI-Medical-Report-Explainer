from fastapi.testclient import TestClient

from lablens_api.db.models import AuditLog


def test_request_id_is_echoed_and_security_headers_are_set(client: TestClient) -> None:
    response = client.get("/api/health", headers={"X-Request-ID": "test-request-123"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "test-request-123"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"
    assert response.headers["Cache-Control"] == "no-store"


def test_generated_request_id_is_returned(client: TestClient) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.headers["X-Request-ID"]


def test_audit_log_stores_request_id(client: TestClient) -> None:
    request_id = "audit-request-123"

    response = client.post(
        "/api/auth/register",
        headers={"X-Request-ID": request_id},
        json={"name": "Trace User", "email": "trace@example.com", "password": "StrongPass123"},
    )

    assert response.status_code == 201
    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        audit_log = db.query(AuditLog).filter(AuditLog.action == "user.registered").one()
        assert audit_log.request_id == request_id

