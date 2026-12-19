from datetime import datetime, timedelta, timezone


def _iso_days_ago(days: int) -> str:
    dt = datetime.now(timezone.utc) - timedelta(days=days)
    return dt.isoformat()


def test_empty_analytics_summary(client):
    res = client.get("/api/analytics/summary?days=7")
    assert res.status_code == 200
    data = res.get_json()
    assert data["session_count"] == 0
    assert data["previous_period_session_count"] == 0
    assert data["total_duration_sec"] == 0
    assert data["duration_delta_pct"] is None
    assert data["avg_score_or_metric"] is None
    assert data["current_streak_days"] == 0
    assert data["longest_streak_days"] == 0


def test_period_comparison_and_streaks(client):
    cat = client.post(
        "/api/categories",
        json={"name": "Focus", "unit": "score", "target_per_week": 5},
    ).get_json()

    # Previous 7-day window (10 days ago): 1000s
    client.post(
        "/api/sessions",
        json={
            "category_id": cat["id"],
            "started_at": _iso_days_ago(10),
            "duration_sec": 1000,
            "score_or_metric": 50,
        },
    )

    # Current 7-day window: 3 consecutive days (0, 1, 2 days ago) -> 1500s total
    for offset, metric in [(0, 80), (1, 90), (2, 100)]:
        client.post(
            "/api/sessions",
            json={
                "category_id": cat["id"],
                "started_at": _iso_days_ago(offset),
                "duration_sec": 500,
                "score_or_metric": metric,
            },
        )

    res = client.get(f"/api/analytics/summary?category_id={cat['id']}&days=7")
    assert res.status_code == 200
    data = res.get_json()

    assert data["session_count"] == 3
    assert data["previous_period_session_count"] == 1
    assert data["total_duration_sec"] == 1500
    assert data["duration_delta_pct"] == 50.0
    assert data["avg_score_or_metric"] == 90.0
    assert data["current_streak_days"] == 3
    assert data["longest_streak_days"] == 3