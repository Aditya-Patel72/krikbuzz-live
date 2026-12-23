"""Authentication tests (M1)."""
from backend.extensions import db
from backend.models import User


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_signup_creates_fan_and_hashes_password(client, app):
    res = client.post("/api/auth/signup", json={
        "email": "newfan@example.com",
        "password": "SecurePassword123!",
        "name": "Cricket Fan",
        "role": "admin",  # MUST be ignored!
    })
    assert res.status_code == 201
    data = res.get_json()
    assert data["token"]
    assert data["user"]["email"] == "newfan@example.com"
    assert data["user"]["name"] == "Cricket Fan"
    assert data["user"]["role"] == "fan"

    with app.app_context():
        user = User.query.filter_by(email="newfan@example.com").first()
        assert user is not None
        assert user.password_hash != "SecurePassword123!"
        assert user.role == "fan"


def test_signup_duplicate_email_rejected(client):
    payload = {"email": "dup@example.com", "password": "SecurePassword123!", "name": "Fan One"}
    assert client.post("/api/auth/signup", json=payload).status_code == 201
    res = client.post("/api/auth/signup", json=payload)
    assert res.status_code == 409


def test_login_success_and_invalid_password(client):
    client.post("/api/auth/signup", json={
        "email": "loginfan@example.com",
        "password": "SecurePassword123!",
        "name": "Login Fan",
    })

    ok = client.post("/api/auth/login", json={
        "email": "loginfan@example.com",
        "password": "SecurePassword123!",
    })
    assert ok.status_code == 200
    assert ok.get_json()["token"]

    bad = client.post("/api/auth/login", json={
        "email": "loginfan@example.com",
        "password": "WrongPassword!",
    })
    assert bad.status_code == 401


def test_invalid_jwt_rejected(client):
    res = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-valid-token"})
    assert res.status_code in (401, 422)
