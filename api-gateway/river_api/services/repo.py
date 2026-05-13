from sqlalchemy import text
from .db import AsyncSessionLocal


async def list_catchments(page: int = 1, limit: int = 50, offset: int | None = None):
    # Calculate offset from page if not provided
    if offset is None:
        offset = (page - 1) * limit

    # Get total count
    count_query = text("SELECT COUNT(*) FROM catchments")
    async with AsyncSessionLocal() as session:
        count_result = await session.execute(count_query)
        total = count_result.scalar_one()

    # Get paginated results
    query = text(
        "SELECT id, name, area_ha, water_body_id FROM catchments ORDER BY name LIMIT :limit OFFSET :offset"
    )
    async with AsyncSessionLocal() as session:
        result = await session.execute(query, {"limit": limit, "offset": offset})
        rows = result.fetchall()
        data = [
            {
                "id": r[0],
                "name": r[1],
                "area_ha": r[2],
                "water_body_id": r[3],
            }
            for r in rows
        ]

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "offset": offset,
        "data": data,
    }


async def get_catchment_by_id(catchment_id: str):
    query = text(
        "SELECT id, name, area_ha, water_body_id, bbox, polygon_geojson FROM catchments WHERE id = :catchment_id"
    )
    async with AsyncSessionLocal() as session:
        result = await session.execute(query, {"catchment_id": catchment_id})
        row = result.first()
        if not row:
            return None
        return {
            "id": row[0],
            "name": row[1],
            "area_ha": row[2],
            "water_body_id": row[3],
            "bbox": row[4],
            "polygon_geojson": row[5],
        }
