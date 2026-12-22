# GPS & Telematics Integration

## What is real vs simulated

| Source | Stored as | Origin |
| --- | --- | --- |
| Hardware GPS / telematics | `source = device` | Authenticated device HTTP ingestion |
| Driver mobile browser | `source = mobile` | Browser geolocation with explicit consent |
| Development simulator | `source = simulator` | Synthetic interpolation along a route |

The UI labels sources (green = GPS device, blue = driver mobile, amber = SIMULATED). Simulated points are never presented as real device data. Real tracking requires physical hardware or the driver's consenting mobile app/browser.

## Architecture

```mermaid
flowchart LR
    subgraph Ingest
        H[HTTP device protocol]
        W[Provider webhook]
        M[Driver mobile]
        S[Dev simulator]
    end
    A[authenticate_device<br/>serial + secret]
    P[GpsProvider.parse<br/>NormalizedLocation]
    V[store_location<br/>validate + idempotency]
    X[Alert evaluation<br/>geofence · overspeed · route deviation]
    DB[(gps_locations PostGIS)]
    R[Redis pub/sub]
    WS[WebSocket clients]
    H --> A --> P --> V
    W --> A
    M --> V
    S --> V
    V --> DB
    V --> X
    V --> R --> WS
```

`NormalizedLocation` (lat, lng, recorded_at, speed, heading, accuracy, ignition, raw) is the provider-independent contract.

## Device registration

1. Admin (with `tracking:manage`) registers a device for a vehicle in **Live Tracking → GPS devices**.
2. The API returns `serial_number` and a one-time `device_secret` (only the SHA-256 hash is stored).
3. Configure the device with both values; rotate the secret if it is lost.

## Ingestion protocol (HTTP devices)

```
POST /api/v1/tracking/ingest
X-Device-Serial: FF-XXXXXXXXXX
X-Device-Secret: <secret>
Content-Type: application/json

{
  "latitude": 12.9716,
  "longitude": 77.5946,
  "recorded_at": "2026-01-01T10:00:00Z",
  "speed_kmh": 48.2,
  "heading": 270,
  "accuracy_m": 5,
  "ignition": true,
  "idempotency_key": "device-message-id"
}
```

Validation: latitude/longitude bounds, timezone-aware timestamp, not more than 5 minutes in the future, not older than 30 days, rate limit per device. Duplicate idempotency keys return the existing point (safe retries). The tenant comes from the device record, never from the payload.

## Location storage

- `latitude`/`longitude` doubles for portable reads and `geography(POINT,4326)` for geospatial queries, with a GiST index.
- Composite index `(company_id, vehicle_id, recorded_at)` supports history and latest-position queries (`DISTINCT ON`).
- Retention job removes points older than `GPS_RETENTION_DAYS` (default 180).

## Alerts

| Alert | Mechanism |
| --- | --- |
| Geofence enter/exit | Circle (haversine) or polygon (ray casting); last event tracked per vehicle+fence |
| Overspeed | Configurable `company.settings.overspeed_kmh` (default 100), throttled per vehicle |
| Route deviation | Distance from the active trip's planned stop segments > 10 km, throttled 30 min |
| Device offline | Celery task marks devices offline after `GPS_OFFLINE_THRESHOLD_SECONDS` |
| Unexpected stop | Available through position/speed history; planned as a rule in the alerting backlog |

Alerts create in-app notifications for users with `tracking:read` and are pushed over WebSockets when possible.

## Adding a new provider

1. Implement `GpsProvider` in `backend/app/gps/`:
   ```python
   class AcmeProvider(GpsProvider):
       name = "acme"
       def verify_request(self, headers, body): ...
       def parse(self, payload) -> list[NormalizedLocation]: ...
   ```
2. Register it in `app/gps/registry.py`.
3. Configure credentials via environment variables and a device `provider` value.
4. Webhooks arrive at `POST /api/v1/tracking/webhook/{provider}`; providers without credentials stay unconfigured (the route returns a clear error instead of pretending to work).

## Live map

- WebSocket `/api/v1/tracking/ws?token=...` sends a snapshot then `location` events.
- Online/offline is derived from `received_at` vs the heartbeat threshold.
- History is queryable by vehicle and datetime range and drawn as a route polyline.

## Map provider abstraction

`MAP_PROVIDER=leaflet` (default, OpenStreetMap, no API key) is implemented. Google Maps and Mapbox are represented by `ExternalMapProvider`, which reads `MAPS_API_KEY` and clearly reports when the adapter is not configured. Adding a provider means implementing `MapProvider.create()` in `frontend/src/app/core/map-provider.ts`.

## Simulator (development only)

Admins can start it from **Live Tracking**: it interpolates points between route coordinates and writes through the same ingestion path every 250 ms–14 s (route length dependent), labeled `simulator`. It is an in-process thread intended for development; production should restrict `tracking:manage` and can disable the endpoint with a feature flag.
