from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_admin
from app.models.user import User, UserRole
from app.models.organization import Organization
from app.schemas.user import UserOut, UserUpdate
from app.services.activity_service import log_activity

router = APIRouter(prefix="/users", tags=["User Management"])


@router.get("", response_model=List[UserOut])
def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    role: Optional[UserRole] = None,
    organization_id: Optional[int] = None,
    is_active: Optional[bool] = None,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List users with optional role, organization, and status filtering (Admin only)."""
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if organization_id:
        query = query.filter(User.organization_id == organization_id)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    
    return query.offset(skip).limit(limit).all()


@router.get("/{id}", response_model=UserOut)
def get_user(
    id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Get user by ID (Admin only)."""
    user = db.query(User).filter(User.id == id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user


@router.patch("/{id}", response_model=UserOut)
def update_user(
    id: int,
    user_in: UserUpdate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Update user information (Admin only)."""
    user = db.query(User).filter(User.id == id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    update_data = user_in.dict(exclude_unset=True)
    
    if "email" in update_data and update_data["email"] != user.email:
        existing = db.query(User).filter(User.email == update_data["email"]).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email address already exists"
            )
            
    if "organization_id" in update_data and update_data["organization_id"] is not None:
        org = db.query(Organization).filter(Organization.id == update_data["organization_id"]).first()
        if not org:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Specified organization does not exist"
            )
            
    for field, value in update_data.items():
        setattr(user, field, value)

    db.commit()
    db.refresh(user)

    log_activity(
        db=db,
        user_id=current_admin.id,
        action="USER_UPDATED",
        description=f"Admin updated user '{user.email}' (ID: {user.id})"
    )

    return user


@router.patch("/{id}/activate", response_model=UserOut)
def activate_user(
    id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Activate a deactivated user account (Admin only)."""
    user = db.query(User).filter(User.id == id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    user.is_active = True
    db.commit()
    db.refresh(user)

    log_activity(
        db=db,
        user_id=current_admin.id,
        action="USER_ACTIVATED",
        description=f"Admin activated user account '{user.email}' (ID: {user.id})"
    )

    return user


@router.patch("/{id}/deactivate", response_model=UserOut)
def deactivate_user(
    id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Deactivate an active user account (Admin only)."""
    user = db.query(User).filter(User.id == id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    if user.id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account"
        )
    
    user.is_active = False
    db.commit()
    db.refresh(user)

    log_activity(
        db=db,
        user_id=current_admin.id,
        action="USER_DEACTIVATED",
        description=f"Admin deactivated user account '{user.email}' (ID: {user.id})"
    )

    return user
