"""Pytest fixtures for Krikbuzz Live."""
import pytest
from backend.app import create_app
from backend.extensions import db
from backend.models import User
from backend.seed import seed_database
from backend.services.auth_service import hash_password, issue_token
from backend.services.redis_service import reset_redis_state


@pytest.fixture()
def app():
    reset_redis_state()
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        seed_database()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def fan_user(app):
    with app.app_context():
        u = User(
            name="Test Fan",
            email="fan@test.com",
            password_hash=hash_password("FanPass123!"),
            role="fan",
        )
        db.session.add(u)
        db.session.commit()
        return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "token": issue_token(u)}


@pytest.fixture()
def second_fan(app):
    with app.app_context():
        u = User(
            name="Second Fan",
            email="fan2@test.com",
            password_hash=hash_password("FanPass123!"),
            role="fan",
        )
        db.session.add(u)
        db.session.commit()
        return {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "token": issue_token(u)}


@pytest.fixture()
def admin_user(app):
    with app.app_context():
        admin = User.query.filter_by(role="admin").first()
        return {"id": admin.id, "email": admin.email, "name": admin.name, "role": admin.role, "token": issue_token(admin)}


@pytest.fixture()
def fan_headers(fan_user):
    return {"Authorization": f"Bearer {fan_user['token']}"}


@pytest.fixture()
def second_fan_headers(second_fan):
    return {"Authorization": f"Bearer {second_fan['token']}"}


@pytest.fixture()
def admin_headers(admin_user):
    return {"Authorization": f"Bearer {admin_user['token']}"}
