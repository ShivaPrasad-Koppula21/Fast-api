from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field, root_validator
from app.models.task import TaskPriority, TaskStatus
from app.schemas.user import UserOut


class TaskBase(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: Optional[str] = None
    priority: Optional[TaskPriority] = TaskPriority.MEDIUM
    status: Optional[TaskStatus] = TaskStatus.TODO
    start_date: Optional[date] = None
    due_date: date

    @root_validator
    def validate_dates(cls, values):
        start = values.get("start_date")
        due = values.get("due_date")
        if start and due and due < start:
            raise ValueError("due_date cannot be earlier than start_date")
        return values


class TaskCreate(TaskBase):
    project_id: int
    assigned_to: Optional[int] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=200)
    description: Optional[str] = None
    priority: Optional[TaskPriority] = None
    status: Optional[TaskStatus] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    assigned_to: Optional[int] = None

    @root_validator
    def validate_dates(cls, values):
        start = values.get("start_date")
        due = values.get("due_date")
        if start and due and due < start:
            raise ValueError("due_date cannot be earlier than start_date")
        return values


class TaskAssign(BaseModel):
    assigned_to: int


class TaskStatusUpdate(BaseModel):
    status: TaskStatus


class TaskOut(TaskBase):
    id: int
    project_id: int
    assigned_to: Optional[int] = None
    created_by: int
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    assignee: Optional[UserOut] = None
    creator: Optional[UserOut] = None

    class Config:
        orm_mode = True
