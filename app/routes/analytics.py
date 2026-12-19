from flask import Blueprint, jsonify, request

from app.services.analytics_service import get_summary

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.get("/summary")
def summary():
    category_raw = request.args.get("category_id")
    category_id = None
    if category_raw is not None:
        try:
            category_id = int(category_raw)
        except ValueError as exc:
            raise ValueError("'category_id' query parameter must be an integer") from exc

    days_raw = request.args.get("days", "7")
    try:
        days = int(days_raw)
    except ValueError as exc:
        raise ValueError("'days' query parameter must be an integer") from exc

    result = get_summary(category_id=category_id, days=days)
    return jsonify(result), 200