from fastapi import APIRouter
from ..services.db import ping_db

router = APIRouter()

@router.get("/health")
async def health():
    db_ok = await ping_db()
    return {"status": "ok", "db": db_ok}
