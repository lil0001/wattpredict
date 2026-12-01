import uuid
from datetime import datetime, time, timedelta, timezone

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models.reading import HourlyAgg
from app.services.cost import estimate_month_cost

client = TestClient(app)
PASSWORD = "motdepasse123"
TARIF = {"name": "Tarif standard", "price_peak": 1.5, "price_offpeak": 0.9,
         "peak_start": "06:00:00", "peak_end": "22:00:00"}


def serie(weeks=8, valeur=1.0):
    idx = pd.date_range("2007-01-01", periods=weeks * 168, freq="h", tz="UTC")
    return pd.Series(valeur, index=idx)


def test_cout_serie_constante():
    # février 2007 = 672 h ; 16 h pleines x 28 j = 448 kWh x 1,5 + 224 kWh x 0,9
    r = estimate_month_cost(serie(), 1.5, 0.9, time(6), time(22))
    assert r["month"] == "2007-02"
    assert r["kwh_peak"] == pytest.approx(448)
    assert r["kwh_offpeak"] == pytest.approx(224)
    assert r["total_cost"] == pytest.approx(873.6)


def test_les_trous_sont_estimes_et_signales():
    s = serie()
    s.iloc[-30:-20] = float("nan")  # 10 h manquantes dans la partie mesurée
    r = estimate_month_cost(s, 1.5, 0.9, time(6), time(22))
    assert r["total_cost"] == pytest.approx(873.6)
    assert r["estimated_hours"] >= 10


def test_pas_assez_de_donnees():
    with pytest.raises(ValueError):
        estimate_month_cost(serie(1), 1.5, 0.9, time(6), time(22))


def creer_utilisateur():
    email = f"{uuid.uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def creer_compteur(user, avec_tarif):
    h = user["headers"]
    org = client.post("/organizations", json={"name": "Entreprise"}, headers=h).json()["id"]
    b = client.post(f"/organizations/{org}/buildings",
                    json={"name": "Siege", "address": "Casablanca"}, headers=h).json()["id"]
    tarif = None
    if avec_tarif:
        tarif = client.post(f"/organizations/{org}/tariffs", json=TARIF,
                            headers=h).json()["id"]
    m = client.post(f"/organizations/{org}/meters",
                    json={"name": "Compteur", "building_id": b, "tariff_id": tarif},
                    headers=h).json()["id"]
    return org, m


def remplir(org, meter, weeks=8):
    t0 = datetime(2007, 1, 1, tzinfo=timezone.utc)
    with SessionLocal() as db:
        db.add_all([
            HourlyAgg(meter_id=meter, ts=t0 + timedelta(hours=i), organization_id=org,
                      avg_kw=1.0, kwh=1.0, n_points=60, coverage=1.0, is_gap=False)
            for i in range(weeks * 168)])
        db.commit()


def test_endpoint_cout():
    user = creer_utilisateur()
    org, meter = creer_compteur(user, avec_tarif=True)
    remplir(org, meter)
    r = client.get(f"/organizations/{org}/meters/{meter}/cost", headers=user["headers"])
    assert r.status_code == 200
    assert r.json()["total_cost"] == pytest.approx(873.6)


def test_cout_sans_tarif_ou_autre_organisation():
    user, autre = creer_utilisateur(), creer_utilisateur()
    org, meter = creer_compteur(user, avec_tarif=False)
    url = f"/organizations/{org}/meters/{meter}/cost"
    assert client.get(url, headers=user["headers"]).status_code == 400
    assert client.get(url, headers=autre["headers"]).status_code == 404