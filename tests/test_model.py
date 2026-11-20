import numpy as np
import pandas as pd
import pytest

from app.ml.model import ForecastModel, detect_anomalies, evaluate_model


def serie(weeks=10, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2007-01-01", periods=weeks * 168, freq="h", tz="UTC")
    vals = [1 + 0.5 * (t.hour >= 18) + 0.2 * (t.dayofweek >= 5) for t in idx]
    return pd.Series(np.array(vals) + rng.normal(0, 0.1, len(idx)), index=idx)


def test_evaluation_retourne_les_metriques():
    r = evaluate_model(serie())
    for cle in ("mae", "rmse", "baseline_mae", "interval_coverage", "sigma"):
        assert cle in r
    assert r["mae"] < 0.3


def test_intervalle_coherent():
    s = serie()
    model = ForecastModel().fit(s.iloc[:-168])
    pred = model.predict(s, s.index[-168:])
    assert (pred["lower"] <= pred["value"]).all()
    assert (pred["value"] <= pred["upper"]).all()


def test_couverture_raisonnable():
    r = evaluate_model(serie())
    assert 0.5 <= r["interval_coverage"] <= 1.0


def test_les_trous_ne_cassent_pas_le_modele():
    s = serie()
    s.iloc[100:130] = float("nan")
    assert evaluate_model(s)["mae"] < 0.3


def test_prevision_dans_le_futur():
    s = serie()
    futur = pd.date_range(s.index.max() + pd.Timedelta(hours=1), periods=24,
                          freq="h", tz="UTC")
    pred = ForecastModel().fit(s).predict(s, futur)
    assert len(pred) == 24
    assert not pred.isna().any().any()


def test_anomalie_detectee():
    idx = pd.date_range("2007-01-01", periods=48, freq="h", tz="UTC")
    attendu = pd.Series(1.0, index=idx)
    reel = attendu.copy()
    reel.iloc[10] = 5.0
    res = detect_anomalies(reel, attendu, sigma=0.2)
    assert len(res) == 1
    assert res[0]["residual_kw"] == pytest.approx(4.0)
    assert "au-dessus" in res[0]["explanation"]


def test_pas_assez_de_donnees():
    with pytest.raises(ValueError):
        ForecastModel().fit(serie(1))