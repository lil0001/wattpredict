"""Plans et limites. Les limites sont dans le code, pas dans la base."""
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.metering import Meter
from app.models.organization import Organization

PLANS = {
    "free": {"label": "Gratuit", "max_meters": 1,
             "horizons": ["24h"], "alerts": False, "reports": False},
    "pro": {"label": "Pro", "max_meters": 50,
            "horizons": ["24h", "7d"], "alerts": True, "reports": True},
}
HORIZONS = ("24h", "7d")


def get_limits(db: Session, org_id: int) -> dict:
    org = db.get(Organization, org_id)
    return PLANS.get(org.plan if org else "free", PLANS["free"])


def count_meters(db: Session, org_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(Meter).where(Meter.organization_id == org_id)
    )


def check_meter_quota(db: Session, org_id: int) -> None:
    limits = get_limits(db, org_id)
    if count_meters(db, org_id) >= limits["max_meters"]:
        raise HTTPException(
            status_code=403,
            detail=(f"Votre plan {limits['label']} est limité à "
                    f"{limits['max_meters']} compteur(s). Passez au plan Pro."),
        )


def check_horizon(db: Session, org_id: int, horizon: str) -> None:
    if horizon not in HORIZONS:
        raise HTTPException(status_code=400, detail="Horizon inconnu (24h ou 7d)")
    limits = get_limits(db, org_id)
    if horizon not in limits["horizons"]:
        raise HTTPException(
            status_code=403,
            detail=f"L'horizon {horizon} n'est pas inclus dans le plan {limits['label']}.",
        )


def check_alerts(db: Session, org_id: int) -> None:
    limits = get_limits(db, org_id)
    if not limits["alerts"]:
        raise HTTPException(
            status_code=403,
            detail=f"Les alertes d'anomalie ne sont pas incluses dans le plan {limits['label']}.",
        )


def check_reports(db: Session, org_id: int) -> None:
    limits = get_limits(db, org_id)
    if not limits["reports"]:
        raise HTTPException(
            status_code=403,
            detail=f"Les rapports mensuels ne sont pas inclus dans le plan {limits['label']}.",
        )