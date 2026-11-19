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


def creer_organisation(user, nom="Entreprise A"):
    r = client.post("/organizations", json={"name": nom}, headers=user["headers"])
    return r.json()["id"]


def inviter(user, org_id, email, role="member"):
    return client.post(
        f"/organizations/{org_id}/invitations",
        json={"email": email, "role": role},
        headers=user["headers"],
    )


def accepter(user, token):
    return client.post(
        "/invitations/accept", json={"token": token}, headers=user["headers"]
    )


def test_invitation_et_acceptation():
    owner = creer_utilisateur()
    invite = creer_utilisateur()
    org_id = creer_organisation(owner)

    r = inviter(owner, org_id, invite["email"])
    assert r.status_code == 201
    token = r.json()["token"]

    r = accepter(invite, token)
    assert r.status_code == 200
    assert r.json()["id"] == org_id
    assert r.json()["role"] == "member"

    r = client.get(f"/organizations/{org_id}/members", headers=owner["headers"])
    assert len(r.json()) == 2


def test_jeton_utilisable_une_seule_fois():
    owner = creer_utilisateur()
    invite = creer_utilisateur()
    org_id = creer_organisation(owner)
    token = inviter(owner, org_id, invite["email"]).json()["token"]

    assert accepter(invite, token).status_code == 200
    assert accepter(invite, token).status_code == 400


def test_mauvais_destinataire():
    owner = creer_utilisateur()
    invite = creer_utilisateur()
    autre = creer_utilisateur()
    org_id = creer_organisation(owner)
    token = inviter(owner, org_id, invite["email"]).json()["token"]

    assert accepter(autre, token).status_code == 403


def test_membre_ne_peut_pas_inviter():
    owner = creer_utilisateur()
    membre = creer_utilisateur()
    tiers = creer_utilisateur()
    org_id = creer_organisation(owner)
    token = inviter(owner, org_id, membre["email"]).json()["token"]
    accepter(membre, token)

    assert inviter(membre, org_id, tiers["email"]).status_code == 403


def test_admin_ne_peut_pas_inviter_un_admin():
    owner = creer_utilisateur()
    admin = creer_utilisateur()
    tiers = creer_utilisateur()
    org_id = creer_organisation(owner)
    token = inviter(owner, org_id, admin["email"], role="admin").json()["token"]
    accepter(admin, token)

    assert inviter(admin, org_id, tiers["email"], role="admin").status_code == 403
    assert inviter(admin, org_id, tiers["email"], role="member").status_code == 201


def test_annulation_invitation():
    owner = creer_utilisateur()
    invite = creer_utilisateur()
    org_id = creer_organisation(owner)
    r = inviter(owner, org_id, invite["email"])
    token = r.json()["token"]
    inv_id = r.json()["id"]

    r = client.delete(
        f"/organizations/{org_id}/invitations/{inv_id}", headers=owner["headers"]
    )
    assert r.status_code == 204
    assert accepter(invite, token).status_code == 400


def test_isolation_des_invitations():
    a = creer_utilisateur()
    b = creer_utilisateur()
    org_a = creer_organisation(a)

    r = client.get(f"/organizations/{org_a}/invitations", headers=b["headers"])
    assert r.status_code == 404