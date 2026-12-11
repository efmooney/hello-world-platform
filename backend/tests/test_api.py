from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import SqliteExecutor, UserRepo
from app.deps import get_repo, get_settings
from app.main import app

SCHEMA = (Path(__file__).parent.parent / "migrations" / "0001_create_users.sql").read_text()
PASSWORD = "correct-horse-battery"


@pytest.fixture
def client():
    executor = SqliteExecutor()
    executor.apply_schema(SCHEMA)
    settings = Settings(
        jwt_secret="x" * 40,
        admin_emails=("boss@example.com",),
        expose_verification_token=True,
        pbkdf2_iterations=1000,  # fast for tests
    )
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_repo] = lambda: UserRepo(executor)
    yield TestClient(app)
    app.dependency_overrides.clear()


def register(client, email="ann@example.com", name="Ann"):
    r = client.post(
        "/api/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": name},
    )
    return r


def verified_token(client, email="ann@example.com", name="Ann"):
    reg = register(client, email, name)
    assert reg.status_code == 201
    assert client.post(
        "/api/auth/verify", json={"token": reg.json()["verification_token"]}
    ).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200
    return login.json()["access_token"]


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_public_hello(client):
    r = client.get("/api/hello")
    assert r.status_code == 200
    assert r.json()["message"] == "Hello, World!"


def test_hello_name(client):
    assert client.get("/api/hello/greet/Sam").json()["message"] == "Hello, Sam!"


def test_hello_name_rejects_weird_characters(client):
    assert client.get("/api/hello/greet/<script>").status_code == 422


def test_protected_requires_token(client):
    assert client.get("/api/hello/me").status_code == 401
    assert client.get("/api/hello/me", headers=auth("garbage")).status_code == 401


def test_full_flow_register_verify_login_hello(client):
    token = verified_token(client)
    r = client.get("/api/hello/me", headers=auth(token))
    assert r.status_code == 200
    assert "Ann" in r.json()["message"]
    r = client.post("/api/hello/custom", json={"greeting": "Howdy"}, headers=auth(token))
    assert r.json()["message"] == "Howdy, Ann!"
    me = client.get("/api/auth/me", headers=auth(token)).json()
    assert me["email"] == "ann@example.com" and me["is_verified"] is True


def test_login_blocked_until_verified(client):
    register(client)
    r = client.post("/api/auth/login", json={"email": "ann@example.com", "password": PASSWORD})
    assert r.status_code == 403


def test_wrong_password_and_unknown_user_look_the_same(client):
    register(client)
    bad_pw = client.post("/api/auth/login", json={"email": "ann@example.com", "password": "nope"})
    unknown = client.post("/api/auth/login", json={"email": "who@example.com", "password": "nope"})
    assert bad_pw.status_code == unknown.status_code == 401
    assert bad_pw.json() == unknown.json()


def test_duplicate_email_conflict(client):
    assert register(client).status_code == 201
    assert register(client).status_code == 409


def test_weak_password_rejected(client):
    r = client.post("/api/auth/register", json={"email": "a@b.co", "password": "short"})
    assert r.status_code == 422


def test_bad_verification_token(client):
    r = client.post("/api/auth/verify", json={"token": "not-a-real-token-value"})
    assert r.status_code == 400


def test_verification_token_single_use(client):
    reg = register(client).json()
    assert client.post("/api/auth/verify", json={"token": reg["verification_token"]}).status_code == 200
    assert client.post("/api/auth/verify", json={"token": reg["verification_token"]}).status_code == 400


def test_resend_verification_issues_new_token(client):
    old = register(client).json()["verification_token"]
    new = client.post(
        "/api/auth/resend-verification", json={"email": "ann@example.com"}
    ).json()["verification_token"]
    assert new != old
    assert client.post("/api/auth/verify", json={"token": old}).status_code == 400
    assert client.post("/api/auth/verify", json={"token": new}).status_code == 200


def test_admin_endpoint_requires_admin_role(client):
    user_token = verified_token(client, "ann@example.com", "Ann")
    assert client.get("/api/hello/admin", headers=auth(user_token)).status_code == 403
    admin_token = verified_token(client, "boss@example.com", "Boss")
    r = client.get("/api/hello/admin", headers=auth(admin_token))
    assert r.status_code == 200
    assert r.json()["access"] == "admin"


def test_expired_token_rejected(client):
    from app.security import create_access_token

    verified_token(client)
    expired = create_access_token(1, "user", "x" * 40, -10)
    assert client.get("/api/hello/me", headers=auth(expired)).status_code == 401


def test_token_signed_with_other_secret_rejected(client):
    from app.security import create_access_token

    verified_token(client)
    forged = create_access_token(1, "admin", "y" * 40, 3600)
    assert client.get("/api/hello/me", headers=auth(forged)).status_code == 401


def test_cors_preflight(client):
    r = client.options(
        "/api/hello/me",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert r.status_code == 204
    assert r.headers["access-control-allow-origin"] == "*"
