from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_keys import generate_key
from app.core.deps import get_api_key, get_current_user, require_roles
from app.core.roles import ADMIN, OWNER
from app.db import get_db
from app.models.api_key import ApiKey
from app.models.organization import Membership
from app.models.user import User
from app.schemas.api_key import ApiKeyCreate, ApiKeyCreated, ApiKeyOut

router = APIRouter(tags=["api-keys"])


@router.post(
    "/organizations/{org_id}/api-keys",
    response_model=ApiKeyCreated,
    status_code=201,
)
def create_api_key(
    org_id: int,
    data: ApiKeyCreate,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    key, prefix, key_hash = generate_key()
    api_key = ApiKey(
        organization_id=org_id,
        name=data.name.strip(),
        key_prefix=prefix,
        key_hash=key_hash,
        created_by=user.id,
    )
    db.add(api_key)
    db.commit()
    db.refresh(api_key)
    return ApiKeyCreated(**ApiKeyOut.model_validate(api_key).model_dump(), key=key)


@router.get("/organizations/{org_id}/api-keys", response_model=list[ApiKeyOut])
def list_api_keys(
    org_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    return db.scalars(
        select(ApiKey)
        .where(ApiKey.organization_id == org_id)
        .order_by(ApiKey.id.desc())
    ).all()


@router.delete("/organizations/{org_id}/api-keys/{key_id}", status_code=204)
def revoke_api_key(
    org_id: int,
    key_id: int,
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    api_key = db.scalar(
        select(ApiKey).where(ApiKey.id == key_id, ApiKey.organization_id == org_id)
    )
    if api_key is None:
        raise HTTPException(status_code=404, detail="Clé introuvable")
    if api_key.revoked_at is not None:
        raise HTTPException(status_code=400, detail="Clé déjà révoquée")
    api_key.revoked_at = datetime.now(timezone.utc)
    db.commit()


@router.get("/integration/ping")
def ping(api_key: ApiKey = Depends(get_api_key)):
    return {"organization_id": api_key.organization_id, "key_name": api_key.name}