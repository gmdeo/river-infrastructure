import os
import time
import json
from io import BytesIO
from celery import Celery
import psycopg2
from psycopg2.extras import Json
from minio import Minio
from minio.error import S3Error

celery_app = Celery(
    "river_worker",
    broker=os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0"),
    backend=os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/1"),
)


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


def _update_job(job_id: str, status: str, progress: int, message: str, log: list, results=None, orientation=None, artifacts=None):
    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE analysis_jobs
                SET status=%s, progress=%s, message=%s, log=%s, results=%s, orientation=%s, artifacts=%s,
                    completed_at=CASE WHEN %s='complete' THEN NOW() ELSE completed_at END
                WHERE id=%s
                """,
                (
                    status,
                    progress,
                    message,
                    Json(log),
                    Json(results) if results is not None else None,
                    orientation,
                    Json(artifacts) if artifacts is not None else None,
                    status,
                    job_id,
                ),
            )
        conn.commit()


def _minio_client():
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    access_key = os.getenv("MINIO_ACCESS_KEY", os.getenv("MINIO_ROOT_USER", "minioadmin"))
    secret_key = os.getenv("MINIO_SECRET_KEY", os.getenv("MINIO_ROOT_PASSWORD", "minioadmin"))
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)


def _ensure_bucket(client: Minio, bucket: str):
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)


def _put_json(client: Minio, bucket: str, key: str, payload: dict):
    data = json.dumps(payload, indent=2).encode("utf-8")
    stream = BytesIO(data)
    client.put_object(
        bucket,
        key,
        stream,
        length=stream.getbuffer().nbytes,
        content_type="application/json",
    )


@celery_app.task(name="river_worker.ping")
def ping():
    return "pong"


def _synthetic_results():
    # Minimal placeholder result payload, derived from mock data contract
    return {
        "summary": {
            "catchment": "River Nadder & Wylye",
            "area_ha": 15600,
            "segmentsAnalyzed": 145,
            "maxRiskPercent": 182,
            "avgRiskPercent": 74,
            "hotspotCount": 5,
            "totalPointSources": 9,
            "avgFlow": 0.56,
            "ecoliGrade": "C",
            "flowModelR2": 0.84,
        },
        "segments": [],
        "pointSources": [],
        "slurryTanks": [],
    }


def _synthetic_geojson():
    return {"type": "FeatureCollection", "features": []}


@celery_app.task(name="river_worker.run_analysis")
def run_analysis(job_id: str):
    log = []
    stages = [
        (
            "downloading",
            18,
            "Downloading Open River Network…",
            ["INFO: Downloaded Open River Network (14.2 MB)"],
        ),
        (
            "delineating",
            38,
            "Delineating subcatchments…",
            ["INFO: Built directed river graph (145 nodes, 144 edges)"],
        ),
        (
            "loads",
            60,
            "Calculating agricultural loads…",
            ["INFO: Flow model R²=0.84 for this catchment"],
        ),
        (
            "detection",
            82,
            "Running detection models…",
            ["INFO: Detected 3 candidate tanks (>0.75 confidence)"],
        ),
        (
            "exporting",
            96,
            "Propagating risk downstream & exporting…",
            ["INFO: Wrote risk_map.geojson"],
        ),
    ]

    for status, progress, message, new_logs in stages:
        log.extend(new_logs)
        # Set orientation during delineating stage
        if status == "delineating":
            orientation = "downstream"  # In real implementation, this would be derived from the river graph
            _update_job(job_id, status, progress, message, log, orientation=orientation)
        else:
            _update_job(job_id, status, progress, message, log)
        time.sleep(0.1)

    results = _synthetic_results()

    # Attempt to write artifacts to MinIO (best-effort)
    minio_disabled = os.getenv("MINIO_DISABLED", "false").lower() == "true"
    artifacts = None
    if not minio_disabled:
        try:
            client = _minio_client()
            bucket = os.getenv("MINIO_BUCKET_RESULTS", "river-results")
            _ensure_bucket(client, bucket)
            geojson_key = f"jobs/{job_id}/risk_map.geojson"
            summary_key = f"jobs/{job_id}/summary.json"
            _put_json(client, bucket, geojson_key, _synthetic_geojson())
            _put_json(client, bucket, summary_key, results["summary"])
            # Store artifacts separately from results
            artifacts = {
                "bucket": bucket,
                "risk_map_geojson": geojson_key,
                "summary_json": summary_key,
            }
            log.append("INFO: Stored artifacts to object store")
        except (S3Error, Exception):
            log.append("WARN: Failed to store artifacts to object store")

    _update_job(
        job_id,
        "complete",
        100,
        "Analysis complete",
        log + ["INFO: Done in 8.4s (synthetic)"],
        results,
        orientation="downstream",  # Preserve orientation from delineation
        artifacts=artifacts,
    )
    return {"job_id": job_id, "status": "complete"}
