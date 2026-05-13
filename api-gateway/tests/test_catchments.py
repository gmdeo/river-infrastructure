from fastapi.testclient import TestClient
from river_api.main import app


def test_list_catchments_returns_seeded_rows():
    client = TestClient(app)
    r = client.get("/catchments")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, dict)
    assert "total" in data
    assert "page" in data
    assert "limit" in data
    assert "offset" in data
    assert "data" in data
    assert isinstance(data["data"], list)
    assert len(data["data"]) >= 3
    ids = {c["id"] for c in data["data"]}
    assert {"nadder", "avon", "thames"}.issubset(ids)


def test_list_catchments_with_pagination():
    client = TestClient(app)
    r = client.get("/catchments?page=1&limit=2")
    assert r.status_code == 200
    data = r.json()
    assert data["page"] == 1
    assert data["limit"] == 2
    assert data["offset"] == 0
    assert len(data["data"]) <= 2


def test_get_catchment_by_id():
    client = TestClient(app)
    r = client.get("/catchments/nadder")
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == "nadder"
    assert data["name"] == "River Nadder & Wylye"
    assert "bbox" in data
    assert "polygon_geojson" in data


def test_get_catchment_not_found():
    client = TestClient(app)
    r = client.get("/catchments/nonexistent")
    assert r.status_code == 404
    assert r.json()["detail"] == "Catchment not found"
