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


def test_status_returns_message_and_log():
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

    message = "Downloading Open River Network…"
    log = ["INFO: Downloaded Open River Network (14.2 MB)"]
    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE analysis_jobs SET status=%s, progress=%s, message=%s, log=%s WHERE id=%s",
                ("downloading", 18, message, Json(log), job_id),
            )
        conn.commit()

    r2 = client.get(f"/analysis/{job_id}/status")
    assert r2.status_code == 200
    body = r2.json()
    assert body["status"] == "downloading"
    assert body["progress"] == 18
    assert body["message"] == message
    assert body["log"] == log
