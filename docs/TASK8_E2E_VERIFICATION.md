# Task 8 — End-to-End Verification

## Date
2026-05-13

## Scope
Verify full River Intelligence runtime path without code changes:
1. API health contracts
2. Job submission and async processing lifecycle
3. Results retrieval contract
4. Persistence in Postgres
5. Artifact persistence in MinIO
6. Regression safety across gateway and worker tests

## Environment + Preconditions (Verified)
- Baseline commit for Task 8 runtime verification: `d4352fb`
- API reachable on `127.0.0.1:8000`
- Verification scope for Task 8 is runtime behavior + persistence evidence; repository cleanliness is tracked separately from runtime validation.

## Verification Evidence

### 1) Health + observability contract
Observed at `2026-05-13T14:38:42Z`:
- `GET /health` → `200`, body `{"status":"ok","db":true}`, `X-Request-ID` present (`202cddf7-e8a4-4eea-95cc-1356c118dd0e`)
- `GET /health/live` → `200`, body `{"status":"ok","service":"api-gateway"}`, `X-Request-ID` present (`12f0292f-c72f-4866-9277-ef0c6b2fa9cb`)
- `GET /health/ready` → `200`, body `{"status":"ok","db":true}`, `X-Request-ID` present (`8372a999-a0f1-48b6-8cc7-15ecdfd73dbf`)

### 2) End-to-end job lifecycle
Submitted analysis request via `POST /analysis/start`.

Validated run:
- `job_id`: `d9b5318d-6f14-4995-9b3b-563cd676ead3`
- start response: `200` with body `{"job_id":"d9b5318d-6f14-4995-9b3b-563cd676ead3"}`
- sampled polled status sequence: `queued -> detection -> exporting -> complete`

Terminal state:
- `status`: `complete`
- `progress`: `100`
- `orientation`: `downstream`
- `artifacts`: present

Note: sequence above is sampled polling output, not guaranteed to include every intermediate worker stage.

### 3) Results endpoint contract
`GET /analysis/{job_id}/results` returned `200` and included:
- `results` payload present
- `artifacts` object with keys:
  - `bucket`
  - `results_json`
  - `summary_json`
  - `risk_map_geojson`
  - `combined_layers_geojson`
  - `urls` map with the same artifact key set

### 4) Database persistence verification
For `job_id = d9b5318d-6f14-4995-9b3b-563cd676ead3`, row confirmed:
- `status = complete`
- `progress = 100`
- `orientation = downstream`
- `results IS NOT NULL`
- `artifacts IS NOT NULL`

### 5) MinIO object persistence verification
Using authenticated MinIO object metadata checks (`stat_object`):
- `results_json`: exists
- `summary_json`: exists
- `risk_map_geojson`: exists
- `combined_layers_geojson`: exists

Public URL fetch behavior for artifact URLs:
- all returned `403` with `application/xml`
- consistent with private bucket policy and not a missing-object condition

### 6) Regression suite verification
Executed full package test suites:

- `api-gateway` command:
  - `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. pytest --tb=short`
  - result: `34 passed, 1 warning`
- `worker` command:
  - `PYTHONDONTWRITEBYTECODE=1 pytest --tb=short`
  - result: `14 passed`

No regressions detected within the executed gateway/worker test suites.

## Pass/Fail Criteria and Outcome
Criteria checked:
- Health endpoints all `200`: ✅
- Job reaches terminal state: ✅
- Job completes successfully: ✅
- Results endpoint returns `200`: ✅
- DB persisted results/artifacts: ✅
- MinIO objects exist for all advertised artifact keys: ✅

**Task 8 outcome: PASS**

## Command Log (concise)
- Health contract checks: HTTP calls to `/health`, `/health/live`, `/health/ready`
- E2E validation run:
  - submit job (`POST /analysis/start`)
  - poll status (`GET /analysis/{job_id}/status`)
  - fetch results (`GET /analysis/{job_id}/results`)
  - validate DB row (Postgres query)
  - validate MinIO object existence (`stat_object`)
- Regression checks:
  - gateway pytest suite
  - worker pytest suite

## Reproducibility Appendix (raw command examples + key outputs)

### Health checks
```bash
curl -sS -i http://127.0.0.1:8000/health
curl -sS -i http://127.0.0.1:8000/health/live
curl -sS -i http://127.0.0.1:8000/health/ready
```
Key outputs from validated run:
- `/health` -> `200`, `{"status":"ok","db":true}`, `X-Request-ID` present
- `/health/live` -> `200`, `{"status":"ok","service":"api-gateway"}`, `X-Request-ID` present
- `/health/ready` -> `200`, `{"status":"ok","db":true}`, `X-Request-ID` present

### Job start + status + results
```bash
curl -sS -X POST http://127.0.0.1:8000/analysis/start \
  -H 'content-type: application/json' \
  -d '{"catchment_id":"nadder","catchment_url":null,"models":["risk-map"],"config":{"pollutant":"P","randomSeed":909}}'

curl -sS http://127.0.0.1:8000/analysis/d9b5318d-6f14-4995-9b3b-563cd676ead3/status
curl -sS http://127.0.0.1:8000/analysis/d9b5318d-6f14-4995-9b3b-563cd676ead3/results
```
Key outputs from validated run:
- start -> `200`, body `{"job_id":"d9b5318d-6f14-4995-9b3b-563cd676ead3"}`
- sampled status sequence -> `queued -> detection -> exporting -> complete`
- results -> `200`, `results` present, `artifacts` includes `bucket`, `results_json`, `summary_json`, `risk_map_geojson`, `combined_layers_geojson`, and `urls`

### DB persistence check
```python
import psycopg2
conn = psycopg2.connect(host='127.0.0.1', port=5432, dbname='riverintel', user='river', password='riverpass')
with conn, conn.cursor() as cur:
    cur.execute("""
    SELECT status, progress, orientation,
           results IS NOT NULL AS results_present,
           artifacts IS NOT NULL AS artifacts_present
    FROM analysis_jobs
    WHERE id=%s
    """, ('d9b5318d-6f14-4995-9b3b-563cd676ead3',))
    print(cur.fetchone())
```
Validated output:
- `status=complete`, `progress=100`, `orientation=downstream`, `results_present=true`, `artifacts_present=true`

### MinIO object existence + URL behavior
```python
from minio import Minio
client = Minio('localhost:9000', access_key='minioadmin', secret_key='minioadmin', secure=False)
bucket = 'river-results'
job_id = 'd9b5318d-6f14-4995-9b3b-563cd676ead3'
keys = [
    f'jobs/{job_id}/results.json',
    f'jobs/{job_id}/summary.json',
    f'jobs/{job_id}/risk_map.geojson',
    f'jobs/{job_id}/combined_layers.geojson',
]
for k in keys:
    client.stat_object(bucket, k)
```
Validated output:
- all four `stat_object` checks succeeded
- object keys verified:
  - `jobs/d9b5318d-6f14-4995-9b3b-563cd676ead3/results.json`
  - `jobs/d9b5318d-6f14-4995-9b3b-563cd676ead3/summary.json`
  - `jobs/d9b5318d-6f14-4995-9b3b-563cd676ead3/risk_map.geojson`
  - `jobs/d9b5318d-6f14-4995-9b3b-563cd676ead3/combined_layers.geojson`

Public artifact URL fetches returned:
- HTTP `403`
- `content-type: application/xml`

### Regression suites
```bash
(cd /home/mm/river-intelligence/api-gateway && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. pytest --tb=short)
(cd /home/mm/river-intelligence/worker && PYTHONDONTWRITEBYTECODE=1 pytest --tb=short)
```
Validated output:
- api-gateway: `34 passed, 1 warning`
- worker: `14 passed`

## Completion Decision
Task 8 is complete and ready to close.
Task 9 (Deployment & release checklist) is the next execution step.