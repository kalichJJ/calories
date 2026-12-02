# Calorie Tracker API

Backend-only first iteration of a personal calorie tracker. It uses FastAPI, async SQLAlchemy, PostgreSQL, Alembic, JWT access tokens and rotating opaque refresh tokens.

## Local setup

Requirements: Python 3.13+, [uv](https://docs.astral.sh/uv/), and Docker with Docker Compose (for example, Docker Desktop on macOS). Start Docker Desktop before running the setup commands.

```sh
cp .env.example .env
uv sync
docker compose up -d postgres
uv run alembic upgrade head
uv run uvicorn app.main:app --reload
```

OpenAPI is available at `/docs`; API routes are under `/api/v1`. Liveness and readiness probes are `/health/live` and `/health/ready`. Readiness checks PostgreSQL. Configure `DATABASE_URL`, `JWT_SECRET`, `COOKIE_SECURE` and optionally `SENTRY_DSN` in `.env` before deployment.

## Development

```sh
uv run ruff check .
uv run mypy app
uv run pytest
```

Refresh tokens are held only as hashes in PostgreSQL and delivered in an HttpOnly cookie. All catalog and diary access is scoped to the authenticated user. Diary entries store per-100g nutrition snapshots so catalog edits do not rewrite history.
