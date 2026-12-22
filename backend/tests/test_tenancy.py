import uuid

from app.core.security import hash_password, utcnow
from app.models.tenancy import CompanyMembership, User
from tests.conftest import (
    auth_headers,
    create_customer,
    create_shipment,
    create_vehicle,
    invite_user,
    register_company,
)


def test_vehicle_isolation_between_companies(client, admin, second_admin):
    vehicle = create_vehicle(client, admin)
    response = client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=second_admin["headers"])
    assert response.status_code == 404
    listing = client.get("/api/v1/vehicles", headers=second_admin["headers"]).json()
    assert listing["total"] == 0


def test_cannot_switch_tenant_with_header(client, admin, second_admin):
    vehicle = create_vehicle(client, admin)
    # Company B user tries to force company A through the header.
    headers = auth_headers(second_admin["access_token"], admin["company_id"])
    response = client.get(f"/api/v1/vehicles/{vehicle['id']}", headers=headers)
    assert response.status_code == 404
    assert client.get("/api/v1/vehicles", headers=headers).json()["total"] == 0


def test_cross_tenant_shipment_access_denied(client, admin, second_admin):
    customer = create_customer(client, admin)
    shipment = create_shipment(client, admin, customer["id"])
    assert client.get(f"/api/v1/shipments/{shipment['id']}", headers=second_admin["headers"]).status_code == 404
    assert client.get(f"/api/v1/shipments/{shipment['id']}/timeline", headers=second_admin["headers"]).status_code == 404


def test_customer_only_sees_own_shipments(client, admin, customer_user):
    own_customer = create_customer(client, admin, user_id=customer_user["user_id"], name="Own Customer")
    other_customer = create_customer(client, admin, name="Other Customer")
    own = create_shipment(client, admin, own_customer["id"])
    other = create_shipment(client, admin, other_customer["id"])

    listing = client.get("/api/v1/shipments", headers=customer_user["headers"])
    assert listing.status_code == 200, listing.text
    ids = [row["id"] for row in listing.json()["items"]]
    assert own["id"] in ids
    assert other["id"] not in ids
    assert client.get(f"/api/v1/shipments/{other['id']}", headers=customer_user["headers"]).status_code == 403
    assert client.get(f"/api/v1/shipments/{own['id']}", headers=customer_user["headers"]).status_code == 200


def test_superadmin_can_manage_platform(client, admin, db):
    superadmin = User(
        email=f"root-{uuid.uuid4().hex[:6]}@fleetflow.io",
        hashed_password=hash_password("Password123"),
        full_name="Root Admin",
        is_active=True,
        is_superadmin=True,
    )
    db.add(superadmin)
    db.commit()
    login = client.post("/api/v1/auth/login", json={"email": superadmin.email, "password": "Password123"})
    assert login.status_code == 200, login.text
    headers = auth_headers(login.json()["access_token"])
    listing = client.get("/api/v1/companies/platform", headers=headers)
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1
    company_id = listing.json()["items"][0]["id"]
    updated = client.patch(f"/api/v1/companies/platform/{company_id}", headers=headers, json={"subscription_plan": "enterprise"})
    assert updated.status_code == 200
    assert updated.json()["subscription_plan"] == "enterprise"
    # A regular admin may not use platform endpoints.
    assert client.get("/api/v1/companies/platform", headers=admin["headers"]).status_code == 403


def test_multi_company_membership(client, admin, db):
    from app.models.tenancy import Company, CompanyMembership, Role

    other = Company(name="Second Employer", slug=f"second-{uuid.uuid4().hex[:6]}")
    db.add(other)
    db.flush()
    membership = CompanyMembership(company_id=other.id, user_id=uuid.UUID(admin["company_id"]) if False else None)
    # Attach the admin user to a second company.
    from app.repositories.tenancy import UserRepository

    user = UserRepository(db).get_by_email(admin["email"])
    membership.user_id = user.id
    role = db.query(Role).filter(Role.code == "dispatcher", Role.company_id.is_(None)).first()
    membership.roles.append(role)
    db.add(membership)
    db.commit()
    switched = client.post("/api/v1/auth/switch-company", headers=auth_headers(admin["access_token"]), json={"company_id": str(other.id)})
    assert switched.status_code == 200, switched.text
    me = client.get("/api/v1/auth/me", headers=auth_headers(switched.json()["access_token"], str(other.id)))
    assert me.status_code == 200
    assert len(me.json()["memberships"]) == 2
