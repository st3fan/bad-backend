import pytest
from fastapi.testclient import TestClient

from app.db import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("TODO_DB_PATH", str(db_path))
    init_db()
    with TestClient(app) as test_client:
        yield test_client


def _signup_and_headers(client: TestClient, username: str, email: str, password: str, role: str = "user") -> dict:
    resp = client.post(
        "/api/signup",
        json={"username": username, "email": email, "password": password, "role": role},
    )
    assert resp.status_code == 201
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_signup_and_duplicate_checks(client: TestClient):
    resp = client.post(
        "/api/signup",
        json={"username": "alice", "email": "alice@example.com", "password": "password123"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["username"] == "alice"
    assert body["user"]["role"] == "user"

    dup_user = client.post(
        "/api/signup",
        json={"username": "alice", "email": "other@example.com", "password": "password123"},
    )
    assert dup_user.status_code == 400
    assert dup_user.json()["detail"] == "Username already taken"

    dup_email = client.post(
        "/api/signup",
        json={"username": "alice2", "email": "alice@example.com", "password": "password123"},
    )
    assert dup_email.status_code == 400
    assert dup_email.json()["detail"] == "Email already taken"


def test_signin_success_and_errors(client: TestClient):
    _signup_and_headers(client, "bob", "bob@example.com", "bobpass")

    ok = client.post("/api/signin", json={"username": "bob", "password": "bobpass"})
    assert ok.status_code == 200
    assert ok.json()["access_token"]
    assert ok.json()["user"]["username"] == "bob"

    missing = client.post("/api/signin", json={"username": "nobody", "password": "wrong"})
    assert missing.status_code == 401
    assert missing.json()["detail"] == "User not found"

    bad_pw = client.post("/api/signin", json={"username": "bob", "password": "wrong"})
    assert bad_pw.status_code == 401
    assert bad_pw.json()["detail"] == "Invalid password"


def test_me_endpoint(client: TestClient):
    unauthed = client.get("/api/me")
    assert unauthed.status_code == 401

    headers = _signup_and_headers(client, "carol", "carol@example.com", "carolpass")
    me = client.get("/api/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "carol"
    assert me.json()["email"] == "carol@example.com"


def test_lists_crud(client: TestClient):
    headers = _signup_and_headers(client, "dave", "dave@example.com", "davepass")

    created = client.post("/api/lists", json={"name": "Groceries"}, headers=headers)
    assert created.status_code == 201
    list_id = created.json()["id"]
    assert created.json()["name"] == "Groceries"

    listed = client.get("/api/lists", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    detail = client.get(f"/api/lists/{list_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.json()["items"] == []

    renamed = client.put(f"/api/lists/{list_id}", json={"name": "Weekly Groceries"}, headers=headers)
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Weekly Groceries"

    deleted = client.delete(f"/api/lists/{list_id}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    missing = client.get(f"/api/lists/{list_id}", headers=headers)
    assert missing.status_code == 404


def test_items_crud(client: TestClient):
    headers = _signup_and_headers(client, "eve", "eve@example.com", "evepass")
    list_id = client.post("/api/lists", json={"name": "Tasks"}, headers=headers).json()["id"]

    created = client.post(f"/api/lists/{list_id}/items", json={"text": "Buy milk"}, headers=headers)
    assert created.status_code == 201
    item = created.json()
    item_id = item["id"]
    assert item["text"] == "Buy milk"
    assert item["done"] is False

    fetched = client.get(f"/api/items/{item_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == item_id

    updated = client.patch(
        f"/api/items/{item_id}",
        json={"text": "Buy oat milk", "done": True},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["text"] == "Buy oat milk"
    assert updated.json()["done"] is True

    deleted = client.delete(f"/api/items/{item_id}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True

    missing = client.get(f"/api/items/{item_id}", headers=headers)
    assert missing.status_code == 404


def test_item_search(client: TestClient):
    headers = _signup_and_headers(client, "frank", "frank@example.com", "frankpass")
    list_id = client.post("/api/lists", json={"name": "Errands"}, headers=headers).json()["id"]
    client.post(f"/api/lists/{list_id}/items", json={"text": "Walk the dog"}, headers=headers)
    client.post(f"/api/lists/{list_id}/items", json={"text": "Feed the cat"}, headers=headers)

    resp = client.get("/api/items/search", params={"q": "dog"}, headers=headers)
    assert resp.status_code == 200
    results = resp.json()
    assert len(results) == 1
    assert results[0]["text"] == "Walk the dog"


def test_admin_users_access(client: TestClient):
    user_headers = _signup_and_headers(client, "grace", "grace@example.com", "gracepass")
    forbidden = client.get("/api/admin/users", headers=user_headers)
    assert forbidden.status_code == 403

    admin_headers = _signup_and_headers(
        client,
        "siteadmin",
        "siteadmin@example.com",
        "adminpass",
        role="admin",
    )
    allowed = client.get("/api/admin/users", headers=admin_headers)
    assert allowed.status_code == 200
    usernames = [u["username"] for u in allowed.json()]
    assert "grace" in usernames
    assert "siteadmin" in usernames
