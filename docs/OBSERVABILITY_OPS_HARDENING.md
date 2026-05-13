## Observability and Ops Hardening (Task 7)

Implemented in `api-gateway` with minimal scoped changes.

### 1) Request observability middleware
- Added HTTP middleware in `river_api/main.py`.
- Request ID behavior:
  - Uses incoming `x-request-id` when present.
  - Otherwise generates a UUID4 request ID.
- Always sets `X-Request-ID` on responses, including middleware-generated errors.
- Explicitly set for middleware-generated `429` and `500` responses.

  - `app_name`
  - `app_version`
  - `method`
  - `path`
  - `status_code`
  - `duration_ms`
  - `request_id`

### 2) Health routes
- Existing `GET /health` kept as-is in behavior (`{"status":"ok","db":<bool>}`).
- Added `GET /health/live`:
  - `200 {"status":"ok","service":"api-gateway"}`
- Added `GET /health/ready`:
  - `200 {"status":"ok","db":true}` when DB ping succeeds.
  - `503 {"status":"degraded","db":false}` when DB ping fails.

### 3) Optional in-memory rate limiting
- Added in `river_api/main.py`.
- Controlled by settings:
  - `api_rate_limit_enabled` (default `true`)
  - `api_rate_limit_rpm` (default `120`)
- Applied only to:
  - `POST /analysis/start`
  - `GET /analysis/{job_id}/results`
- Keying strategy:
  - client host + route group (`analysis_start` / `analysis_results`)
- Exceeded limit response:
  - `429 {"detail":"rate limit exceeded"}`

### 4) Typed settings fields
- Added in `river_api/settings.py`:
  - `app_name`
  - `app_version`
  - `api_rate_limit_enabled`
  - `api_rate_limit_rpm` with `ge=1` validation
- Existing DB default values kept unchanged.

### 5) Tests
- Added `api-gateway/tests/test_observability_ops.py` covering:
  - `X-Request-ID` on `/health`
  - passthrough incoming `x-request-id`
  - `/health/live` contract
  - `/health/ready` contract (`200` or `503` schema)
  - forced rate limiting on `/analysis/start` (second request `429`)
  - limiter disabled mode on `/analysis/start` (both `200`)
  - limiter on `/analysis/{job_id}/results`
