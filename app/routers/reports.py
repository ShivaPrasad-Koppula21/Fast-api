from datetime import date
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, case, and_

from app.core.dependencies import (
    get_db, get_current_user, get_current_admin, get_current_manager_or_admin
)
from app.models.user import User, UserRole
from app.models.project import Project
from app.models.task import Task, TaskStatus
from app.schemas.task import TaskOut
from app.services.report_service import (
    get_admin_dashboard_metrics,
    get_manager_dashboard_metrics,
    get_employee_dashboard_metrics
)

router = APIRouter(tags=["Dashboards & Reports"])


# ================= DASHBOARD ENDPOINTS =================

@router.get("/dashboard/admin")
def admin_dashboard(
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Admin executive dashboard with company-wide metrics."""
    return get_admin_dashboard_metrics(db, current_admin.organization_id)


@router.get("/dashboard/manager")
def manager_dashboard(
    current_user: User = Depends(get_current_manager_or_admin),
    db: Session = Depends(get_db)
):
    """Project Manager dashboard with managed projects workload and progress."""
    return get_manager_dashboard_metrics(db, current_user.id)


@router.get("/dashboard/employee")
def employee_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Employee personal workspace dashboard with active tasks and deadlines."""
    return get_employee_dashboard_metrics(db, current_user.id)


# ================= REPORT ENDPOINTS =================

@router.get("/reports/projects")
def report_projects(
    current_user: User = Depends(get_current_manager_or_admin),
    db: Session = Depends(get_db)
):
    """Comprehensive projects progress and performance report."""
    query = db.query(Project)
    if current_user.role != UserRole.ADMIN:
        query = query.filter(Project.manager_id == current_user.id)
    elif current_user.organization_id:
        query = query.filter(Project.organization_id == current_user.organization_id)

    projects = query.all()
    report = []
    for p in projects:
        task_counts = (
            db.query(
                func.count(Task.id).label("total"),
                func.count(case((Task.status == TaskStatus.COMPLETED, 1))).label("completed")
            )
            .filter(Task.project_id == p.id)
            .one()
        )
        total = task_counts.total or 0
        comp = task_counts.completed or 0
        rate = round((comp / total * 100.0), 2) if total > 0 else 0.0

        report.append({
            "project_id": p.id,
            "name": p.name,
            "status": p.status.value,
            "priority": p.priority.value,
            "start_date": p.start_date,
            "end_date": p.end_date,
            "manager_name": p.manager.name if p.manager else None,
            "total_tasks": total,
            "completed_tasks": comp,
            "completion_rate": rate
        })
    return report


@router.get("/reports/tasks")
def report_tasks(
    current_user: User = Depends(get_current_manager_or_admin),
    db: Session = Depends(get_db)
):
    """Task breakdown grouped by status and priority using SQL aggregation."""
    query = db.query(
        Task.status,
        Task.priority,
        func.count(Task.id).label("count")
    ).join(Project, Task.project_id == Project.id)

    if current_user.role != UserRole.ADMIN:
        query = query.filter(Project.manager_id == current_user.id)
    elif current_user.organization_id:
        query = query.filter(Project.organization_id == current_user.organization_id)

    results = query.group_by(Task.status, Task.priority).all()

    return [
        {
            "status": r.status.value,
            "priority": r.priority.value,
            "count": r.count
        }
        for r in results
    ]


@router.get("/reports/employees")
def report_employees(
    current_user: User = Depends(get_current_manager_or_admin),
    db: Session = Depends(get_db)
):
    """Employee workload report: total assigned, completed, and overdue tasks."""
    today = date.today()

    query = db.query(
        User.id,
        User.name,
        User.email,
        func.count(Task.id).label("total_tasks"),
        func.count(case((Task.status == TaskStatus.COMPLETED, 1))).label("completed_tasks"),
        func.count(case((and_(Task.due_date < today, Task.status != TaskStatus.COMPLETED), 1))).label("overdue_tasks")
    ).join(Task, Task.assigned_to == User.id)

    if current_user.role != UserRole.ADMIN:
        query = query.join(Project, Task.project_id == Project.id).filter(Project.manager_id == current_user.id)
    elif current_user.organization_id:
        query = query.filter(User.organization_id == current_user.organization_id)

    results = query.group_by(User.id, User.name, User.email).all()

    return [
        {
            "employee_id": r.id,
            "name": r.name,
            "email": r.email,
            "total_tasks": r.total_tasks,
            "completed_tasks": r.completed_tasks,
            "overdue_tasks": r.overdue_tasks,
            "completion_rate": round((r.completed_tasks / r.total_tasks * 100.0), 2) if r.total_tasks > 0 else 0.0
        }
        for r in results
    ]


@router.get("/reports/overdue", response_model=List[TaskOut])
def report_overdue_tasks(
    current_user: User = Depends(get_current_manager_or_admin),
    db: Session = Depends(get_db)
):
    """Detailed list of overdue tasks across managed projects."""
    today = date.today()

    query = db.query(Task).join(Project, Task.project_id == Project.id).filter(
        Task.due_date < today,
        Task.status != TaskStatus.COMPLETED
    )

    if current_user.role != UserRole.ADMIN:
        query = query.filter(Project.manager_id == current_user.id)
    elif current_user.organization_id:
        query = query.filter(Project.organization_id == current_user.organization_id)

    return query.order_by(Task.due_date.asc()).all()
