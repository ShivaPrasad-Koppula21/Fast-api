from datetime import datetime
from typing import Optional
from fastapi import HTTPException, status
from app.models.task import Task, TaskStatus
from app.models.user import User, UserRole


# Allowed transitions map: current_status -> list of next permitted statuses
ALLOWED_TRANSITIONS = {
    TaskStatus.TODO: [TaskStatus.IN_PROGRESS],
    TaskStatus.IN_PROGRESS: [TaskStatus.IN_REVIEW, TaskStatus.TODO],
    TaskStatus.IN_REVIEW: [TaskStatus.COMPLETED, TaskStatus.IN_PROGRESS],
    TaskStatus.COMPLETED: [TaskStatus.IN_PROGRESS, TaskStatus.TODO]
}


def validate_status_transition(task: Task, new_status: TaskStatus, user: User) -> None:
    """Validate task status transition based on workflow rules and user role."""
    if task.status == new_status:
        return

    allowed_next = ALLOWED_TRANSITIONS.get(task.status, [])
    if new_status not in allowed_next:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from {task.status.value} to {new_status.value}. Allowed: {[s.value for s in allowed_next]}"
        )

    # Role specific constraints
    # Marking task as COMPLETED requires Project Manager or Admin review
    if new_status == TaskStatus.COMPLETED:
        if user.role == UserRole.EMPLOYEE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees cannot approve tasks to COMPLETED directly. Move to IN_REVIEW for manager approval."
            )

    # Reopening a COMPLETED task requires Project Manager or Admin
    if task.status == TaskStatus.COMPLETED:
        if user.role == UserRole.EMPLOYEE:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a Project Manager or Admin can reopen a completed task."
            )


def apply_status_change(task: Task, new_status: TaskStatus) -> None:
    """Update task status and set/clear completion timestamp."""
    task.status = new_status
    if new_status == TaskStatus.COMPLETED:
        task.completed_at = datetime.utcnow()
    else:
        task.completed_at = None
