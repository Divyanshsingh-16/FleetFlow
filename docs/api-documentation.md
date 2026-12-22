# API Documentation

Base URL: `/api/v1` · Interactive docs: `/docs` (Swagger) and `/redoc` · OpenAPI JSON: `/openapi.json`

## Conventions

- JSON requests/responses. File uploads use `multipart/form-data`.
- Auth: `Authorization: Bearer <access_token>`; tenant selection: optional `X-Company-Id` (must be an active membership).
- Refresh token: `HttpOnly` cookie `ff_refresh` (path `/api/v1/auth`) or `refresh_token` in the body.
- Paginated lists return:

```json
{ "items": [], "total": 42, "page": 1, "page_size": 20, "pages": 3 }
```

- List parameters: `page`, `page_size` (≤100), `search`, `sort`, `order=asc|desc`, plus module filters.
- Errors:

```json
{"error": {"code": "forbidden", "message": "You do not have permission to perform this action", "details": null, "request_id": "…"}}
```

Status codes: 200/201/204 success, 400 bad request, 401 unauthenticated, 403 forbidden, 404 not found/not in tenant, 409 conflict/state, 422 validation, 429 rate limited, 500 unexpected.

## Authentication (`/auth`)

| Method | Path | Description |
| --- | --- | --- |
| POST | `/auth/register-company` | Create company + first admin, returns tokens |
| POST | `/auth/login` | Email/password (+ optional `company_id`) |
| POST | `/auth/refresh` | Rotate refresh token (reuse detection revokes family) |
| POST | `/auth/logout` | Revoke refresh token |
| GET | `/auth/me` | User, memberships, active company, roles, permissions |
| POST | `/auth/switch-company` | New access token for another membership |
| POST | `/auth/forgot-password` | Issue reset token (dev response includes token when email is disabled) |
| POST | `/auth/reset-password` | Consume reset token |
| POST | `/auth/activate` | Activate invited account |
| POST | `/auth/change-password` | Invalidate other sessions |

## Companies & administration

| Method | Path | Permission |
| --- | --- | --- |
| GET/PATCH | `/companies/current` | `company:read` / `company:manage` |
| GET | `/companies/platform` | super admin |
| PATCH | `/companies/platform/{id}` | super admin |
| GET | `/users` | `users:read` |
| POST | `/users/invite` | `users:manage` |
| PATCH/DELETE | `/users/{id}` | `users:manage` |
| GET/POST | `/roles` | `roles:read` / `roles:manage` |
| PATCH/DELETE | `/roles/{id}` | `roles:manage` |
| GET | `/roles/permissions` | authenticated |
| GET | `/audit-logs` | `audit:read` |

## Fleet

| Method | Path | Permission |
| --- | --- | --- |
| GET/POST | `/vehicles` | `vehicles:read` / `vehicles:manage` |
| GET/PATCH | `/vehicles/{id}` | `vehicles:read` / `vehicles:manage` |
| POST | `/vehicles/{id}/archive` | `vehicles:manage` |
| GET | `/vehicles/{id}/history` | `vehicles:read` |
| GET | `/vehicles/expiring-documents` | `vehicles:read` |
| GET/POST | `/vehicles/{id}/documents` | `vehicles:read` / `documents:manage` |
| GET | `/vehicles/documents/{id}/download` | `vehicles:read` |
| DELETE | `/vehicles/documents/{id}` | `documents:manage` |
| GET/POST | `/drivers`, `/drivers/{id}`, `/drivers/{id}/documents` | `drivers:read` / `drivers:manage` |
| GET/POST | `/maintenance`, `/maintenance/vendors` | `maintenance:read` / `maintenance:manage` |
| GET | `/maintenance/upcoming` | `maintenance:read` |
| GET/POST | `/fuel` | `fuel:read` / `fuel:manage` |
| GET | `/fuel/efficiency/{vehicle_id}`, `/fuel/monthly-totals` | `fuel:read` |
| GET/POST/PATCH | `/expenses` | `expenses:read` / `expenses:manage` |
| POST | `/expenses/{id}/decision` | `expenses:approve` |
| POST | `/expenses/{id}/receipt` | `expenses:manage` |

## Logistics

| Method | Path | Permission / notes |
| --- | --- | --- |
| GET/POST/PATCH | `/customers` | `customers:read` / `customers:manage` |
| GET | `/shipments` | `shipments:read_all` or `shipments:read_own` (customer scoping) |
| POST | `/shipments` | `shipments:manage` |
| POST | `/shipments/portal/requests` | `shipments:read_own`; customer resolved server-side |
| GET/PATCH | `/shipments/{id}` | read permission; edit before pickup |
| POST | `/shipments/{id}/status` | `shipments:manage`; transitions validated |
| POST | `/shipments/{id}/cancel` | `shipments:manage` |
| GET | `/shipments/{id}/timeline` | read permission |
| POST | `/shipments/{id}/delivery-proof` | `delivery_proofs:create` (photo or signature required) |
| GET | `/shipments/{id}/delivery-proof` | customer/authorized staff |
| GET | `/delivery-proofs/{id}/photo|signature` | owner/staff/driver |
| GET/POST | `/trips` | read scoped to own trips for drivers |
| POST | `/trips/{id}/assign` | `trips:dispatch`; conflicts + capacity checked |
| POST | `/trips/{id}/start|complete|cancel` | dispatcher or assigned driver (cancel dispatch) |
| PATCH | `/trips/{id}/stops/{stop_id}` | dispatcher or assigned driver |
| POST | `/trips/{id}/shipments/{shipment_id}/status` | driver on assigned trip |
| GET | `/dispatch/board` | `trips:read_all` |

## Tracking & geofences

| Method | Path | Auth |
| --- | --- | --- |
| GET | `/tracking/live` | `tracking:read` |
| GET | `/tracking/history/{vehicle_id}` | `tracking:read` |
| GET/POST | `/tracking/devices` | `tracking:manage` |
| POST | `/tracking/devices/{id}/rotate-secret` | `tracking:manage` |
| POST | `/tracking/ingest` | **device** serial + secret headers |
| POST | `/tracking/webhook/{provider}` | provider/device auth |
| POST | `/tracking/driver-location` | `tracking:ingest` + explicit consent |
| POST | `/tracking/simulator/start|stop` | `tracking:manage` |
| GET | `/tracking/simulator/status` | `tracking:read` |
| WS | `/tracking/ws?token=...` | JWT + `tracking:read` |
| GET/POST/PATCH/DELETE | `/geofences...` | `tracking:read` / `geofences:manage` |
| GET | `/geofences/events` | `tracking:read` |

Device ingestion example:

```bash
curl -X POST http://localhost:8000/api/v1/tracking/ingest \
  -H "Content-Type: application/json" \
  -H "X-Device-Serial: FF-1234567890" \
  -H "X-Device-Secret: <secret shown once>" \
  -d '{"latitude":12.9716,"longitude":77.5946,"recorded_at":"2026-01-01T10:00:00Z","speed_kmh":48,"idempotency_key":"msg-001"}'
```

## Notifications, analytics & reports

| Method | Path | Description |
| --- | --- | --- |
| GET | `/notifications` | Paginated, `unread_only` |
| GET | `/notifications/unread-count` | Bell counter |
| POST | `/notifications/read` | Mark ids (or all) read |
| GET/PUT | `/notifications/preferences` | Per event/channel toggle |
| GET | `/analytics/dashboard` | KPIs, charts, map, recent activity |
| GET | `/analytics/fleet|deliveries|drivers|expenses` | Report JSON (date filters) |
| GET | `/reports` | Available report keys |
| GET | `/reports/{report}?format=csv|xlsx|pdf` | File export (`reports:export`) |

## WebSocket protocol

Connect: `ws://localhost:8000/api/v1/tracking/ws?token=<access_token>`

Server → client messages:

```json
{"event": "snapshot", "vehicles": [{"vehicle_id": "...", "latitude": 12.9, "online": true, "source": "device"}]}
{"event": "location", "location": {"vehicle_id": "...", "latitude": 12.9, "longitude": 77.5, "speed_kmh": 42, "source": "device", "recorded_at": "..."}}
{"event": "notification", "notification": {"id": "...", "type": "geofence_enter", "title": "..."}}
```

Client → server: `{"action": "ping"}` → `{"event": "pong"}`. Unauthorized handshakes close with 4401/4403.

## Rate limits

Per-IP API limit (`API_RATE_LIMIT_PER_MINUTE`, default 300), stricter auth limit (`AUTH_RATE_LIMIT_PER_MINUTE`, default 20), and per-device GPS limit (`GPS_INGEST_RATE_LIMIT_PER_MINUTE`). Exceeding returns 429.
