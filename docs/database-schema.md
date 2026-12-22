# Database Schema

PostgreSQL 16 + PostGIS 3.4, SQLAlchemy 2 models, Alembic migrations:

1. `0001` initial schema (all tables, constraints, indexes)
2. `0002` seed permissions and system roles
3. `0003` Row Level Security policies on tenant-owned tables

All primary keys are UUIDs (except nothing), timestamps are timezone-aware and default to `now()`.

## ER diagram (core)

```mermaid
erDiagram
    COMPANIES ||--o{ COMPANY_MEMBERSHIPS : has
    USERS ||--o{ COMPANY_MEMBERSHIPS : joins
    COMPANY_MEMBERSHIPS }o--o{ ROLES : membership_roles
    ROLES }o--o{ PERMISSIONS : role_permissions
    USERS ||--o{ REFRESH_TOKENS : owns
    USERS ||--o{ AUTH_TOKENS : owns

    COMPANIES ||--o{ VEHICLES : owns
    COMPANIES ||--o{ DRIVERS : owns
    COMPANIES ||--o{ CUSTOMERS : owns
    COMPANIES ||--o{ SHIPMENTS : owns
    COMPANIES ||--o{ TRIPS : owns
    COMPANIES ||--o{ GPS_DEVICES : owns
    COMPANIES ||--o{ GPS_LOCATIONS : owns
    COMPANIES ||--o{ GEOFENCES : owns
    COMPANIES ||--o{ MAINTENANCE_RECORDS : owns
    COMPANIES ||--o{ FUEL_RECORDS : owns
    COMPANIES ||--o{ EXPENSES : owns
    COMPANIES ||--o{ NOTIFICATIONS : owns
    COMPANIES ||--o{ AUDIT_LOGS : owns

    VEHICLES ||--o{ VEHICLE_DOCUMENTS : has
    VEHICLES ||--o{ GPS_DEVICES : tracks
    VEHICLES ||--o{ GPS_LOCATIONS : reports
    VEHICLES ||--o{ MAINTENANCE_RECORDS : services
    VEHICLES ||--o{ FUEL_RECORDS : consumes
    VEHICLES ||--o{ EXPENSES : costs

    DRIVERS ||--o{ DRIVER_DOCUMENTS : has
    DRIVERS ||--o{ TRIPS : drives

    CUSTOMERS ||--o{ SHIPMENTS : orders
    CUSTOMERS |o--o| USERS : portal_account

    SHIPMENTS ||--o{ SHIPMENT_STATUS_HISTORY : logs
    SHIPMENTS ||--o{ TRIP_SHIPMENTS : loaded_on
    SHIPMENTS ||--o{ DELIVERY_PROOFS : proves

    TRIPS ||--o{ TRIP_SHIPMENTS : carries
    TRIPS ||--o{ TRIP_STOPS : visits
    TRIPS ||--o{ FUEL_RECORDS : refuels
    TRIPS ||--o{ EXPENSES : costs

    GPS_DEVICES ||--o{ GPS_LOCATIONS : emits
    GEOFENCES ||--o{ GEOFENCE_EVENTS : triggers
    GPS_LOCATIONS ||--o{ GEOFENCE_EVENTS : at

    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ NOTIFICATION_PREFERENCES : configures
```

## Tables

### Platform & identity

| Table | Purpose | Key constraints |
| --- | --- | --- |
| `companies` | Tenants | unique `slug` |
| `users` | Global accounts (a user can join several companies) | unique `email` |
| `company_memberships` | User ↔ company with status/owner flag | unique (`company_id`,`user_id`) |
| `roles` | System roles (`company_id IS NULL`) and tenant custom roles | unique (`company_id`,`code`) |
| `permissions` | Permission catalog | unique `code` |
| `role_permissions` | Role ↔ permission | composite PK |
| `membership_roles` | Membership ↔ role | composite PK |
| `refresh_tokens` | Hashed rotating refresh tokens | unique `token_hash` |
| `auth_tokens` | Hashed one-time activation/reset tokens | unique `token_hash` |

### Fleet

| Table | Purpose | Notes |
| --- | --- | --- |
| `vehicles` | Fleet assets | unique (`company_id`,`registration_number`), `archived_at` soft delete, check capacity ≥ 0 |
| `vehicle_documents` | Uploaded compliance files | FK cascade with vehicle |
| `drivers` | Driver profiles, optional `user_id` | unique (`company_id`,`license_number`), soft delete |
| `driver_documents` | Licenses/medical files | |
| `maintenance_vendors` | Workshops | |
| `maintenance_records` | Services with costs and next-service reminders | indexed (`company_id`,`vehicle_id`,`service_date`) |
| `fuel_records` | Purchases and odometer | indexed (`company_id`,`vehicle_id`,`filled_at`) |
| `expenses` | Categories, approval state, receipt | indexed (`company_id`,`category`,`incurred_on`) |

### Logistics

| Table | Purpose | Notes |
| --- | --- | --- |
| `customers` | Shippers, optional portal user | unique (`company_id`,`code`) |
| `shipments` | Orders and lifecycle status | unique (`company_id`,`shipment_number`), check weight ≥ 0 |
| `shipment_status_history` | Transition log | indexed by shipment + created |
| `trips` | Dispatched journeys | unique (`company_id`,`trip_number`), indexes for vehicle/driver conflict queries |
| `trip_shipments` | Trip ↔ shipment | unique pair, `stop_order` |
| `trip_stops` | Multi-stop plan | unique (`trip_id`,`sequence`) |
| `delivery_proofs` | POD with photo/signature/coords | |

### Tracking & platform events

| Table | Purpose | Notes |
| --- | --- | --- |
| `gps_devices` | Telematics devices per vehicle | unique `serial_number`, secret stored as SHA-256 hash |
| `gps_locations` | Position history | `geography(POINT,4326)` + GiST index, unique `idempotency_key`, composite history index |
| `geofences` | Circle/polygon fences | |
| `geofence_events` | Enter/exit events | |
| `notifications` | In-app notifications | indexed by user/read/created |
| `notification_preferences` | Per-event/channel toggles | unique tuple |
| `audit_logs` | Security-relevant action trail | indexed (`company_id`,`created_at`) |

## Tenant isolation

Every tenant table has `company_id` with a cascading FK. Application repositories always filter by the authenticated company. RLS policies (migration `0003`) add:

```sql
ALTER TABLE vehicles ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON vehicles
  USING (company_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid)
  WITH CHECK (company_id = NULLIF(current_setting('app.current_tenant', true), '')::uuid);
```

The API sets `app.current_tenant` per transaction from the validated membership. Child tables without `company_id` (`trip_shipments`, `trip_stops`, `shipment_status_history`) are reached only through their tenant-scoped parents.

## Indexing strategy

- Tenant-first composite indexes on all list/filter paths.
- Partial/soft-delete aware queries (`archived_at IS NULL`).
- PostGIS GiST index on `gps_locations.location`.
- Unique business keys are tenant-composite (e.g. registration number per company).
- GPS history uses `DISTINCT ON (vehicle_id)` backed by `(company_id, vehicle_id, recorded_at)`.

## Data lifecycle

- Soft delete: vehicles, drivers, customers (`archived_at`).
- GPS history: retention job deletes rows older than `GPS_RETENTION_DAYS` (default 180).
- Audit logs and shipment history are append-only.
- Refresh/auth tokens expire and are revoked on rotation.
