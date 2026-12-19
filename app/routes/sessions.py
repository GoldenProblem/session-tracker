from flask import Blueprint, jsonify, request

from app.models import Session, db
from app.services.session_service import create_session, list_sessions

sessions_bp = Blueprint("sessions", __name__)


@sessions_bp.get("")
def get_sessions():
    category_raw = request.args.get("category_id")
    category_id = None
    if category_raw is not None:
        try:
            category_id = int(category_raw)
        except ValueError as exc:
            raise ValueError("'category_id' query parameter must be an integer") from exc

    tag = request.args.get("tag")
    date_from = request.args.get("from")
    date_to = request.args.get("to")

    sessions = list_sessions(
        category_id=category_id,
        tag=tag,
        date_from=date_from,
        date_to=date_to,
    )
    return jsonify([s.to_dict() for s in sessions]), 200


@sessions_bp.post("")
def post_session():
    data = request.get_json(silent=True)
    session = create_session(data)
    return jsonify(session.to_dict()), 201


@sessions_bp.delete("/<int:session_id>")
def delete_session(session_id: int):
    session = db.session.get(Session, session_id)
    if session is None:
        raise LookupError(f"Session {session_id} not found")
    db.session.delete(session)
    db.session.commit()
    return jsonify({"deleted": True, "id": session_id}), 200