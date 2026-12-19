from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil

from flask import current_app

from app.models import Category, Session, Tag, db


def _parse_iso_datetime(value: str | None) -> datetime:
    if not value or not isinstance(value, str):
        raise ValueError("started_at must be an ISO-8601 datetime string")
    normalized = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "category"


def _storage_root() -> Path:
    base_dir = Path(current_app.root_path).parent
    root = Path(
        current_app.config.get("CATEGORY_STORAGE_DIR", base_dir / "data" / "categories")
    )
    root.mkdir(parents=True, exist_ok=True)
    return root


def category_folder_path(category: Category) -> Path:
    folder = (
        _storage_root()
        / f"user_{category.user_id}"
        / f"{category.id}_{_slugify(category.name)}"
    )
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _write_session_file(category: Category, session: Session) -> None:
    folder = category_folder_path(category)
    file_path = folder / f"session_{session.id}.json"
    payload = {
        "session": session.to_dict(),
        "category": category.to_dict(),
    }
    file_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def _delete_session_file(category: Category, session_id: int) -> None:
    folder = category_folder_path(category)
    file_path = folder / f"session_{session_id}.json"
    if file_path.exists():
        file_path.unlink()


def _sync_category_folder(category: Category, old_folder: Path | None = None) -> None:
    new_folder = category_folder_path(category)
    if old_folder and old_folder.exists() and old_folder != new_folder:
        for item in old_folder.iterdir():
            target = new_folder / item.name
            if target.exists():
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
            shutil.move(str(item), str(target))
        shutil.rmtree(old_folder, ignore_errors=True)

    sessions = (
        Session.query.filter_by(category_id=category.id)
        .order_by(Session.started_at.desc(), Session.id.desc())
        .all()
    )
    for s in sessions:
        _write_session_file(category, s)


def list_categories(user_id: int) -> list[Category]:
    return (
        Category.query.filter_by(user_id=user_id)
        .order_by(Category.id.asc())
        .all()
    )


def create_category(user_id: int, payload: dict) -> Category:
    name = str(payload.get("name", "")).strip()
    unit = str(payload.get("unit", "")).strip()
    target_raw = payload.get("target_per_week")

    if not name:
        raise ValueError("Category name is required")
    if not unit:
        raise ValueError("Category unit is required")
    try:
        target_per_week = int(target_raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("target_per_week must be an integer") from exc
    if target_per_week < 1:
        raise ValueError("target_per_week must be >= 1")

    category = Category(
        user_id=user_id, name=name, unit=unit, target_per_week=target_per_week
    )
    db.session.add(category)
    db.session.commit()
    category_folder_path(category)
    return category


def update_category(user_id: int, category_id: int, payload: dict) -> Category:
    category = Category.query.filter_by(id=category_id, user_id=user_id).first()
    if not category:
        raise LookupError(f"Category {category_id} not found")

    old_folder = category_folder_path(category)

    if "name" in payload:
        name = str(payload["name"]).strip()
        if not name:
            raise ValueError("Category name cannot be empty")
        category.name = name

    if "unit" in payload:
        unit = str(payload["unit"]).strip()
        if not unit:
            raise ValueError("Category unit cannot be empty")
        category.unit = unit

    if "target_per_week" in payload:
        try:
            target = int(payload["target_per_week"])
        except (TypeError, ValueError) as exc:
            raise ValueError("target_per_week must be an integer") from exc
        if target < 1:
            raise ValueError("target_per_week must be >= 1")
        category.target_per_week = target

    db.session.commit()
    _sync_category_folder(category, old_folder=old_folder)
    return category


def delete_category(user_id: int, category_id: int) -> None:
    category = Category.query.filter_by(id=category_id, user_id=user_id).first()
    if not category:
        raise LookupError(f"Category {category_id} not found")

    folder = category_folder_path(category)
    db.session.delete(category)
    db.session.commit()
    if folder.exists():
        shutil.rmtree(folder, ignore_errors=True)


def _get_or_create_tags(raw_tags: list[str] | None) -> list[Tag]:
    if not raw_tags:
        return []
    result: list[Tag] = []
    seen: set[str] = set()
    for raw in raw_tags:
        name = str(raw).strip().lower()
        if not name or name in seen:
            continue
        seen.add(name)
        tag = Tag.query.filter_by(name=name).first()
        if not tag:
            tag = Tag(name=name)
            db.session.add(tag)
        result.append(tag)
    return result


def list_sessions(
    user_id: int,
    category_id: int | None = None,
    tag: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> list[Session]:
    user_cat_ids = [
        c.id for c in Category.query.filter_by(user_id=user_id).all()
    ]
    if not user_cat_ids:
        return []

    query = Session.query.filter(Session.category_id.in_(user_cat_ids))

    if category_id is not None:
        if category_id not in user_cat_ids:
            return []
        query = query.filter(Session.category_id == category_id)
    if tag:
        clean_tag = tag.strip().lower()
        query = query.filter(Session.tags.any(Tag.name == clean_tag))
    if date_from:
        query = query.filter(Session.started_at >= _parse_iso_datetime(date_from))
    if date_to:
        query = query.filter(Session.started_at <= _parse_iso_datetime(date_to))

    return query.order_by(Session.started_at.desc(), Session.id.desc()).all()


def create_session(user_id: int, payload: dict) -> Session:
    try:
        category_id = int(payload.get("category_id"))
    except (TypeError, ValueError) as exc:
        raise ValueError("category_id is required") from exc

    category = Category.query.filter_by(id=category_id, user_id=user_id).first()
    if not category:
        raise LookupError(f"Category {category_id} not found")

    started_at = _parse_iso_datetime(payload.get("started_at"))

    try:
        duration_sec = int(payload.get("duration_sec"))
    except (TypeError, ValueError) as exc:
        raise ValueError("duration_sec must be an integer") from exc
    if duration_sec < 1:
        raise ValueError("duration_sec must be >= 1")

    metric_raw = payload.get("score_or_metric")
    score_or_metric = (
        None if metric_raw is None or metric_raw == "" else float(metric_raw)
    )

    notes_raw = payload.get("notes")
    notes = None if notes_raw is None else str(notes_raw).strip() or None

    tags = _get_or_create_tags(payload.get("tags"))

    session = Session(
        category_id=category.id,
        started_at=started_at,
        duration_sec=duration_sec,
        score_or_metric=score_or_metric,
        notes=notes,
        tags=tags,
    )
    db.session.add(session)
    db.session.commit()
    _write_session_file(category, session)
    return session


def delete_session(user_id: int, session_id: int) -> None:
    session = db.session.get(Session, session_id)
    if not session:
        raise LookupError(f"Session {session_id} not found")

    category = Category.query.filter_by(
        id=session.category_id, user_id=user_id
    ).first()
    if not category:
        raise LookupError(f"Session {session_id} not found")

    db.session.delete(session)
    db.session.commit()
    _delete_session_file(category, session_id)