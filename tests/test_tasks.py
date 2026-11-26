import datetime
import pytest
from app.models.task import TaskStatus


def test_create_task_success(client, pm_headers, test_project, employee_user):
    today = datetime.date.today()
    response = client.post(
        "/api/v1/tasks",
        headers=pm_headers,
        json={
            "title": "Design Database Schema",
            "description": "Create all 8 ER models",
            "project_id": test_project.id,
            "assigned_to": employee_user.id,
            "priority": "HIGH",
            "start_date": str(today),
            "due_date": str(today + datetime.timedelta(days=3))
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Design Database Schema"
    assert data["assigned_to"] == employee_user.id


def test_reject_task_assignment_to_non_member(client, pm_headers, test_project, other_employee):
    today = datetime.date.today()
    # other_employee is NOT a member of test_project
    response = client.post(
        "/api/v1/tasks",
        headers=pm_headers,
        json={
            "title": "Invalid Assignment Task",
            "project_id": test_project.id,
            "assigned_to": other_employee.id,
            "due_date": str(today + datetime.timedelta(days=3))
        }
    )
    assert response.status_code == 400
    assert "must be an active member" in response.json()["detail"]


def test_employee_updates_own_task_status_workflow(client, employee_headers, test_task):
    # Transition TODO -> IN_PROGRESS
    response = client.patch(
        f"/api/v1/tasks/{test_task.id}/status",
        headers=employee_headers,
        json={"status": "IN_PROGRESS"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "IN_PROGRESS"

    # Transition IN_PROGRESS -> IN_REVIEW
    response = client.patch(
        f"/api/v1/tasks/{test_task.id}/status",
        headers=employee_headers,
        json={"status": "IN_REVIEW"}
    )
    assert response.status_code == 200
    assert response.json()["status"] == "IN_REVIEW"


def test_employee_cannot_complete_task_directly(client, employee_headers, test_task):
    # Employee cannot directly mark COMPLETED without PM review
    response = client.patch(
        f"/api/v1/tasks/{test_task.id}/status",
        headers=employee_headers,
        json={"status": "COMPLETED"}
    )
    # Direct jump from TODO to COMPLETED is rejected by workflow or permission
    assert response.status_code in [400, 403]


def test_pm_approves_task_to_completed_with_timestamp(client, pm_headers, employee_headers, test_task):
    # Move to IN_PROGRESS
    client.patch(
        f"/api/v1/tasks/{test_task.id}/status",
        headers=employee_headers,
        json={"status": "IN_PROGRESS"}
    )
    # Move to IN_REVIEW
    client.patch(
        f"/api/v1/tasks/{test_task.id}/status",
        headers=employee_headers,
        json={"status": "IN_REVIEW"}
    )
    # PM approves to COMPLETED
    response = client.patch(
        f"/api/v1/tasks/{test_task.id}/status",
        headers=pm_headers,
        json={"status": "COMPLETED"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "COMPLETED"
    assert data["completed_at"] is not None


def test_employee_cannot_update_other_employee_task(client, other_employee_headers, test_task):
    # test_task is assigned to employee_user, not other_employee
    response = client.patch(
        f"/api/v1/tasks/{test_task.id}/status",
        headers=other_employee_headers,
        json={"status": "IN_PROGRESS"}
    )
    assert response.status_code == 403


def test_invalid_status_transition_rejected(client, pm_headers, test_task):
    # test_task is TODO, cannot jump directly to IN_REVIEW
    response = client.patch(
        f"/api/v1/tasks/{test_task.id}/status",
        headers=pm_headers,
        json={"status": "IN_REVIEW"}
    )
    assert response.status_code == 400
    assert "Invalid status transition" in response.json()["detail"]


def test_overdue_tasks_report(client, pm_headers, db_session, test_project, employee_user, pm_user):
    yesterday = datetime.date.today() - datetime.timedelta(days=1)
    from app.models.task import Task, TaskPriority, TaskStatus
    overdue_task = Task(
        title="Late Task",
        project_id=test_project.id,
        assigned_to=employee_user.id,
        created_by=pm_user.id,
        priority=TaskPriority.HIGH,
        status=TaskStatus.TODO,
        due_date=yesterday
    )
    db_session.add(overdue_task)
    db_session.commit()

    response = client.get("/api/v1/reports/overdue", headers=pm_headers)
    assert response.status_code == 200
    overdue_list = response.json()
    assert any(t["id"] == overdue_task.id for t in overdue_list)
