from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import get_membership
from app.core.lookup import get_in_org
from app.db import get_db
from app.ml.baseline import load_hourly
from app.models.metering import Meter, Tariff
from app.models.organization import Membership
from app.services.cost import estimate_month_cost

router = APIRouter(prefix="/organizations/{org_id}/meters/{meter_id}",
                   tags=["cost"])


@router.get("/cost")
def get_cost(
    org_id: int,
    meter_id: int,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    meter = get_in_org(db, Meter, org_id, meter_id, "Compteur")
    if meter.tariff_id is None:
        raise HTTPException(status_code=400, detail="Aucun tarif associé à ce compteur")
    tariff = get_in_org(db, Tariff, org_id, meter.tariff_id, "Tarif")
    try:
        return estimate_month_cost(load_hourly(db, meter_id), tariff.price_peak,
                                   tariff.price_offpeak, tariff.peak_start,
                                   tariff.peak_end)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))