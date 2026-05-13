import json
import logging
import re
import time
import uuid
from collections import defaultdict, deque
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .routers import analysis, catchments, health, results
from .settings import settings

app = FastAPI(title=settings.app_name, version=settings.app_version)

access_logger = logging.getLogger("river_api.access")

_RATE_LIMIT_ROUTES = (
    ("POST", "analysis_start", re.compile(r"^/analysis/start$")),
    ("GET", "analysis_results", re.compile(r"^/analysis/[^/]+/results$")),
)
_rate_limit_events: dict[tuple[str, str], deque[float]] = defaultdict(deque)
_rate_limit_lock = Lock()


# Dev-friendly CORS. Tighten in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _rate_limit_group(method: str, path: str) -> str | None:
    for target_method, group, pattern in _RATE_LIMIT_ROUTES:
        if method == target_method and pattern.match(path):
            return group
    return None


def _is_rate_limited(client_host: str, group: str) -> bool:
    now = time.time()
    window_start = now - 60
    key = (client_host, group)

    with _rate_limit_lock:
        events = _rate_limit_events[key]
        while events and events[0] <= window_start:
            events.popleft()
        if len(events) >= settings.api_rate_limit_rpm:
            return True
        events.append(now)
    return False


def _log_request(method: str, path: str, status_code: int, duration_ms: int, request_id: str) -> None:
    access_logger.info(
        json.dumps(
            {
                "app_name": settings.app_name,
                "app_version": settings.app_version,
                "method": method,
                "path": path,
                "status_code": status_code,
                "duration_ms": duration_ms,
                "request_id": request_id,
            }
        )
    )


@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    start = time.perf_counter()
    request_id = request.headers.get("x-request-id") or str(uuid.uuid4())

    group = _rate_limit_group(request.method, request.url.path)
    if settings.api_rate_limit_enabled and group is not None:
        client_host = request.client.host if request.client else "unknown"
        if _is_rate_limited(client_host, group):
            response = JSONResponse(status_code=429, content={"detail": "rate limit exceeded"})
            response.headers["X-Request-ID"] = request_id
            duration_ms = int((time.perf_counter() - start) * 1000)
            _log_request(request.method, request.url.path, response.status_code, duration_ms, request_id)
            return response

    try:
        response = await call_next(request)
    except Exception:
        response = JSONResponse(status_code=500, content={"detail": "internal server error"})

    response.headers["X-Request-ID"] = request_id
    duration_ms = int((time.perf_counter() - start) * 1000)
    _log_request(request.method, request.url.path, response.status_code, duration_ms, request_id)
    return response


app.include_router(health.router)
app.include_router(analysis.router)
app.include_router(catchments.router)
app.include_router(results.router)
