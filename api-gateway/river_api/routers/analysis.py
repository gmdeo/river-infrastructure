from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import List, Any, Optional, Dict
from ..services import jobs
from ..services.celery_client import enqueue_analysis

router = APIRouter(prefix="/analysis", tags=["analysis"])

class StartAnalysisInput(BaseModel):
    catchment_id: str
    catchment_url: str | None = None
    models: List[str]
    config: Any

@router.get("", response_model=dict)
async def list_analysis_jobs(
    page: int = Query(1, ge=1, description="Page number (starting from 1)"),
    limit: int = Query(50, ge=1, le=100, description="Number of items per page"),
    offset: int | None = Query(None, ge=0, description="Number of items to skip (alternative to page)")
):
    return await jobs.list_jobs(page=page, limit=limit, offset=offset)

@router.post("/start")
async def start_analysis(payload: StartAnalysisInput):
    job_id = await jobs.create_job(
        payload.catchment_id,
        payload.models,
        payload.config,
        catchment_url=payload.catchment_url,
    )
    enqueue_analysis(job_id)
    return {"job_id": job_id}

class JobStatus(BaseModel):
    job_id: str
    status: str
    progress: int
    message: str
    log: List[str]
    orientation: Optional[str] = None
    artifacts: Optional[Dict[str, Any]] = None

@router.get("/{job_id}/status", response_model=JobStatus)
async def get_status(job_id: str):
    data = await jobs.get_job_status(job_id)
    if not data:
        raise HTTPException(status_code=404, detail="job not found")
    return data
