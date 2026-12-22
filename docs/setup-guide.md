# Local Setup Guide

## Prerequisites

| Tool | Version |
| --- | --- |
| Python | 3.12+ |
| Node.js | 22+ (24 used in CI) |
| PostgreSQL + PostGIS | 16 / 3.4 (Docker recommended) |
| Redis | 7 (optional for dev; required for Celery) |
| Docker | optional, for the full stack |

## 1. Database

With Docker:

```bash
docker run -d --name fleetflow-pg \
  -e POSTGRES_USER=fleetflow -e POSTGRES_PASSWORD=fleetflow_dev -e POSTGRES_DB=fleetflow \
  -p 5432:5432 postgis/postgis:16-3.4
```

Or use an existing PostgreSQL 16 server:

```sql
CREATE DATABASE fleetflow;
\c fleetflow
CREATE EXTENSION IF NOT EXISTS postgis;
```

Tests use a separate database (`fleetflow_test`) and will create/patch it automatically if the configured user can connect.

## 2. Backend

```bash
cd backend
python -m venv ../.venv
source ../.venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

Edit `.env` if your database credentials differ. Then:

```bash
alembic upgrade head        # schema + permissions/roles + RLS policies
python -m app.seed          # optional demo tenants (Acme & Globex)
uvicorn app.main:app --reload
```

- API: <http://localhost:8000>
- Swagger: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>

Demo login after seeding: `admin@acme.demo` / `Demo1234!`.

## 3. Frontend

```bash
cd frontend
npm ci
npm start
```

The development environment points at `http://localhost:8000/api/v1`. The app is served at <http://localhost:4200>.

## 4. Redis / Celery (optional)

```bash
redis-server &
cd backend
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info
```

## 5. Running tests

```bash
# Backend (uses TEST_DATABASE_URL from backend/.env, default fleetflow_test)
cd backend && pytest

# Frontend unit tests
cd frontend && npm run test:ci

# E2E (starts backend and frontend automatically)
cd frontend && npx playwright install chromium && npm run e2e
```

## 6. Full stack via Docker

```bash
cp .env.example .env
docker compose up --build
```

Open <http://localhost:8080>. The backend applies migrations and seeds demo data when `SEED_DEV_DATA=true`.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `geometry/geography does not exist` | PostGIS extension missing: `CREATE EXTENSION postgis;` |
| Tests fail connecting to database | Ensure PostgreSQL is running and `TEST_DATABASE_URL` points to an accessible DB |
| `System roles are not initialized` | Run `alembic upgrade head` (seed migration) |
| Frontend requests fail with CORS | Add the frontend origin to `CORS_ORIGINS` |
| Map is blank | Default Leaflet tiles require internet access; switch `MAP_PROVIDER` to a configured provider for offline use |
| Cookies not sent | Use `localhost` (not 127.0.0.1) consistently so the refresh cookie is same-site |
| Playwright cannot launch | `npx playwright install --with-deps chromium` |

## Resetting

```bash
# Development data
cd backend && python -m app.seed --reset

# Full schema reset
alembic downgrade base && alembic upgrade head
```
