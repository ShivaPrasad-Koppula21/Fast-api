import pytest


def test_employee_cannot_access_admin_dashboard(client, employee_headers):
    response = client.get("/api/v1/dashboard/admin", headers=employee_headers)
    assert response.status_code == 403


def test_pm_cannot_access_admin_dashboard(client, pm_headers):
    response = client.get("/api/v1/dashboard/admin", headers=pm_headers)
    assert response.status_code == 403


def test_admin_can_access_admin_dashboard(client, admin_headers):
    response = client.get("/api/v1/dashboard/admin", headers=admin_headers)
    assert response.status_code == 200
    assert "total_organizations" in response.json()


def test_employee_cannot_create_organizations(client, employee_headers):
    response = client.post(
        "/api/v1/organizations",
        headers=employee_headers,
        json={"name": "Forbidden Org"}
    )
    assert response.status_code == 403


def test_admin_can_create_and_manage_organizations(client, admin_headers):
    # Create org
    res = client.post(
        "/api/v1/organizations",
        headers=admin_headers,
        json={"name": "Global Logistics", "description": "Shipping org"}
    )
    assert res.status_code == 201
    org_id = res.json()["id"]

    # Read org
    get_res = client.get(f"/api/v1/organizations/{org_id}", headers=admin_headers)
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Global Logistics"


def test_employee_cannot_manage_users(client, employee_headers, pm_user):
    response = client.patch(
        f"/api/v1/users/{pm_user.id}/deactivate",
        headers=employee_headers
    )
    assert response.status_code == 403
