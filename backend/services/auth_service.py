"""Authentication & RBAC service using bcrypt and Flask-JWT-Extended."""
import re
from functools import wraps
from flask import jsonify
from flask_jwt_extended import create_access_token, get_jwt_identity, verify_jwt_in_request
from backend.extensions import bcrypt, db
from backend.models.user import User

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(plain_password: str) -> str:
    return bcrypt.generate_password_hash(plain_password).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    return bcrypt.check_password_hash(password_hash, plain_password)


def create_user(name: str, email: str, password: str) -> tuple[User | None, str | None, int]:
    """Public signup always creates role='fan' — ignores any supplied role."""
    clean_name = (name or "").strip()
    clean_email = (email or "").strip().lower()
    raw_password = password or ""

    if not clean_name or len(clean_name) < 2:
        return None, "Name must be at least 2 characters.", 400
    if not clean_email or not EMAIL_RE.match(clean_email):
        return None, "A valid email address is required.", 400
    if len(raw_password) < 8:
        return None, "Password must be at least 8 characters.", 400

    existing = User.query.filter_by(email=clean_email).first()
    if existing:
        return None, "An account with this email already exists.", 409

    user = User(
        name=clean_name,
        email=clean_email,
        password_hash=hash_password(raw_password),
        role="fan",  # Strictly hardcoded for public signup
    )
    db.session.add(user)
    db.session.commit()
    return user, None, 201


def authenticate_user(email: str, password: str) -> tuple[User | None, str | None]:
    clean_email = (email or "").strip().lower()
    raw_password = password or ""
    if not clean_email or not raw_password:
        return None, "Email and password are required."

    user = User.query.filter_by(email=clean_email).first()
    if not user or not verify_password(raw_password, user.password_hash):
        return None, "Invalid email or password."
    return user, None


def issue_token(user: User) -> str:
    return create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role, "email": user.email, "name": user.name},
    )


def get_current_user() -> User | None:
    identity = get_jwt_identity()
    if identity is None:
        return None
    try:
        user_id = int(identity)
    except (TypeError, ValueError):
        return None
    return db.session.get(User, user_id)


def require_auth(fn):
    """Reusable JWT authentication decorator that verifies user exists in DB."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if not user:
            return jsonify({"error": "Authenticated user not found."}), 401
        return fn(*args, **kwargs)
    return wrapper


def require_roles(*allowed_roles: str):
    """Reusable server-side RBAC decorator."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if not user:
                return jsonify({"error": "Authenticated user not found."}), 401
            if user.role not in allowed_roles:
                return jsonify({"error": "Forbidden: insufficient role permissions."}), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator
