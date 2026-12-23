"""API Blueprints registration."""
from backend.routes.auth_routes import auth_bp
from backend.routes.match_routes import match_bp
from backend.routes.prediction_routes import prediction_bp
from backend.routes.leaderboard_routes import leaderboard_bp
from backend.routes.chat_routes import chat_bp
from backend.routes.ai_routes import ai_bp
from backend.routes.admin_routes import admin_bp


def register_blueprints(app) -> None:
    app.register_blueprint(auth_bp)
    app.register_blueprint(match_bp)
    app.register_blueprint(prediction_bp)
    app.register_blueprint(leaderboard_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(admin_bp)
