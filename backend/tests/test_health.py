from fastapi.testclient import TestClient


def test_deep_health_check_reports_core_dependencies(client: TestClient) -> None:
    response = client.get("/api/health/deep")

    assert response.status_code == 200
    body = response.json()
    assert body["database"]["status"] == "ok"
    assert body["storage"]["provider"] == "local"
    assert body["ai"]["provider"] == "local"
    assert body["status"] in {"ok", "degraded"}
