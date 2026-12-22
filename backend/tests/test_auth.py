from __future__ import annotations

import uuid

from tests.conftest import auth_headers, invite_user, register_company


def test_register_company_and_me(client):
    data = register_company(client)
    me = client.get("/api/v1/auth/me", headers=auth_headers(data["access_token"], data["company_id"]))
    assert me.status_code == 200, me.text
    body = me.json()
    assert body["user"]["email"] == data["email"]
    assert body["active_company_id"] == data["company_id"]
    assert "company_admin" in body["roles"]
    assert "vehicles:manage" in body["permissions"]


def test_register_duplicate_email(client):
    data = register_company(client)
    response = client.post(
        "/api/v1/auth/register-company",
        json={
            "company_name": "Other Co", "admin_full_name": "Other Admin",
            "email": data["email"], "password": "Password123",
        },
    )
    assert response.status_code == 409


def test_login_success_and_failure(client):
    data = register_company(client)
    ok = client.post("/api/v1/auth/login", json={"email": data["email"], "password": data["password"]})
    assert ok.status_code == 200
    assert ok.json()["access_token"]
    bad = client.post("/api/v1/auth/login", json={"email": data["email"], "password": "wrong-password"})
    assert bad.status_code == 401


def test_unauthenticated_access_rejected(client):
    assert client.get("/api/v1/vehicles").status_code == 401
    assert client.get("/api/v1/auth/me").status_code == 401


def test_refresh_rotation_and_reuse_detection(client):
    data = register_company(client)
    first = client.post("/api/v1/auth/login", json={"email": data["email"], "password": data["password"]}).json()
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert refreshed.status_code == 200, refreshed.text
    second = refreshed.json()
    assert second["refresh_token"] != first["refresh_token"]
    # Reusing the rotated token must fail and revoke the family.
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert reuse.status_code == 401
    after_reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": second["refresh_token"]})
    assert after_reuse.status_code == 401


def test_logout_revokes_refresh_token(client):
    data = register_company(client)
    tokens = client.post("/api/v1/auth/login", json={"email": data["email"], "password": data["password"]}).json()
    headers = auth_headers(tokens["access_token"])
    assert client.post("/api/v1/auth/logout", headers=headers, json={"refresh_token": tokens["refresh_token"]}).status_code == 200
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_invite_activate_and_login(client, admin):
    member = invite_user(client, admin, role_codes=["dispatcher"], full_name="New Dispatcher")
    me = client.get("/api/v1/auth/me", headers=member["headers"])
    assert me.status_code == 200
    assert "dispatcher" in me.json()["roles"]


def test_password_reset_flow(client):
    data = register_company(client)
    response = client.post("/api/v1/auth/forgot-password", json={"email": data["email"]})
    assert response.status_code == 200
    message = response.json()["message"]
    token = message.split("Development reset token: ")[1].strip()
    reset = client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "NewPassword123"})
    assert reset.status_code == 200, reset.text
    assert client.post("/api/v1/auth/login", json={"email": data["email"], "password": "NewPassword123"}).status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": data["email"], "password": data["password"]}).status_code == 401
    # token is single-use
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "AnotherPass123"}).status_code == 401


def test_password_policy_enforced(client):
    response = client.post(
        "/api/v1/auth/register-company",
        json={"company_name": "Weak Co", "admin_full_name": "Weak Admin", "email": f"weak-{uuid.uuid4().hex[:6]}@x.test", "password": "short"},
    )
    assert response.status_code == 422


def test_change_password_revokes_old_sessions(client, admin):
    changed = client.post(
        "/api/v1/auth/change-password",
        headers=admin["headers"],
        json={"current_password": admin["password"], "new_password": "ChangedPass123"},
    )
    assert changed.status_code == 200, changed.text
    # Access token carries the old token version and is rejected.
    assert client.get("/api/v1/auth/me", headers=admin["headers"]).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": admin["email"], "password": "ChangedPass123"}).status_code == 200


def test_switch_company_requires_membership(client, admin, second_admin):
    response = client.post(
        "/api/v1/auth/switch-company",
        headers=auth_headers(admin["access_token"]),
        json={"company_id": second_admin["company_id"]},
    )
    assert response.status_code == 401
