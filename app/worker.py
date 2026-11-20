from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery(
    "wattpredict",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks"],
)

celery_app.conf.update(
    timezone="Africa/Casablanca",
    enable_utc=True,
    task_track_started=True,
)

# Tâches planifiées (la tâche nocturne réelle viendra en semaine 4)
celery_app.conf.beat_schedule = {
    "nightly-heartbeat": {
        "task": "app.tasks.nightly_heartbeat",
        "schedule": crontab(hour=2, minute=0),
    },
    "nightly-aggregation": {
        "task": "app.tasks.aggregate_meter",
        "schedule": crontab(hour=2, minute=30),
    },
    "nightly-forecast": {
        "task": "app.tasks.forecast_all",
        "schedule": crontab(hour=3, minute=0),
    },
}