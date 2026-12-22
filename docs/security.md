# Security

## Authentication

- **Passwords**: Argon2id via `argon2-cffi`. Minimum policy: 8+ characters, letter and number. Rehash is supported by the hasher configuration.
- **Access tokens**: HS256 JWT, 15 minutes by default (`ACCESS_TOKEN_EXPIRE_MINUTES`), claims `sub`, `cid`, `ver`, `type`, `jti`, `iat`, `exp`. Verified for signature, expiry and token type.
- **Refresh tokens**: opaque 384-bit random values, stored only as SHA-256 hashes. Rotated on every refresh; presenting a rotated token is treated as theft, revoking every session of that user.
- **Cookie transport**: `HttpOnly`, `SameSite=Lax`, path `/api/v1/auth`, `Secure` in production. Access tokens are kept in memory/sessionStorage in the SPA; refresh tokens are never readable by JavaScript when cookies are used.
- **Revocation**: `users.token_version` increments on password change/reset, invalidating all access tokens; refresh tokens are revoked in bulk.
- **Login rate limiting** plus generic error messages (no user enumeration).

## Authorization

- Permission-based RBAC: 39 permissions, 6 system roles, custom tenant roles.
- Route guards (`require_company("code")`) for every endpoint; services also check ownership (driver's own trip, customer's own shipment).
- Frontend guards and navigation filtering are UX only – the API is the enforcement point.
- Super-admin platform endpoints are isolated under `/companies/platform` and audited.

## Tenant isolation

1. **Application layer**: repositories are constructed with the authenticated `company_id`; every query includes it. A tenant cannot request another tenant's record by id (returns 404).
2. **Context layer**: `X-Company-Id` is only honored for active memberships (or a super admin); otherwise the token claim/first membership wins.
3. **Database layer**: RLS policies keyed on `app.current_tenant` (set per transaction). Table owners bypass RLS unless `FORCE ROW LEVEL SECURITY`; use a non-owner app role in production for full enforcement.
4. **Tests**: cross-tenant vehicle/shipment access and tenant-header spoofing are covered in `backend/tests/test_tenancy.py`.

## Data protection

- SQL injection: SQLAlchemy Core/ORM parameterization only; no string-built SQL from user input (the one dynamic `ORDER BY` is restricted to a whitelist).
- Input validation: Pydantic v2 on every request; enum/status transitions validated server-side.
- File uploads: MIME/extension allowlist (JPEG/PNG/WebP/PDF/CSV/XLSX), size limit, random server-side filenames, path traversal protection on download, authenticated download endpoints.
- Secrets: environment variables only; `.env` files are git-ignored; `.env.example` contains no real credentials.
- Logs: structured JSON; passwords/tokens are never logged; unexpected exceptions are logged server-side while clients receive a generic message + request id.
- CORS: explicit origin allowlist, credentials enabled.
- Rate limits: per IP (API/auth) and per GPS device.
- Device ingestion: per-device serial + high-entropy secret, stored as a hash; device determines tenant (never the payload).

## WebSocket security

- Handshake requires a valid access token in the query string (browser WebSocket limitation) plus `tracking:read`.
- Each socket is bound to one company room; messages are only broadcast within that tenant.
- Unauthorized handshakes close with 4401/4403.

## Driver privacy

Driver location is shared only after an explicit UI action, browser geolocation permission, and with `consent: true` validated by the API. Sharing is visible (pulsing indicator, last sent time) and can be stopped at any time; the watch is cleared when leaving the page. There is no silent background tracking.

## Audit logging

Security-relevant actions (vehicle/trip/expense/user/role changes, dispatch, GPS device management, simulator usage, platform updates) write an `audit_logs` row with actor, company, entity, before/after snapshots, IP, user agent and request id.

## Known limitations / hardening backlog

- Access token in `sessionStorage` is a pragmatic trade-off; a BFF or in-memory-only approach is stronger against XSS.
- WebSocket token in the query string can appear in proxy logs; short-lived tokens limit exposure (use a one-time ticket in the future).
- The development simulator writes synthetic points by design; production deployments should restrict `tracking:manage` and may disable the simulator endpoint with a feature flag.
- Email/SMS adapters are disabled until providers are configured.
- The app connects as the schema owner by default (RLS bypass). Production must use a non-owner role as described in the deployment guide.
