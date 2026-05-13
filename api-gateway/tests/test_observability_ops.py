import json
import logging

from fastapi.testclient import TestClient
import pytest

from river_api.main import app
from river_api.settings import settings
import river_api.main as main_module
import river_api.routers.analysis as analysis_router
import river_api.routers.results as results_router


@pytest.fixture(autouse=True)
def reset_rate_limit_state():
    prev_enabled = settings.api_rate_limit_enabled
    prev_rpm = settings.api_rate_limit_rpm
    main_module._rate_limit_events.clear()
    yield
    settings.api_rate_limit_enabled = prev_enabled
    settings.api_rate_limit_rpm = prev_rpm
    main_module._rate_limit_events.clear()


def test_health_has_x_request_id_header():
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert "X-Request-ID" in r.headers
    assert r.headers["X-Request-ID"]


def test_health_passthrough_incoming_request_id():
    client = TestClient(app)
    request_id = "req-12345"
    r = client.get("/health", headers={"x-request-id": request_id})
    assert r.status_code == 200
    assert r.headers.get("X-Request-ID") == request_id


def test_health_live_contract():
    client = TestClient(app)
    r = client.get("/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "api-gateway"}


def test_health_ready_contract_db_up(monkeypatch):
    async def fake_ping_db():
        return True

    monkeypatch.setattr("river_api.routers.health.ping_db", fake_ping_db)

    client = TestClient(app)
    r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": True}


def test_health_ready_contract_db_down(monkeypatch):
    async def fake_ping_db():
        return False

    monkeypatch.setattr("river_api.routers.health.ping_db", fake_ping_db)

    client = TestClient(app)
    r = client.get("/health/ready")
    assert r.status_code == 503
    assert r.json() == {"status": "degraded", "db": False}


def test_rate_limit_forced_on_analysis_start(monkeypatch):
    async def fake_create_job(
        catchment_id: str,
        models: list[str],
        config: dict,
        catchment_url: str | None = None,
    ) -> str:
        return "job-1"

    monkeypatch.setattr(analysis_router.jobs, "create_job", fake_create_job)
    monkeypatch.setattr(analysis_router, "enqueue_analysis", lambda job_id: None)

    settings.api_rate_limit_enabled = True
    settings.api_rate_limit_rpm = 1

    client = TestClient(app)
    payload = {
        "catchment_id": "nadder",
        "catchment_url": None,
        "models": ["risk-map"],
        "config": {"pollutant": "P"},
    }

    first = client.post("/analysis/start", json=payload)
    second = client.post("/analysis/start", json=payload)

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json() == {"detail": "rate limit exceeded"}


def test_rate_limiter_disabled_for_analysis_start(monkeypatch):
    async def fake_create_job(
        catchment_id: str,
        models: list[str],
        config: dict,
        catchment_url: str | None = None,
    ) -> str:
        return "job-1"

    monkeypatch.setattr(analysis_router.jobs, "create_job", fake_create_job)
    monkeypatch.setattr(analysis_router, "enqueue_analysis", lambda job_id: None)

    settings.api_rate_limit_enabled = False
    settings.api_rate_limit_rpm = 1

    client = TestClient(app)
    payload = {
        "catchment_id": "nadder",
        "catchment_url": None,
        "models": ["risk-map"],
        "config": {"pollutant": "P"},
    }

    first = client.post("/analysis/start", json=payload)
    second = client.post("/analysis/start", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200


def test_rate_limiter_applies_to_analysis_results(monkeypatch):
    async def fake_get_job_results(job_id: str):
        return {
            "job_id": job_id,
            "status": "complete",
            "results": {"summary": {"ok": True}},
            "artifacts": None,
        }

    monkeypatch.setattr(results_router.jobs, "get_job_results", fake_get_job_results)

    settings.api_rate_limit_enabled = True
    settings.api_rate_limit_rpm = 1

    client = TestClient(app)

    first = client.get("/analysis/job-1/results")
    second = client.get("/analysis/job-1/results")

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.json() == {"detail": "rate limit exceeded"}


def test_rate_limiter_is_method_aware(monkeypatch):
    async def fake_list_jobs():
        return []

    monkeypatch.setattr(analysis_router.jobs, "list_jobs", fake_list_jobs)

    settings.api_rate_limit_enabled = True
    settings.api_rate_limit_rpm = 1

    client = TestClient(app)

    # GET /analysis/start should not be rate limited (only POST is targeted)
    first = client.get("/analysis/start")
    second = client.get("/analysis/start")

    assert first.status_code == 405
    assert second.status_code == 405


def test_non_target_routes_not_rate_limited():
    settings.api_rate_limit_enabled = True
    settings.api_rate_limit_rpm = 1

    client = TestClient(app)

    for _ in range(3):
        r = client.get("/health")
        assert r.status_code == 200


def test_structured_access_log_contains_required_fields(caplog):
    client = TestClient(app)

    with caplog.at_level(logging.INFO, logger="river_api.access"):
        r = client.get("/health", headers={"x-request-id": "req-log-1"})

    assert r.status_code == 200

    records = [rec for rec in caplog.records if rec.name == "river_api.access"]
    assert records, "Expected at least one access log record"

    payload = json.loads(records[-1].message)
    assert payload["method"] == "GET"
    assert payload["path"] == "/health"
    assert payload["status_code"] == 200
    assert isinstance(payload["duration_ms"], int)
    assert payload["request_id"] == "req-log-1"
    assert payload["app_name"]
    assert payload["app_version"]


def test_unhandled_exception_still_gets_request_id_header(monkeypatch):
    async def boom():
        raise RuntimeError("boom")

    monkeypatch.setattr("river_api.routers.health.ping_db", boom)

    client = TestClient(app)
    r = client.get("/health", headers={"x-request-id": "req-err-1"})

    assert r.status_code == 500
    assert r.headers.get("X-Request-ID") == "req-err-1"
    assert r.json() == {"detail": "internal server error"}
