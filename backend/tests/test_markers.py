from fastapi.testclient import TestClient


def test_marker_catalog_lists_supported_markers(client: TestClient) -> None:
    response = client.get("/api/markers")

    assert response.status_code == 200
    markers = response.json()["markers"]
    names = {marker["display_name"] for marker in markers}
    assert {"HbA1c", "HDL", "TSH", "Vitamin D"}.issubset(names)
    hba1c = next(marker for marker in markers if marker["display_name"] == "HbA1c")
    assert "hba1c" in hba1c["aliases"]

