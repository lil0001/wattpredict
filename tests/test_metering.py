import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
PASSWORD = "motdepasse123"

TARIF = {
    "name": "Tarif standard",
    "price_peak": 1.5,
    "price_offpeak": 0.9,
    "peak_start": "06:00:00",
    "peak_end": "22:00:00",
}


def creer_utilisateur():
    email = f"{uuid.uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    token = r.json()["access_token"]
    return {"email": email, "headers": {"Authorization": f"Bearer {token}"}}


def creer_organisation(user):
    r = client.post("/organizations", json={"name": "Entreprise"}, headers=user["headers"])
    return r.json()["id"]


def ajouter_membre(owner, org_id, membre):
    token = client.post(
        f"/organizations/{org_id}/invitations",
        json={"email": membre["email"], "role": "member"},
        headers=owner["headers"],
    ).json()["token"]
    client.post("/invitations/accept", json={"token": token}, headers=membre["headers"])


def creer_batiment(user, org_id, nom="Siège"):
    return client.post(
        f"/organizations/{org_id}/buildings",
        json={"name": nom, "address": "Casablanca"},
        headers=user["headers"],
    )


def creer_compteur(user, org_id, building_id, tariff_id=None):
    return client.post(
        f"/organizations/{org_id}/meters",
        json={"name": "Compteur principal", "building_id": building_id, "tariff_id": tariff_id},
        headers=user["headers"],
    )


def test_flux_complet():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    h = owner["headers"]

    r = creer_batiment(owner, org_id)
    assert r.status_code == 201
    building_id = r.json()["id"]

    r = client.post(f"/organizations/{org_id}/tariffs", json=TARIF, headers=h)
    assert r.status_code == 201
    tariff_id = r.json()["id"]

    r = creer_compteur(owner, org_id, building_id, tariff_id)
    assert r.status_code == 201
    meter_id = r.json()["id"]
    assert r.json()["building_id"] == building_id

    r = client.get(f"/organizations/{org_id}/meters", headers=h)
    assert len(r.json()) == 1

    r = client.put(
        f"/organizations/{org_id}/meters/{meter_id}",
        json={"name": "Compteur renommé", "building_id": building_id, "tariff_id": None},
        headers=h,
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Compteur renommé"
    assert r.json()["tariff_id"] is None


def test_membre_en_lecture_seule():
    owner = creer_utilisateur()
    membre = creer_utilisateur()
    org_id = creer_organisation(owner)
    ajouter_membre(owner, org_id, membre)
    creer_batiment(owner, org_id)

    r = client.get(f"/organizations/{org_id}/buildings", headers=membre["headers"])
    assert r.status_code == 200
    assert len(r.json()) == 1

    assert creer_batiment(membre, org_id, "Autre").status_code == 403


def test_isolation_des_batiments():
    a = creer_utilisateur()
    b = creer_utilisateur()
    org_a = creer_organisation(a)
    building_a = creer_batiment(a, org_a).json()["id"]

    r = client.get(f"/organizations/{org_a}/buildings", headers=b["headers"])
    assert r.status_code == 404
    r = client.get(f"/organizations/{org_a}/buildings/{building_a}", headers=b["headers"])
    assert r.status_code == 404
    assert creer_batiment(b, org_a).status_code == 404


def test_compteur_avec_batiment_d_une_autre_organisation():
    a = creer_utilisateur()
    b = creer_utilisateur()
    org_a = creer_organisation(a)
    org_b = creer_organisation(b)
    building_a = creer_batiment(a, org_a).json()["id"]

    assert creer_compteur(b, org_b, building_a).status_code == 404

    building_b = creer_batiment(b, org_b).json()["id"]
    tariff_a = client.post(
        f"/organizations/{org_a}/tariffs", json=TARIF, headers=a["headers"]
    ).json()["id"]
    assert creer_compteur(b, org_b, building_b, tariff_a).status_code == 404


def test_tarif_heures_invalides():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    mauvais = {**TARIF, "peak_start": "22:00:00", "peak_end": "06:00:00"}

    r = client.post(f"/organizations/{org_id}/tariffs", json=mauvais, headers=owner["headers"])
    assert r.status_code == 422


def test_suppression_batiment_avec_compteurs():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    h = owner["headers"]
    building_id = creer_batiment(owner, org_id).json()["id"]
    meter_id = creer_compteur(owner, org_id, building_id).json()["id"]

    r = client.delete(f"/organizations/{org_id}/buildings/{building_id}", headers=h)
    assert r.status_code == 409

    client.delete(f"/organizations/{org_id}/meters/{meter_id}", headers=h)
    r = client.delete(f"/organizations/{org_id}/buildings/{building_id}", headers=h)
    assert r.status_code == 204