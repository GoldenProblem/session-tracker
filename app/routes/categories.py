import json
from flask import Blueprint, jsonify, request
from app.models import Session, db
from app.routes.auth import current_user_id
from app.services.session_service import (
    category_folder_path,
    create_category,
    delete_category,
    list_categories,
    update_category,
)

categories_bp = Blueprint("categories", __name__, url_prefix="/api/categories")


def _require_user():
    uid = current_user_id()
    if not uid:
        return None, (jsonify({"error": "Authentication required"}), 401)
    return uid, None


@categories_bp.get("")
def get_categories():
    uid, err = _require_user()
    if err:
        return err
    cats = list_categories(uid)
    return jsonify([c.to_dict() for c in cats]), 200


@categories_bp.post("")
def post_category():
    uid, err = _require_user()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        cat = create_category(uid, payload)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(cat.to_dict()), 201


@categories_bp.patch("/<int:category_id>")
def patch_category(category_id: int):
    uid, err = _require_user()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    try:
        cat = update_category(uid, category_id, payload)
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(cat.to_dict()), 200


@categories_bp.delete("/<int:category_id>")
def remove_category(category_id: int):
    uid, err = _require_user()
    if err:
        return err
    try:
        delete_category(uid, category_id)
    except LookupError as exc:
        return jsonify({"error": str(exc)}), 404
    return jsonify({"ok": True}), 200


@categories_bp.get("/<int:category_id>/folder")
def get_category_folder(category_id: int):
    uid, err = _require_user()
    if err:
        return err
    cats = {c.id: c for c in list_categories(uid)}
    cat = cats.get(category_id)
    if not cat:
        return jsonify({"error": "Category not found"}), 404

    folder = category_folder_path(cat)
    sessions = (
        Session.query.filter_by(category_id=cat.id)
        .order_by(Session.started_at.desc(), Session.id.desc())
        .all()
    )

    files = []
    for path in sorted(folder.glob("session_*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = None
        files.append({"filename": path.name, "data": data})

    return (
        jsonify(
            {
                "category": cat.to_dict(),
                "folder_path": str(folder),
                "files_count": len(files),
                "files": files,
                "sessions": [s.to_dict() for s in sessions],
            }
        ),
        200,
    )