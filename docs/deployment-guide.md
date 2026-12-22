# Deployment Guide

## Reference deployment (Docker Compose)

The repository ships a complete Compose stack:

| Service | Image / build | Role |
| --- | --- | --- |
| `postgres` | `postgis/postgis:16-3.4` | Database (persistent volume) |
| `redis` | `redis:7-alpine` | Cache, rate limiting, Celery broker, WS fan-out |
| `backend` | `./backend` | FastAPI (runs migrations on start) |
| `worker` | `./backend` | Celery worker |
| `beat` | `./backend` | Celery beat scheduler |
| `frontend` | `./frontend` | Angular build served by Nginx |
| `nginx` | `nginx:1.27-alpine` | Edge reverse proxy |

### Steps

```bash
git clone <repo> && cd FleetFlow
cp .env.example .env
# Edit .env: set a strong SECRET_KEY, real DB password, CORS origins, SEED_DEV_DATA=false
docker compose up -d --build
docker compose ps          # wait for healthy
```

- App: `http://<host>:8080`
- Swagger: `http://<host>:8080/docs`
- API direct: `http://<host>:8000` (you can remove the published port in production)

### Production settings

1. **Secrets**: generate a long random `SECRET_KEY` (`openssl rand -hex 48`), strong database password. Never use the defaults from `.env.example`.
2. **Disable demo data**: `SEED_DEV_DATA=false`.
3. **TLS**: terminate HTTPS at the edge Nginx or a cloud load balancer; forward `X-Forwarded-Proto`. Secure cookies activate automatically when `ENVIRONMENT=production`.
4. **RLS enforcement**: the app connects as the schema owner, which bypasses RLS. Create a dedicated role for the API:
   ```sql
   CREATE ROLE fleetflow_app LOGIN PASSWORD '...';
   GRANT CONNECT ON DATABASE fleetflow TO fleetflow_app;
   GRANT USAGE ON SCHEMA public TO fleetflow_app;
   GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO fleetflow_app;
   GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO fleetflow_app;
   ```
   Run migrations as the owner, run the API with `DATABASE_URL` using `fleetflow_app`. Because the app sets `app.current_tenant` per request, policies then apply as a second isolation layer (login/membership queries happen before tenant context, so validate this role configuration in staging).
5. **CORS**: set `CORS_ORIGINS` to your real frontend origin(s).
6. **Uploads**: the `/app/uploads` volume must be backed up and shared by API instances.
7. **Backups**:
   ```bash
   docker exec fleetflow-postgres-1 pg_dump -U fleetflow fleetflow | gzip > backup-$(date +%F).sql.gz
   ```
   Schedule daily with retention; test restores.
8. **Monitoring**: `/health` is consumed by Docker healthchecks; ship structured JSON logs to your log platform; add uptime checks on `/health` and error alerts on 5xx.

### Migrations on deploy

The backend entrypoint runs `alembic upgrade head` before starting (disable with `RUN_MIGRATIONS=false`). For zero-downtime deployments, run migrations as a separate release step and keep migrations backward-compatible.

### Scaling

- Scale API replicas freely (`docker compose up -d --scale backend=3` behind Nginx) – stateless auth + Redis-backed tracking fan-out.
- Celery workers can scale independently; beat must run exactly once.
- PostgreSQL: tune connections (SQLAlchemy pool), consider PgBouncer, read replicas for analytics.

## CI/CD

GitHub Actions (`.github/workflows/ci.yml`) runs on push/PR:

1. **Backend** – Pytest against PostGIS + Redis services.
2. **Frontend** – production build + Vitest unit tests.
3. **E2E** – migrate/seed a PostGIS database, install Chromium, run Playwright (backend + frontend are started by Playwright).
4. **Docker** – builds both production images.

Deployment itself is intentionally manual: pull the commit, `docker compose up -d --build`. Add an environment-protected deploy job (e.g. SSH or your platform's action) when a target environment is available.

## Alternative deployments

- **Backend**: any container platform (ECS, Cloud Run, Render, Railway, Kubernetes). Required env from `backend/.env.example`; expose port 8000.
- **Frontend**: static build (`npm run build`, output `dist/frontend/browser`) on a CDN/S3+CloudFront, or the provided Nginx image.
- **Database**: managed PostgreSQL with PostGIS (RDS/Aurora/Cloud SQL/Supabase/Neon).
- **Redis**: managed Redis/ElastiCache.
- **Celery**: separate worker + a single beat scheduler.

## Operational checklist

- [ ] Strong secrets and database credentials
- [ ] `SEED_DEV_DATA=false`
- [ ] HTTPS + production cookie flags
- [ ] CORS restricted
- [ ] Database backups and restore rehearsal
- [ ] Log aggregation and alerting
- [ ] Rate limits enabled
- [ ] Email/SMS providers configured (or intentionally disabled)
- [ ] GPS device secrets distributed securely
- [ ] RLS app role configured (recommended)
