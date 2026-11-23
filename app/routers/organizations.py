from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import func

from app.core.plans import PLANS, count_meters

from app.core.deps import get_current_user, get_membership, require_roles
from app.core.roles import ADMIN, OWNER
from app.db import get_db
from app.models.organization import Membership, Organization
from app.models.user import User
from app.schemas.organization import (
    MemberOut,
    OrganizationCreate,
    OrganizationOut,
    RoleUpdate,
)

router = APIRouter(prefix="/organizations", tags=["organizations"])


def to_out(m: Membership) -> OrganizationOut:
    o = m.organization
    return OrganizationOut(id=o.id, name=o.name, plan=o.plan, role=m.role)


def to_member(m: Membership) -> MemberOut:
    return MemberOut(user_id=m.user_id, email=m.user.email, role=m.role)


def find_target(db: Session, org_id: int, user_id: int) -> Membership:
    target = db.scalar(
        select(Membership).where(
            Membership.organization_id == org_id,
            Membership.user_id == user_id,
        )
    )
    if target is None:
        raise HTTPException(status_code=404, detail="Membre introuvable")
    return target


@router.post("", response_model=OrganizationOut, status_code=201)
def create_organization(
    data: OrganizationCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    org = Organization(name=data.name.strip())
    db.add(org)
    db.flush()
    membership = Membership(user_id=user.id, organization_id=org.id, role=OWNER)
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return to_out(membership)


@router.get("", response_model=list[OrganizationOut])
def list_my_organizations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    memberships = db.scalars(
        select(Membership).where(Membership.user_id == user.id).order_by(Membership.id)
    ).all()
    return [to_out(m) for m in memberships]


@router.get("/{org_id}", response_model=OrganizationOut)
def get_organization(membership: Membership = Depends(get_membership)):
    return to_out(membership)


@router.get("/{org_id}/members", response_model=list[MemberOut])
def list_members(
    org_id: int,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    members = db.scalars(
        select(Membership)
        .where(Membership.organization_id == org_id)
        .order_by(Membership.id)
    ).all()
    return [to_member(m) for m in members]


@router.patch("/{org_id}/members/{user_id}", response_model=MemberOut)
def change_role(
    org_id: int,
    user_id: int,
    data: RoleUpdate,
    membership: Membership = Depends(require_roles(OWNER)),
    db: Session = Depends(get_db),
):
    target = find_target(db, org_id, user_id)
    if target.role == OWNER:
        raise HTTPException(
            status_code=400, detail="Le rôle du propriétaire ne peut pas être modifié"
        )
    target.role = data.role
    db.commit()
    db.refresh(target)
    return to_member(target)


@router.delete("/{org_id}/members/{user_id}", status_code=204)
def remove_member(
    org_id: int,
    user_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    target = find_target(db, org_id, user_id)
    if target.role == OWNER:
        raise HTTPException(
            status_code=400, detail="Le propriétaire ne peut pas être retiré"
        )
    if membership.role == ADMIN and target.role == ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Un administrateur ne peut pas retirer un autre administrateur",
        )
    db.delete(target)
    db.commit()

class PlanUpdate(BaseModel):
    plan: Literal["free", "pro"]


@router.put("/{org_id}/plan", response_model=OrganizationOut)
def change_plan(
    org_id: int,
    data: PlanUpdate,
    membership: Membership = Depends(require_roles(OWNER)),
    db: Session = Depends(get_db),
):
    max_meters = PLANS[data.plan]["max_meters"]
    if count_meters(db, org_id) > max_meters:
        raise HTTPException(
            status_code=409,
            detail=(f"Impossible de passer au plan {PLANS[data.plan]['label']} : "
                    f"supprimez d'abord des compteurs (maximum {max_meters})."),
        )
    membership.organization.plan = data.plan
    db.commit()
    db.refresh(membership)
    return to_out(membership)