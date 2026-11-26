from typing import Optional
from sqlalchemy.orm import Session
from app.models.activity_log import ActivityLog


def log_activity(
    db: Session,
    user_id: int,
    action: str,
    description: str,
    project_id: Optional[int] = None,
    task_id: Optional[int] = None,
    commit: bool = True
) -> ActivityLog:
    """Record an immutable activity log entry."""
    activity = ActivityLog(
        user_id=user_id,
        project_id=project_id,
        task_id=task_id,
        action=action,
        description=description
    )
    db.add(activity)
    if commit:
        db.commit()
        db.refresh(activity)
    return activity
