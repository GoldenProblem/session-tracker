import os
from flask import Flask, jsonify, render_template
from sqlalchemy.exc import IntegrityError

from app.config import Config
from app.models import db


def create_app(config_class: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)
    app.config.setdefault(
        "SECRET_KEY", os.environ.get("SECRET_KEY", "dev-secret-change-me")
    )
    app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
    app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")

    db.init_app(app)

    from app.routes.analytics import analytics_bp
    from app.routes.auth import auth_bp
    from app.routes.categories import categories_bp
    from app.routes.sessions import sessions_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(categories_bp, url_prefix="/api/categories")
    app.register_blueprint(sessions_bp, url_prefix="/api/sessions")
    app.register_blueprint(analytics_bp, url_prefix="/api/analytics")

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/login")
    def login_page():
        return render_template("login.html")

    @app.get("/register")
    def register_page():
        return render_template("register.html")

    @app.get("/health")
    def health_check():
        return jsonify({"status": "ok"}), 200

    @app.errorhandler(ValueError)
    def handle_value_error(error: ValueError):
        return jsonify({"error": str(error)}), 400

    @app.errorhandler(LookupError)
    def handle_lookup_error(error: LookupError):
        return jsonify({"error": str(error)}), 404

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(_error: IntegrityError):
        db.session.rollback()
        return jsonify({"error": "Database integrity conflict"}), 409

    with app.app_context():
        db.create_all()

    return app