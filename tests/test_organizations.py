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


def test_creation_organisation_proprietaire():
    u = creer_utilisateur()
    r = client.post("/organizations", json={"name": "Entreprise A"}, headers=u["headers"])
    assert r.status_code == 201
    assert r.json()["role"] == "owner"
    assert r.json()["plan"] == "free"

    r = client.get("/organizations", headers=u["headers"])
    assert len(r.json()) == 1


def test_isolation_entre_organisations():
    a = creer_utilisateur()
    b = creer_utilisateur()
    org_a = client.post(
        "/organizations", json={"name": "Entreprise A"}, headers=a["headers"]
    ).json()["id"]

    assert client.get(f"/organizations/{org_a}", headers=b["headers"]).status_code == 404
    assert (
        client.get(f"/organizations/{org_a}/members", headers=b["headers"]).status_code
        == 404
    )
    assert client.get("/organizations", headers=b["headers"]).json() == []


def test_sans_connexion():
    assert client.get("/organizations").status_code == 401