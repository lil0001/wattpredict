import logging
from datetime import datetime, timezone

from sqlalchemy import select, text

from app.db import SessionLocal
from app.models.reading import HourlyAgg
from app.services.aggregation import run_aggregation
from app.services.forecasting import run_forecast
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
    """Recalcule prévisions et anomalies de tous les compteurs qui ont des agrégats."""
    results = {}
    with SessionLocal() as db:
        for meter_id in db.scalars(select(HourlyAgg.meter_id).distinct()).all():
            try:
                results[meter_id] = run_forecast(db, meter_id)
            except ValueError as exc:
                results[meter_id] = {"skipped": str(exc)}
    logger.info("Prévisions nocturnes : %s", results)
    return results