from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_current_admin
from app.models.organization import Organization
from app.models.user import User
from app.schemas.organization import (
    OrganizationCreate, OrganizationUpdate, OrganizationOut
)
from app.services.activity_service import log_activity

router = APIRouter(prefix="/organizations", tags=["Organizations"])


@router.post("", response_model=OrganizationOut, status_code=status.HTTP_201_CREATED)
def create_organization(
    org_in: OrganizationCreate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Create a new organization (Admin only)."""
    existing = db.query(Organization).filter(Organization.name == org_in.name).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An organization with this name already exists"
        )
    
    org = Organization(
        name=org_in.name,
        description=org_in.description,
        is_active=org_in.is_active if org_in.is_active is not None else True
    )
    db.add(org)
    db.commit()
    db.refresh(org)

    log_activity(
        db=db,
        user_id=current_admin.id,
        action="ORGANIZATION_CREATED",
        description=f"Admin created organization '{org.name}' (ID: {org.id})"
    )

    return org


@router.get("", response_model=List[OrganizationOut])
def list_organizations(
    skip: int = 0,
    limit: int = 100,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """List all organizations (Admin only)."""
    return db.query(Organization).offset(skip).limit(limit).all()


@router.get("/{id}", response_model=OrganizationOut)
def get_organization(
    id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Get organization by ID (Admin only)."""
    org = db.query(Organization).filter(Organization.id == id).first()
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    return org


@router.patch("/{id}", response_model=OrganizationOut)
def update_organization(
    id: int,
    org_in: OrganizationUpdate,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Update organization details (Admin only)."""
    org = db.query(Organization).filter(Organization.id == id).first()
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    
    update_data = org_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(org, field, value)

    db.commit()
    db.refresh(org)

    log_activity(
        db=db,
        user_id=current_admin.id,
        action="ORGANIZATION_UPDATED",
        description=f"Admin updated organization '{org.name}' (ID: {org.id})"
    )

    return org


@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_organization(
    id: int,
    current_admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db)
):
    """Delete an organization (Admin only)."""
    org = db.query(Organization).filter(Organization.id == id).first()
    if not org:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found"
        )
    
    org_name = org.name
    db.delete(org)
    db.commit()

    log_activity(
        db=db,
        user_id=current_admin.id,
        action="ORGANIZATION_DELETED",
        description=f"Admin deleted organization '{org_name}' (ID: {id})"
    )
    return None
