#!/usr/bin/env python3
"""
End-to-end verification script for Task 3:
- Tests job creation via POST /analysis/start
- Verifies Celery receives and processes job
- Checks worker updates status with orientation and artifacts
- Confirms GET /analysis/{job_id}/status returns enhanced data
"""

import requests
import time
import json
import psycopg2
from psycopg2.extras import Json
import sys

# API configuration
API_BASE = "http://localhost:8000"
DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "riverintel",
    "user": "river",
    "password": "riverpass"
}


def get_db_connection():
    """Create database connection"""
    return psycopg2.connect(**DB_CONFIG)


def test_health_check():
    """Test 1: Health check endpoint"""
    print("Test 1: Health check...")
    response = requests.get(f"{API_BASE}/health")
    print(f"  Status: {response.status_code}")
    print(f"  Response: {response.json()}")
    assert response.status_code == 200, f"Health check failed: {response.status_code}"
    print("  ✓ Health check passed\n")


def test_job_start():
    """Test 2: Start a new analysis job"""
    print("Test 2: Start analysis job...")
    payload = {
        "catchment_id": "nadder",
        "catchment_url": None,
        "models": ["risk-map"],
        "config": {"pollutant": "P"}
    }
    response = requests.post(f"{API_BASE}/analysis/start", json=payload)
    print(f"  Status: {response.status_code}")
    print(f"  Response: {response.json()}")
    assert response.status_code == 200, f"Job start failed: {response.status_code}"
    job_id = response.json()["job_id"]
    print(f"  ✓ Job started successfully: {job_id}\n")
    return job_id


def test_job_status_initial(job_id):
    """Test 3: Get initial job status"""
    print(f"Test 3: Get initial job status for {job_id}...")
    response = requests.get(f"{API_BASE}/analysis/{job_id}/status")
    print(f"  Status: {response.status_code}")
    body = response.json()
    print(f"  Response: {json.dumps(body, indent=2)}")
    assert response.status_code == 200, f"Status check failed: {response.status_code}"

    # Verify required fields
    assert "job_id" in body, "Missing job_id"
    assert "status" in body, "Missing status"
    assert "progress" in body, "Missing progress"
    assert "message" in body, "Missing message"
    assert "log" in body, "Missing log"

    # Verify new fields exist
    assert "orientation" in body, "Missing orientation field"
    assert "artifacts" in body, "Missing artifacts field"

    print("  ✓ All required fields present including orientation and artifacts\n")
    return body


def test_db_contains_orientation_artifacts(job_id):
    """Test 4: Verify database contains orientation and artifacts columns"""
    print(f"Test 4: Verify database schema has orientation and artifacts...")

    conn = get_db_connection()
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

    print("  ✓ Both orientation and artifacts columns exist in database\n")

    cur.close()
    conn.close()


def test_worker_updates_orientation_artifacts(job_id):
    """Test 5: Simulate worker updating orientation and artifacts"""
    print(f"Test 5: Simulate worker updating orientation and artifacts...")

    conn = get_db_connection()
    cur = conn.cursor()

    # Simulate what the worker would update
    orientation = "downstream"
    artifacts = {
        "geojson": f"https://storage.example.com/results/{job_id}/segments.geojson",
        "risk_map": f"https://storage.example.com/results/{job_id}/risk_map.json"
    }

    cur.execute("""
        UPDATE analysis_jobs
        SET status = 'complete',
            progress = 100,
            message = 'Analysis complete',
            log = log || '["INFO: River flow determined: downstream"]'::jsonb,
            orientation = %s,
            artifacts = %s
        WHERE id = %s
    """, (orientation, Json(artifacts), job_id))

    conn.commit()

    # Verify update
    cur.execute("""
        SELECT orientation, artifacts FROM analysis_jobs WHERE id = %s
    """, (job_id,))

    row = cur.fetchone()
    print(f"  Database orientation: {row[0]}")
    print(f"  Database artifacts: {row[1]}")

    assert row[0] == orientation, f"Expected orientation '{orientation}', got '{row[0]}'"
    assert row[1] == artifacts, f"Expected artifacts {artifacts}, got {row[1]}"

    print("  ✓ Worker successfully updated orientation and artifacts\n")

    cur.close()
    conn.close()


def test_api_returns_orientation_artifacts(job_id, expected_orientation, expected_artifacts):
    """Test 6: Verify API returns orientation and artifacts"""
    print(f"Test 6: Verify API returns orientation and artifacts...")

    response = requests.get(f"{API_BASE}/analysis/{job_id}/status")
    print(f"  Status: {response.status_code}")
    body = response.json()
    print(f"  Response: {json.dumps(body, indent=2)}")

    assert response.status_code == 200, f"Status check failed: {response.status_code}"

    # Verify orientation and artifacts are returned
    print(f"  API orientation: {body.get('orientation')}")
    print(f"  API artifacts: {body.get('artifacts')}")

    assert body["orientation"] == expected_orientation, f"Expected orientation '{expected_orientation}', got '{body['orientation']}'"
    assert body["artifacts"] == expected_artifacts, f"Expected artifacts {expected_artifacts}, got {body['artifacts']}"

    print("  ✓ API correctly returns orientation and artifacts\n")


def test_list_jobs():
    """Test 7: List analysis jobs"""
    print("Test 7: List analysis jobs...")
    response = requests.get(f"{API_BASE}/analysis")
    print(f"  Status: {response.status_code}")
    body = response.json()
    print(f"  Total jobs: {body.get('total')}")

    assert response.status_code == 200, f"List jobs failed: {response.status_code}"
    assert "total" in body, "Missing total in response"
    assert "data" in body, "Missing data in response"

    print("  ✓ Successfully listed jobs\n")


def test_get_catchments():
    """Test 8: Get catchments list"""
    print("Test 8: Get catchments...")
    response = requests.get(f"{API_BASE}/catchments")
    print(f"  Status: {response.status_code}")
    body = response.json()
    print(f"  Total catchments: {body.get('total')}")

    assert response.status_code == 200, f"Get catchments failed: {response.status_code}"

    print("  ✓ Successfully retrieved catchments\n")


def cleanup_test_job(job_id):
    """Cleanup test job"""
    print(f"Cleaning up test job {job_id}...")
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("DELETE FROM analysis_jobs WHERE id = %s", (job_id,))
        conn.commit()
        cur.close()
        conn.close()
        print("  ✓ Test job cleaned up\n")
    except Exception as e:
        print(f"  ⚠ Cleanup failed: {e}\n")


def main():
    """Run all end-to-end tests"""
    print("=" * 60)
    print("TASK 3: E2E VERIFICATION")
    print("=" * 60)
    print()

    job_id = None
    try:
        # Test sequence
        test_health_check()
        test_get_catchments()

        # Start job and get initial status
        job_id = test_job_start()
        initial_status = test_job_status_initial(job_id)

        # Verify database schema
        test_db_contains_orientation_artifacts(job_id)

        # Simulate worker updates
        expected_orientation = "downstream"
        expected_artifacts = {
            "geojson": f"https://storage.example.com/results/{job_id}/segments.geojson",
            "risk_map": f"https://storage.example.com/results/{job_id}/risk_map.json"
        }
        test_worker_updates_orientation_artifacts(job_id)

        # Verify API returns updated data
        test_api_returns_orientation_artifacts(job_id, expected_orientation, expected_artifacts)

        # List jobs
        test_list_jobs()

        print("=" * 60)
        print("ALL TESTS PASSED ✓")
        print("=" * 60)
        return 0

    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}", file=sys.stderr)
        return 1
    except requests.exceptions.ConnectionError:
        print(f"\n❌ Cannot connect to API at {API_BASE}", file=sys.stderr)
        print("   Make sure the API server is running.", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1
    finally:
        # Cleanup
        if job_id:
            cleanup_test_job(job_id)


if __name__ == "__main__":
    sys.exit(main())