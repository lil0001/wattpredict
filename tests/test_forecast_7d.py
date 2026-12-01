import uuid
from datetime import datetime, timedelta, timezone

import numpy as np
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models.reading import DailyAgg

client = TestClient(app)
PASSWORD = "motdepasse123"


def creer_utilisateur():
    email = f"{uuid.uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def creer_organisation_et_compteur(user):
    h = user["headers"]
    org_id = client.post("/organizations", json={"name": "Entreprise"}, headers=h).json()["id"]
    b = client.post(f"/organizations/{org_id}/buildings",
                    json={"name": "Siege", "address": "Casablanca"}, headers=h).json()["id"]
    m = client.post(f"/organizations/{org_id}/meters",
                    json={"name": "Compteur", "building_id": b, "tariff_id": None},
                    headers=h).json()["id"]
    return org_id, m


def passer_en_pro(user, org_id):
    client.put(f"/organizations/{org_id}/plan", json={"plan": "pro"},
               headers=user["headers"])


def remplir_jours(org_id, meter_id, weeks=10):
    rng = np.random.default_rng(0)
    t0 = datetime(2007, 1, 1, tzinfo=timezone.utc)
    rows = []
    for i in range(weeks * 7):
        ts = t0 + timedelta(days=i)
        v = 1.0 + 0.4 * (ts.weekday() >= 5) + rng.normal(0, 0.05)
        rows.append(DailyAgg(meter_id=meter_id, ts=ts, organization_id=org_id,
                             avg_kw=float(v), kwh=float(v * 24), n_points=1440,
                             coverage=1.0, is_gap=False))
    with SessionLocal() as db:
        db.add_all(rows)
        db.commit()


def test_prevision_7_jours_pro():
    owner = creer_utilisateur()
    org_id, meter_id = creer_organisation_et_compteur(owner)
    passer_en_pro(owner, org_id)
    remplir_jours(org_id, meter_id)
    base = f"/organizations/{org_id}/meters/{meter_id}"

    r = client.post(f"{base}/forecast/run?horizon=7d", headers=owner["headers"])
    assert r.status_code == 200
    assert r.json()["forecast_rows"] == 7

    r = client.get(f"{base}/forecast?horizon=7d", headers=owner["headers"])
    assert r.status_code == 200
    assert len(r.json()) == 7
    for p in r.json():
        assert p["lower_kw"] <= p["value_kw"] <= p["upper_kw"]


def test_recalcul_7_jours_sans_doublon():
    owner = creer_utilisateur()
    org_id, meter_id = creer_organisation_et_compteur(owner)
    passer_en_pro(owner, org_id)
    remplir_jours(org_id, meter_id)
    base = f"/organizations/{org_id}/meters/{meter_id}"
    client.post(f"{base}/forecast/run?horizon=7d", headers=owner["headers"])
    client.post(f"{base}/forecast/run?horizon=7d", headers=owner["headers"])
    r = client.get(f"{base}/forecast?horizon=7d", headers=owner["headers"])
    assert len(r.json()) == 7


def test_7_jours_refuse_en_gratuit_meme_avec_donnees():
    owner = creer_utilisateur()
    org_id, meter_id = creer_organisation_et_compteur(owner)
    remplir_jours(org_id, meter_id)
    base = f"/organizations/{org_id}/meters/{meter_id}"
    assert client.post(f"{base}/forecast/run?horizon=7d",
                       headers=owner["headers"]).status_code == 403


def test_7_jours_pas_assez_de_donnees():
    owner = creer_utilisateur()
    org_id, meter_id = creer_organisation_et_compteur(owner)
    passer_en_pro(owner, org_id)
    r = client.post(f"/organizations/{org_id}/meters/{meter_id}/forecast/run?horizon=7d",
                    headers=owner["headers"])
    assert r.status_code == 400