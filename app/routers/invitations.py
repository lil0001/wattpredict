import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles
from app.core.mailer import send_email
from app.core.roles import ADMIN, OWNER
from app.db import get_db
from app.models.invitation import Invitation
from app.models.organization import Membership, Organization
from app.models.user import User
from app.schemas.invitation import (
    InvitationAccept,
    InvitationCreate,
    InvitationCreated,
    InvitationOut,
)
from app.schemas.organization import OrganizationOut

router = APIRouter(tags=["invitations"])

INVITATION_DAYS = 7


@router.post(
    "/organizations/{org_id}/invitations",
    response_model=InvitationCreated,
    status_code=201,
)
def create_invitation(
    org_id: int,
    data: InvitationCreate,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    if data.role == ADMIN and membership.role != OWNER:
        raise HTTPException(
            status_code=403,
            detail="Seul le propriétaire peut inviter un administrateur",
        )

    email = data.email.lower()
    now = datetime.now(timezone.utc)

    deja_membre = db.scalar(
        select(Membership)
        .join(User, User.id == Membership.user_id)
        .where(Membership.organization_id == org_id, User.email == email)
    )
    if deja_membre:
        raise HTTPException(status_code=409, detail="Cette personne est déjà membre")

    en_attente = db.scalar(
        select(Invitation).where(
            Invitation.organization_id == org_id,
            Invitation.email == email,
            Invitation.status == "pending",
            Invitation.expires_at > now,
        )
    )
    if en_attente:
        raise HTTPException(
            status_code=409, detail="Une invitation est déjà en attente pour cet e-mail"
        )

    invitation = Invitation(
        organization_id=org_id,
        email=email,
        token=secrets.token_urlsafe(32),
        role=data.role,
        status="pending",
        expires_at=now + timedelta(days=INVITATION_DAYS),
    )
    db.add(invitation)
    db.commit()
    db.refresh(invitation)

    org = db.get(Organization, org_id)
    send_email(
        to=email,
        subject=f"Invitation à rejoindre {org.name} sur WattPredict",
        body=f"Rôle : {data.role}\nJeton d'invitation : {invitation.token}",
    )
    return InvitationCreated.model_validate(invitation)


@router.get(
    "/organizations/{org_id}/invitations", response_model=list[InvitationOut]
)
def list_invitations(
    org_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(Invitation)
        .where(Invitation.organization_id == org_id)
        .order_by(Invitation.id.desc())
    ).all()


@router.delete("/organizations/{org_id}/invitations/{invitation_id}", status_code=204)
def revoke_invitation(
    org_id: int,
    invitation_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    invitation = db.scalar(
        select(Invitation).where(
            Invitation.id == invitation_id, Invitation.organization_id == org_id
        )
    )
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation introuvable")
    if invitation.status != "pending":
        raise HTTPException(
            status_code=400, detail="Seule une invitation en attente peut être annulée"
        )
    invitation.status = "revoked"
    db.commit()


@router.post("/invitations/accept", response_model=OrganizationOut)
def accept_invitation(
    data: InvitationAccept,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    invitation = db.scalar(select(Invitation).where(Invitation.token == data.token))
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitation introuvable")
    if invitation.email != user.email.lower():
        raise HTTPException(
            status_code=403,
            detail="Cette invitation est destinée à une autre adresse e-mail",
        )
    if invitation.status != "pending":
        raise HTTPException(status_code=400, detail="Invitation déjà utilisée ou annulée")
    if invitation.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Invitation expirée")

    deja_membre = db.scalar(
        select(Membership).where(
            Membership.user_id == user.id,
            Membership.organization_id == invitation.organization_id,
        )
    )
    if deja_membre:
        raise HTTPException(status_code=409, detail="Vous êtes déjà membre")

    membership = Membership(
        user_id=user.id,
        organization_id=invitation.organization_id,
        role=invitation.role,
    )
    invitation.status = "accepted"
    db.add(membership)
    db.commit()
    db.refresh(membership)

    org = membership.organization
    return OrganizationOut(id=org.id, name=org.name, plan=org.plan, role=membership.role)