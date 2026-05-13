from fastapi import APIRouter
from fastapi.responses import JSONResponse

from ..services.db import ping_db

router = APIRouter()


@router.get("/health")
async def health():
    db_ok = await ping_db()
    return {"status": "ok", "db": db_ok}


@router.get("/health/live")
async def health_live():
    return {"status": "ok", "service": "api-gateway"}


@router.get("/health/ready")
async def health_ready():
    db_ok = await ping_db()
    if db_ok:
        return {"status": "ok", "db": True}
    return JSONResponse(status_code=503, content={"status": "degraded", "db": False})
