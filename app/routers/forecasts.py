from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import get_membership, require_roles
from app.core.lookup import get_in_org
from app.core.plans import check_alerts, check_horizon
from app.core.roles import ADMIN, OWNER
from app.db import get_db
from app.models.forecast import Anomaly, Forecast
from app.models.metering import Meter
from app.models.organization import Membership
from app.services.forecasting import run_forecast, run_forecast_7d

router = APIRouter(prefix="/organizations/{org_id}/meters/{meter_id}",
                   tags=["forecasts"])


class ForecastOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    horizon: str
    target_ts: datetime
    value_kw: float
    lower_kw: float
    upper_kw: float
    created_at: datetime


class AnomalyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    ts: datetime
    actual_kw: float
    expected_kw: float
    residual_kw: float
    explanation: str


@router.post("/forecast/run")
def compute_forecast(
    org_id: int,
    meter_id: int,
    horizon: str = "24h",
    membership: Membership = Depends(require_roles(OWNER, ADMIN)),
    db: Session = Depends(get_db),
):
    get_in_org(db, Meter, org_id, meter_id, "Compteur")
    check_horizon(db, org_id, horizon)
    try:
        if horizon == "7d":
            return run_forecast_7d(db, meter_id)
        return run_forecast(db, meter_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/forecast", response_model=list[ForecastOut])
def get_forecast(
    org_id: int,
    meter_id: int,
    horizon: str = "24h",
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    get_in_org(db, Meter, org_id, meter_id, "Compteur")
    check_horizon(db, org_id, horizon)
    return db.scalars(
        select(Forecast)
        .where(Forecast.organization_id == org_id,
               Forecast.meter_id == meter_id,
               Forecast.horizon == horizon)
        .order_by(Forecast.target_ts)
    ).all()


@router.get("/alerts", response_model=list[AnomalyOut])
def get_alerts(
    org_id: int,
    meter_id: int,
    limit: int = 100,
    membership: Membership = Depends(get_membership),
    db: Session = Depends(get_db),
):
    get_in_org(db, Meter, org_id, meter_id, "Compteur")
    check_alerts(db, org_id)
    return db.scalars(
        select(Anomaly)
        .where(Anomaly.organization_id == org_id, Anomaly.meter_id == meter_id)
        .order_by(Anomaly.ts.desc())
        .limit(min(limit, 500))
    ).all()