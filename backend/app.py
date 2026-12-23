"""Krikbuzz Live — Flask Application Factory."""
import os
import logging
from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from backend.config import CONFIG_MAP
from backend.extensions import db, migrate, jwt, bcrypt, socketio
from backend.routes import register_blueprints
from backend.sockets import register_match_socket_handlers, register_chat_socket_handlers

FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))


def create_app(config_name: str | None = None) -> Flask:
    env = config_name or os.getenv("FLASK_ENV", "development")
    cfg_class = CONFIG_MAP.get(env, CONFIG_MAP["development"])

    app = Flask(
        __name__,
        static_folder=FRONTEND_DIR,
        static_url_path="",
    )
    app.config.from_object(cfg_class)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    # CORS allowlist
    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
        supports_credentials=True,
    )

    # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    bcrypt.init_app(app)

    # Configure Socket.IO with /ws path and optional Redis message queue
    socketio_kwargs = {
        "cors_allowed_origins": app.config["CORS_ORIGINS"] if env == "production" else "*",
        "path": "ws",
        "ping_timeout": 20,
        "ping_interval": 10,
        "manage_session": False,
    }
    if app.config.get("USE_REDIS_QUEUE") and app.config.get("REDIS_URL"):
        socketio_kwargs["message_queue"] = app.config["REDIS_URL"]
        app.logger.info("Socket.IO Redis message queue enabled.")

    if env == "testing":
        socketio_kwargs["async_mode"] = "threading"

    socketio.init_app(app, **socketio_kwargs)

    # Register blueprints & Socket.IO handlers
    register_blueprints(app)
    register_match_socket_handlers()
    register_chat_socket_handlers()

    # JWT error handlers
    @jwt.unauthorized_loader
    def missing_token_callback(reason):
        return jsonify({"error": f"Authentication required: {reason}"}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(reason):
        return jsonify({"error": f"Invalid authentication token: {reason}"}), 401

    @jwt.expired_token_loader
    def expired_token_callback(_jwt_header, _jwt_payload):
        return jsonify({"error": "Authentication token has expired. Please log in again."}), 401

    # Secure global error handlers
    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        if exc.code == 413:
            return jsonify({"error": "Request payload too large."}), 413
        return jsonify({"error": exc.description or exc.name}), exc.code

    @app.errorhandler(Exception)
    def handle_unexpected_exception(exc: Exception):
        app.logger.exception("Unhandled error: %s", exc)
        return jsonify({"error": "An internal server error occurred."}), 500

    # Serve frontend pages cleanly when running unified Flask server
    @app.route("/")
    def serve_index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.route("/<path:filename>")
    def serve_frontend(filename: str):
        if filename.startswith("api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        full_path = os.path.join(FRONTEND_DIR, filename)
        if os.path.isfile(full_path):
            return send_from_directory(FRONTEND_DIR, filename)
        return send_from_directory(FRONTEND_DIR, "index.html")

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    socketio.run(app, host="0.0.0.0", port=port, debug=app.config["DEBUG"])
