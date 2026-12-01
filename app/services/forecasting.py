"""Calcule la prévision 24 h et les anomalies d'un compteur."""
import pandas as pd
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.ml.baseline import load_hourly
from app.ml.model import MIN_HOURS, ForecastModel, detect_anomalies
from app.models.forecast import Anomaly, Forecast
from app.models.metering import Meter
from app.ml.daily import MIN_DAYS, DailyForecastModel, load_daily

HORIZON = "24h"
HOLDOUT = 168  # les 7 derniers jours servent à détecter les anomalies


def run_forecast(db: Session, meter_id: int) -> dict:
    meter = db.get(Meter, meter_id)
    if meter is None:
        raise ValueError("Compteur introuvable")
    s = load_hourly(db, meter_id)
    if s.dropna().shape[0] < MIN_HOURS + HOLDOUT:
        raise ValueError(
            f"Pas assez de données (minimum {MIN_HOURS + HOLDOUT} heures valides)")

    # 1) Anomalies : modèle entraîné sans la dernière semaine, résidus sur cette semaine
    recent = s.iloc[-HOLDOUT:]
    check = ForecastModel().fit(s.iloc[:-HOLDOUT])
    pred = check.predict(s, recent.index)
    ok = recent.notna()
    sigma = float((recent[ok] - pred["value"][ok]).std())
    anomalies = detect_anomalies(recent, pred["value"], sigma) if sigma > 0 else []

    # 2) Prévision des 24 h qui suivent la dernière mesure
    model = ForecastModel().fit(s)
    futur = pd.date_range(s.index.max() + pd.Timedelta(hours=1), periods=24,
                          freq="h", tz="UTC")
    fc = model.predict(s, futur)

    db.execute(delete(Forecast).where(Forecast.meter_id == meter_id,
                                      Forecast.horizon == HORIZON))
    db.add_all([
        Forecast(organization_id=meter.organization_id, meter_id=meter_id,
                 horizon=HORIZON, target_ts=ts.to_pydatetime(),
                 value_kw=float(r.value), lower_kw=float(r.lower),
                 upper_kw=float(r.upper))
        for ts, r in fc.iterrows()
    ])
    for a in anomalies:
        stmt = insert(Anomaly).values(
            organization_id=meter.organization_id, meter_id=meter_id,
            ts=a["ts"].to_pydatetime(), actual_kw=a["actual_kw"],
            expected_kw=a["expected_kw"], residual_kw=a["residual_kw"],
            explanation=a["explanation"])
        db.execute(stmt.on_conflict_do_update(
            index_elements=["meter_id", "ts"],
            set_={"actual_kw": a["actual_kw"], "expected_kw": a["expected_kw"],
                  "residual_kw": a["residual_kw"],
                  "explanation": a["explanation"]}))
    db.commit()
    return {"forecast_rows": len(fc), "anomalies": len(anomalies),
            "sigma": round(sigma, 4), "forecast_from": futur[0].isoformat()}

def run_forecast_7d(db: Session, meter_id: int) -> dict:
    meter = db.get(Meter, meter_id)
    if meter is None:
        raise ValueError("Compteur introuvable")
    s = load_daily(db, meter_id)
    if s.dropna().shape[0] < MIN_DAYS:
        raise ValueError(f"Pas assez de données (minimum {MIN_DAYS} jours valides)")

    model = DailyForecastModel().fit(s)
    futur = pd.date_range(s.index.max() + pd.Timedelta(days=1), periods=7,
                          freq="D", tz="UTC")
    fc = model.predict(s, futur)

    db.execute(delete(Forecast).where(Forecast.meter_id == meter_id,
                                      Forecast.horizon == "7d"))
    db.add_all([
        Forecast(organization_id=meter.organization_id, meter_id=meter_id,
                 horizon="7d", target_ts=ts.to_pydatetime(),
                 value_kw=float(r.value), lower_kw=float(r.lower),
                 upper_kw=float(r.upper))
        for ts, r in fc.iterrows()
    ])
    db.commit()
    return {"forecast_rows": len(fc), "forecast_from": futur[0].isoformat()}