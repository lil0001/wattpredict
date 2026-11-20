import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
PASSWORD = "motdepasse123"

CSV = b"ts,value_kw\n2007-01-01 00:00:00,1.2\n2007-01-01 00:01:00,1.3\n"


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


def creer_compteur(user, org_id):
    h = user["headers"]
    b = client.post(f"/organizations/{org_id}/buildings",
                    json={"name": "Siege", "address": "Casablanca"}, headers=h)
    r = client.post(f"/organizations/{org_id}/meters",
                    json={"name": "Compteur", "building_id": b.json()["id"],
                          "tariff_id": None}, headers=h)
    return r.json()["id"]


def creer_cle(user, org_id):
    r = client.post(f"/organizations/{org_id}/api-keys",
                    json={"name": "test"}, headers=user["headers"])
    return r.json()["key"], r.json()["id"]


def lot(meter_id, n=2, base_minute=0):
    return {
        "meter_id": meter_id,
        "readings": [
            {"ts": f"2007-01-01T{(base_minute + i) // 60:02d}:{(base_minute + i) % 60:02d}:00Z",
             "value_kw": 1.0 + i}
            for i in range(n)
        ],
    }


def test_batch_et_doublons():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    cle, _ = creer_cle(owner, org_id)
    h = {"X-API-Key": cle}

    r = client.post("/readings/batch", json=lot(meter_id), headers=h)
    assert r.status_code == 201
    assert r.json() == {"received": 2, "inserted": 2, "duplicates_ignored": 0}

    r = client.post("/readings/batch", json=lot(meter_id), headers=h)
    assert r.status_code == 201
    assert r.json() == {"received": 2, "inserted": 0, "duplicates_ignored": 2}


def test_batch_sans_cle_ou_cle_revoquee():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)

    assert client.post("/readings/batch", json=lot(meter_id)).status_code == 401

    cle, key_id = creer_cle(owner, org_id)
    client.delete(f"/organizations/{org_id}/api-keys/{key_id}", headers=owner["headers"])
    r = client.post("/readings/batch", json=lot(meter_id), headers={"X-API-Key": cle})
    assert r.status_code == 401


def test_batch_isolation_compteur_autre_organisation():
    a = creer_utilisateur()
    b = creer_utilisateur()
    org_a = creer_organisation(a)
    org_b = creer_organisation(b)
    meter_a = creer_compteur(a, org_a)
    cle_b, _ = creer_cle(b, org_b)

    r = client.post("/readings/batch", json=lot(meter_a), headers={"X-API-Key": cle_b})
    assert r.status_code == 404


def test_batch_validation():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    cle, _ = creer_cle(owner, org_id)
    h = {"X-API-Key": cle}

    negatif = {"meter_id": meter_id,
               "readings": [{"ts": "2007-01-01T00:00:00Z", "value_kw": -1}]}
    assert client.post("/readings/batch", json=negatif, headers=h).status_code == 422

    trop = {"meter_id": meter_id,
            "readings": [{"ts": "2007-01-01T00:00:00Z", "value_kw": 1}] * 1001}
    assert client.post("/readings/batch", json=trop, headers=h).status_code == 422

    vide = {"meter_id": meter_id, "readings": []}
    assert client.post("/readings/batch", json=vide, headers=h).status_code == 422


def test_import_csv_droits_et_isolation():
    owner = creer_utilisateur()
    membre = creer_utilisateur()
    autre = creer_utilisateur()
    org_id = creer_organisation(owner)
    org_autre = creer_organisation(autre)
    ajouter_membre(owner, org_id, membre)
    meter_id = creer_compteur(owner, org_id)
    url = f"/organizations/{org_id}/meters/{meter_id}/import"
    fichier = {"file": ("m.csv", CSV, "text/csv")}

    # le propriétaire peut importer
    r = client.post(url, files=fichier, headers=owner["headers"])
    assert r.status_code == 200
    assert r.json()["inserted"] == 2

    # un membre n'a pas le droit
    r = client.post(url, files={"file": ("m.csv", CSV, "text/csv")}, headers=membre["headers"])
    assert r.status_code == 403

    # un utilisateur d'une autre organisation : 404
    r = client.post(url, files={"file": ("m.csv", CSV, "text/csv")}, headers=autre["headers"])
    assert r.status_code == 404

    # compteur de l'organisation A appelé via l'organisation B : 404
    url_croise = f"/organizations/{org_autre}/meters/{meter_id}/import"
    r = client.post(url_croise, files={"file": ("m.csv", CSV, "text/csv")},
                    headers=autre["headers"])
    assert r.status_code == 404


def test_import_csv_colonnes_invalides():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    meter_id = creer_compteur(owner, org_id)
    url = f"/organizations/{org_id}/meters/{meter_id}/import"

    r = client.post(url, files={"file": ("m.csv", b"a,b\n1,2\n", "text/csv")},
                    headers=owner["headers"])
    assert r.status_code == 400