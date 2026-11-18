import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
PASSWORD = "motdepasse123"


def creer_utilisateur():
    email = f"{uuid.uuid4().hex[:8]}@test.com"
    client.post("/auth/register", json={"email": email, "password": PASSWORD})
    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    token = r.json()["access_token"]
    return {"email": email, "headers": {"Authorization": f"Bearer {token}"}}


def creer_organisation(user):
    r = client.post("/organizations", json={"name": "Entreprise A"}, headers=user["headers"])
    return r.json()["id"]


def creer_cle(user, org_id, nom="Compteur 1"):
    return client.post(
        f"/organizations/{org_id}/api-keys", json={"name": nom}, headers=user["headers"]
    )


def test_creation_et_utilisation_cle():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)

    r = creer_cle(owner, org_id)
    assert r.status_code == 201
    cle = r.json()["key"]
    assert cle.startswith("wp_")

    r = client.get("/integration/ping", headers={"X-API-Key": cle})
    assert r.status_code == 200
    assert r.json()["organization_id"] == org_id


def test_cle_absente_ou_fausse():
    assert client.get("/integration/ping").status_code == 401
    r = client.get("/integration/ping", headers={"X-API-Key": "wp_fausse"})
    assert r.status_code == 401


def test_cle_revoquee():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    r = creer_cle(owner, org_id)
    cle, key_id = r.json()["key"], r.json()["id"]

    r = client.delete(
        f"/organizations/{org_id}/api-keys/{key_id}", headers=owner["headers"]
    )
    assert r.status_code == 204
    assert client.get("/integration/ping", headers={"X-API-Key": cle}).status_code == 401


def test_membre_ne_peut_pas_creer_de_cle():
    owner = creer_utilisateur()
    membre = creer_utilisateur()
    org_id = creer_organisation(owner)

    token = client.post(
        f"/organizations/{org_id}/invitations",
        json={"email": membre["email"], "role": "member"},
        headers=owner["headers"],
    ).json()["token"]
    client.post("/invitations/accept", json={"token": token}, headers=membre["headers"])

    assert creer_cle(membre, org_id).status_code == 403


def test_la_liste_ne_montre_pas_la_cle():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    creer_cle(owner, org_id)

    r = client.get(f"/organizations/{org_id}/api-keys", headers=owner["headers"])
    assert r.status_code == 200
    assert len(r.json()) == 1
    assert "key" not in r.json()[0]
    assert "key_hash" not in r.json()[0]


def test_isolation_des_cles():
    a = creer_utilisateur()
    b = creer_utilisateur()
    org_a = creer_organisation(a)

    assert creer_cle(b, org_a).status_code == 404
    r = client.get(f"/organizations/{org_a}/api-keys", headers=b["headers"])
    assert r.status_code == 404