# AstroLogy

An astrology product built with **Python + FastAPI** (async SQLAlchemy + Alembic) and a **React + TypeScript + Vite** frontend, structured after the `ModelBridge` architecture.

## Project Structure

```text
AstroLogy/
├── app/
│   ├── main.py                  # FastAPI app factory, CORS, lifespan, SPA static fallback
│   ├── core/
│   │   ├── config.py            # Pydantic BaseSettings (.env)
│   │   └── security.py          # Password hashing (bcrypt) & JWT helpers (PyJWT)
│   ├── db/
│   │   ├── base.py              # SQLAlchemy DeclarativeBase
│   │   └── session.py           # Async engine & get_db dependency (SQLite / PostgreSQL)
│   ├── models/                  # SQLAlchemy ORM models (User, BirthProfile)
│   ├── schemas/                 # Pydantic request/response schemas
│   ├── services/                # Business logic layer
│   └── api/
│       ├── deps.py              # Current user & DB session dependencies
│       └── routes/              # /health, /api/auth/*, /api/profiles/*
├── frontend/                    # React + TypeScript + Vite SPA (builds into ./public)
├── alembic/                     # Async Alembic migrations
├── tests/
│   ├── conftest.py              # In-memory SQLite async test fixture
│   ├── unit/
│   └── integration/
├── pyproject.toml
├── .env.example
├── Dockerfile
└── docker-compose.yml
```

## Quick Start (Local Development)

### 1. Environment Configuration
```bash
cp .env.example .env
```
By default `.env` uses local SQLite (`sqlite+aiosqlite:///./astrology.db`), so it runs immediately without external services.

### 2. Backend Setup
```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -e ".[dev]"
```

### 3. Frontend Build
```bash
npm --prefix frontend install
npm --prefix frontend run build
```

### 4. Run Server & Tests
```bash
# Run FastAPI (serves API + built frontend at http://localhost:8000)
uvicorn app.main:app --reload --port 8000

# Run frontend dev server with HMR at http://localhost:5173 (proxies /api & /health to :8000)
npm --prefix frontend run dev

# Run tests & linter
pytest -v
ruff check .
```

### 5. Run with Docker + PostgreSQL
```bash
docker compose up --build
```
