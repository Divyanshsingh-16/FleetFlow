from __future__ import annotations

import base64

from tests.conftest import (
    create_customer,
    create_driver,
    create_shipment,
    create_trip,
    create_vehicle,
)


def _setup(client, admin, driver_user):
    driver = create_driver(client, admin, user_id=driver_user["user_id"], full_name="Drew Driver")
    vehicle = create_vehicle(client, admin, capacity=5000)
    customer = create_customer(client, admin)
    s1 = create_shipment(client, admin, customer["id"], cargo_weight=1000)
    s2 = create_shipment(client, admin, customer["id"], cargo_weight=1200)
    return driver, vehicle, customer, s1, s2


def test_trip_creation_assigns_resources_and_shipments(client, admin, driver_user):
    driver, vehicle, _, s1, s2 = _setup(client, admin, driver_user)
    trip = create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[s1["id"], s2["id"]])
    assert trip["status"] == "scheduled"
    assert trip["vehicle_registration"] == vehicle["registration_number"]
    assert trip["driver_name"] == "Drew Driver"
    assert set(trip["shipment_ids"]) == {s1["id"], s2["id"]}
    assert client.get(f"/api/v1/shipments/{s1['id']}", headers=admin["headers"]).json()["status"] == "assigned"
    assert client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=admin["headers"]).json()["status"] == "assigned"


def test_vehicle_and_driver_assignment_conflicts(client, admin, driver_user):
    driver, vehicle, customer, s1, _ = _setup(client, admin, driver_user)
    create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[s1["id"]])
    s3 = create_shipment(client, admin, customer["id"])
    vehicle2 = create_vehicle(client, admin)
    conflict = client.post(
        "/api/v1/trips", headers=admin["headers"],
        json={"start_location": "Origin", "destination": "Destination", "shipment_ids": [s3["id"]], "vehicle_id": vehicle["id"], "driver_id": driver["id"]},
    )
    assert conflict.status_code == 409
    # Same vehicle, different driver
    driver2 = create_driver(client, admin, full_name="Second Driver")
    conflict2 = client.post(
        "/api/v1/trips", headers=admin["headers"],
        json={"start_location": "Origin", "destination": "Destination", "vehicle_id": vehicle["id"], "driver_id": driver2["id"]},
    )
    assert conflict2.status_code == 409
    # Same driver, different vehicle
    conflict3 = client.post(
        "/api/v1/trips", headers=admin["headers"],
        json={"start_location": "Origin", "destination": "Destination", "vehicle_id": vehicle2["id"], "driver_id": driver["id"]},
    )
    assert conflict3.status_code == 409


def test_trip_capacity_check(client, admin, driver_user):
    driver, vehicle, customer, _, _ = _setup(client, admin, driver_user)
    heavy = create_shipment(client, admin, customer["id"], cargo_weight=9000)
    response = client.post(
        "/api/v1/trips", headers=admin["headers"],
        json={"start_location": "Origin", "destination": "Destination", "shipment_ids": [heavy["id"]], "vehicle_id": vehicle["id"], "driver_id": driver["id"]},
    )
    assert response.status_code == 409
    assert "capacity" in response.json()["error"]["message"].lower()


def test_full_delivery_workflow(client, admin, driver_user):
    driver, vehicle, customer, s1, _ = _setup(client, admin, driver_user)
    trip = create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[s1["id"]])

    started = client.post(f"/api/v1/trips/{trip['id']}/start", headers=driver_user["headers"])
    assert started.status_code == 200, started.text
    assert started.json()["status"] == "in_progress"
    assert client.get(f"/api/v1/shipments/{s1['id']}", headers=admin["headers"]).json()["status"] == "picked_up"

    base = f"/api/v1/trips/{trip['id']}/shipments/{s1['id']}/status"
    assert client.post(base, headers=driver_user["headers"], json={"status": "in_transit"}).status_code == 200
    assert client.post(base, headers=driver_user["headers"], json={"status": "out_for_delivery"}).status_code == 200
    # Delivered is only allowed through a delivery proof.
    assert client.post(base, headers=driver_user["headers"], json={"status": "delivered"}).status_code == 422

    early_complete = client.post(f"/api/v1/trips/{trip['id']}/complete", headers=driver_user["headers"])
    assert early_complete.status_code == 409

    signature = "data:image/png;base64," + base64.b64encode(b"fake-png-signature").decode()
    proof = client.post(
        f"/api/v1/shipments/{s1['id']}/delivery-proof",
        headers=driver_user["headers"],
        data={"receiver_name": "Jane Receiver", "receiver_phone": "+1-555", "signature_data_url": signature},
    )
    assert proof.status_code == 201, proof.text
    assert client.get(f"/api/v1/shipments/{s1['id']}", headers=admin["headers"]).json()["status"] == "delivered"

    completed = client.post(f"/api/v1/trips/{trip['id']}/complete", headers=driver_user["headers"], json={"actual_distance_km": 33.2})
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "completed"
    assert client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=admin["headers"]).json()["status"] == "available"
    assert client.get(f"/api/v1/drivers/{driver['id']}", headers=admin["headers"]).json()["status"] == "available"


def test_driver_cannot_operate_another_trip(client, admin, driver_user):
    from tests.conftest import invite_user

    other_user = invite_user(client, admin, role_codes=["driver"], email="other-driver@acme-fleet.io", full_name="Other Driver")
    driver, vehicle, _, s1, _ = _setup(client, admin, driver_user)
    trip = create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[s1["id"]])
    response = client.post(f"/api/v1/trips/{trip['id']}/start", headers=other_user["headers"])
    assert response.status_code == 403


def test_dispatch_board(client, admin, driver_user):
    driver, vehicle, _, s1, s2 = _setup(client, admin, driver_user)
    create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[s1["id"]])
    board = client.get("/api/v1/dispatch/board", headers=admin["headers"])
    assert board.status_code == 200, board.text
    data = board.json()
    assert len(data["columns"]["scheduled"]) == 1
    assert any(row["id"] == s2["id"] for row in data["unassigned_shipments"])
    assert data["available_drivers"] == []  # the only driver is assigned
