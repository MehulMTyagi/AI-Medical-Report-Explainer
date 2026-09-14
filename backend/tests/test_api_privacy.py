from fastapi.testclient import TestClient

from conftest import register_user, upload_pdf_report
from lablens_api.db.models import AuditLog, Report, User


def test_account_export_lists_user_reports(client: TestClient) -> None:
    token = register_user(client, "privacy@example.com")
    upload_pdf_report(client, token)

    response = client.get(
        "/api/auth/me/export",
        headers={"Authorization": f"Bearer {token}", "X-Request-ID": "account-export-1"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == "privacy@example.com"
    assert len(body["reports"]) == 1
    assert "education only" in body["safety_notice"].lower()

    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        audit_log = db.query(AuditLog).filter(AuditLog.action == "user.exported").one()
        assert audit_log.request_id == "account-export-1"


def test_account_delete_removes_user_reports_and_anonymizes_audits(client: TestClient) -> None:
    token = register_user(client, "delete-me@example.com")
    upload_pdf_report(client, token)

    response = client.delete(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}", "X-Request-ID": "account-delete-1"},
    )

    assert response.status_code == 200
    assert response.json()["deleted_reports"] == 1
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 401

    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        assert db.query(User).count() == 0
        assert db.query(Report).count() == 0
        deleted_audit = db.query(AuditLog).filter(AuditLog.action == "user.deleted").one()
        assert deleted_audit.user_id is None
        assert deleted_audit.request_id == "account-delete-1"
