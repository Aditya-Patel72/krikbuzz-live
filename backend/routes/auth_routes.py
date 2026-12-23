"""Authentication routes (M1)."""
from flask import Blueprint, request, jsonify
from backend.services.auth_service import (
    create_user,
    authenticate_user,
    issue_token,
    require_auth,
    get_current_user,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/signup")
def signup():
    data = request.get_json(silent=True) or {}
    # Public signup NEVER honors any supplied role field.
    user, err, status = create_user(
        name=data.get("name", ""),
        email=data.get("email", ""),
        password=data.get("password", ""),
    )
    if err:
        return jsonify({"error": err}), status

    token = issue_token(user)
    return jsonify({
        "token": token,
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role,
        },
    }), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    user, err = authenticate_user(
        email=data.get("email", ""),
        password=data.get("password", ""),
    )
    if err:
        return jsonify({"error": err}), 401

    token = issue_token(user)
    return jsonify({
        "token": token,
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role,
        },
    }), 200


@auth_bp.get("/me")
@require_auth
def me():
    user = get_current_user()
    return jsonify({"user": user.to_dict()}), 200
