from fastapi.testclient import TestClient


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

