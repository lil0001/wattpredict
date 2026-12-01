"""Prévision à 7 jours sur la série journalière."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.ml.baseline import mae, temporal_split

FEATURES = ["dayofweek", "month", "lag7", "lag14", "roll7"]
MIN_DAYS = 56
QUANTILES = (0.1, 0.9)

DAILY_SQL = text("""
SELECT ts, CASE WHEN is_gap THEN NULL ELSE avg_kw END AS avg_kw
FROM daily_agg WHERE meter_id = :m ORDER BY ts
""")


def load_daily(db: Session, meter_id: int) -> pd.Series:
    rows = db.execute(DAILY_SQL, {"m": meter_id}).all()
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows, columns=["ts", "avg_kw"])
    idx = pd.to_datetime(df["ts"], utc=True)
    return pd.Series(df["avg_kw"].astype(float).to_numpy(), index=idx).asfreq("D")


def make_features(s: pd.Series) -> pd.DataFrame:
    # Horizon 7 j : tous les retards sont >= 7 jours (connus au moment de prévoir)
    past = s.shift(7)
    return pd.DataFrame({
        "dayofweek": s.index.day_of_week,
        "month": s.index.month,
        "lag7": past,
        "lag14": s.shift(14),
        "roll7": past.rolling(7, min_periods=4).mean(),
    }, index=s.index)


class DailyForecastModel:
    def fit(self, s: pd.Series) -> "DailyForecastModel":
        X, y = make_features(s)[FEATURES], s
        ok = y.notna()
        if ok.sum() < MIN_DAYS:
            raise ValueError(f"Pas assez de données (minimum {MIN_DAYS} jours valides)")
        kw = dict(max_iter=150, learning_rate=0.05, random_state=0)
        self.mean_ = HistGradientBoostingRegressor(**kw).fit(X[ok], y[ok])
        self.low_ = HistGradientBoostingRegressor(
            loss="quantile", quantile=QUANTILES[0], **kw).fit(X[ok], y[ok])
        self.high_ = HistGradientBoostingRegressor(
            loss="quantile", quantile=QUANTILES[1], **kw).fit(X[ok], y[ok])
        return self

    def predict(self, s: pd.Series, index: pd.DatetimeIndex) -> pd.DataFrame:
        full = pd.date_range(min(s.index.min(), index.min()),
                             max(s.index.max(), index.max()), freq="D", tz="UTC")
        X = make_features(s.reindex(full)).loc[index, FEATURES]
        value = self.mean_.predict(X).clip(min=0)
        low = np.minimum(self.low_.predict(X).clip(min=0), value)
        high = np.maximum(self.high_.predict(X), value)
        return pd.DataFrame({"value": value, "lower": low, "upper": high}, index=index)


def evaluate_daily(s: pd.Series, test_fraction: float = 0.2) -> dict:
    train, test = temporal_split(s, test_fraction)
    pred = DailyForecastModel().fit(train).predict(s, test.index)
    # baseline : moyenne par jour de la semaine
    prof = train.groupby(train.index.day_of_week).mean()
    base = pd.Series(prof.reindex(test.index.day_of_week).to_numpy(), index=test.index)
    return {"mae": mae(test, pred["value"]), "baseline_mae": mae(test, base),
            "n_test": int(test.notna().sum())}