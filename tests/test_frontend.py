from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_page_accueil_servie():
    r = client.get("/app/")
    assert r.status_code == 200
    assert "WattPredict" in r.text