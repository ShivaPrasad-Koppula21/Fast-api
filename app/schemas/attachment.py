from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.schemas.user import UserOut


class AttachmentOut(BaseModel):
    id: int
    task_id: int
    uploaded_by: int
    file_name: str
    file_type: str
    file_size: int
    uploaded_at: datetime
    uploader: Optional[UserOut] = None

    class Config:
        orm_mode = True
