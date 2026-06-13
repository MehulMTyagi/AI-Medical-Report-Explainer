from fastapi.testclient import TestClient

from conftest import register_user, upload_pdf_report
from lablens_api.api.routes import reports
from lablens_api.services.extraction import OcrUnavailableError


def test_upload_list_detail_and_trend(client: TestClient) -> None:
    token = register_user(client)
    uploaded = upload_pdf_report(client, token, hba1c="6.2")

    assert uploaded["lab_name"] == "City Diagnostics"
    assert uploaded["report_date"] == "12/06/2026"
    assert [result["display_name"] for result in uploaded["lab_results"]] == ["HbA1c", "HDL"]

    listing = client.get("/api/reports", headers={"Authorization": f"Bearer {token}"})
    assert listing.status_code == 200
    assert listing.json()[0]["result_count"] == 2

    detail = client.get(
        f"/api/reports/{uploaded['id']}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert detail.status_code == 200
    assert "education only" in detail.json()["safety_notice"].lower()

    trend = client.get("/api/reports/trends/hba1c", headers={"Authorization": f"Bearer {token}"})
    assert trend.status_code == 200
    assert trend.json()["marker_name"] == "hba1c"
    assert len(trend.json()["points"]) == 1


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

    assert other_detail.status_code == 404
    assert other_delete.status_code == 404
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

    monkeypatch.setattr(reports, "extract_text_from_upload", raise_ocr_error)
    response = client.post(
        "/api/reports",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("scan.png", b"not-real-image", "image/png")},
    )

    assert response.status_code == 422
    assert "Tesseract" in response.json()["detail"]
