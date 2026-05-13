from fastapi.testclient import TestClient
from river_api.main import app


def test_start_analysis_returns_job_id():
    client = TestClient(app)
    payload = {
        "catchment_id": "nadder",
        "catchment_url": None,
        "models": ["risk-map"],
        "config": {"pollutant": "P"}
    }
    r = client.post("/analysis/start", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert "job_id" in body
