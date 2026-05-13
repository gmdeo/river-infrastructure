"""
End-to-end verification tests for Task 3 orientation and artifacts fields.
Tests that the database schema includes orientation and artifacts,
and that the API correctly returns these fields.
"""

from fastapi.testclient import TestClient
from river_api.main import app
from river_api.settings import settings
import psycopg2
from psycopg2.extras import Json
import pytest


def _db_conn():
    """Create database connection"""
    return psycopg2.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
    )


def test_database_schema_has_orientation_and_artifacts():
    """Test 1: Verify database has orientation and artifacts columns"""
    client = TestClient(app)
    conn = _db_conn()
    cur = conn.cursor()

    # Check if columns exist in database
    cur.execute("""
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_name = 'analysis_jobs'
        AND column_name IN ('orientation', 'artifacts')
        ORDER BY column_name
    """)

    columns = cur.fetchall()
    print(f"  Columns found: {columns}")

    assert len(columns) == 2, f"Expected 2 columns (orientation, artifacts), found {len(columns)}"

    column_names = [col[0] for col in columns]
    assert "orientation" in column_names, "orientation column not found"
    assert "artifacts" in column_names, "artifacts column not found"

    # Verify orientation column type
    orientation_row = [col for col in columns if col[0] == 'orientation']
    assert orientation_row, "orientation column not found"
    assert orientation_row[0][1] in ['text', 'character varying'], f"orientation should be text type, got {orientation_row[0][1]}"

    # Verify artifacts column type
    artifacts_row = [col for col in columns if col[0] == 'artifacts']
    assert artifacts_row, "artifacts column not found"
    assert artifacts_row[0][1] == 'jsonb', f"artifacts should be jsonb type, got {artifacts_row[0][1]}"

    cur.close()
    conn.close()


def test_job_status_includes_orientation_and_artifacts():
    """Test 2: Verify job status GET includes orientation and artifacts fields"""
    conn = _db_conn()
    cur = conn.cursor()

    # Create a test job
    cur.execute("""
        INSERT INTO analysis_jobs (catchment_id, status, progress, models, config, message, log)
        VALUES ('nadder', 'queued', 0, '[]'::jsonb, '{}'::jsonb, 'Waiting to start...', '[]'::jsonb)
        RETURNING id
    """)
    job_id = str(cur.fetchone()[0])
    conn.commit()
    cur.close()
    conn.close()

    try:
        # Get status via API
        client = TestClient(app)
        response = client.get(f"/analysis/{job_id}/status")
        assert response.status_code == 200, f"Status check failed: {response.status_code}"

        body = response.json()
        print(f"  Response: {body}")

        # Verify required fields
        assert "job_id" in body, "Missing job_id"
        assert "status" in body, "Missing status"
        assert "progress" in body, "Missing progress"
        assert "message" in body, "Missing message"
        assert "log" in body, "Missing log"

        # Verify new fields exist
        assert "orientation" in body, "Missing orientation field"
        assert "artifacts" in body, "Missing artifacts field"

        # For new job, orientation should be None and artifacts should be empty dict
        assert body["orientation"] is None, f"Expected orientation None for new job, got {body['orientation']}"
        assert body["artifacts"] == {}, f"Expected artifacts {{}} for new job, got {body['artifacts']}"
    finally:
        # Cleanup
        conn = _db_conn()
        cur = conn.cursor()
        cur.execute("DELETE FROM analysis_jobs WHERE id = %s", (job_id,))
        conn.commit()
        cur.close()
        conn.close()


def test_worker_can_update_orientation_and_artifacts():
    """Test 3: Verify worker can update orientation and artifacts via database"""
    conn = _db_conn()
    cur = conn.cursor()

    # Create a test job
    cur.execute("""
        INSERT INTO analysis_jobs (catchment_id, status, progress, models, config, message, log)
        VALUES ('nadder', 'delineating', 50, '[]'::jsonb, '{}'::jsonb, 'Processing...', '[]'::jsonb)
        RETURNING id
    """)
    job_id = str(cur.fetchone()[0])
    conn.commit()

    # Simulate worker update
    orientation = "downstream"
    artifacts = {
        "geojson": f"https://storage.example.com/results/{job_id}/segments.geojson",
        "risk_map": f"https://storage.example.com/results/{job_id}/risk_map.json"
    }

    cur.execute("""
        UPDATE analysis_jobs
        SET orientation = %s,
            artifacts = %s,
            status = 'complete',
            progress = 100,
            message = 'Analysis complete'
        WHERE id = %s
    """, (orientation, Json(artifacts), job_id))
    conn.commit()

    try:
        # Verify database update
        cur.execute("""
            SELECT orientation, artifacts FROM analysis_jobs WHERE id = %s
        """, (job_id,))
        row = cur.fetchone()

        assert row[0] == orientation, f"Expected orientation '{orientation}', got '{row[0]}'"
        assert row[1] == artifacts, f"Expected artifacts {artifacts}, got {row[1]}"

        # Verify API returns updated values
        cur.close()
        conn.close()

        client = TestClient(app)
        response = client.get(f"/analysis/{job_id}/status")
        assert response.status_code == 200, f"Status check failed: {response.status_code}"

        body = response.json()
        print(f"  Response: {body}")

        assert body["orientation"] == orientation, f"API returned wrong orientation: {body['orientation']}"
        assert body["artifacts"] == artifacts, f"API returned wrong artifacts: {body['artifacts']}"

        # Verify other fields also updated correctly
        assert body["status"] == "complete", f"Expected status complete, got {body['status']}"
        assert body["progress"] == 100, f"Expected progress 100, got {body['progress']}"
        assert body["message"] == "Analysis complete", f"Wrong message: {body['message']}"

    finally:
        # Cleanup
        conn = _db_conn()
        cur = conn.cursor()
        cur.execute("DELETE FROM analysis_jobs WHERE id = %s", (job_id,))
        conn.commit()
        cur.close()
        conn.close()


def test_workspace_integration():
    """Test 4: Integration test via POST /analysis/start and GET status"""
    conn = _db_conn()
    cur = conn.cursor()

    # Create a test job via API
    client = TestClient(app)
    payload = {
        "catchment_id": "nadder",
        "catchment_url": None,
        "models": ["risk-map"],
        "config": {"pollutant": "P"}
    }
    response = client.post("/analysis/start", json=payload)
    assert response.status_code == 200
    job_id = response.json()["job_id"]
    print(f"  Created job: {job_id}")

    try:
        # Get initial status (simulates worker processing)
        response = client.get(f"/analysis/{job_id}/status")
        assert response.status_code == 200
        body = response.json()
        print(f"  Initial status: {body}")

        # Verify orientation and artifacts fields exist (even if None/{} initially)
        assert "orientation" in body, "orientation field missing"
        assert "artifacts" in body, "artifacts field missing"

        # Simulate worker updating these fields via database
        artifacts_url = f"https://storage.example.com/results/{job_id}"
        cur.execute("""
            UPDATE analysis_jobs
            SET orientation = 'downstream',
                artifacts = %s,
                status = 'complete',
                progress = 100
            WHERE id = %s
        """, (Json({
            "geojson": f"{artifacts_url}/segments.geojson",
            "risk_map": f"{artifacts_url}/risk_map.json"
        }), job_id))
        conn.commit()

        # Get updated status
        response = client.get(f"/analysis/{job_id}/status")
        assert response.status_code == 200
        body = response.json()
        print(f"  Updated status: {body}")

        # Verify fields are now populated
        assert body["orientation"] == "downstream", f"Expected orientation downstream, got {body['orientation']}"
        assert body["artifacts"]["geojson"] is not None, "artifacts.geojson should not be None"
        assert body["artifacts"]["risk_map"] is not None, "artifacts.risk_map should not be None"

    finally:
        # Cleanup
        cur.execute("DELETE FROM analysis_jobs WHERE id = %s", (job_id,))
        conn.commit()
        cur.close()
        conn.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])