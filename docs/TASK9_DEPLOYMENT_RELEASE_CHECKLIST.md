# Task 9 — Deployment & Release Checklist

## Date
2026-05-13

## Scope
Deployment and release checklist for River Intelligence with:
- explicit go/no-go gates,
- executable verification commands,
- migration and rollback procedures,
- operational checks,
- evidence alignment with Task 8 and Task 9 replay.

## Repository Baseline (Verified)
- Branch: `main`
- HEAD: `b313d9b`
- Prior completed tasks:
  - Task 7: observability + ops hardening
  - Task 8: end-to-end verification evidence

Verification commands:
```bash
git rev-parse --abbrev-ref HEAD
git rev-parse --short HEAD
git log --oneline -3
```

## Evidence Sources
- Primary source of record: `docs/TASK8_E2E_VERIFICATION.md`
- Task 9 replay evidence (2026-05-13):
  - data-plane health checks
  - full gateway/worker regressions
  - runtime smoke lifecycle + results contract
  - DB + MinIO persistence checks

## Runtime Topology (Verified)
From `docker-compose.yml`:
- `redis` (`redis:7-alpine`) on `6379`
- `postgres` (`postgis/postgis:15-3.4`) on `5432`
- `minio` (`minio/minio:latest`) on `9000/9001`

## API Base URL Convention
- Task 8 baseline used `http://127.0.0.1:8000`
- Task 9 isolated replay used `http://127.0.0.1:18000`
- Set one explicit value per run:
```bash
export API_BASE_URL=http://127.0.0.1:8000
# or
# export API_BASE_URL=http://127.0.0.1:18000
```

## Release Readiness Evidence (Executed 2026-05-13)

### 1) Core services healthy
- `river-redis`: healthy
- `river-postgres`: healthy
- `river-minio`: healthy

### 2) Object storage initialization
- `python scripts/init_minio_buckets.py` succeeded
- Buckets confirmed:
  - `river-results`
  - `river-uploads`

### 3) Regression suites
- API gateway:
  - command: `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. pytest --tb=short`
  - result: `34 passed, 1 warning`
- Worker:
  - command: `PYTHONDONTWRITEBYTECODE=1 pytest --tb=short`
  - result: `14 passed`

### 4) Runtime contract replay (release smoke)
Validated run:
- `job_id`: `b3041238-0918-416a-bba1-1cecbb70a782`
- sampled status sequence: `queued -> detection -> exporting -> complete`
- terminal: `status=complete`, `progress=100`, `orientation=downstream`
- `GET /analysis/{job_id}/results` -> `200`
- Postgres `results`/`artifacts` non-null
- MinIO artifact object `stat_object` checks passed
- public artifact URLs returned `403 application/xml` under private-bucket policy (expected private-access behavior)

## Deployment & Release Gates (Must Pass)

### A. Pre-Deployment Gate
- [ ] Release SHA selected and documented
- [ ] Config parity reviewed for target environment
- [ ] Secrets loaded from environment/secret manager
- [ ] Data-plane dependencies healthy (`redis`, `postgres`, `minio`)
- [ ] MinIO access policy decision recorded (private/public)

### B. Schema/Migration Gate
- [ ] Forward migration path verified for target SHA
- [ ] Rollback migration path verified
- [ ] Required schema columns verified post-migration

### C. Build/Test Gate
- [ ] API gateway suite passes with zero failures
- [ ] Worker suite passes with zero failures
- [ ] Persistence script exits 0 (`scripts/validate_persistence.sh`)
- [ ] Health contract checks pass

### D. Release Smoke Gate
- [ ] Submit analysis via `POST /analysis/start`
- [ ] Poll status to terminal `complete`
- [ ] Verify `GET /analysis/{job_id}/results` returns `200`
- [ ] Verify Postgres persistence (`results`, `artifacts`, `orientation`)
- [ ] Verify MinIO object existence for required artifacts

### E. Operational Gate
- [ ] `X-Request-ID` header present on API responses
- [ ] Rate-limiter behavior validated for configured settings
- [ ] Access logs include expected fields (`method`, `path`, `status_code`, `duration_ms`, `request_id`)
- [ ] Worker task lifecycle logs captured
- [ ] Backup and restore procedure for Postgres + MinIO verified in environment
- [ ] Queue policy defined for in-flight jobs (drain timeout / replay rules)

### F. Product/Compliance Gate
- [ ] Open-Risk-Map is explicitly labeled development simulation
- [ ] Release notes avoid scientific/production flood-model claims
- [ ] External communication includes simulation disclaimer

### G. Artifact Access Gate
- [ ] One artifact-access method is selected and tested:
  - authenticated MinIO access (**currently supported**), or
  - intentionally public bucket policy, or
  - pre-signed URL workflow (only if implemented before release)
- [ ] Release notes document artifact retrieval method

### H. Final Decision
- **GO** only if Gates A-G pass.
- **NO-GO** if any mandatory gate fails.

## Minimum Environment Variables (Code-Verified)

### API Gateway
From `api-gateway/river_api/settings.py` and `api-gateway/river_api/services/jobs.py`:
- `DB_HOST`
- `DB_PORT`
- `DB_NAME`
- `DB_USER`
- `DB_PASSWORD`
- `MINIO_ENDPOINT`
- `MINIO_SECURE`
- `API_RATE_LIMIT_ENABLED`
- `API_RATE_LIMIT_RPM`

Important note:
- API Celery routing is currently hardcoded in `api-gateway/river_api/services/celery_client.py`.
- `CELERY_BROKER_URL` / `CELERY_BACKEND_URL` are **not** API runtime controls until externalized.

### Worker
From `worker/river_worker/app.py`:
- `POSTGRES_HOST`
- `POSTGRES_PORT`
- `POSTGRES_DB`
- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `CELERY_BROKER_URL`
- `CELERY_BACKEND_URL`
- `MINIO_ENDPOINT`
- `MINIO_ACCESS_KEY`
- `MINIO_SECRET_KEY`
- `MINIO_SECURE`
- `MINIO_BUCKET_RESULTS`
- `MINIO_DISABLED`
- `USE_OPEN_RISK_MAP`

### MinIO Initialization Script
From `scripts/init_minio_buckets.py`:
- `MINIO_ENDPOINT`
- `MINIO_ACCESS_KEY` (or `MINIO_ROOT_USER` fallback)
- `MINIO_SECRET_KEY` (or `MINIO_ROOT_PASSWORD` fallback)
- `MINIO_SECURE`
- `MINIO_BUCKET_RESULTS`

## Command Reference (Copy/Paste)

### 1) Data-plane readiness
```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
python scripts/init_minio_buckets.py
```

### 2) Migration rehearsal (staging/maintenance only)
Use environment-driven DB credentials:
```bash
export PGHOST=127.0.0.1
export PGPORT=5432
export PGDATABASE=riverintel
export PGUSER=river
export PGPASSWORD='REPLACE_ME'
```

Forward migration rehearsal:
```bash
python - <<'PY'
import os, psycopg2, pathlib
sql = pathlib.Path('migrations/003_add_orientation_artifacts.sql').read_text()
conn = psycopg2.connect(
    host=os.environ['PGHOST'],
    port=os.environ['PGPORT'],
    dbname=os.environ['PGDATABASE'],
    user=os.environ['PGUSER'],
    password=os.environ['PGPASSWORD'],
)
with conn, conn.cursor() as cur:
    cur.execute(sql)
print('forward migration applied')
PY
```

Rollback rehearsal:
```bash
python - <<'PY'
import os, psycopg2, pathlib
sql = pathlib.Path('migrations/003_add_orientation_artifacts_rollback.sql').read_text()
conn = psycopg2.connect(
    host=os.environ['PGHOST'],
    port=os.environ['PGPORT'],
    dbname=os.environ['PGDATABASE'],
    user=os.environ['PGUSER'],
    password=os.environ['PGPASSWORD'],
)
with conn, conn.cursor() as cur:
    cur.execute(sql)
print('rollback migration applied')
PY
```

Rollback verification (columns removed):
```bash
python - <<'PY'
import os, psycopg2, sys
conn = psycopg2.connect(
    host=os.environ['PGHOST'],
    port=os.environ['PGPORT'],
    dbname=os.environ['PGDATABASE'],
    user=os.environ['PGUSER'],
    password=os.environ['PGPASSWORD'],
)
with conn, conn.cursor() as cur:
    cur.execute("""
    SELECT COUNT(*)
    FROM information_schema.columns
    WHERE table_name='analysis_jobs'
      AND column_name IN ('results','artifacts','orientation')
    """)
    count = cur.fetchone()[0]
print('rollback column count', count)
if count != 0:
    sys.exit(1)
PY
```

Re-forward after rollback rehearsal:
```bash
python - <<'PY'
import os, psycopg2, pathlib
sql = pathlib.Path('migrations/003_add_orientation_artifacts.sql').read_text()
conn = psycopg2.connect(
    host=os.environ['PGHOST'],
    port=os.environ['PGPORT'],
    dbname=os.environ['PGDATABASE'],
    user=os.environ['PGUSER'],
    password=os.environ['PGPASSWORD'],
)
with conn, conn.cursor() as cur:
    cur.execute(sql)
print('forward migration re-applied')
PY
```

Schema verification (columns present):
```bash
python - <<'PY'
import os, psycopg2, sys
conn = psycopg2.connect(
    host=os.environ['PGHOST'],
    port=os.environ['PGPORT'],
    dbname=os.environ['PGDATABASE'],
    user=os.environ['PGUSER'],
    password=os.environ['PGPASSWORD'],
)
with conn, conn.cursor() as cur:
    cur.execute("""
    SELECT column_name
    FROM information_schema.columns
    WHERE table_name='analysis_jobs'
      AND column_name IN ('results','artifacts','orientation')
    ORDER BY column_name
    """)
    cols = [r[0] for r in cur.fetchall()]
print(cols)
if cols != ['artifacts', 'orientation', 'results']:
    sys.exit(1)
PY
```

### 3) Build/test gate
```bash
(cd api-gateway && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. pytest --tb=short)
(cd worker && PYTHONDONTWRITEBYTECODE=1 pytest --tb=short)
bash scripts/validate_persistence.sh
```
Pass criteria:
- zero failed tests,
- persistence script exit code `0`.

### 4) Health and observability checks
```bash
curl -sS -D - -o /dev/null "$API_BASE_URL/health" | grep -i '^x-request-id:'
curl -sS "$API_BASE_URL/health"
curl -sS "$API_BASE_URL/health/live"
curl -sS "$API_BASE_URL/health/ready"
(cd api-gateway && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. pytest -q tests/test_observability_ops.py)
```
Pass criteria:
- `X-Request-ID` header present,
- expected health payloads/status,
- observability tests pass.

### 5) Smoke lifecycle + results checks
```bash
export JOB_JSON=$(curl -sS -X POST "$API_BASE_URL/analysis/start" \
  -H 'content-type: application/json' \
  -d '{"catchment_id":"nadder","catchment_url":null,"models":["risk-map"],"config":{"pollutant":"P","randomSeed":909}}')

python - <<'PY'
import json, os, sys, time, urllib.request
api = os.environ['API_BASE_URL']
job = json.loads(os.environ['JOB_JSON'])
job_id = job['job_id']
for _ in range(180):
    with urllib.request.urlopen(f"{api}/analysis/{job_id}/status", timeout=20) as r:
        d = json.loads(r.read().decode())
    if d.get('status') == 'complete':
        break
    time.sleep(0.5)
else:
    print('timeout waiting for complete')
    sys.exit(1)
with urllib.request.urlopen(f"{api}/analysis/{job_id}/results", timeout=20) as r:
    print('results status', r.status)
print('job_id', job_id)
PY
```
Pass criteria:
- start returns `job_id`,
- status reaches `complete`,
- results endpoint returns `200`.

### 6) DB + MinIO persistence checks for smoke job
```bash
python - <<'PY'
import json, os, psycopg2
from minio import Minio
job_id = json.loads(os.environ['JOB_JSON'])['job_id']
conn = psycopg2.connect(
    host=os.environ['PGHOST'],
    port=os.environ['PGPORT'],
    dbname=os.environ['PGDATABASE'],
    user=os.environ['PGUSER'],
    password=os.environ['PGPASSWORD'],
)
with conn, conn.cursor() as cur:
    cur.execute('''
    SELECT status, progress, orientation,
           results IS NOT NULL AS results_present,
           artifacts IS NOT NULL AS artifacts_present,
           artifacts
    FROM analysis_jobs
    WHERE id=%s
    ''', (job_id,))
    row = cur.fetchone()
if not row:
    raise SystemExit('job row not found')
status, progress, orientation, results_present, artifacts_present, artifacts = row
print('db', status, progress, orientation, results_present, artifacts_present)
if status != 'complete' or not results_present or not artifacts_present:
    raise SystemExit('db persistence check failed')

bucket = artifacts.get('bucket', 'river-results')
keys = [
    artifacts.get('results_json'),
    artifacts.get('summary_json'),
    artifacts.get('risk_map_geojson'),
    artifacts.get('combined_layers_geojson'),
]
minio_endpoint = os.environ.get('MINIO_ENDPOINT')
minio_access_key = os.environ.get('MINIO_ACCESS_KEY') or os.environ.get('MINIO_ROOT_USER')
minio_secret_key = os.environ.get('MINIO_SECRET_KEY') or os.environ.get('MINIO_ROOT_PASSWORD')
if not (minio_endpoint and minio_access_key and minio_secret_key):
    raise SystemExit('missing required MinIO credentials/env vars')

client = Minio(
    minio_endpoint,
    access_key=minio_access_key,
    secret_key=minio_secret_key,
    secure=os.environ.get('MINIO_SECURE', 'false').lower() == 'true',
)
for k in keys:
    if not k:
        raise SystemExit('missing artifact key in metadata')
    client.stat_object(bucket, k)
print('minio objects verified')
PY
```
Pass criteria:
- DB row exists with `status=complete`, `results_present=true`, `artifacts_present=true`
- MinIO `stat_object` succeeds for all required artifact keys.

### 7) Queue-state checks before rollback/reopen
```bash
(cd worker && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. celery -A river_worker.app:celery_app inspect active)
(cd worker && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. celery -A river_worker.app:celery_app inspect reserved)
(cd worker && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=. celery -A river_worker.app:celery_app inspect scheduled)
```
Pass criteria:
- in-flight queue state documented,
- explicit drain/replay decision recorded before traffic reopen,
- scheduled tasks accounted for in rollback/reopen decision.

## Release Procedure
1. Confirm release SHA and environment parity.
2. Confirm data-plane health.
3. Run migration rehearsal/verification gate in staging or controlled maintenance window.
4. Run build/test gate.
5. Run health/observability checks.
6. Run smoke lifecycle + results gate.
7. Record all evidence (commands, outputs, `job_id`) in release notes.
8. Tag and deploy.
9. Run post-deploy health and one-job smoke before announcement.

## Rollback Plan

### Rollback triggers
- health contract regression,
- stuck/failed job processing beyond accepted threshold,
- DB/MinIO persistence write failure,
- schema/code mismatch.

### Rollback actions
1. Stop new intake (`POST /analysis/start`).
2. Capture queue state (`active`, `reserved`, `scheduled`) and apply queue policy:
   - drain-with-timeout, or
   - forced stop + explicit replay queue list.
3. Re-deploy previous known-good app tag/commit.
4. Apply rollback migration in controlled maintenance mode if required.
5. Restart API + worker.
6. Re-run health + smoke + persistence checks.
7. Reopen traffic only after all mandatory gates pass.

## Known Risks
1. Open-Risk-Map remains development simulation; production-science claims are prohibited.
2. Private buckets cause `403` for unauthenticated public object URLs unless policy/access method is changed.
3. API Celery routing is hardcoded; configuration drift risk remains until externalized.

## Outcome
Task 9 checklist completed with explicit executable gates, migration/rollback coverage, and evidence-backed release criteria.