from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_user
from app.models.project import Project, ProjectStatus, ProjectPriority
from app.models.project_member import ProjectMember, MemberRole
from app.models.user import User, UserRole
from app.schemas.project import (
    ProjectCreate, ProjectUpdate, ProjectOut, ProjectProgressOut, ProjectMemberOut
)
from app.services.project_service import calculate_project_progress
from app.services.activity_service import log_activity

router = APIRouter(prefix="/projects", tags=["Projects"])


def verify_project_access(project: Project, user: User, write_access: bool = False) -> None:
    """Verify that a user has authorized access to the project."""
    if user.role == UserRole.ADMIN:
        # Organization check if user is bound to an org
        if user.organization_id and project.organization_id != user.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: project belongs to another organization"
            )
        return

    # Check same organization
    if user.organization_id != project.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: cross-organization access is not permitted"
        )

    if write_access:
        # Only the project's manager or Admin can write/update
        if user.role != UserRole.PROJECT_MANAGER or project.manager_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the assigned Project Manager can modify this project"
            )
    else:
        # Read access: Manager or member
        if user.role == UserRole.PROJECT_MANAGER and project.manager_id == user.id:
            return
        # Check membership
        is_member = any(m.user_id == user.id for m in project.members)
        if not is_member:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this project"
            )


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    project_in: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new project (Project Manager or Admin)."""
    if current_user.role not in [UserRole.ADMIN, UserRole.PROJECT_MANAGER]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Project Managers or Admins can create projects"
        )
    
    # Determine organization
    org_id = project_in.organization_id or current_user.organization_id
    if not org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project must be associated with an organization"
        )
    
    if current_user.organization_id and current_user.role != UserRole.ADMIN:
        if org_id != current_user.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot create project in another organization"
            )
    
    # Manager id
    manager_id = project_in.manager_id if (current_user.role == UserRole.ADMIN and project_in.manager_id) else current_user.id
    
    manager = db.query(User).filter(User.id == manager_id).first()
    if not manager or not manager.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned manager not found or inactive"
        )
    
    if manager.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Project manager must belong to the project's organization"
        )

    project = Project(
        name=project_in.name,
        description=project_in.description,
        organization_id=org_id,
        manager_id=manager_id,
        start_date=project_in.start_date,
        end_date=project_in.end_date,
        status=project_in.status or ProjectStatus.PLANNING,
        priority=project_in.priority or ProjectPriority.MEDIUM
    )
    db.add(project)
    db.flush()

    # Automatically add manager as a project member with LEAD role
    membership = ProjectMember(
        project_id=project.id,
        user_id=manager_id,
        member_role=MemberRole.LEAD
    )
    db.add(membership)
    db.commit()
    db.refresh(project)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="PROJECT_CREATED",
        description=f"Project '{project.name}' created by {current_user.name}",
        project_id=project.id
    )

    return project


@router.get("", response_model=List[ProjectOut])
def list_projects(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[ProjectStatus] = None,
    priority: Optional[ProjectPriority] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List projects accessible to the current user."""
    query = db.query(Project)

    if current_user.role == UserRole.ADMIN:
        if current_user.organization_id:
            query = query.filter(Project.organization_id == current_user.organization_id)
    elif current_user.role == UserRole.PROJECT_MANAGER:
        # Project managers can see projects they manage or where they belong
        query = query.filter(
            (Project.manager_id == current_user.id) |
            (Project.id.in_(
                db.query(ProjectMember.project_id).filter(ProjectMember.user_id == current_user.id)
            ))
        )
    else:
        # Employees can view only assigned projects
        query = query.filter(
            Project.id.in_(
                db.query(ProjectMember.project_id).filter(ProjectMember.user_id == current_user.id)
            )
        )

    if status:
        query = query.filter(Project.status == status)
    if priority:
        query = query.filter(Project.priority == priority)

    return query.offset(skip).limit(limit).all()


@router.get("/{id}", response_model=ProjectOut)
def get_project(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve details of a single project."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    verify_project_access(project, current_user, write_access=False)
    return project


@router.put("/{id}", response_model=ProjectOut)
def update_project(
    id: int,
    project_in: ProjectUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update project details (Assigned PM or Admin)."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    verify_project_access(project, current_user, write_access=True)

    update_data = project_in.dict(exclude_unset=True)
    
    # Manager reassignment validation
    if "manager_id" in update_data and update_data["manager_id"] != project.manager_id:
        if current_user.role != UserRole.ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only administrators can reassign project managers"
            )
        new_manager = db.query(User).filter(User.id == update_data["manager_id"]).first()
        if not new_manager or not new_manager.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="New project manager not found or inactive"
            )
        if new_manager.organization_id != project.organization_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New manager must belong to project organization"
            )

    for field, value in update_data.items():
        setattr(project, field, value)

    db.commit()
    db.refresh(project)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="PROJECT_UPDATED",
        description=f"Project '{project.name}' updated by {current_user.name}",
        project_id=project.id
    )

    if project.status == ProjectStatus.COMPLETED:
        log_activity(
            db=db,
            user_id=current_user.id,
            action="PROJECT_COMPLETED",
            description=f"Project '{project.name}' marked as COMPLETED",
            project_id=project.id
        )

    return project


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a project (Assigned PM or Admin)."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    verify_project_access(project, current_user, write_access=True)

    project_name = project.name
    db.delete(project)
    db.commit()

    log_activity(
        db=db,
        user_id=current_user.id,
        action="PROJECT_DELETED",
        description=f"Project '{project_name}' deleted by {current_user.name}"
    )
    return None


@router.get("/{id}/progress", response_model=ProjectProgressOut)
def get_project_progress(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Calculate and return live task progress metrics for a project."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    verify_project_access(project, current_user, write_access=False)
    return calculate_project_progress(db, project)


@router.get("/{id}/members", response_model=List[ProjectMemberOut])
def get_project_members(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List members belonging to a project."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    verify_project_access(project, current_user, write_access=False)
    return project.members
