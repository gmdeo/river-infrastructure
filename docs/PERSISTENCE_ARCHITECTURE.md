# Results and Artifacts Persistence Architecture

## Overview

The River Intelligence system implements a comprehensive persistence layer for analysis results and artifacts using:
- **PostgreSQL (PostGIS)** for structured data and metadata
- **MinIO** (S3-compatible object storage) for large data files
- **Migration system** for database schema evolution

## Architecture Components

### 1. Database Schema

The `analysis_jobs` table contains the following persistence-related fields:

```sql
results JSONB DEFAULT NULL                -- Analysis results payload
artifacts JSONB DEFAULT '{}'              -- MinIO artifact metadata
orientation TEXT                          -- River flow direction
```

#### Fields Details:

- **results**: Stores the complete analysis results JSON structure including:
  - `summary`: High-level metrics (catchment name, area, risk scores, etc.)
  - `segments`: Individual river segment analysis data
  - `pointSources`: Identified pollution sources
  - `slurryTanks`: Detected slurry storage locations

- **artifacts**: Stores MinIO object metadata including:
  - `bucket`: MinIO bucket name
  - `risk_map_geojson`: Path to GeoJSON risk map
  - `summary_json`: Path to summary data
  - Additional files can be added as needed

- **orientation**: Stores the detected river flow direction ("upstream" or "downstream")

### 2. MinIO Object Storage

#### Bucket Structure:
```
river-results/                    # Primary results bucket
└── jobs/
    └── {job_id}/
        ├── risk_map.geojson     # Spatial risk analysis
        ├── summary.json         # Summary statistics
        └── {other artifacts}    # Additional output files
```

#### Artifact Metadata Format:
```json
{
  "bucket": "river-results",
  "risk_map_geojson": "jobs/{job_id}/risk_map.geojson",
  "summary_json": "jobs/{job_id}/summary.json",
  "urls": {
    "risk_map_geojson": "http://localhost:9000/river-results/jobs/{job_id}/risk_map.geojson",
    "summary_json": "http://localhost:9000/river-results/jobs/{job_id}/summary.json"
  }
}
```

### 3. Worker Implementation

The worker handles persistence through several stages:

#### MinIO Client Configuration:
```python
def _minio_client():
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    access_key = os.getenv("MINIO_ACCESS_KEY", os.getenv("MINIO_ROOT_USER", "minioadmin"))
    secret_key = os.getenv("MINIO_SECRET_KEY", os.getenv("MINIO_ROOT_PASSWORD", "minioadmin"))
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)
```

#### Bucket Creation:
```python
def _ensure_bucket(client: Minio, bucket: str):
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)
```

#### Results Persistence Flow:
1. Job starts execution
2. Progress updates stored to database (`_update_job`)
3. Upon completion:
   - Generate analysis results
   - Store results to MinIO (GeoJSON, summary files)
   - Store metadata to Postgres (`results` and `artifacts` columns)
   - Mark job as complete

#### Best-Effort Storage:
```python
minio_disabled = os.getenv("MINIO_DISABLED", "false").lower() == "true"
if not minio_disabled:
    try:
        # Store to MinIO
        # ...
    except (S3Error, Exception):
        # Log warning but don't fail the job
        log.append("WARN: Failed to store artifacts to object store")
```

### 4. API Layer

#### Results Endpoint Enhancement:
```python
@router.get("/{job_id}/results")
async def get_results(job_id: str):
    data = await jobs.get_job_results(job_id)
    if not data:
        raise HTTPException(status_code=404, detail="job not found")
    if data["status"] != "complete" or data["results"] is None:
        raise HTTPException(status_code=409, detail="results not ready")
    
    return {
        "job_id": data["job_id"], 
        "results": data["results"],
        "artifacts": data.get("artifacts")  # Include artifacts with URLs
    }
```

#### Services Layer:
The `jobs.py` service generates public URLs for artifacts:

```python
def _get_minio_public_url(bucket: str, key: str) -> str:
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
    protocol = "https" if secure else "http"
    return f"{protocol}://{endpoint}/{bucket}/{key}"
```

### 5. API Response Format

#### Successful Results Response:
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "results": {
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
      "flowModelR2": 0.84
    },
    "segments": [],
    "pointSources": [],
    "slurryTanks": []
  },
  "artifacts": {
    "bucket": "river-results",
    "risk_map_geojson": "jobs/550e8400-e29b-41d4-a716-446655440000/risk_map.geojson",
    "summary_json": "jobs/550e8400-e29b-41d4-a716-446655440000/summary.json",
    "urls": {
      "risk_map_geojson": "http://localhost:9000/river-results/jobs/550e8400-e29b-41d4-a716-446655440000/risk_map.geojson",
      "summary_json": "http://localhost:9000/river-results/jobs/550e8400-e29b-41d4-a716-446655440000/summary.json"
    }
  }
}
```

#### Error Responses:
- **404 Not Found**: Job ID doesn't exist
- **409 Conflict**: Results not ready (job not complete or results not populated)

## Environment Configuration

Required environment variables:

```bash
# MinIO Configuration
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_SECURE=false
MINIO_BUCKET_RESULTS=river-results
MINIO_DISABLED=false

# Database Configuration
POSTGRES_DB=riverdb
POSTGRES_USER=riveruser
POSTGRES_PASSWORD=riverpass
POSTGRES_PORT=5432
```

## Initialization Scripts

### 1. MinIO Bucket Initialization
```bash
# Run the bucket initialization script
python scripts/init_minio_buckets.py
```

This creates required buckets:
- `river-results`: Main storage for analysis output
- `river-uploads`: Storage for future file uploads

### 2. Database Migrations
```bash
# Apply migrations (if not already applied)
# Migration 003 adds orientation and artifacts columns
```

## Data Flow End-to-End

### Request Flow:
```
Client → API Gateway (POST /analysis/start) 
        → Celery Task Queue 
        → Worker
        → Database (INSERT analysis_jobs)
        → Returns job_id
```

### Processing Flow:
```
Worker (run_analysis) 
      → Downloads data
      → Processes segments
      → Runs models
      → Generates results
      → Stores to MinIO (artifacts)
      → Updates Database (results + artifacts metadata)
      → Status: complete
```

### Retrieval Flow:
```
Client → API Gateway (GET /analysis/:job_id/results)
        → Database (SELECT results, artifacts)
        → Generate MinIO URLs
        → Return results + artifact URLs
```

## Testing

### End-to-End Tests

The test suite `test_persistence_e2e.py` includes:

1. **test_results_not_ready_returns_409**: Validates error handling for incomplete jobs
2. **test_results_returns_stored_results**: Verifies basic results persistence
3. **test_artifacts_persisted_to_minio_and_postgres**: Complete flow test
   - Stores artifacts to MinIO
   - Stores metadata to Postgres
   - Verifies MinIO object storage
   - Verifies Postgres metadata
   - Confirms API returns correct URLs
4. **test_results_with_null_artifacts**: Handles jobs without artifacts
5. **test_results_endpoint_returns_404_for_nonexistent_job**: Error handling

### Running Tests:
```bash
# From api-gateway directory
pytest tests/test_persistence_e2e.py -v
```

## Key Design Decisions

### 1. Separation of Results and Artifacts
- **Results**: Structured data stored directly in Postgres (JSONB)
- **Artifacts**: Large files stored in MinIO with metadata in Postgres
- **Rationale**: Allows efficient storage and retrieval of different data types

### 2. Best-Effort MinIO Storage
- Worker continues even if MinIO is unavailable
- Results stored in database regardless of object storage
- Enables graceful degradation and recovery

### 3. Public URL Generation
- URLs generated dynamically based on environment configuration
- Supports both HTTP and HTTPS
- Enables flexible deployment scenarios

### 4. Backwards Compatibility
- Existing jobs without `artifacts` column handled gracefully
- New columns added via migration (003)
- Maintains compatibility with older data

## Security Considerations

### Access Control:
1. **MinIO**: Uses access key/secret authentication
2. **Database**: Uses separate user credentials
3. **API**: Results endpoint requires job_id (no authentication required for demo)

### Recommendations:
- Implement API authentication for production
- Use HTTPS for MinIO and API endpoints
- Set up proper IAM policies for MinIO buckets
- Add rate limiting to results endpoint

## Scalability

### Current Design Supports:
- **Horizontal scaling**: Multiple workers can write to same MinIO bucket
- **Vertical scaling**: PostgreSQL with JSONB optimized for structured data
- **Storage growth**: MinIO can handle large spatial datasets (GeoJSON)

### Future Enhancements:
- Add distributed locking for concurrent access
- Implement object lifecycle policies (archival/deletion)
- Add CDN for artifact distribution
- Implement query/indexing on results data

## Monitoring

### Key Metrics:
1. MinIO bucket size and object count
2. PostgreSQL table sizes (results, artifacts columns)
3. API endpoint response times
4. Worker job completion rates

### Health Checks:
- MinIO availability
- Database connectivity
- Bucket permissions

## Troubleshooting

### Common Issues:
1. **MinIO connection failures**: Check `MINIO_ENDPOINT` and credentials
2. **Artifacts missing in response**: Verify `artifacts` column not NULL
3. **URLs incorrect**: Check `MINIO_SECURE` setting and endpoint format
4. **Migration errors**: Ensure database schema is up to date

### Debug Commands:
```bash
# Check MinIO buckets
mc ls river-results/

# Verify job artifacts
psql -c "SELECT id, status, artifacts FROM analysis_jobs WHERE id = '...';"

# Test MinIO access
curl http://localhost:9000/river-results/jobs/{job_id}/summary.json
```

## Future Enhancements

1. **Artifact Versioning**: Support multiple versions per job
2. **Incremental Results**: Stream results as they become available
3. **Large File Support**: Add support for CSV, NetCDF, other formats
4. **Query API**: Add endpoints to query results by criteria
5. **Download Endpoints**: Provide direct download endpoints for artifacts
6. **Compression**: Enable GZIP compression for large artifacts

This architecture provides a robust, scalable foundation for storing and serving river intelligence analysis results.