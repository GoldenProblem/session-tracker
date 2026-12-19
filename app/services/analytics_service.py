from datetime import datetime, timedelta, timezone

from app.models import Session


def _calculate_streaks(session_dates: set) -> tuple[int, int]:
    if not session_dates:
        return 0, 0

    sorted_days = sorted(session_dates)
    longest = 1
    current_run = 1

    for i in range(1, len(sorted_days)):
        if (sorted_days[i] - sorted_days[i - 1]).days == 1:
            current_run += 1
            longest = max(longest, current_run)
        else:
            current_run = 1

    today = datetime.now(timezone.utc).date()
    yesterday = today - timedelta(days=1)

    if today not in session_dates and yesterday not in session_dates:
        current_streak = 0
    else:
        anchor = today if today in session_dates else yesterday
        current_streak = 1
        cursor = anchor - timedelta(days=1)
        while cursor in session_dates:
            current_streak += 1
            cursor -= timedelta(days=1)

    return current_streak, longest


def get_summary(category_id: int | None = None, days: int = 7) -> dict:
    if days < 1 or days > 365:
        raise ValueError("'days' must be between 1 and 365")

    now = datetime.now(timezone.utc)
    current_start = now - timedelta(days=days)
    previous_start = current_start - timedelta(days=days)

    base_query = Session.query
    if category_id is not None:
        base_query = base_query.filter(Session.category_id == category_id)

    current_sessions = (
        base_query.filter(Session.started_at >= current_start, Session.started_at <= now).all()
    )
    previous_sessions = (
        base_query.filter(Session.started_at >= previous_start, Session.started_at < current_start).all()
    )

    total_duration_sec = sum(s.duration_sec for s in current_sessions)
    prev_duration_sec = sum(s.duration_sec for s in previous_sessions)

    metrics = [s.score_or_metric for s in current_sessions if s.score_or_metric is not None]
    avg_metric = round(sum(metrics) / len(metrics), 2) if metrics else None

    duration_delta_pct = (
        round(((total_duration_sec - prev_duration_sec) / prev_duration_sec) * 100, 1)
        if prev_duration_sec > 0
        else None
    )

    all_sessions = base_query.all()
    active_days = {s.started_at.astimezone(timezone.utc).date() for s in all_sessions}
    current_streak, longest_streak = _calculate_streaks(active_days)

    return {
        "period_days": days,
        "category_id": category_id,
        "session_count": len(current_sessions),
        "previous_period_session_count": len(previous_sessions),
        "total_duration_sec": total_duration_sec,
        "duration_delta_pct": duration_delta_pct,
        "avg_score_or_metric": avg_metric,
        "current_streak_days": current_streak,
        "longest_streak_days": longest_streak,
    }