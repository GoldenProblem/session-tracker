from datetime import datetime, timedelta, timezone
from flask import Blueprint, jsonify, request
from app.models import Category, Session
from app.routes.auth import current_user_id

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/analytics")


def _streak_days(dates_set: set) -> tuple[int, int]:
    if not dates_set:
        return 0, 0
    ordered = sorted(dates_set)
    longest = 1
    run = 1
    for i in range(1, len(ordered)):
        if (ordered[i] - ordered[i - 1]).days == 1:
            run += 1
            longest = max(longest, run)
        else:
            run = 1

    today = datetime.now(timezone.utc).date()
    current = 0
    cursor = today if today in dates_set else today - timedelta(days=1)
    while cursor in dates_set:
        current += 1
        cursor -= timedelta(days=1)
    return current, longest


@analytics_bp.get("/summary")
def summary():
    uid = current_user_id()
    if not uid:
        return jsonify({"error": "Authentication required"}), 401

    days = request.args.get("days", default=7, type=int)
    days = max(1, min(days, 365))

    now = datetime.now(timezone.utc)
    cur_start = now - timedelta(days=days)
    prev_start = now - timedelta(days=days * 2)

    user_cat_ids = [c.id for c in Category.query.filter_by(user_id=uid).all()]
    if not user_cat_ids:
        return (
            jsonify(
                {
                    "session_count": 0,
                    "total_duration_sec": 0,
                    "duration_delta_pct": None,
                    "avg_score_or_metric": None,
                    "current_streak_days": 0,
                    "longest_streak_days": 0,
                }
            ),
            200,
        )

    cur_sessions = Session.query.filter(
        Session.category_id.in_(user_cat_ids),
        Session.started_at >= cur_start,
    ).all()

    prev_sessions = Session.query.filter(
        Session.category_id.in_(user_cat_ids),
        Session.started_at >= prev_start,
        Session.started_at < cur_start,
    ).all()

    cur_dur = sum(s.duration_sec for s in cur_sessions)
    prev_dur = sum(s.duration_sec for s in prev_sessions)

    if prev_dur == 0:
        delta_pct = None
    else:
        delta_pct = round(((cur_dur - prev_dur) / prev_dur) * 100, 1)

    metrics = [
        s.score_or_metric for s in cur_sessions if s.score_or_metric is not None
    ]
    avg_metric = round(sum(metrics) / len(metrics), 2) if metrics else None

    all_sessions = Session.query.filter(Session.category_id.in_(user_cat_ids)).all()
    dates_set = {s.started_at.date() for s in all_sessions}
    cur_streak, best_streak = _streak_days(dates_set)

    return (
        jsonify(
            {
                "session_count": len(cur_sessions),
                "total_duration_sec": cur_dur,
                "duration_delta_pct": delta_pct,
                "avg_score_or_metric": avg_metric,
                "current_streak_days": cur_streak,
                "longest_streak_days": best_streak,
            }
        ),
        200,
    )