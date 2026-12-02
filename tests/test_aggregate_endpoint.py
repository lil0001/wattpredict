import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.db import SessionLocal
from app.main import app
from app.models.reading import HourlyAgg, Reading

client = TestClient(app)
PASSWORD = "motdepasse123"
DEBUT = datetime(2024, 3, 10, 12, 0, tzinfo=timezone.utc)


def creer_utilisateur():
    email = f"{uuid.uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    token = r.json()["access_token"]
    return {"email": email, "headers": {"Authorization": f"Bearer {token}"}}


def creer_compteur(user):
    h = user["headers"]
    org_id = client.post("/organizations", json={"name": "Entreprise"}, headers=h).json()["id"]
    building_id = client.post(
        f"/organizations/{org_id}/buildings", json={"name": "Siège"}, headers=h
    ).json()["id"]
    meter_id = client.post(
        f"/organizations/{org_id}/meters",
        json={"name": "Compteur", "building_id": building_id},
        headers=h,
    ).json()["id"]
    return org_id, meter_id


def inserer_mesures(org_id, meter_id, minutes=120, valeur=6.0):
    with SessionLocal() as db:
        db.add_all([
            Reading(organization_id=org_id, meter_id=meter_id,
                    ts=DEBUT + timedelta(minutes=i), value_kw=valeur)
            for i in range(minutes)
        ])
        db.commit()


def test_agregation_via_api():
    owner = creer_utilisateur()
    org_id, meter_id = creer_compteur(owner)
    inserer_mesures(org_id, meter_id)

    r = client.post(f"/organizations/{org_id}/meters/{meter_id}/aggregate",
                    headers=owner["headers"])
    assert r.status_code == 200
    assert r.json()["hourly_rows"] == 2
    assert r.json()["daily_rows"] == 1

    with SessionLocal() as db:
        n = db.scalar(select(func.count()).select_from(HourlyAgg)
                      .where(HourlyAgg.meter_id == meter_id))
    assert n == 2

    # idempotent : on peut relancer sans doublons
    r = client.post(f"/organizations/{org_id}/meters/{meter_id}/aggregate",
                    headers=owner["headers"])
    assert r.status_code == 200


def test_un_membre_ne_peut_pas_agreger():
    owner = creer_utilisateur()
    membre = creer_utilisateur()
    org_id, meter_id = creer_compteur(owner)
    token = client.post(
        f"/organizations/{org_id}/invitations",
        json={"email": membre["email"], "role": "member"},
        headers=owner["headers"],
    ).json()["token"]
    client.post("/invitations/accept", json={"token": token}, headers=membre["headers"])

    r = client.post(f"/organizations/{org_id}/meters/{meter_id}/aggregate",
                    headers=membre["headers"])
    assert r.status_code == 403


def test_isolation_de_l_agregation():
    a = creer_utilisateur()
    b = creer_utilisateur()
    org_a, meter_a = creer_compteur(a)

    r = client.post(f"/organizations/{org_a}/meters/{meter_a}/aggregate",
                    headers=b["headers"])
    assert r.status_code == 404