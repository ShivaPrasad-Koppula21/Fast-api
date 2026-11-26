from typing import Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.models.task import Task, TaskStatus
from app.models.project import Project


def calculate_project_progress(db: Session, project: Project) -> Dict[str, Any]:
    """Calculate task progress metrics for a project."""
    # Count tasks by status using optimized SQL GROUP BY
    status_counts = (
        db.query(Task.status, func.count(Task.id))
        .filter(Task.project_id == project.id)
        .group_by(Task.status)
        .all()
    )
    counts = {s: 0 for s in TaskStatus}
    total = 0
    for st, count in status_counts:
        counts[st] = count
        total += count

    todo = counts[TaskStatus.TODO]
    in_progress = counts[TaskStatus.IN_PROGRESS]
    in_review = counts[TaskStatus.IN_REVIEW]
    completed = counts[TaskStatus.COMPLETED]

    # Handle projects with zero tasks without division-by-zero errors
    completion_percentage = round((completed / total * 100.0), 2) if total > 0 else 0.0

    return {
        "project_id": project.id,
        "project_name": project.name,
        "total_tasks": total,
        "todo_tasks": todo,
        "in_progress_tasks": in_progress,
        "in_review_tasks": in_review,
        "completed_tasks": completed,
        "completion_percentage": completion_percentage
    }
