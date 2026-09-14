from fastapi.testclient import TestClient

from conftest import make_pdf_report, register_user, upload_pdf_report
from lablens_api.core.config import settings
from lablens_api.db.models import AuditLog
from lablens_api.services.extraction import OcrUnavailableError
from lablens_api.services import report_processing


def test_upload_list_detail_and_trend(client: TestClient) -> None:
    token = register_user(client)
    uploaded = upload_pdf_report(client, token, hba1c="6.2")

    assert uploaded["lab_name"] == "City Diagnostics"
    assert uploaded["report_date"] == "12/06/2026"
    assert [result["display_name"] for result in uploaded["lab_results"]] == ["HbA1c", "HDL"]
    assert uploaded["lab_results"][0]["confidence_score"] > 0.8

    listing = client.get("/api/reports", headers={"Authorization": f"Bearer {token}"})
    assert listing.status_code == 200
    assert listing.json()[0]["result_count"] == 2
    assert listing.json()[0]["status"] == "processed"

    detail = client.get(
        f"/api/reports/{uploaded['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert detail.status_code == 200
    assert "education only" in detail.json()["safety_notice"].lower()

    status_response = client.get(
        f"/api/reports/{uploaded['id']}/status",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "processed"
    assert status_response.json()["result_count"] == 2

    trend = client.get("/api/reports/trends/hba1c", headers={"Authorization": f"Bearer {token}"})
    assert trend.status_code == 200
    assert trend.json()["marker_name"] == "hba1c"
    assert len(trend.json()["points"]) == 1


def test_all_marker_trends(client: TestClient) -> None:
    token = register_user(client)
    upload_pdf_report(client, token, hba1c="5.8")
    upload_pdf_report(client, token, hba1c="6.2")

    response = client.get("/api/reports/trends", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    marker_names = {marker["marker_name"] for marker in response.json()["markers"]}
    assert {"hba1c", "hdl"}.issubset(marker_names)
    hba1c = next(marker for marker in response.json()["markers"] if marker["marker_name"] == "hba1c")
    assert len(hba1c["points"]) == 2
    assert "increased" in hba1c["summary"]


def test_report_summary_and_pdf_export(client: TestClient) -> None:
    token = register_user(client)
    uploaded = upload_pdf_report(client, token, hba1c="6.2")

    summary = client.get(
        f"/api/reports/{uploaded['id']}/summary",
        headers={"Authorization": f"Bearer {token}"},
    )
    export = client.get(
        f"/api/reports/{uploaded['id']}/export",
        headers={"Authorization": f"Bearer {token}", "X-Request-ID": "export-request-1"},
    )

    assert summary.status_code == 200
    assert summary.json()["total_markers"] == 2
    assert summary.json()["abnormal_markers"] == 1
    assert len(summary.json()["doctor_questions"]) >= 3
    assert export.status_code == 200
    assert export.headers["content-type"] == "application/pdf"
    assert export.content.startswith(b"%PDF")

    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        audit_log = db.query(AuditLog).filter(AuditLog.action == "report.exported").one()
        assert audit_log.resource_id == uploaded["id"]
        assert audit_log.request_id == "export-request-1"


def test_original_report_download_is_owned_and_audited(client: TestClient) -> None:
    owner_token = register_user(client, "owner-download@example.com")
    other_token = register_user(client, "other-download@example.com")
    pdf_bytes = make_pdf_report(hba1c="6.2")
    upload = client.post(
        "/api/reports",
        headers={"Authorization": f"Bearer {owner_token}"},
        files={"file": ("original.pdf", pdf_bytes, "application/pdf")},
    )
    report_id = upload.json()["id"]

    download = client.get(
        f"/api/reports/{report_id}/download",
        headers={"Authorization": f"Bearer {owner_token}", "X-Request-ID": "download-request-1"},
    )
    other_download = client.get(
        f"/api/reports/{report_id}/download",
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content == pdf_bytes
    assert other_download.status_code == 404

    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        audit_log = db.query(AuditLog).filter(AuditLog.action == "report.downloaded").one()
        assert audit_log.resource_id == report_id
        assert audit_log.request_id == "download-request-1"


def test_report_ownership_is_enforced(client: TestClient) -> None:
    owner_token = register_user(client, "owner@example.com")
    other_token = register_user(client, "other@example.com")
    uploaded = upload_pdf_report(client, owner_token)

    other_detail = client.get(
        f"/api/reports/{uploaded['id']}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    other_delete = client.delete(
        f"/api/reports/{uploaded['id']}",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    other_listing = client.get("/api/reports", headers={"Authorization": f"Bearer {other_token}"})
    other_summary = client.get(
        f"/api/reports/{uploaded['id']}/summary",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    other_export = client.get(
        f"/api/reports/{uploaded['id']}/export",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    other_status = client.get(
        f"/api/reports/{uploaded['id']}/status",
        headers={"Authorization": f"Bearer {other_token}"},
    )
    other_retry = client.post(
        f"/api/reports/{uploaded['id']}/retry",
        headers={"Authorization": f"Bearer {other_token}"},
    )

    assert other_detail.status_code == 404
    assert other_delete.status_code == 404
    assert other_summary.status_code == 404
    assert other_export.status_code == 404
    assert other_status.status_code == 404
    assert other_retry.status_code == 404
    assert other_listing.status_code == 200
    assert other_listing.json() == []


def test_delete_report_hides_it_from_listing_and_trends(client: TestClient) -> None:
    token = register_user(client)
    uploaded = upload_pdf_report(client, token)

    delete = client.delete(
        f"/api/reports/{uploaded['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    listing = client.get("/api/reports", headers={"Authorization": f"Bearer {token}"})
    trend = client.get("/api/reports/trends/hba1c", headers={"Authorization": f"Bearer {token}"})

    assert delete.status_code == 204
    assert listing.json() == []
    assert trend.json()["points"] == []


def test_upload_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/reports")

    assert response.status_code == 401


def test_ocr_unavailable_returns_actionable_error(
    client: TestClient,
    monkeypatch,
) -> None:
    token = register_user(client)

    def raise_ocr_error(_content: bytes, _content_type: str) -> str:
        raise OcrUnavailableError("missing tesseract")

    monkeypatch.setattr(report_processing, "extract_text_from_upload", raise_ocr_error)
    response = client.post(
        "/api/reports",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("scan.png", b"not-real-image", "image/png")},
    )

    assert response.status_code == 422
    assert "Tesseract" in response.json()["detail"]

    listing = client.get("/api/reports", headers={"Authorization": f"Bearer {token}"})
    assert listing.status_code == 200
    assert listing.json()[0]["status"] == "failed"
    assert "missing tesseract" in listing.json()[0]["processing_error"]


def test_retry_failed_report_processing(client: TestClient, monkeypatch) -> None:
    token = register_user(client)
    original_extractor = report_processing.extract_text_from_upload

    def raise_once(_content: bytes, _content_type: str) -> str:
        raise OcrUnavailableError("missing tesseract")

    monkeypatch.setattr(report_processing, "extract_text_from_upload", raise_once)
    failed = client.post(
        "/api/reports",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("report.pdf", make_pdf_report(), "application/pdf")},
    )
    assert failed.status_code == 422

    listing = client.get("/api/reports", headers={"Authorization": f"Bearer {token}"})
    report_id = listing.json()[0]["id"]
    assert listing.json()[0]["status"] == "failed"

    monkeypatch.setattr(report_processing, "extract_text_from_upload", original_extractor)
    retry = client.post(
        f"/api/reports/{report_id}/retry",
        headers={"Authorization": f"Bearer {token}", "X-Request-ID": "retry-request-1"},
    )

    assert report_id
    assert retry.status_code == 200
    assert retry.json()["status"] == "processed"
    assert retry.json()["processing_error"] is None
    assert retry.json()["lab_results"]

    session_factory = client.app.state.testing_session_factory
    with session_factory() as db:
        audit_log = db.query(AuditLog).filter(AuditLog.action == "report.retried").one()
        assert audit_log.request_id == "retry-request-1"


def test_upload_rate_limit_blocks_repeated_uploads(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "upload_rate_limit", 1)
    monkeypatch.setattr(settings, "upload_rate_limit_window_seconds", 60)
    token = register_user(client)

    first = upload_pdf_report(client, token)
    second = client.post(
        "/api/reports",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("report.pdf", b"%PDF-pretend", "application/pdf")},
    )

    assert first["id"]
    assert second.status_code == 429
    assert "Retry-After" in second.headers
