from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_user
from app.models.activity_log import ActivityLog
from app.models.project import Project
from app.models.task import Task
from app.models.project_member import ProjectMember
from app.models.user import User, UserRole
from app.schemas.activity import ActivityLogOut

router = APIRouter(tags=["Activities"])


@router.get("/activities", response_model=List[ActivityLogOut])
def list_activities(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    action: Optional[str] = None,
    project_id: Optional[int] = None,
    task_id: Optional[int] = None,
    user_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve activity history logs with filtering and pagination."""
    query = db.query(ActivityLog).join(User, ActivityLog.user_id == User.id)

    # Scoping by role & organization
    if current_user.role == UserRole.ADMIN:
        if current_user.organization_id:
            query = query.filter(User.organization_id == current_user.organization_id)
    elif current_user.role == UserRole.PROJECT_MANAGER:
        # Projects managed or where user is member
        query = query.filter(
            (ActivityLog.user_id == current_user.id) |
            (ActivityLog.project_id.in_(
                db.query(Project.id).filter(Project.manager_id == current_user.id)
            ))
        )
    else:
        # Employee sees their own activities or activities in projects they belong to
        query = query.filter(
            (ActivityLog.user_id == current_user.id) |
            (ActivityLog.project_id.in_(
                db.query(ProjectMember.project_id).filter(ProjectMember.user_id == current_user.id)
            ))
        )

    if action:
        query = query.filter(ActivityLog.action == action)
    if project_id:
        query = query.filter(ActivityLog.project_id == project_id)
    if task_id:
        query = query.filter(ActivityLog.task_id == task_id)
    if user_id:
        query = query.filter(ActivityLog.user_id == user_id)

    return query.order_by(ActivityLog.created_at.desc()).offset(skip).limit(limit).all()


@router.get("/projects/{id}/activities", response_model=List[ActivityLogOut])
def get_project_activities(
    id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all activities recorded for a specific project."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    # Access check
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
                detail="Access forbidden"
            )

    return (
        db.query(ActivityLog)
        .filter(ActivityLog.project_id == id)
        .order_by(ActivityLog.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/tasks/{id}/activities", response_model=List[ActivityLogOut])
def get_task_activities(
    id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve all activities recorded for a specific task."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    project = task.project
    if current_user.role != UserRole.ADMIN:
        if current_user.organization_id != project.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden"
            )
        is_member = any(m.user_id == current_user.id for m in project.members)
        if not is_member and task.assigned_to != current_user.id and project.manager_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden"
            )

    return (
        db.query(ActivityLog)
        .filter(ActivityLog.task_id == id)
        .order_by(ActivityLog.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
