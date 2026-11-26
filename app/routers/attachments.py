import os
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_user
from app.models.attachment import Attachment
from app.models.task import Task
from app.models.user import User, UserRole
from app.schemas.attachment import AttachmentOut
from app.utils.file_upload import save_upload_file, delete_physical_file
from app.services.activity_service import log_activity

router = APIRouter(tags=["Attachments"])


def verify_attachment_access(task: Task, user: User) -> None:
    """Verify user belongs to project or is admin to access attachments."""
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
            detail="Only authorized project members can access task attachments"
        )


@router.post("/tasks/{id}/attachments", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED)
def upload_task_attachment(
    id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload an attachment for a task (Max 5 MB, authorized members only)."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    
    verify_attachment_access(task, current_user)

    file_path, original_filename, file_size = save_upload_file(file)

    attachment = Attachment(
        task_id=task.id,
        uploaded_by=current_user.id,
        file_name=original_filename,
        file_path=file_path,
        file_type=file.content_type or "application/octet-stream",
        file_size=file_size
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="ATTACHMENT_UPLOADED",
        description=f"Attachment '{original_filename}' uploaded to task '{task.title}'",
        project_id=task.project_id,
        task_id=task.id
    )

    return attachment


@router.get("/tasks/{id}/attachments", response_model=List[AttachmentOut])
def list_task_attachments(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List all attachments uploaded to a task."""
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found"
        )
    verify_attachment_access(task, current_user)
    return db.query(Attachment).filter(Attachment.task_id == id).all()


@router.get("/attachments/{id}/download")
def download_attachment(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Download an attachment file (Authorized project members only)."""
    attachment = db.query(Attachment).filter(Attachment.id == id).first()
    if not attachment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found"
        )
    
    task = attachment.task
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Associated task not found"
        )
    
    verify_attachment_access(task, current_user)

    if not os.path.exists(attachment.file_path):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Physical file does not exist on server storage"
        )

    return FileResponse(
        path=attachment.file_path,
        filename=attachment.file_name,
        media_type=attachment.file_type
    )


@router.delete("/attachments/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete an attachment record and remove the physical file."""
    attachment = db.query(Attachment).filter(Attachment.id == id).first()
    if not attachment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Attachment not found"
        )
    
    task = attachment.task
    is_uploader = attachment.uploaded_by == current_user.id
    is_admin = current_user.role == UserRole.ADMIN
    is_pm = (
        current_user.role == UserRole.PROJECT_MANAGER and
        task and
        task.project and
        task.project.manager_id == current_user.id
    )

    if not (is_uploader or is_admin or is_pm):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to delete this attachment"
        )

    file_path = attachment.file_path
    file_name = attachment.file_name
    task_id = attachment.task_id
    project_id = task.project_id if task else None

    db.delete(attachment)
    db.commit()

    # Physically delete file
    delete_physical_file(file_path)

    log_activity(
        db=db,
        user_id=current_user.id,
        action="ATTACHMENT_DELETED",
        description=f"Attachment '{file_name}' deleted",
        project_id=project_id,
        task_id=task_id
    )

    return None
