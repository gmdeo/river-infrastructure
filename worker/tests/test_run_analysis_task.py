import os
import json
import psycopg2
from psycopg2.extras import Json
from river_worker.app import run_analysis


def _db_conn():
    db_host = os.getenv("DB_HOST") or os.getenv("POSTGRES_HOST", "localhost")
    db_port = int(os.getenv("DB_PORT") or os.getenv("POSTGRES_PORT", "5432"))
    db_name = os.getenv("DB_NAME") or os.getenv("POSTGRES_DB", "riverintel")
    db_user = os.getenv("DB_USER") or os.getenv("POSTGRES_USER", "river")
    db_password = os.getenv("DB_PASSWORD") or os.getenv("POSTGRES_PASSWORD", "riverpass")
    return psycopg2.connect(
        host=db_host,
        port=db_port,
        dbname=db_name,
        user=db_user,
        password=db_password,
    )


def _parse_json(value):
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str):
        return json.loads(value)
    return value


def _create_job():
    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO analysis_jobs (catchment_id, status, progress, models, config) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                ("nadder", "queued", 0, Json(["risk-map"]), Json({"pollutant": "P"})),
            )
            job_id = str(cur.fetchone()[0])
        conn.commit()
    return job_id


def test_run_analysis_updates_job_and_results():
    job_id = _create_job()
    result = run_analysis(job_id)
    assert result["job_id"] == job_id

    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT status, progress, results, message, log FROM analysis_jobs WHERE id=%s",
                (job_id,),
            )
            row = cur.fetchone()

    status, progress, results, message, log = row
    results = _parse_json(results)
    log = _parse_json(log)

    assert status == "complete"
    assert progress == 100
    assert message == "Analysis complete"
    assert isinstance(log, list)
    assert results is not None
    assert "summary" in results
