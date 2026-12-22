# FleetFlow

**Enterprise logistics & fleet management SaaS** — a multi-tenant platform to run vehicles, drivers, shipments, trips, dispatch, live GPS tracking, maintenance, fuel, expenses, delivery proof, customers, reporting and role-based administration.

Built as a production-oriented full-stack application: Angular 22 frontend, FastAPI + PostgreSQL/PostGIS backend, real-time WebSocket tracking, background workers and a Docker deployment stack.

---

## Table of contents

- [Project overview](#project-overview)
- [Screenshots](#screenshots)
- [Feature list](#feature-list)
- [Technology stack](#technology-stack)
- [Architecture](#architecture)
- [Repository structure](#repository-structure)
- [Installation](#installation)
- [Environment configuration](#environment-configuration)
- [Docker setup](#docker-setup)
- [API documentation](#api-documentation)
- [Testing](#testing)
- [Deployment](#deployment)
- [Future enhancements](#future-enhancements)

---

## Project overview

FleetFlow is a shared-database, multi-tenant SaaS for logistics companies. Every company owns its users, vehicles, drivers, customers, shipments, trips, GPS devices, maintenance, fuel and expenses; all tenant data is isolated by `company_id` at the repository layer and, additionally, by PostgreSQL Row Level Security policies.

Roles are granular: **Super Admin** (platform), **Company Admin**, **Fleet Manager**, **Dispatcher**, **Driver** and **Customer**. Navigation, routes and API endpoints are all permission-aware.

The platform covers the full operational loop:

1. A company registers and invites its team.
2. Fleet managers add vehicles, drivers and compliance documents.
3. Dispatchers create shipments for customers, plan trips, assign vehicles/drivers and dispatch.
4. Drivers work the driver portal, share their location with explicit consent and capture proof of delivery.
5. GPS devices (or the clearly-labeled development simulator) stream positions into PostGIS-backed history.
6. Analytics and exportable reports are calculated from the stored records.

## Screenshots

Screenshots of the running application live in [`docs/screenshots/`](docs/screenshots/) and are captured from the seeded demo workspace:

| Screen | File |
| --- | --- |
| Dashboard | `docs/screenshots/dashboard.png` |
| Vehicles | `docs/screenshots/vehicles.png` |
| Dispatch board | `docs/screenshots/dispatch.png` |
| Live tracking | `docs/screenshots/tracking.png` |
| Driver portal | `docs/screenshots/driver-portal.png` |

To regenerate them, start the stack with demo data and run `node scripts/capture-screenshots.mjs` from `frontend/`.

## Feature list

**Multi-tenancy & security**
- Shared PostgreSQL schema with tenant isolation at repository level plus RLS policies
- Membership-based company resolution; `X-Company-Id` is validated against memberships, never trusted directly
- Users can belong to multiple companies and switch workspaces
- Argon2 password hashing, short-lived JWT access tokens, rotating opaque refresh tokens with reuse detection
- Granular RBAC (39 permissions, 6 system roles, custom company roles)
- Audit logging, request ids, rate limiting, secure file uploads

**Fleet operations**
- Vehicles with full specifications, compliance expiries, documents, archive, assignment/trip/maintenance history
- Drivers with license data, documents, portal accounts, performance and trip timeline
- Maintenance records and vendors, odometer reminders, vehicle maintenance status
- Fuel purchases, efficiency (km/L) and monthly trends
- Expenses with approval workflow, receipts, categories and analytics

**Logistics**
- Customers with optional customer-portal accounts
- Shipments with a validated lifecycle (`draft → confirmed → assigned → picked_up → in_transit → out_for_delivery → delivered`, plus hold/failure/cancel)
- Trips with multi-stop planning, vehicle/driver conflict prevention, capacity checks, start/complete, planned vs actual distance
- Visual dispatch board with backlog, resource availability and assignment
- Delivery proof: receiver, photo, signature, notes, coordinates

**Tracking**
- Provider-independent GPS architecture with device registration/authentication, idempotent ingestion, PostGIS history, geofences, overspeed/offline/route-deviation alerts
- WebSocket live map with Redis fan-out for horizontal scaling
- Driver mobile location sharing with explicit consent controls
- Development simulator that labels data as simulated (never presented as real)

**Analytics & reporting**
- Dashboard KPIs and charts from live data
- Fleet, delivery, driver and expense reports with CSV/XLSX/PDF export

**Administration**
- Users & invitations, roles & permissions, company settings, notification preferences, audit logs

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | Angular 22 (standalone, signals, zoneless), TypeScript 6, Angular Material, Tailwind CSS 4, RxJS, Chart.js, Leaflet |
| Backend | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PyJWT, Argon2 |
| Database | PostgreSQL 16 + PostGIS 3.4, Redis 7 |
| Async | Celery worker + beat (document/maintenance/GPS retention alerts) |
| Realtime | Native WebSocket + Redis pub/sub bridge |
| Infrastructure | Docker, Docker Compose, Nginx, GitHub Actions |
| Testing | Pytest (55 backend tests), Vitest (14 frontend unit tests), Playwright (2 E2E workflows) |

## Architecture

```mermaid
flowchart LR
    subgraph Client
        A[Angular SPA]
        D[Driver mobile browser]
        G[GPS device / telematics]
    end
    subgraph Edge
        N[Nginx]
    end
    subgraph Backend
        API[FastAPI /api/v1]
        WS[WebSocket hub]
        W[Celery worker]
        B[Celery beat]
    end
    subgraph Data
        PG[(PostgreSQL + PostGIS)]
        RD[(Redis)]
        FS[(Uploads volume)]
    end
    A --> N --> API
    D --> N
    G -->|device serial + secret| API
    WS <--> RD
    API --- PG
    API --- RD
    API --- FS
    W --- PG
    W --- RD
    B --> W
    A <--> WS
```

Request flow inside the backend:

```
API routes → dependencies (auth/tenant/RBAC) → services → repositories → SQLAlchemy models → PostgreSQL
```

See [docs/architecture.md](docs/architecture.md) for the detailed design.

## Repository structure

```
FleetFlow/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # thin routers per module
│   │   ├── core/            # config, db, security, context, permissions, realtime…
│   │   ├── gps/             # provider interface + adapters
│   │   ├── models/          # SQLAlchemy 2 domain model
│   │   ├── repositories/    # tenant-scoped data access
│   │   ├── schemas/         # Pydantic v2 contracts
│   │   ├── services/        # business logic
│   │   ├── workers/         # Celery app and tasks
│   │   ├── seed.py          # clearly-labelled demo data
│   │   └── main.py
│   ├── migrations/          # Alembic revisions (schema, RBAC seed, RLS)
│   ├── tests/               # pytest integration suite
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                # Angular 22 application
│   ├── src/app/core/        # services, interceptors, guards, models, nav
│   ├── src/app/shared/      # design system components
│   ├── src/app/features/    # feature pages
│   ├── e2e/                 # Playwright workflows
│   └── Dockerfile
├── infrastructure/nginx/    # edge reverse proxy
├── docs/                    # architecture, API, database, setup, deployment, security, GPS
├── .github/workflows/ci.yml
├── docker-compose.yml
└── README.md
```

## Installation

### Prerequisites

- Python 3.12+
- Node.js 22+ (built with Node 24)
- PostgreSQL 16 with PostGIS, or Docker
- Redis (optional for local dev; required for Celery)

### Quick start (local)

```bash
# 1. Database (PostGIS)
docker run -d --name fleetflow-pg \
  -e POSTGRES_USER=fleetflow -e POSTGRES_PASSWORD=fleetflow_dev -e POSTGRES_DB=fleetflow \
  -p 5432:5432 postgis/postgis:16-3.4

# 2. Backend
cd backend
python -m venv ../.venv && source ../.venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # adjust if needed
alembic upgrade head           # schema + RBAC seed + RLS
python -m app.seed             # optional demo tenants

# 3. Frontend (new terminal)
cd frontend
npm ci
npm start                      # http://localhost:4200
```

Backend runs at `http://localhost:8000` (`/docs` for Swagger). The Angular dev server calls it directly; CORS origins are configured through `CORS_ORIGINS`.

Demo accounts after `python -m app.seed` (password `Demo1234!`): `admin@acme.demo`, `dispatcher@acme.demo`, `fleet@acme.demo`, `driver@acme.demo`, `customer@acme.demo`, and `admin@globex.demo` for the second tenant.

## Environment configuration

Backend configuration is loaded from environment variables or `backend/.env` (never committed). See [`backend/.env.example`](backend/.env.example); the root [`.env.example`](.env.example) drives Docker Compose.

Key variables:

| Variable | Purpose |
| --- | --- |
| `SECRET_KEY` | JWT signing secret (required in production) |
| `DATABASE_URL` / `TEST_DATABASE_URL` | PostgreSQL DSNs |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis endpoints |
| `CORS_ORIGINS` | Comma-separated allowed origins |
| `UPLOAD_DIR`, `MAX_UPLOAD_MB` | Secure file storage |
| `GPS_OFFLINE_THRESHOLD_SECONDS`, `GPS_RETENTION_DAYS` | Tracking behavior |
| `MAP_PROVIDER`, `MAPS_API_KEY` | Map provider abstraction (default `leaflet`, no key) |
| `EMAIL_ENABLED`, `SMTP_*`, `SMS_ENABLED`, `SMS_*` | Optional delivery adapters |
| `RATE_LIMIT_ENABLED` | API/auth rate limits |

## Docker setup

The full stack (PostgreSQL/PostGIS, Redis, API, Celery worker/beat, Angular served by Nginx, edge Nginx) runs with Compose:

```bash
cp .env.example .env
docker compose up --build
```

- Application: `http://localhost:8080`
- API docs: `http://localhost:8080/docs`
- The backend container runs migrations automatically and seeds demo data when `SEED_DEV_DATA=true`.

## API documentation

Interactive docs are generated by FastAPI at `/docs` (Swagger) and `/redoc`, or `http://localhost:8080/docs` behind Nginx.

REST base path: `/api/v1`. Highlights:

```
POST /api/v1/auth/register-company     POST /api/v1/auth/login
POST /api/v1/auth/refresh              GET  /api/v1/auth/me
GET  /api/v1/vehicles                 POST /api/v1/vehicles
GET  /api/v1/shipments                POST /api/v1/shipments/{id}/status
GET  /api/v1/trips                    POST /api/v1/trips/{id}/assign
GET  /api/v1/dispatch/board           GET  /api/v1/tracking/live
POST /api/v1/tracking/ingest          WS   /api/v1/tracking/ws
GET  /api/v1/analytics/dashboard      GET  /api/v1/reports/{report}?format=csv
```

See [docs/api-documentation.md](docs/api-documentation.md) for the grouped endpoint reference, pagination and error format.

## Testing

```bash
# Backend integration tests (real PostgreSQL/PostGIS)
cd backend && pytest

# Frontend unit tests
cd frontend && npm run test:ci

# End-to-end (starts backend + frontend automatically)
cd frontend && npm run e2e
```

The backend suite covers authentication, refresh rotation, RBAC, tenant isolation, shipment workflows, trip conflicts/capacity, GPS ingestion/idempotency/geofences, analytics and exports. E2E covers registration → fleet setup → shipment → trip → driver delivery with signature proof → analytics, plus seeded demo login.

## Deployment

`docker compose up --build` is the reference deployment. For production, see [docs/deployment-guide.md](docs/deployment-guide.md): set strong secrets, disable demo seeding, terminate TLS, connect the app with a non-owner database role so RLS is enforced, run migrations in a release step, and configure backups/monitoring.

## Future enhancements

- Google Maps / Mapbox provider implementations (abstraction already in place)
- S3-compatible object storage for documents and proofs
- Mobile driver app (the responsive portal covers the workflow today)
- Telematics protocol adapters (Traccar, Teltonika) through the GPS provider interface
- Subscription billing and platform-level invoicing
- Multi-language UI and per-tenant branding
- Advanced route optimization and ETA prediction
