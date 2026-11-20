import pandas as pd
import pytest

from app.ml.baseline import (WeekHourBaseline, evaluate_baseline, mae, rmse,
                             temporal_split)


def serie(weeks=8):
    idx = pd.date_range("2007-01-01", periods=weeks * 168, freq="h", tz="UTC")
    vals = [1 + 0.5 * (t.hour >= 18) + 0.2 * (t.dayofweek >= 5) for t in idx]
    return pd.Series(vals, index=idx)


def test_baseline_parfaite_sur_serie_periodique():
    r = evaluate_baseline(serie())
    assert r["mae"] < 1e-9
    assert r["rmse"] < 1e-9


def test_les_trous_sont_ignores():
    s = serie()
    s.iloc[10:30] = float("nan")
    r = evaluate_baseline(s)
    assert r["mae"] < 1e-9
    assert r["n_train"] < int(len(s) * 0.8)


def test_decoupe_temporelle():
    train, test = temporal_split(serie(), 0.25)
    assert train.index.max() < test.index.min()
    assert len(train) + len(test) == len(serie())


def test_valeur_inconnue_utilise_la_moyenne_globale():
    s = serie().iloc[:24]  # un seul jour de la semaine
    model = WeekHourBaseline().fit(s)
    futur = pd.date_range("2007-01-03", periods=3, freq="h", tz="UTC")
    pred = model.predict(futur)
    assert pred.iloc[0] == pytest.approx(s.mean())


def test_metriques():
    y = pd.Series([1.0, 2.0, 3.0])
    yhat = pd.Series([1.0, 2.0, 5.0])
    assert mae(y, yhat) == pytest.approx(2 / 3)
    assert rmse(y, yhat) == pytest.approx((4 / 3) ** 0.5)


def test_pas_assez_de_donnees():
    with pytest.raises(ValueError):
        evaluate_baseline(serie(1))
