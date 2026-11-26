import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure environment is set to testing
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from app.database.base import Base
from app.database.connection import get_db
from app.main import app
from app.core.security import get_password_hash, create_access_token
from app.models.user import User, UserRole
from app.models.organization import Organization
from app.models.project import Project, ProjectStatus, ProjectPriority
from app.models.project_member import ProjectMember, MemberRole
from app.models.task import Task, TaskPriority, TaskStatus
import datetime

# Create SQLite in-memory test database with StaticPool
TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    """Provides a transactional database session rolled back after test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = TestingSessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    """FastAPI TestClient with overridden get_db dependency."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


# Fixtures for organizations and users
@pytest.fixture
def test_org(db_session):
    org = Organization(name="Acme Corp", description="Primary test organization", is_active=True)
    db_session.add(org)
    db_session.commit()
    db_session.refresh(org)
    return org


@pytest.fixture
def second_org(db_session):
    org = Organization(name="Other Corp", description="Secondary test organization", is_active=True)
    db_session.add(org)
    db_session.commit()
    db_session.refresh(org)
    return org


@pytest.fixture
def admin_user(db_session, test_org):
    user = User(
        name="Admin User",
        email="admin@acme.com",
        hashed_password=get_password_hash("AdminPass123!"),
        role=UserRole.ADMIN,
        organization_id=test_org.id,
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def pm_user(db_session, test_org):
    user = User(
        name="Project Manager",
        email="pm@acme.com",
        hashed_password=get_password_hash("ManagerPass123!"),
        role=UserRole.PROJECT_MANAGER,
        organization_id=test_org.id,
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def employee_user(db_session, test_org):
    user = User(
        name="Employee User",
        email="employee@acme.com",
        hashed_password=get_password_hash("EmployeePass123!"),
        role=UserRole.EMPLOYEE,
        organization_id=test_org.id,
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def other_employee(db_session, test_org):
    user = User(
        name="Other Employee",
        email="other@acme.com",
        hashed_password=get_password_hash("OtherPass123!"),
        role=UserRole.EMPLOYEE,
        organization_id=test_org.id,
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def cross_org_user(db_session, second_org):
    user = User(
        name="Foreign User",
        email="foreign@other.com",
        hashed_password=get_password_hash("ForeignPass123!"),
        role=UserRole.EMPLOYEE,
        organization_id=second_org.id,
        is_active=True
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def admin_headers(admin_user):
    token = create_access_token(admin_user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def pm_headers(pm_user):
    token = create_access_token(pm_user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def employee_headers(employee_user):
    token = create_access_token(employee_user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def other_employee_headers(other_employee):
    token = create_access_token(other_employee.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def cross_org_headers(cross_org_user):
    token = create_access_token(cross_org_user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_project(db_session, test_org, pm_user, employee_user):
    today = datetime.date.today()
    project = Project(
        name="Alpha Project",
        description="A major initiative",
        organization_id=test_org.id,
        manager_id=pm_user.id,
        start_date=today,
        end_date=today + datetime.timedelta(days=30),
        status=ProjectStatus.ACTIVE,
        priority=ProjectPriority.HIGH
    )
    db_session.add(project)
    db_session.flush()

    # Add PM and employee as members
    pm_member = ProjectMember(project_id=project.id, user_id=pm_user.id, member_role=MemberRole.LEAD)
    emp_member = ProjectMember(project_id=project.id, user_id=employee_user.id, member_role=MemberRole.MEMBER)
    db_session.add_all([pm_member, emp_member])
    db_session.commit()
    db_session.refresh(project)
    return project


@pytest.fixture
def test_task(db_session, test_project, pm_user, employee_user):
    today = datetime.date.today()
    task = Task(
        title="Develop Authentication",
        description="Implement JWT authentication",
        project_id=test_project.id,
        assigned_to=employee_user.id,
        created_by=pm_user.id,
        priority=TaskPriority.HIGH,
        status=TaskStatus.TODO,
        start_date=today,
        due_date=today + datetime.timedelta(days=7)
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)
    return task
