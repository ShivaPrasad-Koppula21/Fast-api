from datetime import datetime
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_user
from app.models.comment import Comment
from app.models.task import Task
from app.models.project import Project
from app.models.project_member import ProjectMember
from app.models.user import User, UserRole
from app.schemas.comment import CommentCreate, CommentUpdate, CommentOut
from app.services.activity_service import log_activity

router = APIRouter(tags=["Comments"])


def verify_comment_access(task: Task, user: User) -> None:
    """Verify user belongs to project or is admin to access comments."""
    project = task.project
    if user.role == UserRole.ADMIN:
        if user.organization_id and project.organization_id != user.organization_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: task belongs to another organization"
            )
        return

    if user.organization_id != project.organization_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden"
        )

    # Check project membership or PM
    if user.role == UserRole.PROJECT_MANAGER and project.manager_id == user.id:
        return

    is_member = any(m.user_id == user.id for m in project.members)
    if not is_member and task.assigned_to != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only authorized project members can access comments"
        )


@router.post("/tasks/{id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def add_comment(
    id: int,
    comment_in: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Add a comment to a task (Authorized project members only)."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    verify_comment_access(task, current_user)

    comment = Comment(
        task_id=task.id,
        user_id=current_user.id,
        content=comment_in.content
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="COMMENT_ADDED",
        description=f"Comment added to task '{task.title}' by {current_user.name}",
        project_id=task.project_id,
        task_id=task.id
    )

    return comment


@router.get("/tasks/{id}/comments", response_model=List[CommentOut])
def list_task_comments(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List comments on a task."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    verify_comment_access(task, current_user)
    return db.query(Comment).filter(Comment.task_id == id).order_by(Comment.created_at.asc()).all()


@router.put("/comments/{id}", response_model=CommentOut)
def update_comment(
    id: int,
    comment_in: CommentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a comment (Author only)."""
    comment = db.query(Comment).filter(Comment.id == id).first()
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found"
        )
    
    # Author only can edit their own comment
    if comment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your own comments"
        )

    comment.content = comment_in.content
    comment.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(comment)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="COMMENT_UPDATED",
        description=f"Comment ID {comment.id} updated by {current_user.name}",
        project_id=comment.task.project_id if comment.task else None,
        task_id=comment.task_id
    )

    return comment


@router.delete("/comments/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a comment (Author, Project Manager, or Admin)."""
    comment = db.query(Comment).filter(Comment.id == id).first()
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Comment not found"
        )
    
    # Check deletion authorization: comment author, project manager of this project, or admin
    is_author = comment.user_id == current_user.id
    is_admin = current_user.role == UserRole.ADMIN
    is_pm = (
        current_user.role == UserRole.PROJECT_MANAGER and
        comment.task and
        comment.task.project and
        comment.task.project.manager_id == current_user.id
    )

    if not (is_author or is_admin or is_pm):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to delete this comment"
        )

    task_id = comment.task_id
    project_id = comment.task.project_id if comment.task else None
    db.delete(comment)
    db.commit()

    log_activity(
        db=db,
        user_id=current_user.id,
        action="COMMENT_DELETED",
        description=f"Comment ID {id} deleted by {current_user.name}",
        project_id=project_id,
        task_id=task_id
    )
    return None
