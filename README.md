# Session Tracker & Analytics API

Backend REST API and lightweight HTML dashboard built with **Python 3.13**, **Flask** (App Factory), **Flask-SQLAlchemy (SQLite)**, and **Pytest**.

## Project Structure

```text
session-tracker/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── models.py
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── analytics.py
│   │   ├── categories.py
│   │   └── sessions.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── analytics_service.py
│   │   └── session_service.py
│   └── templates/
│       └── index.html
├── tests/
├── .env.example
├── requirements.txt
└── run.py
```

## Activity Diagram

```mermaid
flowchart TD
    Start([Start]) --> OpenUI[Open Dashboard at GET /]
    OpenUI --> LoadInit[Fetch /api/categories, /api/sessions, /api/analytics/summary]
    LoadInit --> Action{User Action}

    Action -->|Create Category| CatForm[Fill Name, Unit*, Target/week*]
    CatForm --> PostCat[POST /api/categories]
    PostCat --> CatSvc[session_service.create_category]
    CatSvc --> CatValid{Valid payload?}
    CatValid -->|No| ErrCat[Return 400 ValueError / 409 Conflict]
    CatValid -->|Yes| SaveCat[(Save Category to SQLite)]
    SaveCat --> Refresh

    Action -->|Log Session| SesForm[Fill Category*, Duration*, optional Metric/Tags/Notes]
    SesForm --> PostSes[POST /api/sessions]
    PostSes --> SesSvc[session_service.create_session]
    SesSvc --> SesValid{Category exists & fields valid?}
    SesValid -->|No| ErrSes[Return 400 / 404 LookupError]
    SesValid -->|Yes| Tags[Get or create normalized Tags]
    Tags --> SaveSes[(Save Session + session_tags)]
    SaveSes --> Refresh

    Action -->|Filter Sessions| FilterUI[GET /api/sessions?category_id=&tag=&from=&to=]
    FilterUI --> ListSvc[session_service.list_sessions]
    ListSvc --> RenderTable[Update Sessions Table]

    Action -->|Delete Session| DelSes[DELETE /api/sessions/<id>]
    DelSes --> Found{Session found?}
    Found -->|No| Err404[Return 404 LookupError]
    Found -->|Yes| RemSes[(Delete from SQLite)]
    RemSes --> Refresh

    Refresh[Refresh UI & Recalculate Analytics] --> AnalyticsSvc[analytics_service.get_summary: totals, delta %, streaks]
    AnalyticsSvc --> RenderUI[Render Summary Grid & Sessions Table]
    RenderTable --> Action

    ErrCat --> ShowErr[Show error message in UI]
    ErrSes --> ShowErr
    Err404 --> ShowErr
    ShowErr --> Action
    RenderUI --> Action
```

## Setup & Run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000/` for the dashboard or `http://127.0.0.1:5000/health` for the health check.

## Run Tests

```powershell
pytest
```

## API Endpoints

* `GET /health` — Health check
* `GET /api/categories` — List categories
* `POST /api/categories` — Create category (`name`, `unit`, `target_per_week`)
* `GET /api/sessions` — List sessions (supports `category_id`, `tag`, `from`, `to`)
* `POST /api/sessions` — Create session (`category_id`, `started_at`, `duration_sec`, optional `score_or_metric`, `tags`, `notes`)
* `DELETE /api/sessions/<id>` — Delete session
* `GET /api/analytics/summary?days=7` — Period summary, delta %, average metric, and streaks