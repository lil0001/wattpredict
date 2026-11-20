"""Modèle de prévision (24 h), intervalle de prévision et détection d'anomalies."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from app.ml.baseline import (WeekHourBaseline, mae, rmse, temporal_split)

FEATURES = ["hour", "dayofweek", "month", "lag24", "lag168", "roll24"]
MIN_HOURS = 24 * 21  # au moins 3 semaines de données valides
QUANTILES = (0.1, 0.9)  # intervalle de prévision à 80 %


def make_features(s: pd.Series) -> pd.DataFrame:
    """Variables explicatives. Tous les retards sont >= 24 h : ils sont connus
    au moment de prévoir les 24 prochaines heures. Les trous restent NaN."""
    past = s.shift(24)
    return pd.DataFrame({
        "hour": s.index.hour,
        "dayofweek": s.index.dayofweek,
        "month": s.index.month,
        "lag24": past,
        "lag168": s.shift(168),
        "roll24": past.rolling(24, min_periods=12).mean(),
    }, index=s.index)


class ForecastModel:
    """Valeur centrale + bornes basse/haute (régression par quantiles)."""

    def fit(self, s: pd.Series) -> "ForecastModel":
        X, y = make_features(s)[FEATURES], s
        ok = y.notna()
        if ok.sum() < MIN_HOURS:
            raise ValueError(f"Pas assez de données (minimum {MIN_HOURS} heures valides)")
        self.mean_ = HistGradientBoostingRegressor(
            max_iter=200, learning_rate=0.05, random_state=0).fit(X[ok], y[ok])
        self.low_ = HistGradientBoostingRegressor(
            loss="quantile", quantile=QUANTILES[0], max_iter=200,
            learning_rate=0.05, random_state=0).fit(X[ok], y[ok])
        self.high_ = HistGradientBoostingRegressor(
            loss="quantile", quantile=QUANTILES[1], max_iter=200,
            learning_rate=0.05, random_state=0).fit(X[ok], y[ok])
        return self

    def predict(self, s: pd.Series, index: pd.DatetimeIndex) -> pd.DataFrame:
        """Prévision aux heures `index` (peut dépasser la fin de `s`)."""
        full = pd.date_range(min(s.index.min(), index.min()),
                             max(s.index.max(), index.max()), freq="h", tz="UTC")
        X = make_features(s.reindex(full)).loc[index, FEATURES]
        value = self.mean_.predict(X).clip(min=0)
        low = np.minimum(self.low_.predict(X).clip(min=0), value)
        high = np.maximum(self.high_.predict(X), value)
        return pd.DataFrame({"value": value, "lower": low, "upper": high}, index=index)


def detect_anomalies(actual: pd.Series, expected: pd.Series,
                     sigma: float, k: float = 3.0) -> list[dict]:
    """Résidu = réel - prévu. Alerte si |résidu| > k écarts-types."""
    residual = (actual - expected).dropna()
    out = []
    for ts, r in residual[residual.abs() > k * sigma].items():
        sens = "au-dessus" if r > 0 else "en dessous"
        out.append({
            "ts": ts,
            "actual_kw": float(actual[ts]),
            "expected_kw": float(expected[ts]),
            "residual_kw": float(r),
            "explanation": (
                f"{ts:%Y-%m-%d %H:%M} : consommation de {actual[ts]:.2f} kW "
                f"pour {expected[ts]:.2f} kW attendus, soit {abs(r):.2f} kW "
                f"{sens} de la prévision ({abs(r) / sigma:.1f} écarts-types)."),
        })
    return out


def evaluate_model(s: pd.Series, test_fraction: float = 0.2) -> dict:
    """Compare le modèle à la baseline sur la même découpe temporelle."""
    train, test = temporal_split(s, test_fraction)
    model = ForecastModel().fit(train)
    pred = model.predict(s, test.index)

    base = WeekHourBaseline().fit(train).predict(test.index)
    model_mae, base_mae = mae(test, pred["value"]), mae(test, base)

    ok = test.notna()
    inside = (test[ok] >= pred["lower"][ok]) & (test[ok] <= pred["upper"][ok])
    sigma = float((test[ok] - pred["value"][ok]).std())
    anomalies = detect_anomalies(test, pred["value"], sigma)
    return {
        "mae": model_mae,
        "rmse": rmse(test, pred["value"]),
        "baseline_mae": base_mae,
        "improvement_pct": 100 * (base_mae - model_mae) / base_mae,
        "interval_coverage": float(inside.mean()),  # visé : environ 0.80
        "sigma": sigma,
        "n_anomalies": len(anomalies),
        "n_test": int(ok.sum()),
    }