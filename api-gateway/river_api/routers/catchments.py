from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Any, Optional
from ..services import repo

router = APIRouter(prefix="/catchments", tags=["catchments"])


class Catchment(BaseModel):
    id: str
    name: str
    area_ha: float | None = None
    water_body_id: str | None = None


class CatchmentDetail(BaseModel):
    id: str
    name: str
    area_ha: float | None = None
    water_body_id: str | None = None
    bbox: Any | None = None
    polygon_geojson: Any | None = None


class PaginatedCatchments(BaseModel):
    total: int
    page: int
    limit: int
    offset: int
    data: List[Catchment]


@router.get("", response_model=PaginatedCatchments)
async def list_catchments(
    page: int = Query(1, ge=1, description="Page number (starting from 1)"),
    limit: int = Query(50, ge=1, le=100, description="Number of items per page"),
    offset: int | None = Query(None, ge=0, description="Number of items to skip (alternative to page)")
):
    return await repo.list_catchments(page=page, limit=limit, offset=offset)


@router.get("/{catchment_id}", response_model=CatchmentDetail)
async def get_catchment(catchment_id: str):
    data = await repo.get_catchment_by_id(catchment_id)
    if not data:
        raise HTTPException(status_code=404, detail="Catchment not found")
    return data
