from __future__ import annotations

import os

# Must be set before importing the app so settings pick the test database.
os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault("TEST_DATABASE_URL", "postgresql+psycopg://fleetflow:fleetflow_dev@localhost:5432/fleetflow_test")
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["SECRET_KEY"] = "test-secret-key-0123456789-abcdefghijklmnop"
os.environ["UPLOAD_DIR"] = "/tmp/fleetflow-test-uploads"

import subprocess  # noqa: E402
import sys  # noqa: E402
import uuid  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


def _prepare_database() -> None:
    Base.metadata.drop_all(engine)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True, cwd=os.path.dirname(os.path.dirname(__file__)))


def _truncate() -> None:
    # DELETE in reverse dependency order instead of TRUNCATE ... CASCADE, which
    # would also wipe system roles/permissions through their company FK.
    keep = {"roles", "permissions", "role_permissions"}
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name in keep:
                continue
            conn.execute(text(f'DELETE FROM "{table.name}"'))


_prepare_database()


@pytest.fixture(autouse=True)
def clean_db():
    _truncate()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# ---------------------------------------------------------------------------
# factories
# ---------------------------------------------------------------------------
def register_company(client: TestClient, *, company_name="Acme Logistics", email=None, password="Password123") -> dict:
    email = email or f"admin-{uuid.uuid4().hex[:8]}@acme-fleet.io"
    response = client.post(
        "/api/v1/auth/register-company",
        json={
            "company_name": company_name,
            "admin_full_name": "Acme Admin",
            "email": email,
            "password": password,
            "currency": "USD",
            "timezone": "UTC",
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()
    data["email"] = email
    data["password"] = password
    data["company_name"] = company_name
    return data


def auth_headers(token: str, company_id: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if company_id:
        headers["X-Company-Id"] = company_id
    return headers


@pytest.fixture()
def admin(client):
    data = register_company(client)
    return {**data, "headers": auth_headers(data["access_token"], data["company_id"])}


@pytest.fixture()
def second_admin(client):
    data = register_company(client, company_name="Globex Freight", email=f"admin-{uuid.uuid4().hex[:8]}@globex-freight.io")
    return {**data, "headers": auth_headers(data["access_token"], data["company_id"])}


def invite_user(client, admin: dict, *, role_codes: list[str], email: str | None = None, full_name="Team Member") -> dict:
    email = email or f"user-{uuid.uuid4().hex[:8]}@acme-fleet.io"
    response = client.post(
        "/api/v1/users/invite",
        headers=admin["headers"],
        json={"email": email, "full_name": full_name, "role_codes": role_codes},
    )
    assert response.status_code == 201, response.text
    data = response.json()
    activation_token = data.get("activation_token")
    assert activation_token, "dev/test environments return the activation token"
    activate = client.post("/api/v1/auth/activate", json={"token": activation_token, "password": "Password123"})
    assert activate.status_code == 200, activate.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123", "company_id": admin["company_id"]})
    assert login.status_code == 200, login.text
    tokens = login.json()
    return {
        "email": email, "password": "Password123", "user_id": data["id"],
        "access_token": tokens["access_token"], "headers": auth_headers(tokens["access_token"], admin["company_id"]),
    }


@pytest.fixture()
def dispatcher(client, admin):
    return invite_user(client, admin, role_codes=["dispatcher"], full_name="Dana Dispatcher")


@pytest.fixture()
def driver_user(client, admin):
    return invite_user(client, admin, role_codes=["driver"], full_name="Drew Driver")


@pytest.fixture()
def customer_user(client, admin):
    return invite_user(client, admin, role_codes=["customer"], full_name="Casey Customer")


def create_vehicle(client, admin: dict, **overrides) -> dict:
    payload = {
        "registration_number": f"KA-{uuid.uuid4().hex[:6].upper()}",
        "name": "Truck One",
        "vehicle_type": "truck",
        "manufacturer": "Tata",
        "model": "LPT 1613",
        "manufacturing_year": 2022,
        "fuel_type": "diesel",
        "capacity": 5000,
        "capacity_unit": "kg",
        "current_odometer": 10000,
        "status": "available",
    }
    payload.update(overrides)
    response = client.post("/api/v1/vehicles", headers=admin["headers"], json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_driver(client, admin: dict, *, user_id: str | None = None, **overrides) -> dict:
    payload = {
        "full_name": "Drew Driver",
        "phone": "+91-9000000000",
        "license_number": f"DL-{uuid.uuid4().hex[:8].upper()}",
        "license_type": "commercial",
        "license_expiry": "2030-01-01",
        "status": "available",
    }
    if user_id:
        payload["user_id"] = user_id
    payload.update(overrides)
    response = client.post("/api/v1/drivers", headers=admin["headers"], json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_customer(client, admin: dict, *, user_id: str | None = None, **overrides) -> dict:
    payload = {
        "name": "Rocket Supplies",
        "email": f"customer-{uuid.uuid4().hex[:6]}@rocket-supplies.io",
        "phone": "+1-555-0100",
        "address": "12 Warehouse Rd",
        "city": "Austin",
        "country": "USA",
    }
    if user_id:
        payload["user_id"] = user_id
    payload.update(overrides)
    response = client.post("/api/v1/customers", headers=admin["headers"], json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_shipment(client, admin: dict, customer_id: str, *, status="confirmed", **overrides) -> dict:
    payload = {
        "customer_id": customer_id,
        "pickup_address": "1 Origin Street",
        "pickup_latitude": 12.9716,
        "pickup_longitude": 77.5946,
        "delivery_address": "99 Destination Avenue",
        "delivery_latitude": 12.8500,
        "delivery_longitude": 77.4000,
        "cargo_description": "Electronics",
        "cargo_weight": 500,
        "priority": "normal",
        "status": status,
    }
    payload.update(overrides)
    response = client.post("/api/v1/shipments", headers=admin["headers"], json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_trip(client, admin: dict, *, vehicle_id: str, driver_id: str, shipment_ids: list[str], **overrides) -> dict:
    payload = {
        "start_location": "1 Origin Street",
        "destination": "99 Destination Avenue",
        "start_latitude": 12.9716,
        "start_longitude": 77.5946,
        "destination_latitude": 12.85,
        "destination_longitude": 77.4,
        "planned_distance_km": 32.5,
        "shipment_ids": shipment_ids,
        "vehicle_id": vehicle_id,
        "driver_id": driver_id,
    }
    payload.update(overrides)
    response = client.post("/api/v1/trips", headers=admin["headers"], json=payload)
    assert response.status_code == 201, response.text
    return response.json()
