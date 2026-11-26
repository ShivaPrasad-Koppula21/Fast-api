from datetime import date
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import func, case, and_

from app.models.organization import Organization
from app.models.user import User, UserRole
from app.models.project import Project, ProjectStatus
from app.models.project_member import ProjectMember
from app.models.task import Task, TaskStatus


def get_admin_dashboard_metrics(db: Session, organization_id: int = None) -> Dict[str, Any]:
    """Optimized SQL aggregation metrics for Admin dashboard."""
    today = date.today()

    # Total organizations
    total_orgs = db.query(func.count(Organization.id)).scalar() or 0

    # User counts
    user_query = db.query(func.count(User.id))
    if organization_id:
        user_query = user_query.filter(User.organization_id == organization_id)
    total_users = user_query.scalar() or 0

    # Project aggregations
    proj_query = db.query(
        func.count(Project.id).label("total"),
        func.count(case((Project.status == ProjectStatus.ACTIVE, 1))).label("active"),
        func.count(case((Project.status == ProjectStatus.COMPLETED, 1))).label("completed")
    )
    if organization_id:
        proj_query = proj_query.filter(Project.organization_id == organization_id)
    proj_metrics = proj_query.one()

    # Task aggregations
    task_query = db.query(
        func.count(Task.id).label("total"),
        func.count(case((Task.status == TaskStatus.COMPLETED, 1))).label("completed"),
        func.count(case((and_(Task.due_date < today, Task.status != TaskStatus.COMPLETED), 1))).label("overdue")
    ).join(Project, Task.project_id == Project.id)

    if organization_id:
        task_query = task_query.filter(Project.organization_id == organization_id)
    task_metrics = task_query.one()

    total_tasks = task_metrics.total or 0
    completed_tasks = task_metrics.completed or 0
    completion_rate = round((completed_tasks / total_tasks * 100.0), 2) if total_tasks > 0 else 0.0

    return {
        "total_organizations": total_orgs,
        "total_users": total_users,
        "total_projects": proj_metrics.total or 0,
        "active_projects": proj_metrics.active or 0,
        "completed_projects": proj_metrics.completed or 0,
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "overdue_tasks": task_metrics.overdue or 0,
        "overall_completion_rate": completion_rate
    }


def get_manager_dashboard_metrics(db: Session, manager_id: int) -> Dict[str, Any]:
    """Optimized SQL aggregation metrics for Project Manager dashboard."""
    today = date.today()

    # Projects managed
    managed_projects_count = db.query(func.count(Project.id)).filter(Project.manager_id == manager_id).scalar() or 0

    # Distinct members across managed projects
    total_members = (
        db.query(func.count(func.distinct(ProjectMember.user_id)))
        .join(Project, ProjectMember.project_id == Project.id)
        .filter(Project.manager_id == manager_id)
        .scalar() or 0
    )

    # Task metrics across managed projects
    task_stats = (
        db.query(
            func.count(Task.id).label("total"),
            func.count(case((Task.status == TaskStatus.TODO, 1))).label("pending"),
            func.count(case((Task.status == TaskStatus.IN_PROGRESS, 1))).label("in_progress"),
            func.count(case((Task.status == TaskStatus.IN_REVIEW, 1))).label("in_review"),
            func.count(case((Task.status == TaskStatus.COMPLETED, 1))).label("completed"),
            func.count(case((and_(Task.due_date < today, Task.status != TaskStatus.COMPLETED), 1))).label("overdue")
        )
        .join(Project, Task.project_id == Project.id)
        .filter(Project.manager_id == manager_id)
        .one()
    )

    # Project-wise progress list
    managed_projects = db.query(Project).filter(Project.manager_id == manager_id).all()
    project_progress_list = []
    for proj in managed_projects:
        counts = (
            db.query(
                func.count(Task.id).label("total"),
                func.count(case((Task.status == TaskStatus.COMPLETED, 1))).label("completed")
            )
            .filter(Task.project_id == proj.id)
            .one()
        )
        p_total = counts.total or 0
        p_comp = counts.completed or 0
        rate = round((p_comp / p_total * 100.0), 2) if p_total > 0 else 0.0
        project_progress_list.append({
            "project_id": proj.id,
            "project_name": proj.name,
            "status": proj.status.value,
            "total_tasks": p_total,
            "completed_tasks": p_comp,
            "completion_percentage": rate
        })

    return {
        "managed_projects": managed_projects_count,
        "total_project_members": total_members,
        "total_tasks": task_stats.total or 0,
        "pending_tasks": (task_stats.pending or 0) + (task_stats.in_progress or 0) + (task_stats.in_review or 0),
        "completed_tasks": task_stats.completed or 0,
        "overdue_tasks": task_stats.overdue or 0,
        "project_progress": project_progress_list
    }


def get_employee_dashboard_metrics(db: Session, employee_id: int) -> Dict[str, Any]:
    """Optimized metrics for Employee dashboard."""
    today = date.today()

    assigned_projects_count = (
        db.query(func.count(ProjectMember.id))
        .filter(ProjectMember.user_id == employee_id)
        .scalar() or 0
    )

    task_stats = (
        db.query(
            func.count(Task.id).label("total"),
            func.count(case((Task.status == TaskStatus.TODO, 1))).label("pending"),
            func.count(case((Task.status == TaskStatus.IN_PROGRESS, 1))).label("in_progress"),
            func.count(case((Task.status == TaskStatus.IN_REVIEW, 1))).label("in_review"),
            func.count(case((Task.status == TaskStatus.COMPLETED, 1))).label("completed"),
            func.count(case((and_(Task.due_date < today, Task.status != TaskStatus.COMPLETED), 1))).label("overdue")
        )
        .filter(Task.assigned_to == employee_id)
        .one()
    )

    # Upcoming deadlines within next 7 days
    upcoming_tasks = (
        db.query(Task)
        .filter(
            Task.assigned_to == employee_id,
            Task.status != TaskStatus.COMPLETED,
            Task.due_date >= today
        )
        .order_by(Task.due_date.asc())
        .limit(5)
        .all()
    )

    return {
        "assigned_projects": assigned_projects_count,
        "my_tasks": task_stats.total or 0,
        "pending_tasks": task_stats.pending or 0,
        "in_progress_tasks": task_stats.in_progress or 0,
        "in_review_tasks": task_stats.in_review or 0,
        "completed_tasks": task_stats.completed or 0,
        "overdue_tasks": task_stats.overdue or 0,
        "upcoming_deadlines": [
            {
                "task_id": t.id,
                "title": t.title,
                "due_date": t.due_date,
                "priority": t.priority.value,
                "status": t.status.value
            }
            for t in upcoming_tasks
        ]
    }
