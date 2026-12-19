from flask import Blueprint, jsonify, request
from app.routes.auth import current_user_id
from app.services.session_service import create_session, delete_session, list_sessions

sessions_bp = Blueprint("sessions", __name__, url_prefix="/api/sessions")


def _require_user():
    uid = current_user_id()
    if not uid:
        return None, (jsonify({"error": "Authentication required"}), 401)
    return uid, None


@sessions_bp.get("")
def get_sessions():
    uid, err = _require_user()
    if err:
        return err
    category_id = request.args.get("category_id", type=int)
    tag = request.args.get("tag")
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")
    try:
        items = list_sessions(
            user_id=uid,
            category_id=category_id,
            tag=tag,
            date_from=date_from,
            date_to=date_to,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify([s.to_dict() for s in items]), 200


@sessions_bp.post("")
def post_session():
    uid, err = _require_user()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        item = create_session(uid, payload)
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(item.to_dict()), 201


@sessions_bp.delete("/<int:session_id>")
def remove_session(session_id: int):
    uid, err = _require_user()
    if err:
        return err
    try:
        delete_session(uid, session_id)
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    return jsonify({"ok": True}), 200