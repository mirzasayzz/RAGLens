"""Job endpoints: poll a running upload or chat job for live events."""

from fastapi import APIRouter, HTTPException

from .. import jobs

router = APIRouter()


@router.get("/jobs/{job_id}")
def get_job(job_id: str):
    job = jobs.get_job(job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return {
        "id": job["id"],
        "kind": job["kind"],
        "status": job["status"],
        "current_stage": job["current_stage"],
        "events": job["events"],
        "partial_answer": job["partial_answer"],
        "answer": job["answer"],
        "sources": job["sources"],
        "ranked": job["ranked"],
        "ranked_total": job["ranked_total"],
        "prompt": job["prompt"],
        "trace": job["trace"],
        "total_ms": job["total_ms"],
        "result": job["result"],
        "error": job["error"],
    }
