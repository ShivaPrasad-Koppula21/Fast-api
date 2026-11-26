from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, root_validator
from app.models.project import ProjectStatus, ProjectPriority
from app.models.project_member import MemberRole
from app.schemas.user import UserOut


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    description: Optional[str] = None
    start_date: date
    end_date: date
    priority: Optional[ProjectPriority] = ProjectPriority.MEDIUM
    status: Optional[ProjectStatus] = ProjectStatus.PLANNING

    @root_validator
    def validate_dates(cls, values):
        start = values.get("start_date")
        end = values.get("end_date")
        if start and end and end < start:
            raise ValueError("end_date cannot be earlier than start_date")
        return values


class ProjectCreate(ProjectBase):
    organization_id: Optional[int] = None
    manager_id: Optional[int] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=150)
    description: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    priority: Optional[ProjectPriority] = None
    status: Optional[ProjectStatus] = None
    manager_id: Optional[int] = None

    @root_validator
    def validate_dates(cls, values):
        start = values.get("start_date")
        end = values.get("end_date")
        if start and end and end < start:
            raise ValueError("end_date cannot be earlier than start_date")
        return values


class ProjectMemberBase(BaseModel):
    user_id: int
    member_role: Optional[MemberRole] = MemberRole.MEMBER


class ProjectMemberCreate(ProjectMemberBase):
    pass


class ProjectMemberOut(BaseModel):
    id: int
    project_id: int
    user_id: int
    member_role: MemberRole
    joined_at: datetime
    user: Optional[UserOut] = None

    class Config:
        orm_mode = True


class ProjectOut(ProjectBase):
    id: int
    organization_id: int
    manager_id: int
    created_at: datetime
    manager: Optional[UserOut] = None

    class Config:
        orm_mode = True


class ProjectProgressOut(BaseModel):
    project_id: int
    project_name: str
    total_tasks: int
    todo_tasks: int
    in_progress_tasks: int
    in_review_tasks: int
    completed_tasks: int
    completion_percentage: float
