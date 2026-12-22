from tests.conftest import create_customer, create_shipment, create_vehicle, invite_user


def test_dispatcher_cannot_manage_vehicles(client, dispatcher):
    response = client.post(
        "/api/v1/vehicles",
        headers=dispatcher["headers"],
        json={"registration_number": "KA-9999", "name": "Truck", "vehicle_type": "truck"},
    )
    assert response.status_code == 403
    assert client.get("/api/v1/vehicles", headers=dispatcher["headers"]).status_code == 200


def test_driver_cannot_create_trips(client, driver_user):
    response = client.post(
        "/api/v1/trips",
        headers=driver_user["headers"],
        json={"start_location": "A", "destination": "B"},
    )
    assert response.status_code == 403


def test_customer_cannot_create_staff_shipment(client, admin, customer_user):
    customer = create_customer(client, admin, user_id=customer_user["user_id"])
    response = client.post(
        "/api/v1/shipments",
        headers=customer_user["headers"],
        json={"customer_id": customer["id"], "pickup_address": "A street", "delivery_address": "B street"},
    )
    assert response.status_code == 403


def test_customer_portal_request_and_visibility(client, admin, customer_user):
    customer = create_customer(client, admin, user_id=customer_user["user_id"])
    response = client.post(
        "/api/v1/shipments/portal/requests",
        headers=customer_user["headers"],
        json={
            "customer_id": customer["id"],
            "pickup_address": "Warehouse 1",
            "delivery_address": "Shop 2",
            "cargo_description": "Boxes",
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "draft"
    # A different customer cannot submit for this customer.
    other_user = invite_user(client, admin, role_codes=["customer"], email="other-customer@acme-fleet.io")
    denied = client.post(
        "/api/v1/shipments/portal/requests",
        headers=other_user["headers"],
        json={"customer_id": customer["id"], "pickup_address": "X", "delivery_address": "Y"},
    )
    assert denied.status_code == 422


def test_driver_only_sees_own_trips(client, admin, driver_user, db):
    from tests.conftest import create_driver, create_trip, create_customer, create_shipment

    driver = create_driver(client, admin, user_id=driver_user["user_id"], full_name="Drew Driver")
    other_driver = create_driver(client, admin, full_name="Other Driver")
    vehicle = create_vehicle(client, admin)
    other_vehicle = create_vehicle(client, admin)
    customer = create_customer(client, admin)
    shipment = create_shipment(client, admin, customer["id"])
    other_shipment = create_shipment(client, admin, customer["id"])
    own_trip = create_trip(client, admin, vehicle_id=vehicle["id"], driver_id=driver["id"], shipment_ids=[shipment["id"]])
    other_trip = create_trip(client, admin, vehicle_id=other_vehicle["id"], driver_id=other_driver["id"], shipment_ids=[other_shipment["id"]])

    listing = client.get("/api/v1/trips", headers=driver_user["headers"])
    assert listing.status_code == 200
    ids = [row["id"] for row in listing.json()["items"]]
    assert own_trip["id"] in ids
    assert other_trip["id"] not in ids
    assert client.get(f"/api/v1/trips/{other_trip['id']}", headers=driver_user["headers"]).status_code == 403


def test_navigation_permissions_match_roles(client, admin, driver_user):
    me_admin = client.get("/api/v1/auth/me", headers=admin["headers"]).json()
    me_driver = client.get("/api/v1/auth/me", headers=driver_user["headers"]).json()
    assert "users:manage" in me_admin["permissions"]
    assert "users:manage" not in me_driver["permissions"]
    assert "trips:read_own" in me_driver["permissions"]
