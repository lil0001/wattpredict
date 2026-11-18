from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session


def get_in_org(db: Session, model, org_id: int, obj_id: int, label: str):
    obj = db.scalar(
        select(model).where(model.id == obj_id, model.organization_id == org_id)
    )
    if obj is None:
        raise HTTPException(status_code=404, detail=f"{label} introuvable")
    return obj