from sqlalchemy import text
from .db import AsyncSessionLocal
import json


async def create_job(catchment_id: str, models: list, config: dict) -> str:
    query = text(
        """
        INSERT INTO analysis_jobs (catchment_id, status, progress, models, config)
        VALUES (:catchment_id, 'queued', 0, :models, :config)
        RETURNING id
        """
    )
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            query,
            {
                "catchment_id": catchment_id,
                "models": json.dumps(models),
                "config": json.dumps(config),
            },
        )
        await session.commit()
        job_id = str(result.scalar_one())
        return job_id


async def list_jobs(page: int = 1, limit: int = 50, offset: int | None = None):
    # Calculate offset from page if not provided
    if offset is None:
        offset = (page - 1) * limit

    # Get total count
    count_query = text("SELECT COUNT(*) FROM analysis_jobs")
    async with AsyncSessionLocal() as session:
        count_result = await session.execute(count_query)
        total = count_result.scalar_one()

    # Get paginated results
    query = text(
        """
        SELECT id, catchment_id, status, progress, created_at, completed_at
        FROM analysis_jobs
        ORDER BY created_at DESC
        LIMIT :limit OFFSET :offset
        """
    )
    async with AsyncSessionLocal() as session:
        result = await session.execute(query, {"limit": limit, "offset": offset})
        rows = result.fetchall()
        data = [
            {
                "job_id": str(r[0]),
                "catchment_id": r[1],
                "status": r[2],
                "progress": r[3],
                "created_at": r[4].isoformat() if r[4] else None,
                "completed_at": r[5].isoformat() if r[5] else None,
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


async def get_job_status(job_id: str):
    query = text(
        """
        SELECT id, status, progress, message, log
        FROM analysis_jobs
        WHERE id = :job_id
        """
    )
    async with AsyncSessionLocal() as session:
        result = await session.execute(query, {"job_id": job_id})
        row = result.first()
        if not row:
            return None
        # message/log may be NULL for older rows
        message = row[3] if row[3] is not None else "queued"
        log = row[4] if row[4] is not None else []
        return {
            "job_id": str(row[0]),
            "status": row[1],
            "progress": row[2],
            "message": message,
            "log": log,
        }


async def get_job_results(job_id: str):
    query = text(
        """
        SELECT id, status, results
        FROM analysis_jobs
        WHERE id = :job_id
        """
    )
    async with AsyncSessionLocal() as session:
        result = await session.execute(query, {"job_id": job_id})
        row = result.first()
        if not row:
            return None
        return {"job_id": str(row[0]), "status": row[1], "results": row[2]}
