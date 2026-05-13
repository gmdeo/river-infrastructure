from fastapi.testclient import TestClient
from river_api.main import app


def test_list_analysis_jobs_empty():
    client = TestClient(app)
    r = client.get("/analysis")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, dict)
    assert "total" in data
    assert "page" in data
    assert "limit" in data
    assert "offset" in data
    assert "data" in data
    assert isinstance(data["data"], list)
    # May be empty initially
    assert data["total"] >= 0


def test_list_analysis_jobs_with_pagination():
    client = TestClient(app)
    r = client.get("/analysis?page=1&limit=10")
    assert r.status_code == 200
    data = r.json()
    assert data["page"] == 1
    assert data["limit"] == 10
    assert data["offset"] == 0
    assert len(data["data"]) <= 10


def test_list_analysis_jobs_with_offset():
    client = TestClient(app)
    r = client.get("/analysis?offset=0&limit=5")
    assert r.status_code == 200
    data = r.json()
    assert data["offset"] == 0
    assert data["limit"] == 5
    assert len(data["data"]) <= 5