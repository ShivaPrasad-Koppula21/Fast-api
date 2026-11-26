from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_user
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.user import User, UserRole
from app.schemas.task import (
    TaskCreate, TaskUpdate, TaskAssign, TaskStatusUpdate, TaskOut
)
from app.services.task_service import validate_status_transition, apply_status_change
from app.services.activity_service import log_activity

router = APIRouter(tags=["Tasks"])


def verify_task_access(task: Task, user: User, write_access: bool = False) -> None:
    """Verify user has permission to read or modify the task."""
    project = task.project
    if user.role == UserRole.ADMIN:
        if user.organization_id and project.organization_id != user.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: task belongs to another organization"
            )
        return

    # Check same organization
    if user.organization_id != project.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden"
        )

    if write_access:
        # Full task edits (title, description, due date, delete) only by PM of the project or Admin
        if user.role != UserRole.PROJECT_MANAGER or project.manager_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the Project Manager or Admin can edit task details"
            )
    else:
        # Read access: PM of project or member of project
        if user.role == UserRole.PROJECT_MANAGER and project.manager_id == user.id:
            return
        is_member = any(m.user_id == user.id for m in project.members)
        if not is_member and task.assigned_to != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this task"
            )


@router.post("/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    task_in: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new task within a project (PM or Admin)."""
    project = db.query(Project).filter(Project.id == task_in.project_id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )

    # Permission check: Admin or PM of this project
    if current_user.role == UserRole.EMPLOYEE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Employees cannot create tasks"
        )
    if current_user.role == UserRole.PROJECT_MANAGER and project.manager_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only create tasks in projects you manage"
        )

    # Validate assignment if assigned_to is supplied
    if task_in.assigned_to:
        assignee_member = db.query(ProjectMember).filter(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == task_in.assigned_to
        ).first()
        if not assignee_member:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned employee must be an active member of this project"
            )

    task = Task(
        title=task_in.title,
        description=task_in.description,
        project_id=project.id,
        assigned_to=task_in.assigned_to,
        created_by=current_user.id,
        priority=task_in.priority or TaskPriority.MEDIUM,
        status=task_in.status or TaskStatus.TODO,
        start_date=task_in.start_date,
        due_date=task_in.due_date
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="TASK_CREATED",
        description=f"Task '{task.title}' created in project '{project.name}'",
        project_id=project.id,
        task_id=task.id
    )

    return task


@router.get("/tasks/my", response_model=List[TaskOut])
def get_my_tasks(
    status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all tasks assigned to the current authenticated employee."""
    query = db.query(Task).filter(Task.assigned_to == current_user.id)
    if status:
        query = query.filter(Task.status == status)
    if priority:
        query = query.filter(Task.priority == priority)
    return query.order_by(Task.due_date.asc()).all()


@router.get("/tasks", response_model=List[TaskOut])
def list_tasks(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    project_id: Optional[int] = None,
    assigned_to: Optional[int] = None,
    status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    search: Optional[str] = None,
    sort_by: str = Query("created_at", regex="^(created_at|due_date|priority|status)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List tasks with filtering, search, sorting, and pagination."""
    query = db.query(Task).join(Project, Task.project_id == Project.id)

    # Scoping by role
    if current_user.role == UserRole.ADMIN:
        if current_user.organization_id:
            query = query.filter(Project.organization_id == current_user.organization_id)
    elif current_user.role == UserRole.PROJECT_MANAGER:
        query = query.filter(
            (Project.manager_id == current_user.id) |
            (Task.assigned_to == current_user.id)
        )
    else:
        # Employee sees tasks in projects they are member of or assigned to them
        query = query.filter(
            (Task.assigned_to == current_user.id) |
            (Project.id.in_(
                db.query(ProjectMember.project_id).filter(ProjectMember.user_id == current_user.id)
            ))
        )

    if project_id:
        query = query.filter(Task.project_id == project_id)
    if assigned_to:
        query = query.filter(Task.assigned_to == assigned_to)
    if status:
        query = query.filter(Task.status == status)
    if priority:
        query = query.filter(Task.priority == priority)
    if search:
        query = query.filter(Task.title.ilike(f"%{search}%") | Task.description.ilike(f"%{search}%"))

    # Sorting
    sort_col = getattr(Task, sort_by)
    query = query.order_by(sort_col.desc() if sort_order == "desc" else sort_col.asc())

    return query.offset(skip).limit(limit).all()


@router.get("/projects/{id}/tasks", response_model=List[TaskOut])
def list_project_tasks(
    id: int,
    status: Optional[TaskStatus] = None,
    priority: Optional[TaskPriority] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all tasks for a specific project."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Check access
    if current_user.role != UserRole.ADMIN:
        if current_user.organization_id != project.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden"
            )
        is_member = any(m.user_id == current_user.id for m in project.members)
        if not is_member and project.manager_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this project's tasks"
            )

    query = db.query(Task).filter(Task.project_id == id)
    if status:
        query = query.filter(Task.status == status)
    if priority:
        query = query.filter(Task.priority == priority)

    return query.order_by(Task.due_date.asc()).all()


@router.get("/tasks/{id}", response_model=TaskOut)
def get_task(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve details of a single task."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    verify_task_access(task, current_user, write_access=False)
    return task


@router.put("/tasks/{id}", response_model=TaskOut)
def update_task(
    id: int,
    task_in: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update task details (PM or Admin)."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    verify_task_access(task, current_user, write_access=True)

    update_data = task_in.dict(exclude_unset=True)

    # If reassigning
    if "assigned_to" in update_data and update_data["assigned_to"] is not None:
        assignee_member = db.query(ProjectMember).filter(
            ProjectMember.project_id == task.project_id,
            ProjectMember.user_id == update_data["assigned_to"]
        ).first()
        if not assignee_member:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Assigned employee must be an active member of this project"
            )

    # If updating status
    if "status" in update_data and update_data["status"] is not None:
        validate_status_transition(task, update_data["status"], current_user)
        apply_status_change(task, update_data.pop("status"))

    for field, value in update_data.items():
        setattr(task, field, value)

    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="TASK_UPDATED",
        description=f"Task '{task.title}' updated",
        project_id=task.project_id,
        task_id=task.id
    )

    return task


@router.delete("/tasks/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a task (PM or Admin)."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    verify_task_access(task, current_user, write_access=True)

    title = task.title
    project_id = task.project_id
    db.delete(task)
    db.commit()

    log_activity(
        db=db,
        user_id=current_user.id,
        action="TASK_DELETED",
        description=f"Task '{title}' deleted",
        project_id=project_id
    )
    return None


@router.patch("/tasks/{id}/assign", response_model=TaskOut)
def assign_task(
    id: int,
    assign_in: TaskAssign,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Assign task to a project member (PM or Admin)."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    verify_task_access(task, current_user, write_access=True)

    # Check member exists
    member = db.query(ProjectMember).filter(
        ProjectMember.project_id == task.project_id,
        ProjectMember.user_id == assign_in.assigned_to
    ).first()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot assign task: employee is not a member of this project"
        )

    task.assigned_to = assign_in.assigned_to
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)

    target_user = member.user
    user_name = target_user.name if target_user else str(assign_in.assigned_to)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="TASK_ASSIGNED",
        description=f"Task '{task.title}' assigned to {user_name}",
        project_id=task.project_id,
        task_id=task.id
    )

    return task


@router.patch("/tasks/{id}/status", response_model=TaskOut)
def update_task_status(
    id: int,
    status_in: TaskStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update task status along the workflow:
    TODO -> IN_PROGRESS -> IN_REVIEW -> COMPLETED
    Employees can update their assigned tasks; PMs and Admins can update/approve.
    """
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )

    # Permission: employee can update only their assigned task
    if current_user.role == UserRole.EMPLOYEE:
        if task.assigned_to != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees can only update the status of tasks assigned to them"
            )
    else:
        # PM or Admin: verify project access
        verify_task_access(task, current_user, write_access=False)

    validate_status_transition(task, status_in.status, current_user)
    prev_status = task.status.value
    apply_status_change(task, status_in.status)
    task.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(task)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="TASK_STATUS_CHANGED",
        description=f"Task '{task.title}' status changed from {prev_status} to {task.status.value}",
        project_id=task.project_id,
        task_id=task.id
    )

    return task
