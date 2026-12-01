"""Coût prévu du mois : heures mesurées + estimation des heures restantes."""
from datetime import time

import pandas as pd

from app.ml.baseline import WeekHourBaseline

MIN_HOURS = 24 * 14  # au moins 2 semaines de données valides


def month_bounds(ts: pd.Timestamp) -> tuple[pd.Timestamp, pd.Timestamp]:
    start = ts.normalize().replace(day=1)
    end = (start + pd.Timedelta(days=32)).replace(day=1)
    return start, end


def estimate_month_cost(s: pd.Series, price_peak: float, price_offpeak: float,
                        peak_start: time, peak_end: time) -> dict:
    """`s` : série horaire en kW (NaN = trou). Le mois est celui de la dernière mesure."""
    if s.dropna().shape[0] < MIN_HOURS:
        raise ValueError(f"Pas assez de données (minimum {MIN_HOURS} heures valides)")

    last = s.index.max()
    start, end = month_bounds(last)
    idx = pd.date_range(start, end - pd.Timedelta(hours=1), freq="h", tz="UTC")

    expected = WeekHourBaseline().fit(s).predict(idx)
    measured = s.reindex(idx)
    is_measured = measured.notna() & (idx <= last)
    kw = measured.where(is_measured, expected)  # 1 h par ligne : kW = kWh

    peak = pd.Series([peak_start <= t.time() < peak_end for t in idx], index=idx)
    kwh_peak, kwh_off = float(kw[peak].sum()), float(kw[~peak].sum())
    cost_peak, cost_off = kwh_peak * price_peak, kwh_off * price_offpeak

    return {
        "month": f"{start:%Y-%m}",
        "last_measure": last.isoformat(),
        "kwh_total": round(kwh_peak + kwh_off, 2),
        "kwh_peak": round(kwh_peak, 2),
        "kwh_offpeak": round(kwh_off, 2),
        "cost_peak": round(cost_peak, 2),
        "cost_offpeak": round(cost_off, 2),
        "total_cost": round(cost_peak + cost_off, 2),
        "measured_kwh": round(float(kw[is_measured].sum()), 2),
        "estimated_kwh": round(float(kw[~is_measured].sum()), 2),
        "estimated_hours": int((~is_measured).sum()),
        "remaining_hours": int((idx > last).sum()),
    }