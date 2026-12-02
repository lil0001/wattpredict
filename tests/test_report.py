import uuid
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.main import app
from app.models.reading import Reading
from app.services.aggregation import run_aggregation

client = TestClient(app)
PASSWORD = "motdepasse123"
DEBUT = datetime(2024, 3, 10, 12, 0, tzinfo=timezone.utc)
TARIF = {"name": "Tarif standard", "price_peak": 1.5, "price_offpeak": 0.9,
         "peak_start": "06:00:00", "peak_end": "22:00:00"}


def creer_utilisateur():
    email = f"{uuid.uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    token = r.json()["access_token"]
    return {"email": email, "headers": {"Authorization": f"Bearer {token}"}}


def creer_organisation(user, pro=True):
    h = user["headers"]
    org_id = client.post("/organizations", json={"name": "Entreprise"}, headers=h).json()["id"]
    if pro:
        r = client.put(f"/organizations/{org_id}/plan", json={"plan": "pro"}, headers=h)
        assert r.status_code in (200, 204)
    return org_id


def creer_compteur(user, org_id, avec_tarif=True):
    h = user["headers"]
    building_id = client.post(
        f"/organizations/{org_id}/buildings", json={"name": "Siège"}, headers=h
    ).json()["id"]
    tariff_id = None
    if avec_tarif:
        tariff_id = client.post(
            f"/organizations/{org_id}/tariffs", json=TARIF, headers=h
        ).json()["id"]
    return client.post(
        f"/organizations/{org_id}/meters",
        json={"name": "Compteur", "building_id": building_id, "tariff_id": tariff_id},
        headers=h,
    ).json()["id"]


def mesurer_et_agreger(org_id, meter_id):
    """120 minutes à 6 kW : 6 kWh par heure, donc 12 kWh sur 2 heures."""
    with SessionLocal() as db:
        db.add_all([
            Reading(organization_id=org_id, meter_id=meter_id,
                    ts=DEBUT + timedelta(minutes=i), value_kw=6.0)
            for i in range(120)
        ])
        db.commit()
        run_aggregation(db, meter_id)


def test_rapport_mensuel_pro():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    mesurer_et_agreger(org_id, meter_id)

    r = client.get(f"/organizations/{org_id}/report?month=2024-03", headers=owner["headers"])
    assert r.status_code == 200
    data = r.json()
    assert data["month"] == "2024-03"
    assert data["totals"]["kwh_measured"] == pytest.approx(12.0)
    m = data["meters"][0]
    assert m["kwh_peak"] == pytest.approx(12.0)
    assert m["cost"] == pytest.approx(18.0)
    assert m["hours_with_data"] == 2
    assert m["missing_hours"] == 31 * 24 - 2
    assert m["anomalies"] == 0


def test_rapport_sans_tarif():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id, avec_tarif=False)
    mesurer_et_agreger(org_id, meter_id)

    r = client.get(f"/organizations/{org_id}/report?month=2024-03", headers=owner["headers"])
    assert r.status_code == 200
    assert r.json()["meters"][0]["cost"] is None
    assert r.json()["totals"]["meters_without_tariff"] == 1


def test_rapport_mois_par_defaut():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    mesurer_et_agreger(org_id, meter_id)

    r = client.get(f"/organizations/{org_id}/report", headers=owner["headers"])
    assert r.status_code == 200
    assert r.json()["month"] == "2024-03"


def test_rapport_sans_donnees():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    creer_compteur(owner, org_id)

    r = client.get(f"/organizations/{org_id}/report", headers=owner["headers"])
    assert r.status_code == 400


def test_rapport_mois_invalide():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)

    r = client.get(f"/organizations/{org_id}/report?month=2024-13", headers=owner["headers"])
    assert r.status_code == 422


def test_rapport_reserve_au_plan_pro():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner, pro=False)

    r = client.get(f"/organizations/{org_id}/report?month=2024-03", headers=owner["headers"])
    assert r.status_code == 403


def test_rapport_isolation():
    a = creer_utilisateur()
    b = creer_utilisateur()
    org_a = creer_organisation(a)

    r = client.get(f"/organizations/{org_a}/report?month=2024-03", headers=b["headers"])
    assert r.status_code == 404