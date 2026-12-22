from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import (
    create_customer,
    create_driver,
    create_shipment,
    create_trip,
    create_vehicle,
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _create_device(client, admin, vehicle_id):
    response = client.post(
        "/api/v1/tracking/devices",
        headers=admin["headers"],
        json={"vehicle_id": vehicle_id, "label": "Test tracker", "provider": "fleetflow_http"},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_device_creation_and_secret_not_listed(client, admin):
    vehicle = create_vehicle(client, admin)
    device = _create_device(client, admin, vehicle["id"])
    assert device["device_secret"]
    assert device["serial_number"].startswith("FF-")
    listing = client.get("/api/v1/tracking/devices", headers=admin["headers"]).json()
    assert listing["total"] == 1
    assert "device_secret" not in listing["items"][0]
    rotated = client.post(f"/api/v1/tracking/devices/{device['id']}/rotate-secret", headers=admin["headers"])
    assert rotated.status_code == 200
    assert rotated.json()["device_secret"] != device["device_secret"]


def test_device_ingest_authentication_and_idempotency(client, admin):
    vehicle = create_vehicle(client, admin)
    device = _create_device(client, admin, vehicle["id"])
    headers = {"X-Device-Serial": device["serial_number"], "X-Device-Secret": device["device_secret"]}
    payload = {"latitude": 12.9716, "longitude": 77.5946, "recorded_at": _now(), "speed_kmh": 42, "idempotency_key": "abc-123"}

    wrong = client.post("/api/v1/tracking/ingest", headers={"X-Device-Serial": device["serial_number"], "X-Device-Secret": "nope"}, json=payload)
    assert wrong.status_code == 401

    first = client.post("/api/v1/tracking/ingest", headers=headers, json=payload)
    assert first.status_code == 201, first.text
    second = client.post("/api/v1/tracking/ingest", headers=headers, json=payload)
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]
    assert first.json()["source"] == "device"

    history = client.get(f"/api/v1/tracking/history/{vehicle['id']}", headers=admin["headers"]).json()
    assert len(history) == 1
    live = client.get("/api/v1/tracking/live", headers=admin["headers"]).json()
    row = next(r for r in live if r["vehicle_id"] == vehicle["id"])
    assert row["source"] == "device"
    assert row["online"] is True


def test_ingest_validation(client, admin):
    vehicle = create_vehicle(client, admin)
    device = _create_device(client, admin, vehicle["id"])
    headers = {"X-Device-Serial": device["serial_number"], "X-Device-Secret": device["device_secret"]}
    assert client.post("/api/v1/tracking/ingest", headers=headers, json={"latitude": 200, "longitude": 0, "recorded_at": _now()}).status_code == 422
    future = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
    assert client.post("/api/v1/tracking/ingest", headers=headers, json={"latitude": 10, "longitude": 10, "recorded_at": future}).status_code == 422
    naive = "2026-01-01T10:00:00"
    assert client.post("/api/v1/tracking/ingest", headers=headers, json={"latitude": 10, "longitude": 10, "recorded_at": naive}).status_code == 422


def test_geofence_enter_and_exit_events(client, admin):
    vehicle = create_vehicle(client, admin)
    device = _create_device(client, admin, vehicle["id"])
    headers = {"X-Device-Serial": device["serial_number"], "X-Device-Secret": device["device_secret"]}
    fence = client.post(
        "/api/v1/geofences", headers=admin["headers"],
        json={"name": "Depot", "shape": "circle", "center_latitude": 12.9716, "center_longitude": 77.5946, "radius_m": 1000},
    )
    assert fence.status_code == 201, fence.text
    inside = {"latitude": 12.9717, "longitude": 77.5947, "recorded_at": _now()}
    outside = {"latitude": 12.85, "longitude": 77.4, "recorded_at": _now()}
    assert client.post("/api/v1/tracking/ingest", headers=headers, json=inside).status_code == 201
    assert client.post("/api/v1/tracking/ingest", headers=headers, json=outside).status_code == 201
    events = client.get("/api/v1/geofences/events", headers=admin["headers"]).json()
    kinds = sorted(e["event_type"] for e in events["items"])
    assert kinds == ["enter", "exit"]
    # Notifications were generated for tracking readers.
    notifications = client.get("/api/v1/notifications", headers=admin["headers"]).json()
    assert any(n["type"] in {"geofence_enter", "geofence_exit"} for n in notifications["items"])


def test_simulator_produces_clearly_labeled_data(client, admin):
    vehicle = create_vehicle(client, admin)
    started = client.post(
        "/api/v1/tracking/simulator/start", headers=admin["headers"],
        json={"vehicle_id": vehicle["id"], "route": [[12.9716, 77.5946], [12.9720, 77.5950]], "duration_seconds": 10},
    )
    assert started.status_code == 200, started.text
    assert started.json()["running"] is True
    time.sleep(0.8)
    history = client.get(f"/api/v1/tracking/history/{vehicle['id']}", headers=admin["headers"]).json()
    assert history, "simulator should have written at least one point"
    assert all(point["source"] == "simulator" for point in history)
    stopped = client.post("/api/v1/tracking/simulator/stop", headers=admin["headers"])
    assert stopped.status_code == 200
    assert stopped.json()["running"] is False


def test_driver_location_requires_consent_and_trip(client, admin, driver_user):
    driver = create_driver(client, admin, user_id=driver_user["user_id"])
    vehicle = create_vehicle(client, admin)
    customer = create_customer(client, admin)
    shipment = create_shipment(client, admin, customer["id"])
    trip = create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[shipment["id"]])
    client.post(f"/api/v1/trips/{trip['id']}/start", headers=driver_user["headers"])

    payload = {"latitude": 12.97, "longitude": 77.59, "recorded_at": _now(), "consent": False}
    assert client.post("/api/v1/tracking/driver-location", headers=driver_user["headers"], json=payload).status_code == 422
    payload["consent"] = True
    response = client.post("/api/v1/tracking/driver-location", headers=driver_user["headers"], json=payload)
    assert response.status_code == 201, response.text
    assert response.json()["source"] == "mobile"


def test_websocket_auth_and_snapshot(client, admin):
    with client.websocket_connect(f"/api/v1/tracking/ws?token={admin['access_token']}") as ws:
        message = ws.receive_json()
        assert message["event"] == "snapshot"
        assert isinstance(message["vehicles"], list)
        ws.send_json({"action": "ping"})
        assert ws.receive_json()["event"] == "pong"
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/tracking/ws?token=invalid") as ws:
            ws.receive_json()
