"""Rapport mensuel : consommation mesurée, coût et anomalies par compteur."""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.forecast import Anomaly
from app.models.metering import Meter, Tariff
from app.models.reading import HourlyAgg


def month_range(month: str) -> tuple[datetime, datetime]:
    """'2024-03' -> (1er mars 00:00 UTC, 1er avril 00:00 UTC)."""
    try:
        year_s, month_s = month.split("-")
        year, mon = int(year_s), int(month_s)
        start = datetime(year, mon, 1, tzinfo=timezone.utc)
    except ValueError:
        raise ValueError("Mois invalide (format AAAA-MM)")
    end = datetime(year + (mon == 12), mon % 12 + 1, 1, tzinfo=timezone.utc)
    return start, end


def _r2(x):
    return None if x is None else round(x, 2)


def meter_report(db: Session, meter: Meter, tariff: Tariff | None,
                 start: datetime, end: datetime) -> dict:
    rows = db.execute(
        select(HourlyAgg.ts, HourlyAgg.kwh, HourlyAgg.is_gap)
        .where(HourlyAgg.meter_id == meter.id,
               HourlyAgg.ts >= start, HourlyAgg.ts < end)
    ).all()
    rows = [(ts, kwh, gap) for ts, kwh, gap in rows if kwh is not None]

    expected_hours = int((end - start).total_seconds() // 3600)
    kwh_total = sum(kwh for _, kwh, _ in rows)

    kwh_peak = kwh_off = cost = None
    if tariff is not None:
        kwh_peak = kwh_off = 0.0
        for ts, kwh, _ in rows:
            hour = ts.astimezone(timezone.utc).time()
            if tariff.peak_start <= hour < tariff.peak_end:
                kwh_peak += kwh
            else:
                kwh_off += kwh
        cost = kwh_peak * tariff.price_peak + kwh_off * tariff.price_offpeak

    anomalies = db.scalar(
        select(func.count()).select_from(Anomaly)
        .where(Anomaly.meter_id == meter.id,
               Anomaly.ts >= start, Anomaly.ts < end)
    )

    return {
        "meter_id": meter.id,
        "meter_name": meter.name,
        "kwh_measured": _r2(kwh_total),
        "kwh_peak": _r2(kwh_peak),
        "kwh_offpeak": _r2(kwh_off),
        "cost": _r2(cost),
        "hours_with_data": len(rows),
        "missing_hours": expected_hours - len(rows),
        "partial_hours": sum(1 for _, _, gap in rows if gap),
        "coverage": round(len(rows) / expected_hours, 3),
        "anomalies": anomalies,
    }