from __future__ import annotations

from datetime import date, timedelta

from tests.conftest import create_driver, create_vehicle


def test_vehicle_crud_and_search(client, admin):
    vehicle = create_vehicle(client, admin, name="Alpha Truck")
    create_vehicle(client, admin, name="Beta Van", vehicle_type="van")
    listing = client.get("/api/v1/vehicles", headers=admin["headers"], params={"search": "Alpha"}).json()
    assert listing["total"] == 1
    assert listing["items"][0]["id"] == vehicle["id"]
    filtered = client.get("/api/v1/vehicles", headers=admin["headers"], params={"vehicle_type": "van"}).json()
    assert filtered["total"] == 1

    updated = client.patch(f"/api/v1/vehicles/{vehicle['id']}", headers=admin["headers"], json={"name": "Alpha Truck II", "current_odometer": 12000})
    assert updated.status_code == 200
    assert updated.json()["name"] == "Alpha Truck II"

    duplicate = client.post("/api/v1/vehicles", headers=admin["headers"], json={"registration_number": vehicle["registration_number"], "name": "Dup", "vehicle_type": "truck"})
    assert duplicate.status_code == 409

    archived = client.post(f"/api/v1/vehicles/{vehicle['id']}/archive", headers=admin["headers"])
    assert archived.status_code == 200
    assert archived.json()["status"] == "inactive"
    assert client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=admin["headers"]).status_code == 404
    edit = client.patch(f"/api/v1/vehicles/{vehicle['id']}", headers=admin["headers"], json={"name": "Nope"})
    assert edit.status_code == 409


def test_vehicle_document_upload_download_delete(client, admin):
    vehicle = create_vehicle(client, admin)
    upload = client.post(
        f"/api/v1/vehicles/{vehicle['id']}/documents",
        headers=admin["headers"],
        data={"document_type": "insurance", "expires_at": "2030-01-01"},
        files={"file": ("insurance.png", b"\x89PNG\r\n\x1a\nfakeimage", "image/png")},
    )
    assert upload.status_code == 201, upload.text
    document = upload.json()
    docs = client.get(f"/api/v1/vehicles/{vehicle['id']}/documents", headers=admin["headers"]).json()
    assert len(docs) == 1
    download = client.get(f"/api/v1/vehicles/documents/{document['id']}/download", headers=admin["headers"])
    assert download.status_code == 200
    assert download.content.startswith(b"\x89PNG")
    assert client.delete(f"/api/v1/vehicles/documents/{document['id']}", headers=admin["headers"]).status_code == 204
    assert client.get(f"/api/v1/vehicles/documents/{document['id']}/download", headers=admin["headers"]).status_code == 404


def test_vehicle_document_rejects_unsupported_type(client, admin):
    vehicle = create_vehicle(client, admin)
    response = client.post(
        f"/api/v1/vehicles/{vehicle['id']}/documents",
        headers=admin["headers"],
        data={"document_type": "insurance"},
        files={"file": ("malware.exe", b"MZ...", "application/x-msdownload")},
    )
    assert response.status_code == 422


def test_expiring_document_alerts(client, admin):
    soon = (date.today() + timedelta(days=5)).isoformat()
    create_vehicle(client, admin, insurance_expiry=soon)
    rows = client.get("/api/v1/vehicles/expiring-documents", headers=admin["headers"]).json()
    assert any(row["document"] == "insurance" for row in rows)


def test_vehicle_history(client, admin):
    vehicle = create_vehicle(client, admin)
    history = client.get(f"/api/v1/vehicles/{vehicle['id']}/history", headers=admin["headers"])
    assert history.status_code == 200
    body = history.json()
    assert body["vehicle"]["id"] == vehicle["id"]
    assert body["trips"] == []
    assert body["maintenance"] == []


def test_driver_crud_and_documents(client, admin):
    driver = create_driver(client, admin, full_name="Sam Driver")
    listing = client.get("/api/v1/drivers", headers=admin["headers"], params={"search": "Sam"}).json()
    assert listing["total"] == 1
    updated = client.patch(f"/api/v1/drivers/{driver['id']}", headers=admin["headers"], json={"status": "off_duty"})
    assert updated.json()["status"] == "off_duty"

    duplicate = client.post(
        "/api/v1/drivers", headers=admin["headers"],
        json={"full_name": "Dup", "phone": "+123", "license_number": driver["license_number"]},
    )
    assert duplicate.status_code == 409

    upload = client.post(
        f"/api/v1/drivers/{driver['id']}/documents",
        headers=admin["headers"],
        data={"document_type": "license"},
        files={"file": ("license.pdf", b"%PDF-1.4 fake", "application/pdf")},
    )
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["id"]
    assert client.get(f"/api/v1/drivers/documents/{doc_id}/download", headers=admin["headers"]).status_code == 200

    history = client.get(f"/api/v1/drivers/{driver['id']}/history", headers=admin["headers"]).json()
    assert history["driver"]["id"] == driver["id"]
    assert len(history["documents"]) == 1

    archived = client.post(f"/api/v1/drivers/{driver['id']}/archive", headers=admin["headers"])
    assert archived.json()["status"] == "inactive"
