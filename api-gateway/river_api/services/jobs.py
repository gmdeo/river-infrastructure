from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from .db import AsyncSessionLocal
import json
import os
import logging


logger = logging.getLogger(__name__)


def _get_minio_public_url(bucket: str, key: str) -> str:
    """Generate a public MinIO URL for an object.
    
    Args:
        bucket: MinIO bucket name
        key: Object key within the bucket
        
    Returns:
        Public URL for accessing the object
        
    Raises:
        ValueError: If required environment variables are not configured
    """
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    if not endpoint:
        raise ValueError("MINIO_ENDPOINT environment variable must be set")
        
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"
    protocol = "https" if secure else "http"
    return f"{protocol}://{endpoint}/{bucket}/{key}"


async def create_job(
    catchment_id: str,
    models: list[str],
    config: dict,
    catchment_url: str | None = None,
) -> str:
    """Create a new analysis job.

    Args:
        catchment_id: The catchment identifier
        models: List of model names to run
        config: Configuration dictionary for the analysis
        catchment_url: Optional custom catchment geometry source URL

    Returns:
        The unique job identifier
    """
    query_with_url = text(
        """
        INSERT INTO analysis_jobs (catchment_id, catchment_url, status, progress, models, config)
        VALUES (:catchment_id, :catchment_url, 'queued', 0, :models, :config)
        RETURNING id
        """
    )
    query_legacy = text(
        """
        INSERT INTO analysis_jobs (catchment_id, status, progress, models, config)
        VALUES (:catchment_id, 'queued', 0, :models, :config)
        RETURNING id
        """
    )

    params = {
        "catchment_id": catchment_id,
        "catchment_url": catchment_url,
        "models": json.dumps(models),
        "config": json.dumps(config),
    }

    async with AsyncSessionLocal() as session:
        try:
            result = await session.execute(query_with_url, params)
            await session.commit()
            return str(result.scalar_one())
        except SQLAlchemyError as exc:
            # Backward-compat path for environments where catchment_url migration
            # has not yet been applied.
            await session.rollback()
            logger.warning(
                "create_job fallback to legacy insert without catchment_url: %s",
                exc,
            )
            legacy_params = {
                "catchment_id": catchment_id,
                "models": json.dumps(models),
                "config": json.dumps(config),
            }
            result = await session.execute(query_legacy, legacy_params)
            await session.commit()
            return str(result.scalar_one())


async def list_jobs(page: int = 1, limit: int = 50, offset: int | None = None) -> dict:
    """List analysis jobs with pagination.
    
    Args:
        page: Page number (1-indexed)
        limit: Number of jobs per page
        offset: Optional offset to start from (overrides page if provided)
        
    Returns:
        Dictionary containing total count, pagination metadata, and job list
    """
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


async def get_job_status(job_id: str) -> dict | None:
    """Get the status of an analysis job.
    
    Args:
        job_id: The unique job identifier
        
    Returns:
        Dictionary containing job_id, status, progress, message, log, orientation, and artifacts
        None if job not found
    """
    query = text(
        """
        SELECT id, status, progress, message, log, orientation, artifacts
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
        orientation = row[5] if row[5] is not None else None
        artifacts = row[6] if row[6] is not None else {}
        return {
            "job_id": str(row[0]),
            "status": row[1],
            "progress": row[2],
            "message": message,
            "log": log,
            "orientation": orientation,
            "artifacts": artifacts,
        }


async def get_job_results(job_id: str) -> dict | None:
    """Get job results with artifact URLs.
    
    Args:
        job_id: The unique job identifier
        
    Returns:
        Dictionary containing job_id, status, results, and artifacts with public URLs
        None if job not found
        
    Raises:
        ValueError: If MinIO is not configured properly for artifact URL generation
    """
    query = text(
        """
        SELECT id, status, results, artifacts
        FROM analysis_jobs
        WHERE id = :job_id
        """
    )
    async with AsyncSessionLocal() as session:
        result = await session.execute(query, {"job_id": job_id})
        row = result.first()
        if not row:
            return None
        
        # Process artifacts to include public URLs
        artifacts = row[3] if row[3] is not None else None
        if artifacts and isinstance(artifacts, dict):
            bucket = artifacts.get("bucket")
            if bucket:
                # Generate public URLs for artifacts
                artifacts_with_urls = {
                    **artifacts,
                    "urls": {}
                }
                for key_name, object_key in artifacts.items():
                    if key_name not in ["bucket", "urls"]:
                        artifacts_with_urls["urls"][key_name] = _get_minio_public_url(bucket, object_key)
                artifacts = artifacts_with_urls
        
        return {
            "job_id": str(row[0]), 
            "status": row[1], 
            "results": row[2],
            "artifacts": artifacts
        }
