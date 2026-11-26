import datetime
import pytest


def test_pm_create_project(client, pm_headers, test_org, pm_user):
    today = datetime.date.today()
    response = client.post(
        "/api/v1/projects",
        headers=pm_headers,
        json={
            "name": "Beta Initiative",
            "description": "Beta launch project",
            "organization_id": test_org.id,
            "start_date": str(today),
            "end_date": str(today + datetime.timedelta(days=45)),
            "priority": "HIGH",
            "status": "PLANNING"
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Beta Initiative"
    assert data["manager_id"] == pm_user.id


def test_employee_cannot_create_project(client, employee_headers, test_org):
    today = datetime.date.today()
    response = client.post(
        "/api/v1/projects",
        headers=employee_headers,
        json={
            "name": "Unauthorized Project",
            "organization_id": test_org.id,
            "start_date": str(today),
            "end_date": str(today + datetime.timedelta(days=10))
        }
    )
    assert response.status_code == 403


def test_admin_view_all_projects(client, admin_headers, test_project):
    response = client.get("/api/v1/projects", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1
    assert any(p["id"] == test_project.id for p in data)


def test_cross_org_access_rejected(client, cross_org_headers, test_project):
    response = client.get(f"/api/v1/projects/{test_project.id}", headers=cross_org_headers)
    assert response.status_code == 403


def test_duplicate_project_member_rejected(client, pm_headers, test_project, employee_user):
    # Employee is already a member of test_project
    response = client.post(
        f"/api/v1/projects/{test_project.id}/members",
        headers=pm_headers,
        json={
            "user_id": employee_user.id,
            "member_role": "MEMBER"
        }
    )
    assert response.status_code == 409
    assert "already a member" in response.json()["detail"].lower()


def test_project_progress_calculation(client, pm_headers, test_project, test_task):
    response = client.get(f"/api/v1/projects/{test_project.id}/progress", headers=pm_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total_tasks"] == 1
    assert data["todo_tasks"] == 1
    assert data["completed_tasks"] == 0
    assert data["completion_percentage"] == 0.0
