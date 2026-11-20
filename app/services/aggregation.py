"""Agrégation des mesures brutes en hourly_agg et daily_agg."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.orm import Session

MIN_COVERAGE = 0.8  # en dessous, l'heure / le jour est marqué is_gap

HOURLY_SQL = text("""
INSERT INTO hourly_agg
    (meter_id, ts, organization_id, avg_kw, kwh, n_points, coverage, is_gap)
SELECT meter_id,
       date_trunc('hour', ts) AS h,
       organization_id,
       avg(value_kw),
       sum(value_kw) / 60.0,
       count(*),
       least(count(*) / 60.0, 1.0),
       (count(*) / 60.0) < :min_cov
FROM readings
WHERE (CAST(:meter_id AS integer) IS NULL OR meter_id = :meter_id)
  AND (CAST(:t_start AS timestamptz) IS NULL OR ts >= :t_start)
  AND (CAST(:t_end AS timestamptz) IS NULL OR ts < :t_end)
GROUP BY meter_id, organization_id, h
ON CONFLICT (meter_id, ts) DO UPDATE SET
    avg_kw = EXCLUDED.avg_kw,
    kwh = EXCLUDED.kwh,
    n_points = EXCLUDED.n_points,
    coverage = EXCLUDED.coverage,
    is_gap = EXCLUDED.is_gap
""")

DAILY_SQL = text("""
INSERT INTO daily_agg
    (meter_id, ts, organization_id, avg_kw, kwh, n_points, coverage, is_gap)
SELECT meter_id,
       date_trunc('day', ts) AS d,
       organization_id,
       sum(kwh) * 60.0 / sum(n_points),
       sum(kwh),
       sum(n_points),
       least(sum(n_points) / 1440.0, 1.0),
       (sum(n_points) / 1440.0) < :min_cov
FROM hourly_agg
WHERE (CAST(:meter_id AS integer) IS NULL OR meter_id = :meter_id)
  AND (CAST(:t_start AS timestamptz) IS NULL OR ts >= :t_start)
  AND (CAST(:t_end AS timestamptz) IS NULL OR ts < :t_end)
GROUP BY meter_id, organization_id, d
ON CONFLICT (meter_id, ts) DO UPDATE SET
    avg_kw = EXCLUDED.avg_kw,
    kwh = EXCLUDED.kwh,
    n_points = EXCLUDED.n_points,
    coverage = EXCLUDED.coverage,
    is_gap = EXCLUDED.is_gap
""")


def _floor_day(dt: datetime) -> datetime:
    dt = dt.astimezone(timezone.utc)
    return dt.replace(hour=0, minute=0, second=0, microsecond=0)


def run_aggregation(db: Session, meter_id: int | None = None,
                    start: datetime | None = None,
                    end: datetime | None = None) -> dict:
    """Recalcule les agrégats (idempotent). Sans bornes : tout l'historique.

    Les bornes sont alignées sur des jours entiers pour ne jamais
    écraser une heure ou un jour avec des données partielles."""
    if start is not None:
        start = _floor_day(start)
    if end is not None:
        end = _floor_day(end) + timedelta(days=1)

    params = {"meter_id": meter_id, "t_start": start, "t_end": end,
              "min_cov": MIN_COVERAGE}
    hourly = db.execute(HOURLY_SQL, params).rowcount
    daily = db.execute(DAILY_SQL, params).rowcount
    db.commit()
    return {"hourly_rows": hourly, "daily_rows": daily}