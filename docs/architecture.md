# FleetFlow Architecture

## 1. Goals

FleetFlow is a multi-tenant logistics SaaS. The architecture prioritizes:

- **Tenant isolation** by default (repository scoping + PostgreSQL RLS).
- **Thin transport layer**: routers only validate input, call services and shape responses.
- **Testable business logic** in services, independent from FastAPI.
- **Provider independence** for maps, GPS/telematics, email/SMS and file storage.
- **Horizontal scalability** for real-time tracking through Redis pub/sub.

## 2. System context

```mermaid
C4Context
  title FleetFlow system context
  Person(staff, "Logistics staff", "Admins, fleet managers, dispatchers")
  Person(driver, "Driver", "Mobile browser")
  Person(customer, "Customer", "Customer portal")
  System(api, "FleetFlow API", "FastAPI + PostgreSQL/PostGIS")
  System(spa, "FleetFlow Web", "Angular SPA")
  System_Ext(gps, "GPS devices / telematics", "HTTP ingestion")
  System_Ext(mail, "Email / SMS providers", "Disabled until configured")
  Rel(staff, spa, "uses")
  Rel(driver, spa, "uses")
  Rel(customer, spa, "uses")
  Rel(spa, api, "REST + WebSocket")
  Rel(gps, api, "authenticated ingestion")
  Rel(api, mail, "adapter")
```

## 3. Backend layering

```
app/api/v1/*.py          HTTP routes: parsing, status codes, dependencies only
app/api/deps.py          Authentication, company resolution, permission guards
app/services/*.py        Business rules, workflows, transactions, auditing
app/repositories/*.py    Tenant-scoped SQLAlchemy queries (no business rules)
app/models/*.py         SQLAlchemy 2 declarative mappings
app/schemas/*.py        Pydantic v2 request/response contracts
PostgreSQL + PostGIS    Persistence, geospatial indexes, RLS policies
```

Cross-cutting modules under `app/core/`: `config`, `database`, `security`, `context`, `permissions`, `exceptions`, `pagination`, `logging`, `middleware`, `rate_limit`, `realtime`, `files`.

### Request lifecycle

1. `RequestIdMiddleware` assigns/propagates `X-Request-ID`.
2. `ApiRateLimitMiddleware` applies per-IP limits (Redis-backed, in-memory fallback).
3. CORS, then route matching.
4. Dependencies:
   - `get_current_user` validates the JWT, token version and user status.
   - `get_context` loads active memberships, resolves the company from `X-Company-Id` **only if the user is a member**, computes role/permission union and sets `app.current_tenant` for RLS.
   - `require_company(...)` enforces permissions and company context.
5. Route delegates to a service; services use repositories and audit logging.
6. Exceptions become a consistent JSON error envelope with the request id.

## 4. Multi-tenancy

- Shared database, shared schema, `company_id` on every tenant-owned table.
- Repository instances are constructed with a `company_id`; `scoped()` always applies it and filters soft-deleted rows.
- The frontend never chooses a tenant it is not a member of: the header is validated against membership; otherwise the token claim or first membership is used.
- Super admins may target a company explicitly for platform support; that path is audited.
- Row Level Security policies add defense-in-depth (`app.current_tenant` transaction setting). Table owners bypass RLS unless forced, so production should run as a non-owner role (documented in `security.md`).

## 5. Authentication & authorization

- Passwords: Argon2id (`argon2-cffi`).
- Access tokens: HS256 JWT, 15 minutes, carrying `sub`, `cid` (company), `ver` (token version), `jti`, `type`.
- Refresh tokens: opaque 48-byte tokens, stored SHA-256 hashed, rotated on every use. Reuse of a rotated token revokes the whole family.
- Refresh tokens are also set as `HttpOnly`, `SameSite=Lax` cookies scoped to `/api/v1/auth` (Secure in production) and can be passed in the body for API clients.
- Token version increments on password changes, revoking all sessions.
- RBAC: roles → permissions; `require_company("code")` on routes; frontend uses guards and hides navigation.
- Driver and customer data scoping happens in services (own trips / own shipments).

## 6. Real-time tracking

```mermaid
sequenceDiagram
    participant Device as GPS device
    participant API as FastAPI
    participant DB as PostgreSQL/PostGIS
    participant Redis
    participant WS as WebSocket clients
    Device->>API: POST /tracking/ingest (serial + secret)
    API->>API: rate limit, validate timestamp, idempotency key
    API->>DB: insert gps_location (geography POINT)
    API->>DB: geofence/overspeed/route-deviation evaluation
    API->>Redis: PUBLISH tracking:{company}
    Redis-->>API: pmessage (each instance)
    API-->>WS: send JSON to connected sockets of that company
```

Connections are grouped per company; WebSocket handshake requires a valid JWT with `tracking:read`. When Redis is unavailable the hub degrades to single-process broadcast.

## 7. Background jobs

Celery (broker/result backend Redis) with beat schedules:

| Task | Schedule | Purpose |
| --- | --- | --- |
| `check_document_expiry` | daily | Vehicle/driver document expiries → notifications |
| `check_maintenance_due` | daily | Next service dates → notifications |
| `check_offline_devices` | 5 min | Mark devices offline and alert |
| `purge_gps_locations` | daily | Retention policy cleanup |

## 8. Provider abstractions

| Concern | Interface | Implemented | Extensible |
| --- | --- | --- | --- |
| GPS/telematics | `GpsProvider` (`app/gps/base.py`) | `fleetflow_http`, `simulator` | register in `app/gps/registry.py` |
| Maps | `MapProvider` (frontend `core/map-provider.ts`) | Leaflet/OpenStreetMap | Google/Mapbox placeholder reads API key config |
| Email/SMS | `send_email`, `send_sms` (`services/email.py`) | No-op until credentials set | SMTP configured; SMS provider adapter stub |

## 9. Frontend architecture

- Angular 22 standalone components, signals, zoneless change detection.
- `core/`: API client, auth state, interceptors, guards, realtime socket, map provider, nav config, models.
- `shared/`: design-system components (data table, stat card, status badge, pagination, chart, map, signature pad, confirm dialog, empty state).
- `layout/`: responsive application shell (sidebar filtered by permissions, header, notification panel, company switcher).
- `features/`: one folder per module; routes are lazy-loaded and protected by `authGuard` + `permissionGuard`.
- Styling: Tailwind CSS 4 with a small custom design system on top of Angular Material.

## 10. Error model

All API errors share one envelope:

```json
{"error": {"code": "conflict", "message": "Driver is already assigned to active trip TRP-00001", "details": null, "request_id": "..."}}
```

Unhandled errors are logged with stack traces server-side but return a generic message plus request id to clients (no sensitive leakage).

## 11. Scalability notes

- Stateless API instances; sessions live in JWTs and Redis.
- Tracking fan-out scales horizontally via Redis pub/sub.
- Composite tenant indexes on hot query paths; PostGIS GiST index for locations.
- Uploads on a shared volume today; swap `services/files` usage for object storage as the next step.
- Celery separates slow work from requests.
