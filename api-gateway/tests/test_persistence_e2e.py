"""
End-to-end tests for results and artifacts persistence.

Tests the complete flow: Worker → Postgres → MinIO → API Endpoint
"""

import os
import pytest
import time
import json
from fastapi.testclient import TestClient
from river_api.main import app
from river_api.settings import settings
import psycopg2
from psycopg2.extras import Json
from minio import Minio
from minio.error import S3Error
import io


def _db_conn():
    """Create a database connection."""
    return psycopg2.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
    )


def _minio_client():
    """Create a MinIO client using environment variables."""
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    access_key = os.getenv(
        "MINIO_ACCESS_KEY",
        os.getenv("MINIO_ROOT_USER", "minioadmin")
    )
    secret_key = os.getenv(
        "MINIO_SECRET_KEY",
        os.getenv("MINIO_ROOT_PASSWORD", "minioadmin")
    )
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)


def _cleanup_job(job_id: str):
    """Clean up a test job from database and MinIO."""
    # Delete from database
    with _db_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM analysis_jobs WHERE id = %s", (job_id,))
        conn.commit()
    
    # Delete from MinIO (best effort)
    try:
        client = _minio_client()
        bucket = "river-results"
        if client.bucket_exists(bucket):
            try:
                client.remove_object(bucket, f"jobs/{job_id}/risk_map.geojson")
                client.remove_object(bucket, f"jobs/{job_id}/summary.json")
            except S3Error:
                pass
    except Exception:
        pass


def test_results_not_ready_returns_409():
    """Test that results endpoint returns 409 when job is not complete."""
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

    try:
        r2 = client.get(f"/analysis/{job_id}/results")
        assert r2.status_code == 409
        assert "not ready" in r2.json()["detail"]
    finally:
        _cleanup_job(job_id)


def test_results_returns_stored_results():
    """Test that results endpoint returns stored results from database."""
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

    try:
        results = {
            "summary": {
                "catchment": "nadder",
                "area_ha": 28500,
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
    finally:
        _cleanup_job(job_id)


def test_artifacts_persisted_to_minio_and_postgres():
    """Test that artifacts are stored to MinIO and metadata to Postgres."""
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

    try:
        # Simulate worker behavior: store artifacts to MinIO
        client_minio = _minio_client()
        bucket = "river-results"
        
        # Ensure bucket exists
        if not client_minio.bucket_exists(bucket):
            client_minio.make_bucket(bucket)
        
        # Store test artifacts
        geojson_data = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"risk": 0.8},
                    "geometry": {"type": "Point", "coordinates": [-1.92, 51.08]}
                }
            ]
        }
        
        summary_data = {
            "catchment": "nadder",
            "area_ha": 28500,
            "totalRisk": 1.2
        }
        
        geojson_key = f"jobs/{job_id}/risk_map.geojson"
        summary_key = f"jobs/{job_id}/summary.json"
        
        # Upload to MinIO
        geojson_bytes = json.dumps(geojson_data, indent=2).encode('utf-8')
        summary_bytes = json.dumps(summary_data, indent=2).encode('utf-8')
        
        client_minio.put_object(
            bucket,
            geojson_key,
            io.BytesIO(geojson_bytes),
            len(geojson_bytes),
            content_type="application/json"
        )
        
        client_minio.put_object(
            bucket,
            summary_key,
            io.BytesIO(summary_bytes),
            len(summary_bytes),
            content_type="application/json"
        )
        
        # Store artifacts metadata in Postgres
        artifacts = {
            "bucket": bucket,
            "risk_map_geojson": geojson_key,
            "summary_json": summary_key
        }
        
        with _db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """UPDATE analysis_jobs 
                       SET status='complete', progress=100, 
                       results=%s, artifacts=%s 
                       WHERE id=%s""",
                    (Json({"summary": summary_data}), Json(artifacts), job_id),
                )
            conn.commit()
        
        # Verify MinIO storage
        geojson_response = client_minio.get_object(bucket, geojson_key)
        stored_geojson = json.loads(geojson_response.data.decode('utf-8'))
        assert stored_geojson["type"] == "FeatureCollection"
        assert len(stored_geojson["features"]) == 1
        
        summary_response = client_minio.get_object(bucket, summary_key)
        stored_summary = json.loads(summary_response.data.decode('utf-8'))
        assert stored_summary["catchment"] == "nadder"
        assert stored_summary["area_ha"] == 28500
        
        # Verify Postgres metadata
        with _db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT artifacts FROM analysis_jobs WHERE id = %s",
                    (job_id,)
                )
                row = cur.fetchone()
                assert row is not None
                postgres_artifacts = row[0]
                assert postgres_artifacts["bucket"] == bucket
                assert postgres_artifacts["risk_map_geojson"] == geojson_key
                assert postgres_artifacts["summary_json"] == summary_key
        
        # Verify API endpoint returns artifacts with URLs
        r2 = client.get(f"/analysis/{job_id}/results")
        assert r2.status_code == 200
        body = r2.json()
        assert body["job_id"] == job_id
        assert "artifacts" in body
        assert body["artifacts"] is not None
        assert body["artifacts"]["bucket"] == bucket
        assert "urls" in body["artifacts"]
        assert "risk_map_geojson" in body["artifacts"]["urls"]
        assert "summary_json" in body["artifacts"]["urls"]
        
        # Verify URLs are correctly formatted
        expected_geojson_url = f"http://localhost:9000/{bucket}/{geojson_key}"
        expected_summary_url = f"http://localhost:9000/{bucket}/{summary_key}"
        
        assert body["artifacts"]["urls"]["risk_map_geojson"] == expected_geojson_url
        assert body["artifacts"]["urls"]["summary_json"] == expected_summary_url
        
    finally:
        _cleanup_job(job_id)


def test_results_with_null_artifacts():
    """Test that results endpoint handles jobs without artifacts."""
    client = TestClient(app)
    payload = {
        "catchment_id": "avon",
        "catchment_url": None,
        "models": ["risk-map"],
        "config": {"pollutant": "N"},
    }
    r = client.post("/analysis/start", json=payload)
    assert r.status_code == 200
    job_id = r.json()["job_id"]

    try:
        # Create a job with results but no artifacts
        results = {"summary": {"catchment": "avon"}, "segments": []}
        
        with _db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE analysis_jobs SET status='complete', progress=100, results=%s, artifacts=NULL WHERE id=%s",
                    (Json(results), job_id),
                )
            conn.commit()

        r2 = client.get(f"/analysis/{job_id}/results")
        assert r2.status_code == 200
        body = r2.json()
        assert body["job_id"] == job_id
        assert body["results"] == results
        assert body["artifacts"] is None
    finally:
        _cleanup_job(job_id)


def test_results_endpoint_returns_404_for_nonexistent_job():
    """Test that results endpoint returns 404 for nonexistent job."""
    client = TestClient(app)
    fake_job_id = "00000000-0000-0000-0000-000000000000"
    
    r = client.get(f"/analysis/{fake_job_id}/results")
    assert r.status_code == 404
    assert "not found" in r.json()["detail"]