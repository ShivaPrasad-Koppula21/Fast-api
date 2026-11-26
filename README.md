# Project & Task Management System (FastAPI + MySQL + SQLAlchemy)

An enterprise-ready, industry-standard REST API backend for managing organizations, project portfolios, employee assignments, task workflows, activity history, and business intelligence dashboards.

Built with **Python FastAPI**, **MySQL 8.0**, **SQLAlchemy ORM**, **Pydantic**, and **Alembic**.

---

## 1. System Architecture

```
project_task_management/
│
├── app/
│   ├── main.py                     # FastAPI application entry point, CORS & middleware
│   │
│   ├── core/
│   │   ├── config.py               # Pydantic BaseSettings & environment loader
│   │   ├── security.py             # Bcrypt hashing & JWT access token management
│   │   └── dependencies.py         # DB session & Role-Based Access Control (RBAC)
│   │
│   ├── database/
│   │   ├── connection.py           # SQLAlchemy engine & session factory
│   │   └── base.py                 # Declarative Base metadata
│   │
│   ├── models/                     # 8 SQLAlchemy Database Models
│   │   ├── user.py                 # User model (admin, project_manager, employee)
│   │   ├── organization.py         # Multi-tenant organization model
│   │   ├── project.py              # Project model with status and priority enums
│   │   ├── project_member.py       # Association table with unique constraints
│   │   ├── task.py                 # Task entity with deadline & lifecycle tracking
│   │   ├── comment.py              # Task comments with author relationships
│   │   ├── attachment.py           # Metadata for task attachments
│   │   └── activity_log.py         # Immutable audit log
│   │
│   ├── schemas/                    # Pydantic Request & Response Models
│   │   ├── user.py
│   │   ├── organization.py
│   │   ├── project.py
│   │   ├── task.py
│   │   ├── comment.py
│   │   ├── attachment.py
│   │   └── activity.py
│   │
│   ├── routers/                    # Clean modular REST API routers
│   │   ├── auth.py                 # /auth/register, /auth/login, /auth/me
│   │   ├── users.py                # Admin user management & activation
│   │   ├── organizations.py        # Admin multi-tenant organization CRUD
│   │   ├── projects.py             # Project CRUD & progress calculation
│   │   ├── members.py              # Project member assignment & guards
│   │   ├── tasks.py                # Task workflow & assignment
│   │   ├── comments.py             # Commenting & moderation
│   │   ├── attachments.py          # Secure file upload/download
│   │   ├── activities.py           # Audit history retrieval
│   │   └── reports.py              # Dashboards & SQL aggregation reports
│   │
│   ├── services/                   # Business logic services
│   │   ├── project_service.py      # Project progress percentage calculator
│   │   ├── task_service.py         # Task workflow state machine validation
│   │   ├── activity_service.py     # Automated audit logger
│   │   └── report_service.py       # SQL GROUP BY aggregation queries
│   │
│   └── utils/
│       └── file_upload.py          # File security, size limits, anti-traversal
│
├── tests/                          # Automated Pytest suite (31/31 passing - 100%)
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_projects.py
│   ├── test_tasks.py
│   ├── test_permissions.py
│   └── test_comments.py
│
├── alembic/                        # Database schema migrations
│   ├── versions/
│   │   └── 0001_initial_schema.py
│   ├── env.py
│   └── script.py.mako
│
├── uploads/                        # Uploaded attachments storage
├── .env.example                    # Template environment variables
├── alembic.ini                     # Alembic configuration
├── requirements.txt                # Python package dependencies
├── init_db.py                      # Database initialization script
├── generate_review_pdf.py          # PDF specification generator
├── PROJECT_TASK_MANAGEMENT_API_REVIEW.pdf # Project Review PDF Document
└── README.md                       # Complete documentation
```

---

## 2. Technology Stack

- **Python**: 3.10+
- **Framework**: FastAPI (Asynchronous high-performance REST framework)
- **Database**: MySQL 8.0 Community Server
- **ORM**: SQLAlchemy 2.0
- **Database Driver**: PyMySQL + Cryptography
- **Migrations**: Alembic
- **Validation**: Pydantic
- **Security**: PyJWT & Bcrypt
- **Multipart Uploads**: python-multipart
- **Testing**: Pytest & Starlette TestClient (31 Automated Tests)
- **Server**: Uvicorn

---

## 3. Roles and Permissions Matrix

| Capability | Admin | Project Manager | Employee |
|---|:---:|:---:|:---:|
| Manage Organizations | ✅ | ❌ | ❌ |
| Manage Users & Activate/Deactivate | ✅ | ❌ | ❌ |
| Create Projects | ✅ | ✅ | ❌ |
| Manage Project Members | ✅ | ✅ (Own projects) | ❌ |
| Create & Assign Tasks | ✅ | ✅ (Own projects) | ❌ |
| Update Task Details | ✅ | ✅ (Own projects) | ❌ |
| Progress Task: `TODO` → `IN_PROGRESS` | ✅ | ✅ | ✅ (Assigned) |
| Progress Task: `IN_PROGRESS` → `IN_REVIEW` | ✅ | ✅ | ✅ (Assigned) |
| Approve Task: `IN_REVIEW` → `COMPLETED` | ✅ | ✅ | ❌ |
| Reopen Completed Task | ✅ | ✅ | ❌ |
| Comment on Tasks | ✅ | ✅ | ✅ (Project members) |
| Upload / Download Attachments | ✅ | ✅ | ✅ (Project members) |
| View Company-Wide Dashboard | ✅ | ❌ | ❌ |
| View Manager Dashboard & Reports | ✅ | ✅ | ❌ |
| View Employee Dashboard | ✅ | ✅ | ✅ |

---

## 4. Configuration & Database Setup

### Step 4.1: Configure `.env`
Create a `.env` file from `.env.example`:
```env
DATABASE_URL=mysql+pymysql://root:YOUR_PASSWORD@localhost:3306/project_management

JWT_SECRET_KEY=supersecretjwtkey_for_development_and_testing_1234567890
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60

UPLOAD_DIRECTORY=uploads
MAX_FILE_SIZE=5242880
```

### Step 4.2: Initialize Database and Tables
Run the database initialization script:
```bash
python init_db.py
```
Or apply Alembic migrations:
```bash
python -m alembic upgrade head
```

---

## 5. Running the Application

Start the development server with Uvicorn:
```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Once started:
- **Interactive Swagger Documentation**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **ReDoc Documentation**: [http://localhost:8000/redoc](http://localhost:8000/redoc)
- **API Root**: [http://localhost:8000/api/v1](http://localhost:8000/api/v1)

---

## 6. Running Automated Tests

Run the full automated test suite (uses isolated SQLite in-memory database):
```bash
python -m pytest -v
```

All **31 automated tests** cover:
- Authentication & JWT validation
- Duplicate email prevention
- Inactive user login rejection
- Role-based access control
- Cross-organization data isolation
- Task workflow state transition rules
- Project member guard against removing members with active tasks
- Project progress calculations
- Comment ownership and moderation permissions

---

## 7. Core API Endpoints

### Authentication (`/api/v1/auth`)
- `POST /api/v1/auth/register` - Register a new user
- `POST /api/v1/auth/login` - Authenticate and get JWT token
- `GET /api/v1/auth/me` - Get current user profile
- `PATCH /api/v1/auth/change-password` - Change user password

### Organization Management (`/api/v1/organizations`)
- `POST /api/v1/organizations` - Create organization (Admin only)
- `GET /api/v1/organizations` - List all organizations (Admin only)
- `GET /api/v1/organizations/{id}` - View organization details
- `PATCH /api/v1/organizations/{id}` - Update organization
- `DELETE /api/v1/organizations/{id}` - Delete organization

### User Management (`/api/v1/users`)
- `GET /api/v1/users` - List users (supports filtering by role, org, status)
- `GET /api/v1/users/{id}` - Get user profile
- `PATCH /api/v1/users/{id}` - Update user details
- `PATCH /api/v1/users/{id}/activate` - Activate account (Admin only)
- `PATCH /api/v1/users/{id}/deactivate` - Deactivate account (Admin only)

### Project Portfolio (`/api/v1/projects`)
- `POST /api/v1/projects` - Create project (PM & Admin)
- `GET /api/v1/projects` - List accessible projects
- `GET /api/v1/projects/{id}` - Project details
- `PUT /api/v1/projects/{id}` - Update project details
- `DELETE /api/v1/projects/{id}` - Delete project
- `GET /api/v1/projects/{id}/progress` - Project completion percentage
- `GET /api/v1/projects/{id}/members` - List project members

### Project Membership (`/api/v1/projects/{id}/members`)
- `POST /api/v1/projects/{id}/members` - Add employee to project
- `DELETE /api/v1/projects/{id}/members/{user_id}` - Remove member (checks for active tasks)

### Task Management (`/api/v1/tasks`)
- `POST /api/v1/tasks` - Create task
- `GET /api/v1/tasks` - List tasks (filter, search, sort, paginate)
- `GET /api/v1/tasks/my` - My assigned tasks
- `GET /api/v1/tasks/{id}` - Task details
- `PUT /api/v1/tasks/{id}` - Update task
- `DELETE /api/v1/tasks/{id}` - Delete task
- `PATCH /api/v1/tasks/{id}/assign` - Reassign task to project member
- `PATCH /api/v1/tasks/{id}/status` - Advance task along workflow: `TODO` → `IN_PROGRESS` → `IN_REVIEW` → `COMPLETED`
- `GET /api/v1/projects/{id}/tasks` - Project task listing

### Comments & Attachments
- `POST /api/v1/tasks/{id}/comments` - Add comment
- `GET /api/v1/tasks/{id}/comments` - List task comments
- `PUT /api/v1/comments/{id}` - Update comment (author only)
- `DELETE /api/v1/comments/{id}` - Delete comment
- `POST /api/v1/tasks/{id}/attachments` - Upload file attachment (max 5 MB)
- `GET /api/v1/tasks/{id}/attachments` - List attachments
- `GET /api/v1/attachments/{id}/download` - Download attachment
- `DELETE /api/v1/attachments/{id}` - Delete attachment & remove file from disk

### Dashboards & Reports
- `GET /api/v1/dashboard/admin` - Executive admin dashboard
- `GET /api/v1/dashboard/manager` - Project manager dashboard
- `GET /api/v1/dashboard/employee` - Employee workspace dashboard
- `GET /api/v1/reports/projects` - Project completion report
- `GET /api/v1/reports/tasks` - Tasks aggregated by status and priority
- `GET /api/v1/reports/employees` - Employee workload report
- `GET /api/v1/reports/overdue` - Overdue tasks listing
- `GET /api/v1/activities` - Immutable audit log stream
