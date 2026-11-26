from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.schemas.user import UserOut


class ActivityLogOut(BaseModel):
    id: int
    user_id: int
    project_id: Optional[int] = None
    task_id: Optional[int] = None
    action: str
    description: str
    created_at: datetime
    user: Optional[UserOut] = None

    class Config:
        orm_mode = True
