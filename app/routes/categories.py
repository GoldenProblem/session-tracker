from collections import Counter
import json
from pathlib import Path

from flask import Blueprint, jsonify, request

from app.models import Category, Session, db
from app.services.session_service import (
    category_folder_path,
    create_category,
    delete_category,
    list_categories,
    update_category,
)

categories_bp = Blueprint("categories", __name__)


@categories_bp.get("")
def get_categories():
    categories = list_categories()
    payload = []
    for c in categories:
        item = c.to_dict()
        item["folder"] = str(category_folder_path(c))
        payload.append(item)
    return jsonify(payload), 200


@categories_bp.post("")
def post_category():
    data = request.get_json(silent=True) or {}
    category = create_category(data)
    payload = category.to_dict()
    payload["folder"] = str(category_folder_path(category))
    return jsonify(payload), 201


@categories_bp.route("/<int:category_id>", methods=["PATCH", "PUT"])
def patch_category(category_id: int):
    data = request.get_json(silent=True) or {}
    category = update_category(category_id, data)
    payload = category.to_dict()
    payload["folder"] = str(category_folder_path(category))
    return jsonify(payload), 200


@categories_bp.delete("/<int:category_id>")
def remove_category(category_id: int):
    delete_category(category_id)
    return "", 204


@categories_bp.get("/<int:category_id>/folder")
def get_category_folder(category_id: int):
    category = db.session.get(Category, category_id)
    if not category:
        raise LookupError(f"Category {category_id} not found")

    folder = category_folder_path(category)
    sessions = (
        Session.query.filter_by(category_id=category.id)
        .order_by(Session.started_at.desc(), Session.id.desc())
        .all()
    )

    files = []
    for p in sorted(Path(folder).glob("session_*.json")):
        try:
            content = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            content = None
        files.append({"filename": p.name, "data": content})

    activity_durations = Counter()
    activity_counts = Counter()
    for s in sessions:
        labels = s.tags if getattr(s, "tags", None) else [s.notes or category.name]
        share = (s.duration_sec or 0) / max(len(labels), 1)
        for label in labels:
            key = str(label).strip() or category.name
            activity_durations[key] += share
            activity_counts[key] += 1

    chart = [
        {
            "label": label,
            "duration_sec": round(activity_durations[label], 1),
            "sessions": activity_counts[label],
        }
        for label in activity_durations
    ]

    return jsonify(
        {
            "category": category.to_dict(),
            "folder_path": str(folder),
            "files_count": len(files),
            "files": files,
            "sessions": [s.to_dict() for s in sessions],
            "chart": chart,
        }
    ), 200