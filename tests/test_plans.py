import uuid

from fastapi.testclient import TestClient

from app.main import app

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


def creer_batiment(user, org_id):
    r = client.post(f"/organizations/{org_id}/buildings",
                    json={"name": "Siege", "address": "Casablanca"},
                    headers=user["headers"])
    return r.json()["id"]


def creer_compteur(user, org_id, building_id):
    return client.post(
        f"/organizations/{org_id}/meters",
        json={"name": "Compteur", "building_id": building_id, "tariff_id": None},
        headers=user["headers"])


def changer_plan(user, org_id, plan):
    return client.put(f"/organizations/{org_id}/plan", json={"plan": plan},
                      headers=user["headers"])


def test_plan_par_defaut_gratuit():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    r = client.get(f"/organizations/{org_id}", headers=owner["headers"])
    assert r.json()["plan"] == "free"


def test_limite_de_compteurs_gratuit():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    b = creer_batiment(owner, org_id)
    assert creer_compteur(owner, org_id, b).status_code == 201
    r = creer_compteur(owner, org_id, b)
    assert r.status_code == 403
    assert "Gratuit" in r.json()["detail"]


def test_pro_autorise_plusieurs_compteurs():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    b = creer_batiment(owner, org_id)
    assert changer_plan(owner, org_id, "pro").status_code == 200
    for _ in range(3):
        assert creer_compteur(owner, org_id, b).status_code == 201


def test_alertes_reservees_au_plan_pro():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    b = creer_batiment(owner, org_id)
    meter_id = creer_compteur(owner, org_id, b).json()["id"]
    url = f"/organizations/{org_id}/meters/{meter_id}/alerts"

    assert client.get(url, headers=owner["headers"]).status_code == 403
    changer_plan(owner, org_id, "pro")
    assert client.get(url, headers=owner["headers"]).status_code == 200


def test_horizon_7_jours_refuse_en_gratuit():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    b = creer_batiment(owner, org_id)
    meter_id = creer_compteur(owner, org_id, b).json()["id"]
    base = f"/organizations/{org_id}/meters/{meter_id}/forecast"

    assert client.get(f"{base}?horizon=24h", headers=owner["headers"]).status_code == 200
    assert client.get(f"{base}?horizon=7d", headers=owner["headers"]).status_code == 403
    assert client.get(f"{base}?horizon=1y", headers=owner["headers"]).status_code == 400


def test_seul_le_proprietaire_change_le_plan():
    owner = creer_utilisateur()
    membre = creer_utilisateur()
    autre = creer_utilisateur()
    org_id = creer_organisation(owner)
    ajouter_membre(owner, org_id, membre)

    assert changer_plan(membre, org_id, "pro").status_code == 403
    assert changer_plan(autre, org_id, "pro").status_code == 404
    assert changer_plan(owner, org_id, "enterprise").status_code == 422


def test_retrograder_refuse_si_trop_de_compteurs():
    owner = creer_utilisateur()
    org_id = creer_organisation(owner)
    b = creer_batiment(owner, org_id)
    changer_plan(owner, org_id, "pro")
    creer_compteur(owner, org_id, b)
    creer_compteur(owner, org_id, b)

    assert changer_plan(owner, org_id, "free").status_code == 409