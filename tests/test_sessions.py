from datetime import datetime, timedelta, timezone


def _iso_days_ago(days: int) -> str:
    dt = datetime.now(timezone.utc) - timedelta(days=days)
    return dt.isoformat()


def test_health_check(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_create_and_list_categories(client):
    create_resp = client.post(
        "/api/categories",
        json={"name": "Study", "unit": "minutes", "target_per_week": 5},
    )
    assert create_resp.status_code == 201
    created = create_resp.get_json()
    assert created["name"] == "Study"
    assert created["unit"] == "minutes"
    assert created["target_per_week"] == 5

    dup_resp = client.post(
        "/api/categories",
        json={"name": "Study", "unit": "minutes", "target_per_week": 5},
    )
    assert dup_resp.status_code == 409

    list_resp = client.get("/api/categories")
    assert list_resp.status_code == 200
    categories = list_resp.get_json()
    assert len(categories) == 1
    assert categories[0]["id"] == created["id"]


def test_create_filter_and_delete_sessions(client):
    cat_a = client.post(
        "/api/categories",
        json={"name": "Gym", "unit": "kg", "target_per_week": 4},
    ).get_json()
    cat_b = client.post(
        "/api/categories",
        json={"name": "Coding", "unit": "problems", "target_per_week": 6},
    ).get_json()

    s1 = client.post(
        "/api/sessions",
        json={
            "category_id": cat_a["id"],
            "started_at": _iso_days_ago(1),
            "duration_sec": 3600,
            "score_or_metric": 82.5,
            "notes": "Upper body",
            "tags": ["Strength", "Morning"],
        },
    )
    assert s1.status_code == 201
    s1_data = s1.get_json()
    assert s1_data["tags"] == ["strength", "morning"]

    client.post(
        "/api/sessions",
        json={
            "category_id": cat_b["id"],
            "started_at": _iso_days_ago(0),
            "duration_sec": 1800,
            "score_or_metric": 3,
            "tags": ["Python"],
        },
    )

    by_cat = client.get(f"/api/sessions?category_id={cat_a['id']}")
    assert by_cat.status_code == 200
    assert len(by_cat.get_json()) == 1
    assert by_cat.get_json()[0]["id"] == s1_data["id"]

    by_tag = client.get("/api/sessions?tag=python")
    assert by_tag.status_code == 200
    assert len(by_tag.get_json()) == 1
    assert by_tag.get_json()[0]["category_id"] == cat_b["id"]

    delete_resp = client.delete(f"/api/sessions/{s1_data['id']}")
    assert delete_resp.status_code == 200
    assert delete_resp.get_json() == {"deleted": True, "id": s1_data["id"]}

    missing_delete = client.delete(f"/api/sessions/{s1_data['id']}")
    assert missing_delete.status_code == 404


def test_session_validation_errors(client):
    bad_category = client.post(
        "/api/sessions",
        json={
            "category_id": 999,
            "started_at": _iso_days_ago(0),
            "duration_sec": 600,
        },
    )
    assert bad_category.status_code == 404

    cat = client.post(
        "/api/categories",
        json={"name": "Reading", "unit": "pages", "target_per_week": 3},
    ).get_json()

    bad_duration = client.post(
        "/api/sessions",
        json={
            "category_id": cat["id"],
            "started_at": _iso_days_ago(0),
            "duration_sec": 0,
        },
    )
    assert bad_duration.status_code == 400

    bad_date = client.post(
        "/api/sessions",
        json={
            "category_id": cat["id"],
            "started_at": "not-a-date",
            "duration_sec": 600,
        },
    )
    assert bad_date.status_code == 400  