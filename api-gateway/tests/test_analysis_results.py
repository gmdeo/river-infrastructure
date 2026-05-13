from fastapi.testclient import TestClient
from river_api.main import app
from river_api.settings import settings
import psycopg2
from psycopg2.extras import Json


def _db_conn():
    return psycopg2.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
    )


def test_results_not_ready_returns_409():
    client = TestClient(app)
    payload = {
        "catchment_id": "nadder",
        "catchment_url": None,
        "models": ["risk-map"],
        "config": {"pollutant": "P"},
    }
    r = client.post("/analysis/start", json=payload)
    assert r.status_code == 200
    job_id = r.json()["job_id"]

    r2 = client.get(f"/analysis/{job_id}/results")
    assert r2.status_code == 409


def test_results_returns_stored_results():
    client = TestClient(app)
    payload = {
        "catchment_id": "nadder",
        "catchment_url": None,
        "models": ["risk-map"],
        "config": {"pollutant": "P"},
    }
    r = client.post("/analysis/start", json=payload)
    assert r.status_code == 200
    job_id = r.json()["job_id"]

    results = {"summary": {"catchment": "nadder"}, "segments": []}
    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE analysis_jobs SET status='complete', progress=100, results=%s WHERE id=%s",
                (Json(results), job_id),
            )
        conn.commit()

    r2 = client.get(f"/analysis/{job_id}/results")
    assert r2.status_code == 200
    body = r2.json()
    assert body["job_id"] == job_id
    assert body["results"] == results
