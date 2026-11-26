import pytest


def test_add_comment_success(client, employee_headers, test_task):
    response = client.post(
        f"/api/v1/tasks/{test_task.id}/comments",
        headers=employee_headers,
        json={"content": "I have started working on the JWT tokens."}
    )
    assert response.status_code == 201
    data = response.json()
    assert data["content"] == "I have started working on the JWT tokens."
    assert data["task_id"] == test_task.id


def test_edit_own_comment_success(client, employee_headers, test_task):
    # Add comment first
    create_res = client.post(
        f"/api/v1/tasks/{test_task.id}/comments",
        headers=employee_headers,
        json={"content": "Initial comment text"}
    )
    comment_id = create_res.json()["id"]

    # Edit comment
    edit_res = client.put(
        f"/api/v1/comments/{comment_id}",
        headers=employee_headers,
        json={"content": "Updated comment text with more details"}
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["content"] == "Updated comment text with more details"


def test_reject_unauthorized_comment_edit(client, employee_headers, other_employee_headers, test_task):
    # Employee creates comment
    create_res = client.post(
        f"/api/v1/tasks/{test_task.id}/comments",
        headers=employee_headers,
        json={"content": "Employee's private thought"}
    )
    comment_id = create_res.json()["id"]

    # other_employee tries to edit it
    edit_res = client.put(
        f"/api/v1/comments/{comment_id}",
        headers=other_employee_headers,
        json={"content": "Malicious alteration"}
    )
    assert edit_res.status_code == 403
    assert "only edit your own" in edit_res.json()["detail"].lower()


def test_delete_comment_by_author(client, employee_headers, test_task):
    create_res = client.post(
        f"/api/v1/tasks/{test_task.id}/comments",
        headers=employee_headers,
        json={"content": "Temporary remark"}
    )
    comment_id = create_res.json()["id"]

    del_res = client.delete(f"/api/v1/comments/{comment_id}", headers=employee_headers)
    assert del_res.status_code == 204
