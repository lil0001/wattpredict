import uuid
from datetime import datetime, timedelta, timezone

import numpy as np
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models.reading import HourlyAgg

client = TestClient(app)
PASSWORD = "motdepasse123"


def creer_utilisateur():
    email = f"{uuid.uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    return {"email": email,
            "headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}


def creer_organisation(user):
    r = client.post("/organizations", json={"name": "Entreprise"}, headers=user["headers"])
    return r.json()["id"]


def ajouter_membre(owner, org_id, membre):
    token = client.post(
        f"/organizations/{org_id}/invitations",
        json={"email": membre["email"], "role": "member"},
        headers=owner["headers"]).json()["token"]
    client.post("/invitations/accept", json={"token": token}, headers=membre["headers"])


def creer_compteur(user, org_id):
    h = user["headers"]
    b = client.post(f"/organizations/{org_id}/buildings",
                    json={"name": "Siege", "address": "Casablanca"}, headers=h)
    r = client.post(f"/organizations/{org_id}/meters",
                    json={"name": "Compteur", "building_id": b.json()["id"],
                          "tariff_id": None}, headers=h)
    return r.json()["id"]


def remplir_agregats(org_id, meter_id, weeks=8, pic=True):
    """Insère directement des agrégats horaires (8 semaines, profil périodique)."""
    rng = np.random.default_rng(0)
    t0 = datetime(2007, 1, 1, tzinfo=timezone.utc)
    rows = []
    for i in range(weeks * 168):
        ts = t0 + timedelta(hours=i)
        v = 1 + 0.5 * (ts.hour >= 18) + 0.2 * (ts.weekday() >= 5) + rng.normal(0, 0.05)
        if pic and i == weeks * 168 - 50:
            v = 10.0
        rows.append(HourlyAgg(meter_id=meter_id, ts=ts, organization_id=org_id,
                              avg_kw=float(v), kwh=float(v), n_points=60,
                              coverage=1.0, is_gap=False))
    with SessionLocal() as db:
        db.add_all(rows)
        db.commit()


def test_prevision_et_alertes():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    remplir_agregats(org_id, meter_id)
    base = f"/organizations/{org_id}/meters/{meter_id}"

    r = client.post(f"{base}/forecast/run", headers=owner["headers"])
    assert r.status_code == 200
    assert r.json()["forecast_rows"] == 24

    r = client.get(f"{base}/forecast", headers=owner["headers"])
    assert r.status_code == 200
    assert len(r.json()) == 24
    for p in r.json():
        assert p["lower_kw"] <= p["value_kw"] <= p["upper_kw"]
    client.put(f"/organizations/{org_id}/plan", json={"plan": "pro"},
               headers=owner["headers"])
    r = client.get(f"{base}/alerts", headers=owner["headers"])
    assert r.status_code == 200
    assert len(r.json()) >= 1
    assert "écarts-types" in r.json()[0]["explanation"]


def test_recalcul_ne_duplique_pas():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    remplir_agregats(org_id, meter_id, pic=False)
    base = f"/organizations/{org_id}/meters/{meter_id}"
    client.post(f"{base}/forecast/run", headers=owner["headers"])
    client.post(f"{base}/forecast/run", headers=owner["headers"])
    r = client.get(f"{base}/forecast", headers=owner["headers"])
    assert len(r.json()) == 24


def test_pas_assez_de_donnees():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    r = client.post(f"/organizations/{org_id}/meters/{meter_id}/forecast/run",
                    headers=owner["headers"])
    assert r.status_code == 400


def test_droits_et_isolation():
    owner = creer_utilisateur()
    membre = creer_utilisateur()
    autre = creer_utilisateur()
    org_id = creer_organisation(owner)
    ajouter_membre(owner, org_id, membre)
    meter_id = creer_compteur(owner, org_id)
    base = f"/organizations/{org_id}/meters/{meter_id}"

    # un membre peut lire mais pas lancer le calcul
    assert client.get(f"{base}/forecast", headers=membre["headers"]).status_code == 200
    assert client.post(f"{base}/forecast/run", headers=membre["headers"]).status_code == 403
    # un utilisateur d'une autre organisation : 404
    assert client.get(f"{base}/forecast", headers=autre["headers"]).status_code == 404
    assert client.get(f"{base}/alerts", headers=autre["headers"]).status_code == 404


def test_horizon_7d_selon_le_plan():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    base = f"/organizations/{org_id}/meters/{meter_id}"
    # plan Gratuit : refusé par le plan
    assert client.get(f"{base}/forecast?horizon=7d", headers=owner["headers"]).status_code == 403
    assert client.post(f"{base}/forecast/run?horizon=7d", headers=owner["headers"]).status_code == 403
    # plan Pro : autorisé, mais pas assez de données pour calculer
    client.put(f"/organizations/{org_id}/plan", json={"plan": "pro"}, headers=owner["headers"])
    assert client.post(f"{base}/forecast/run?horizon=7d", headers=owner["headers"]).status_code == 400
    assert client.get(f"{base}/forecast?horizon=7d", headers=owner["headers"]).json() == []