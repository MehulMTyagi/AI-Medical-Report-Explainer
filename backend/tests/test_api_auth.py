from fastapi.testclient import TestClient

from lablens_api.core.config import settings


def test_register_login_and_me(client: TestClient) -> None:
    register = client.post(
        "/api/auth/register",
        json={"name": "Mehul", "email": "mehul@example.com", "password": "StrongPass123"},
    )
    assert register.status_code == 201
    token = register.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "mehul@example.com"

    login = client.post(
        "/api/auth/login",
        data={"username": "mehul@example.com", "password": "StrongPass123"},
    )
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"


def test_duplicate_registration_is_rejected(client: TestClient) -> None:
    payload = {"name": "Mehul", "email": "mehul@example.com", "password": "StrongPass123"}

    first = client.post("/api/auth/register", json=payload)
    second = client.post("/api/auth/register", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409


def test_wrong_password_is_rejected(client: TestClient) -> None:
    client.post(
        "/api/auth/register",
        json={"name": "Mehul", "email": "mehul@example.com", "password": "StrongPass123"},
    )

    login = client.post(
        "/api/auth/login",
        data={"username": "mehul@example.com", "password": "WrongPassword123"},
    )

    assert login.status_code == 401


def test_change_password_requires_current_password_and_allows_new_login(
    client: TestClient,
) -> None:
    register = client.post(
        "/api/auth/register",
        json={"name": "Mehul", "email": "mehul@example.com", "password": "StrongPass123"},
    )
    token = register.json()["access_token"]

    wrong_current = client.post(
        "/api/auth/me/password",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "WrongPass123", "new_password": "NewStrongPass123"},
    )
    changed = client.post(
        "/api/auth/me/password",
        headers={"Authorization": f"Bearer {token}", "X-Request-ID": "password-change-1"},
        json={"current_password": "StrongPass123", "new_password": "NewStrongPass123"},
    )
    old_login = client.post(
        "/api/auth/login",
        data={"username": "mehul@example.com", "password": "StrongPass123"},
    )
    new_login = client.post(
        "/api/auth/login",
        data={"username": "mehul@example.com", "password": "NewStrongPass123"},
    )

    assert wrong_current.status_code == 401
    assert changed.status_code == 200
    assert changed.json()["status"] == "password_changed"
    assert old_login.status_code == 401
    assert new_login.status_code == 200


def test_change_password_rejects_same_password(client: TestClient) -> None:
    register = client.post(
        "/api/auth/register",
        json={"name": "Mehul", "email": "mehul@example.com", "password": "StrongPass123"},
    )
    token = register.json()["access_token"]

    response = client.post(
        "/api/auth/me/password",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "StrongPass123", "new_password": "StrongPass123"},
    )

    assert response.status_code == 400


def test_login_rate_limit_blocks_repeated_attempts(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "login_rate_limit", 2)
    monkeypatch.setattr(settings, "login_rate_limit_window_seconds", 60)
    client.post(
        "/api/auth/register",
        json={"name": "Mehul", "email": "mehul@example.com", "password": "StrongPass123"},
    )

    for _ in range(2):
        response = client.post(
            "/api/auth/login",
            data={"username": "mehul@example.com", "password": "WrongPassword123"},
        )
        assert response.status_code == 401

    blocked = client.post(
        "/api/auth/login",
        data={"username": "mehul@example.com", "password": "WrongPassword123"},
    )

    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
