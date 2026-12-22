from __future__ import annotations

import uuid

from tests.conftest import create_customer, create_shipment


def test_shipment_lifecycle_and_validation(client, admin):
    customer = create_customer(client, admin)
    shipment = create_shipment(client, admin, customer["id"], status="draft")
    base = f"/api/v1/shipments/{shipment['id']}"

    # Invalid jump from draft to in_transit.
    bad = client.post(f"{base}/status", headers=admin["headers"], json={"status": "in_transit"})
    assert bad.status_code == 409
    assert bad.json()["error"]["code"] == "invalid_transition"

    confirmed = client.post(f"{base}/status", headers=admin["headers"], json={"status": "confirmed"})
    assert confirmed.status_code == 200
    # Assigned requires a trip.
    assigned = client.post(f"{base}/status", headers=admin["headers"], json={"status": "assigned"})
    assert assigned.status_code == 409

    timeline = client.get(f"{base}/timeline", headers=admin["headers"]).json()
    statuses = [row["to_status"] for row in timeline["history"]]
    assert statuses == ["draft", "confirmed"]


def test_shipment_update_locked_after_pickup(client, admin):
    customer = create_customer(client, admin)
    shipment = create_shipment(client, admin, customer["id"], status="confirmed")
    response = client.patch(f"/api/v1/shipments/{shipment['id']}", headers=admin["headers"], json={"priority": "high"})
    assert response.status_code == 200
    # Force a later status directly in the database for this check.
    from app.core.database import SessionLocal
    from app.models.logistics import Shipment

    with SessionLocal() as db:
        row = db.get(Shipment, uuid.UUID(shipment["id"]))
        row.status = "in_transit"
        db.commit()
    locked = client.patch(f"/api/v1/shipments/{shipment['id']}", headers=admin["headers"], json={"priority": "low"})
    assert locked.status_code == 409


def test_cancel_shipment(client, admin):
    customer = create_customer(client, admin)
    shipment = create_shipment(client, admin, customer["id"])
    response = client.post(f"/api/v1/shipments/{shipment['id']}/cancel", headers=admin["headers"], json={"status": "cancelled", "note": "Customer asked"})
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    again = client.post(f"/api/v1/shipments/{shipment['id']}/cancel", headers=admin["headers"])
    assert again.status_code == 409


def test_shipment_filters(client, admin):
    customer = create_customer(client, admin)
    create_shipment(client, admin, customer["id"], priority="high")
    create_shipment(client, admin, customer["id"], priority="low")
    high = client.get("/api/v1/shipments", headers=admin["headers"], params={"priority": "high"}).json()
    assert high["total"] == 1
    assert high["items"][0]["priority"] == "high"
    by_customer = client.get("/api/v1/shipments", headers=admin["headers"], params={"customer_id": customer["id"]}).json()
    assert by_customer["total"] == 2
