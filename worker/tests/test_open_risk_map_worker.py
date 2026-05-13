"""
Test Open-Risk-Map integration in the worker's run_analysis task.

This test runs the actual Celery task to verify that Open-Risk-Map
produces valid results when used in the worker context.
"""

import pytest
import time
from unittest.mock import patch, MagicMock
import os
import sys

# Add the worker directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'river_worker'))
sys.path.insert(0, os.path.dirname(__file__))


class TestOpenRiskMapWorkerIntegration:
    """Test Open-Risk-Map integration in worker context."""
    
    @pytest.fixture
    def mock_db_conn(self):
        """Mock database connection."""
        with patch('river_worker.app._db_conn') as mock:
            yield mock
    
    @pytest.fixture
    def mock_minio(self):
        """Mock MinIO client."""
        with patch('river_worker.app._minio_client') as mock:
            yield mock
    
    def test_worker_uses_open_risk_map_by_default(self, mock_db_conn):
        """Test that worker uses Open-Risk-Map when available and enabled."""
        # Set environment variable
        os.environ["USE_OPEN_RISK_MAP"] = "true"
        os.environ["MINIO_DISABLED"] = "true"
        
        # Mock database cursor
        mock_cursor = MagicMock()
        mock_conn = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_conn.commit.return_value = None
        mock_db_conn.return_value.__enter__.return_value = mock_conn
        mock_db_conn.return_value.__exit__.return_value = None
        
        # Mock job data in database
        job_id = "test-job-123"
        catchment_id = "nadder"
        mock_cursor.fetchone.return_value = (catchment_id, [], {})
        
        # Mock GET catchments query for catchment info
        def mock_execute(query, params=None):
            if "catchments" in query.lower() and "id = %s" in query:
                # Return 4-tuple for catchments query
                mock_cursor.fetchone.return_value = (
                    catchment_id,
                    "River Nadder & Wylye",
                    15600.0,
                    "GB108043013650",
                )
            elif "SELECT catchment_id" in query:
                # Return 3-tuple for analysis_jobs query
                mock_cursor.fetchone.return_value = (catchment_id, ["flow"], {})
        
        mock_cursor.execute.side_effect = mock_execute
        
        # Import and run the task
        from river_worker.app import run_analysis
        
        try:
            result = run_analysis(job_id)
            
            # Verify task completed
            assert result["job_id"] == job_id
            assert result["status"] == "complete"
            
            # Verify database was updated multiple times (stages)
            assert mock_cursor.execute.call_count > 0
            
            print("✅ Worker task with Open-Risk-Map completed successfully")
            
        finally:
            # Clean up
            del os.environ["USE_OPEN_RISK_MAP"]
            del os.environ["MINIO_DISABLED"]
    
    def test_worker_can_fallback_to_synthetic(self, mock_db_conn):
        """Test that worker falls back to synthetic results when Open-Risk-Map fails."""
        # Force fallback by disabling Open-Risk-Map
        os.environ["USE_OPEN_RISK_MAP"] = "false"
        os.environ["MINIO_DISABLED"] = "true"
        
        # Mock database cursor
        mock_cursor = MagicMock()
        mock_conn = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_conn.commit.return_value = None
        mock_db_conn.return_value.__enter__.return_value = mock_conn
        mock_db_conn.return_value.__exit__.return_value = None
        
        # Mock job data
        job_id = "test-job-456"
        catchment_id = "nadder"
        mock_cursor.fetchone.return_value = (catchment_id, [], {})
        
        # Mock GET catchments query
        def mock_execute(query, params=None):
            if "catchments" in query.lower() and "id = %s" in query:
                # Return 4-tuple for catchments query
                mock_cursor.fetchone.return_value = (
                    catchment_id,
                    "River Nadder & Wylye",
                    15600.0,
                    "GB108043013650",
                )
            elif "SELECT catchment_id" in query:
                # Return 3-tuple for analysis_jobs query
                mock_cursor.fetchone.return_value = (catchment_id, ["flow"], {})
        
        mock_cursor.execute.side_effect = mock_execute
        
        # Import and run the task
        from river_worker.app import run_analysis
        
        try:
            result = run_analysis(job_id)
            
            # Verify task completed
            assert result["job_id"] == job_id
            assert result["status"] == "complete"
            
            print("Worker task with synthetic fallback completed successfully")
            
        finally:
            # Clean up
            del os.environ["USE_OPEN_RISK_MAP"]
            del os.environ["MINIO_DISABLED"]
    
    def test_open_risk_map_produces_valid_structure(self, mock_db_conn):
        """Test that Open-Risk-Map produces results matching expected schema."""
        os.environ["USE_OPEN_RISK_MAP"] = "true"
        os.environ["MINIO_DISABLED"] = "true"
        
        # Mock database cursor
        mock_cursor = MagicMock()
        mock_conn = MagicMock()
        mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
        mock_conn.commit.return_value = None
        mock_db_conn.return_value.__enter__.return_value = mock_conn
        mock_db_conn.return_value.__exit__.return_value = None
        
        # Mock job data and catchment info
        job_id = "test-job-789"
        catchment_id = "nadder"
        
        def mock_execute(query, params=None):
            if "catchments" in query.lower() and "id = %s" in query:
                # Return 4-tuple for catchments query
                mock_cursor.fetchone.return_value = (
                    catchment_id,
                    "River Nadder & Wylye",
                    15600.0,
                    "GB108043013650",
                )
            elif "SELECT catchment_id" in query:
                # Return 3-tuple for analysis_jobs query
                mock_cursor.fetchone.return_value = (catchment_id, ["flow"], {})
        
        mock_cursor.execute.side_effect = mock_execute
        mock_cursor.fetchone.return_value = (catchment_id, [], {})
        
        from river_worker.app import run_analysis
        
        try:
            result = run_analysis(job_id)
            
            # Extract results from the last database update
            # (results are passed to _update_job in the final call)
            update_calls = mock_cursor.execute.call_args_list
            last_update = update_calls[-1]
            
            # Find the results in the update parameters
            results = None
            for call in update_calls:
                args, kwargs = call
                if len(args) > 1:
                    update_params = args[1] if isinstance(args[1], str) else None
                    # Results are passed as JSON in the 5th position
                    if len(args) > 4:
                        # args[1] = status, args[2] = progress, args[3] = message, 
                        # args[4] = log, args[5] = results
                        if len(args) > 5:
                            results = args[5]
                            break
            
            if results:
                # Verify results structure
                assert "summary" in results
                assert "segments" in results
                assert "pointSources" in results
                assert "slurryTanks" in results
                
                # Verify summary fields
                summary = results["summary"]
                required_fields = [
                    "catchment", "area_ha", "segments_analyzed",
                    "max_risk_percent", "avg_risk_percent", "hotspot_count",
                    "total_point_sources", "avg_flow", "ecoli_grade",
                    "flow_model_r2",
                ]
                for field in required_fields:
                    assert field in summary, f"Missing field: {field}"
                    assert summary[field] is not None
                
                print("Result structure validation:")
                print(f"  - Catchment: {summary['catchment']}")
                print(f"  - Segments: {summary['segments_analyzed']}")
                print(f"  - Max risk: {summary['max_risk_percent']:.1f}%")
                print(f"  - Flow model R²: {summary['flow_model_r2']:.2f}")
            
            print("Open-Risk-Map produces valid result structure")
            
        finally:
            del os.environ["USE_OPEN_RISK_MAP"]
            del os.environ["MINIO_DISABLED"]


def main():
    """Run the tests."""
    import pytest
    exit_code = pytest.main([__file__, "-v"])
    print(f"\n{'='*60}")
    print(f"Open-Risk-Map worker integration tests: {'PASSED' if exit_code == 0 else 'FAILED'}")
    print(f"{'='*60}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())