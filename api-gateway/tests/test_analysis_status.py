from fastapi.testclient import TestClient
from river_api.main import app


def test_analysis_status_not_found():
    client = TestClient(app)
    r = client.get("/analysis/00000000-0000-0000-0000-000000000000/status")
    assert r.status_code == 404
