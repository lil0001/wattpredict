import logging
from datetime import datetime, timezone

from sqlalchemy import select, text

from app.core.plans import PLANS
from app.db import SessionLocal
from app.models.metering import Meter
from app.models.organization import Organization
from app.models.reading import HourlyAgg
from app.services.aggregation import run_aggregation
from app.services.forecasting import run_forecast, run_forecast_7d
from app.worker import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.ping")
def ping() -> str:
    return "pong"


@celery_app.task(name="app.tasks.db_check")
def db_check() -> dict:
    with SessionLocal() as db:
        db.execute(text("SELECT 1"))
    return {"db": "ok", "at": datetime.now(timezone.utc).isoformat()}


@celery_app.task(name="app.tasks.nightly_heartbeat")
def nightly_heartbeat() -> str:
    logger.info("Tâche nocturne exécutée (heartbeat)")
    return "ok"


@celery_app.task(name="app.tasks.aggregate_meter")
def aggregate_meter(meter_id: int | None = None) -> dict:
    """Agrège un compteur (ou tous si meter_id est None)."""
    with SessionLocal() as db:
        result = run_aggregation(db, meter_id)
    logger.info("Agrégation terminée : %s", result)
    return result


@celery_app.task(name="app.tasks.forecast_all")
def forecast_all() -> dict:
    """Recalcule prévisions 24 h (tous les plans) et 7 j (plan Pro seulement)."""
    results = {}
    with SessionLocal() as db:
        meter_ids = db.scalars(select(HourlyAgg.meter_id).distinct()).all()
        for meter_id in meter_ids:
            org = db.scalar(
                select(Organization)
                .join(Meter, Meter.organization_id == Organization.id)
                .where(Meter.id == meter_id)
            )
            horizons = PLANS.get(org.plan if org else "free", PLANS["free"])["horizons"]

            try:
                results[f"{meter_id}-24h"] = run_forecast(db, meter_id)
            except ValueError as exc:
                results[f"{meter_id}-24h"] = {"skipped": str(exc)}

            if "7d" in horizons:
                try:
                    results[f"{meter_id}-7d"] = run_forecast_7d(db, meter_id)
                except ValueError as exc:
                    results[f"{meter_id}-7d"] = {"skipped": str(exc)}
    logger.info("Prévisions nocturnes : %s", results)
    return results