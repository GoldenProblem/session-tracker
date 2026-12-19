from flask import Blueprint, jsonify, request, session as flask_session
from app.models import User, db

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def current_user_id() -> int | None:
    uid = flask_session.get("user_id")
    return int(uid) if uid is not None else None


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", ""))

    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({"error": "Username already exists"}), 409

    user = User(username=username)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    flask_session["user_id"] = user.id
    return jsonify(user.to_dict()), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip().lower()
    password = str(data.get("password", ""))

    user = User.query.filter_by(username=username).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid username or password"}), 401

    flask_session["user_id"] = user.id
    return jsonify(user.to_dict()), 200


@auth_bp.post("/logout")
def logout():
    flask_session.pop("user_id", None)
    return jsonify({"ok": True}), 200


@auth_bp.get("/me")
def me():
    uid = current_user_id()
    if not uid:
        return jsonify({"user": None}), 200
    user = db.session.get(User, uid)
    return jsonify({"user": user.to_dict() if user else None}), 200