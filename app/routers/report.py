from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import get_membership
from app.core.plans import check_reports
from app.db import get_db
from app.models.metering import Meter, Tariff
from app.models.organization import Membership
from app.models.reading import HourlyAgg
from app.services.report import meter_report, month_range

router = APIRouter(prefix="/organizations/{org_id}", tags=["report"])


@router.get("/report")
def monthly_report(
    org_id: int,
    month: str | None = Query(
        default=None,
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
        description="Mois au format AAAA-MM (par défaut : dernier mois agrégé)",
    ),
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    check_reports(db, org_id)

    if month is None:
        last = db.scalar(
            select(func.max(HourlyAgg.ts)).where(HourlyAgg.organization_id == org_id)
        )
        if last is None:
            raise HTTPException(
                status_code=400,
                detail="Aucune donnée agrégée : lancez l'agrégation d'un compteur.",
            )
        month = f"{last.astimezone(timezone.utc):%Y-%m}"

    start, end = month_range(month)
    meters = db.scalars(
        select(Meter).where(Meter.organization_id == org_id).order_by(Meter.id)
    ).all()

    items = []
    for meter in meters:
        tariff = db.get(Tariff, meter.tariff_id) if meter.tariff_id else None
        if tariff is not None and tariff.organization_id != org_id:
            tariff = None
        items.append(meter_report(db, meter, tariff, start, end))

    costs = [i["cost"] for i in items if i["cost"] is not None]
    return {
        "organization_id": org_id,
        "month": month,
        "period_start": start.isoformat(),
        "period_end": end.isoformat(),
        "meters": items,
        "totals": {
            "kwh_measured": round(sum(i["kwh_measured"] for i in items), 2),
            "cost": round(sum(costs), 2) if costs else None,
            "anomalies": sum(i["anomalies"] for i in items),
            "meters_without_tariff": sum(1 for i in items if i["cost"] is None),
        },
        "note": ("Les heures sans mesure ne sont pas estimées (voir missing_hours). "
                 "L'estimation du mois complet est fournie par /cost."),
    }