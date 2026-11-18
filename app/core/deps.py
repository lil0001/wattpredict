from datetime import datetime, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import APIKeyHeader, OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.api_keys import hash_key
from app.core.security import decode_token
from app.db import get_db
from app.models.api_key import ApiKey
from app.models.organization import Membership
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    erreur = HTTPException(
        status_code=401,
        detail="Identifiants invalides",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id = int(decode_token(token)["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise erreur

    user = db.get(User, user_id)
    if user is None:
        raise erreur
    return user


def get_membership(
    org_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Membership:
    membership = db.scalar(
        select(Membership).where(
            Membership.organization_id == org_id,
            Membership.user_id == user.id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Organisation introuvable")
    return membership


def require_roles(*roles: str):
    def checker(membership: Membership = Depends(get_membership)) -> Membership:
        if membership.role not in roles:
            raise HTTPException(status_code=403, detail="Droits insuffisants")
        return membership

    return checker


def get_api_key(
    key: str | None = Depends(api_key_header),
    db: Session = Depends(get_db),
) -> ApiKey:
    if not key:
        raise HTTPException(status_code=401, detail="Clé d'API manquante")

    api_key = db.scalar(
        select(ApiKey).where(
            ApiKey.key_hash == hash_key(key),
            ApiKey.revoked_at.is_(None),
        )
    )
    if api_key is None:
        raise HTTPException(status_code=401, detail="Clé d'API invalide ou révoquée")

    api_key.last_used_at = datetime.now(timezone.utc)
    db.commit()
    return api_key