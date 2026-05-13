from fastapi import APIRouter, HTTPException
from ..services import jobs

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.get("/{job_id}/results")
async def get_results(job_id: str):
    data = await jobs.get_job_results(job_id)
    if not data:
        raise HTTPException(status_code=404, detail="job not found")
    if data["status"] != "complete" or data["results"] is None:
        raise HTTPException(status_code=409, detail="results not ready")
    
    return {
        "job_id": data["job_id"], 
        "results": data["results"],
        "artifacts": data.get("artifacts")  # Include artifacts with URLs
    }
