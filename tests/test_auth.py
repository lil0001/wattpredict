import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
PASSWORD = "motdepasse123"


def nouvel_email():
    return f"{uuid.uuid4().hex[:8]}@test.com"


def test_inscription_connexion_me():
    email = nouvel_email()

    r = client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert r.status_code == 201

    r = client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert r.status_code == 409

    r = client.post("/auth/login", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200
    token = r.json()["access_token"]

    r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.json()["email"] == email


def test_mauvais_mot_de_passe():
    email = nouvel_email()
    client.post("/auth/register", json={"email": email, "password": PASSWORD})

    r = client.post("/auth/login", data={"username": email, "password": "faux12345"})
    assert r.status_code == 401