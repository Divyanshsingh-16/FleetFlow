from __future__ import annotations

from datetime import UTC, datetime

from tests.conftest import create_vehicle


def test_maintenance_updates_vehicle_status_and_odometer(client, admin):
    vehicle = create_vehicle(client, admin, current_odometer=1000)
    created = client.post(
        "/api/v1/maintenance", headers=admin["headers"],
        json={
            "vehicle_id": vehicle["id"], "service_type": "Oil change", "service_date": "2026-01-10",
            "odometer": 1500, "parts_cost": 120, "labor_cost": 80, "status": "in_progress",
            "description": "Engine oil and filter",
        },
    )
    assert created.status_code == 201, created.text
    record = created.json()
    assert float(record["total_cost"]) == 200.0
    assert client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=admin["headers"]).json()["status"] == "under_maintenance"
    assert float(client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=admin["headers"]).json()["current_odometer"]) == 1500.0

    completed = client.patch(f"/api/v1/maintenance/{record['id']}", headers=admin["headers"], json={"status": "completed", "next_service_date": "2026-06-01"})
    assert completed.status_code == 200
    assert client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=admin["headers"]).json()["status"] == "available"
    upcoming = client.get("/api/v1/maintenance/upcoming", headers=admin["headers"]).json()
    assert any(row["id"] == record["id"] for row in upcoming)


def test_maintenance_vendors(client, admin):
    response = client.post("/api/v1/maintenance/vendors", headers=admin["headers"], json={"name": "Speedy Garage", "phone": "+1-555-0101"})
    assert response.status_code == 201
    vendors = client.get("/api/v1/maintenance/vendors", headers=admin["headers"]).json()
    assert vendors[0]["name"] == "Speedy Garage"


def test_fuel_records_and_efficiency(client, admin):
    vehicle = create_vehicle(client, admin)
    first = client.post(
        "/api/v1/fuel", headers=admin["headers"],
        json={"vehicle_id": vehicle["id"], "quantity": 20, "unit_price": 1.5, "odometer": 10000, "filled_at": datetime.now(UTC).isoformat()},
    )
    assert first.status_code == 201, first.text
    assert float(first.json()["total_cost"]) == 30.0
    client.post(
        "/api/v1/fuel", headers=admin["headers"],
        json={"vehicle_id": vehicle["id"], "quantity": 20, "unit_price": 1.6, "odometer": 10500, "filled_at": datetime.now(UTC).isoformat()},
    )
    efficiency = client.get(f"/api/v1/fuel/efficiency/{vehicle['id']}", headers=admin["headers"]).json()
    assert efficiency["distance_km"] == 500.0
    assert efficiency["fuel_liters"] == 40.0
    assert efficiency["km_per_liter"] == 12.5
    totals = client.get("/api/v1/fuel/monthly-totals", headers=admin["headers"]).json()
    assert totals and totals[0]["liters"] == 40.0


def test_expense_approval_workflow(client, admin, dispatcher):
    created = client.post(
        "/api/v1/expenses", headers=admin["headers"],
        json={"category": "tolls", "amount": 42.5, "description": "Highway tolls", "incurred_on": "2026-01-15"},
    )
    assert created.status_code == 201, created.text
    expense = created.json()
    assert expense["status"] == "pending"

    cannot = client.post(f"/api/v1/expenses/{expense['id']}/decision", headers=dispatcher["headers"], json={"decision": "approved"})
    assert cannot.status_code == 403

    approved = client.post(f"/api/v1/expenses/{expense['id']}/decision", headers=admin["headers"], json={"decision": "approved"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert client.patch(f"/api/v1/expenses/{expense['id']}", headers=admin["headers"], json={"amount": 1}).status_code == 422
    assert client.post(f"/api/v1/expenses/{expense['id']}/decision", headers=admin["headers"], json={"decision": "rejected"}).status_code == 422

    totals = client.get("/api/v1/expenses/category-totals", headers=admin["headers"]).json()
    assert any(row["category"] == "tolls" and row["amount"] == 42.5 for row in totals)


def test_expense_receipt_upload(client, admin):
    expense = client.post(
        "/api/v1/expenses", headers=admin["headers"],
        json={"category": "parking", "amount": 10, "incurred_on": "2026-01-20"},
    ).json()
    upload = client.post(
        f"/api/v1/expenses/{expense['id']}/receipt", headers=admin["headers"],
        files={"file": ("receipt.pdf", b"%PDF-1.4 fake receipt", "application/pdf")},
    )
    assert upload.status_code == 200, upload.text
    assert upload.json()["receipt_path"]
