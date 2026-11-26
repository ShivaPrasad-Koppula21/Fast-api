from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_user
from app.models.project import Project
from app.models.project_member import ProjectMember, MemberRole
from app.models.task import Task, TaskStatus
from app.models.user import User, UserRole
from app.schemas.project import ProjectMemberCreate, ProjectMemberOut
from app.services.activity_service import log_activity

router = APIRouter(prefix="/projects/{id}/members", tags=["Project Members"])


def verify_manager_or_admin(project: Project, user: User):
    """Ensure user is either system admin or the designated PM of this project."""
    if user.role == UserRole.ADMIN:
        if user.organization_id and project.organization_id != user.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: project belongs to another organization"
            )
        return
    if user.role != UserRole.PROJECT_MANAGER or project.manager_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Project Manager or Admin can manage project members"
        )


@router.post("", response_model=ProjectMemberOut, status_code=status.HTTP_201_CREATED)
def add_project_member(
    id: int,
    member_in: ProjectMemberCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Add an employee to the project."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    verify_manager_or_admin(project, current_user)

    target_user = db.query(User).filter(User.id == member_in.user_id).first()
    if not target_user or not target_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found or is inactive"
        )
    
    # Check same organization
    if target_user.organization_id != project.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot add user from a different organization"
        )

    # Check duplicate
    existing = db.query(ProjectMember).filter(
        ProjectMember.project_id == project.id,
        ProjectMember.user_id == target_user.id
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User is already a member of this project"
        )

    member = ProjectMember(
        project_id=project.id,
        user_id=target_user.id,
        member_role=member_in.member_role or MemberRole.MEMBER
    )
    db.add(member)
    db.commit()
    db.refresh(member)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="MEMBER_ADDED",
        description=f"User '{target_user.name}' added to project '{project.name}' as {member.member_role.value}",
        project_id=project.id
    )

    return member


@router.get("", response_model=List[ProjectMemberOut])
def list_project_members(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List members of a project."""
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
                detail="You do not have access to this project"
            )

    return project.members


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_project_member(
    id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Remove a member from the project. Prevent removal if user has active tasks."""
    project = db.query(Project).filter(Project.id == id).first()
    if not project:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found"
        )
    
    verify_manager_or_admin(project, current_user)

    member = db.query(ProjectMember).filter(
        ProjectMember.project_id == project.id,
        ProjectMember.user_id == user_id
    ).first()
    if not member:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project member not found"
        )

    # Prevent removal if user has active assigned tasks in this project
    active_tasks = db.query(Task).filter(
        Task.project_id == project.id,
        Task.assigned_to == user_id,
        Task.status.in_([TaskStatus.TODO, TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW])
    ).count()

    if active_tasks > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot remove member with {active_tasks} active assigned task(s). Reassign or complete tasks first."
        )

    target_user = member.user
    user_name = target_user.name if target_user else str(user_id)
    db.delete(member)
    db.commit()

    log_activity(
        db=db,
        user_id=current_user.id,
        action="MEMBER_REMOVED",
        description=f"Member '{user_name}' removed from project '{project.name}'",
        project_id=project.id
    )
    return None
