import pytest
from app.models.user import User, UserRole


def test_register_user_success(client, test_org):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "New Developer",
            "email": "developer@acme.com",
            "password": "Password123!",
            "role": "employee",
            "organization_id": test_org.id
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "developer@acme.com"
    assert data["name"] == "New Developer"
    assert "hashed_password" not in data


def test_register_duplicate_email(client, employee_user, test_org):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Duplicate User",
            "email": employee_user.email,
            "password": "Password123!",
            "role": "employee",
            "organization_id": test_org.id
        }
    )
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


def test_login_success(client, employee_user):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": employee_user.email,
            "password": "EmployeePass123!"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == employee_user.email


def test_login_invalid_password(client, employee_user):
    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": employee_user.email,
            "password": "WrongPassword!"
        }
    )
    assert response.status_code == 401
    assert "Invalid email or password" in response.json()["detail"]


def test_login_inactive_user(client, db_session, test_org):
    from app.core.security import get_password_hash
    inactive_user = User(
        name="Inactive Person",
        email="inactive@acme.com",
        hashed_password=get_password_hash("SecretPass123!"),
        role=UserRole.EMPLOYEE,
        organization_id=test_org.id,
        is_active=False
    )
    db_session.add(inactive_user)
    db_session.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={
            "email": "inactive@acme.com",
            "password": "SecretPass123!"
        }
    )
    assert response.status_code == 400
    assert "inactive" in response.json()["detail"].lower()


def test_access_with_invalid_jwt(client):
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.token"}
    )
    assert response.status_code == 401


def test_auth_me_success(client, employee_headers, employee_user):
    response = client.get(
        "/api/v1/auth/me",
        headers=employee_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == employee_user.email
    assert data["id"] == employee_user.id
