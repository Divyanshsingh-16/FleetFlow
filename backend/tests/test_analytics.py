from __future__ import annotations

import base64

from tests.conftest import (
    create_customer,
    create_driver,
    create_shipment,
    create_trip,
    create_vehicle,
)


def _deliver_one(client, admin, driver_user):
    driver = create_driver(client, admin, user_id=driver_user["user_id"])
    vehicle = create_vehicle(client, admin)
    customer = create_customer(client, admin)
    shipment = create_shipment(client, admin, customer["id"])
    trip = create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[shipment["id"]])
    assert client.post(f"/api/v1/trips/{trip['id']}/start", headers=driver_user["headers"]).status_code == 200
    base = f"/api/v1/trips/{trip['id']}/shipments/{shipment['id']}/status"
    for status in ("in_transit", "out_for_delivery"):
        assert client.post(base, headers=driver_user["headers"], json={"status": status}).status_code == 200
    signature = "data:image/png;base64," + base64.b64encode(b"signature").decode()
    proof = client.post(
        f"/api/v1/shipments/{shipment['id']}/delivery-proof", headers=driver_user["headers"],
        data={"receiver_name": "Receiver", "signature_data_url": signature},
    )
    assert proof.status_code == 201, proof.text
    assert client.post(f"/api/v1/trips/{trip['id']}/complete", headers=driver_user["headers"]).status_code == 200
    return {"driver": driver, "vehicle": vehicle, "customer": customer, "shipment": shipment, "trip": trip, "proof": proof.json()}


def test_dashboard_reflects_real_records(client, admin, driver_user):
    data = _deliver_one(client, admin, driver_user)
    dashboard = client.get("/api/v1/analytics/dashboard", headers=admin["headers"])
    assert dashboard.status_code == 200, dashboard.text
    body = dashboard.json()
    assert body["kpis"]["total_vehicles"] == 1
    assert body["kpis"]["total_drivers"] == 1
    assert body["kpis"]["completed_deliveries"] == 1
    assert body["delivery_success_rate"] == 100.0
    assert body["shipment_trend"]
    assert body["driver_performance"][0]["deliveries_completed"] == 1
    assert body["recent_shipments"][0]["shipment_number"] == data["shipment"]["shipment_number"]


def test_reports_json_and_exports(client, admin, driver_user):
    data = _deliver_one(client, admin, driver_user)
    fleet = client.get("/api/v1/analytics/fleet", headers=admin["headers"]).json()
    assert fleet["rows"][0]["registration_number"] == data["vehicle"]["registration_number"]
    deliveries = client.get("/api/v1/analytics/deliveries", headers=admin["headers"]).json()
    assert deliveries["summary"]["delivered"] == 1
    expenses = client.get("/api/v1/analytics/expenses", headers=admin["headers"]).json()
    assert "cost_per_km" in expenses["summary"]

    csv_export = client.get("/api/v1/reports/fleet", headers=admin["headers"], params={"format": "csv"})
    assert csv_export.status_code == 200
    assert csv_export.headers["content-type"].startswith("text/csv")
    assert data["vehicle"]["registration_number"] in csv_export.text

    xlsx = client.get("/api/v1/reports/deliveries", headers=admin["headers"], params={"format": "xlsx"})
    assert xlsx.status_code == 200
    assert xlsx.content[:2] == b"PK"

    pdf = client.get("/api/v1/reports/expenses", headers=admin["headers"], params={"format": "pdf"})
    assert pdf.status_code == 200
    assert pdf.content[:4] == b"%PDF"

    unknown = client.get("/api/v1/reports/nope", headers=admin["headers"])
    assert unknown.status_code == 404


def test_customer_can_download_own_delivery_proof(client, admin, customer_user, driver_user):
    customer = create_customer(client, admin, user_id=customer_user["user_id"], name="Own Customer")
    driver = create_driver(client, admin, user_id=driver_user["user_id"])
    vehicle = create_vehicle(client, admin)
    shipment = create_shipment(client, admin, customer["id"])
    trip = create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[shipment["id"]])
    client.post(f"/api/v1/trips/{trip['id']}/start", headers=driver_user["headers"])
    base = f"/api/v1/trips/{trip['id']}/shipments/{shipment['id']}/status"
    for status in ("in_transit", "out_for_delivery"):
        client.post(base, headers=driver_user["headers"], json={"status": status})
    signature = "data:image/png;base64," + base64.b64encode(b"signature").decode()
    proof = client.post(
        f"/api/v1/shipments/{shipment['id']}/delivery-proof", headers=driver_user["headers"],
        data={"receiver_name": "Receiver", "signature_data_url": signature},
    ).json()
    own = client.get(f"/api/v1/shipments/{shipment['id']}/delivery-proof", headers=customer_user["headers"])
    assert own.status_code == 200, own.text
    signature_download = client.get(f"/api/v1/delivery-proofs/{proof['id']}/signature", headers=customer_user["headers"])
    assert signature_download.status_code == 200
    # Another customer cannot read it.
    from tests.conftest import invite_user

    stranger = invite_user(client, admin, role_codes=["customer"], email="stranger-customer@acme-fleet.io")
    assert client.get(f"/api/v1/delivery-proofs/{proof['id']}/signature", headers=stranger["headers"]).status_code == 403


def test_notifications_are_generated_read_and_mutable(client, admin, driver_user):
    driver = create_driver(client, admin, user_id=driver_user["user_id"])
    vehicle = create_vehicle(client, admin)
    customer = create_customer(client, admin)
    shipment = create_shipment(client, admin, customer["id"])
    trip = create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[shipment["id"]])

    listing = client.get("/api/v1/notifications", headers=driver_user["headers"]).json()
    assert listing["total"] >= 1
    note = listing["items"][0]
    assert note["type"] == "trip_assigned"
    assert client.get("/api/v1/notifications/unread-count", headers=driver_user["headers"]).json()["count"] >= 1
    marked = client.post("/api/v1/notifications/read", headers=driver_user["headers"], json={"ids": [note["id"]]})
    assert marked.json()["updated"] == 1
    assert client.get("/api/v1/notifications/unread-count", headers=driver_user["headers"]).json()["count"] == 0

    # Disable in-app trip_assigned notifications for the driver.
    pref = client.put("/api/v1/notifications/preferences", headers=driver_user["headers"], json={"event_type": "trip_assigned", "channel": "in_app", "enabled": False})
    assert pref.status_code == 200
    assert client.post(f"/api/v1/trips/{trip['id']}/cancel", headers=admin["headers"]).status_code == 200
    vehicle2 = create_vehicle(client, admin)
    shipment2 = create_shipment(client, admin, customer["id"])
    create_trip(client, admin, vehicle_id=vehicle2["id"], driver_id=driver["id"], shipment_ids=[shipment2["id"]])
    listing2 = client.get("/api/v1/notifications", headers=driver_user["headers"]).json()
    assert all(n["id"] != note["id"] or n["read_at"] for n in listing2["items"])
    assert listing2["total"] == listing["total"]  # no new trip_assigned notification
