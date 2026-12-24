from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_database_connection():
    response = client.get("/health/database")

    assert response.status_code == 200
    assert response.json()["status"] == "connected"