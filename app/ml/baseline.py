"""Prévision de référence : moyenne par (jour de la semaine, heure)."""
import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

MIN_HOURS = 24 * 14  # au moins 2 semaines de données

HOURLY_SQL = text("""
SELECT ts, CASE WHEN is_gap THEN NULL ELSE avg_kw END AS avg_kw
FROM hourly_agg WHERE meter_id = :m ORDER BY ts
""")


def load_hourly(db: Session, meter_id: int) -> pd.Series:
    """Série horaire d'un compteur. Les heures manquantes ou en trou restent NaN."""
    rows = db.execute(HOURLY_SQL, {"m": meter_id}).all()
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows, columns=["ts", "avg_kw"])
    idx = pd.to_datetime(df["ts"], utc=True)
    s = pd.Series(df["avg_kw"].astype(float).to_numpy(), index=idx)
    return s.asfreq("h")  # grille horaire complète, trous = NaN (rien n'est inventé)


def _week_hour(index: pd.DatetimeIndex) -> np.ndarray:
    return (index.dayofweek * 24 + index.hour).to_numpy()


class WeekHourBaseline:
    """Prévoit l'heure H par la moyenne des mêmes (jour de semaine, heure) du passé."""

    def fit(self, s: pd.Series) -> "WeekHourBaseline":
        s = s.dropna()
        if s.empty:
            raise ValueError("Aucune donnée pour entraîner la baseline")
        self.profile_ = s.groupby(_week_hour(s.index)).mean()
        self.global_mean_ = float(s.mean())
        return self

    def predict(self, index: pd.DatetimeIndex) -> pd.Series:
        values = self.profile_.reindex(_week_hour(index)).fillna(self.global_mean_)
        return pd.Series(values.to_numpy(), index=index)


def temporal_split(s: pd.Series, test_fraction: float = 0.2):
    """Découpe temporelle (jamais aléatoire) : le test est la fin de la série."""
    cut = int(len(s) * (1 - test_fraction))
    return s.iloc[:cut], s.iloc[cut:]


def mae(y: pd.Series, yhat: pd.Series) -> float:
    ok = ~(y.isna() | yhat.isna())
    return float(np.mean(np.abs(y[ok] - yhat[ok])))


def rmse(y: pd.Series, yhat: pd.Series) -> float:
    ok = ~(y.isna() | yhat.isna())
    return float(np.sqrt(np.mean((y[ok] - yhat[ok]) ** 2)))


def evaluate_baseline(s: pd.Series, test_fraction: float = 0.2) -> dict:
    if s.dropna().shape[0] < MIN_HOURS:
        raise ValueError(f"Pas assez de données (minimum {MIN_HOURS} heures valides)")
    train, test = temporal_split(s, test_fraction)
    model = WeekHourBaseline().fit(train)
    pred = model.predict(test.index)
    return {
        "mae": mae(test, pred),
        "rmse": rmse(test, pred),
        "n_train": int(train.notna().sum()),
        "n_test": int(test.notna().sum()),
        "test_start": test.index.min().isoformat(),
        "test_end": test.index.max().isoformat(),
    }