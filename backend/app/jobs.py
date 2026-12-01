"""In-memory job store for live progress.

Every upload and every chat question creates a job. The background
task writes one event per real stage as it happens, with real
numbers from the work itself. The frontend polls the job and shows
each event as it arrives, so nothing on screen is guessed or faked.
"""

import time
import uuid

_jobs: dict[str, dict] = {}


def create_job(kind: str) -> dict:
    job = {
        "id": uuid.uuid4().hex[:12],
        "kind": kind,
        "status": "running",
        "current_stage": None,
        "events": [],
        "partial_answer": "",
        "answer": "",
        "sources": [],
        "ranked": [],
        "ranked_total": 0,
        "prompt": "",
        "trace": [],
        "total_ms": 0,
        "result": None,
        "error": "",
        "started_at": time.time(),
    }
    _jobs[job["id"]] = job
    if len(_jobs) > 20:
        oldest = sorted(_jobs.values(), key=lambda j: j["started_at"])[:-20]
        for old in oldest:
            _jobs.pop(old["id"], None)
    return job


def get_job(job_id: str):
    return _jobs.get(job_id)


def elapsed_ms(job: dict) -> float:
    return round((time.time() - job["started_at"]) * 1000, 1)


def add_event(job: dict, stage: str, stage_name: str, kind: str, detail: str, data: dict = None):
    """kind is start, progress, or done. One event per real step.
    data is optional real payload, for example a chunk preview or a
    vector strip, so the UI can visualise the step from real data."""
    event = {
        "ms": elapsed_ms(job),
        "stage": stage,
        "stage_name": stage_name,
        "kind": kind,
        "detail": detail,
    }
    if data is not None:
        event["data"] = data
    job["events"].append(event)
    if kind in ("start", "progress"):
        job["current_stage"] = stage
    if kind == "done":
        job["current_stage"] = None


def finish_job(job: dict, result: dict):
    job["status"] = "done"
    job["total_ms"] = elapsed_ms(job)
    job["result"] = result


def fail_job(job: dict, message: str):
    job["status"] = "error"
    job["error"] = message
    job["total_ms"] = elapsed_ms(job)
    add_event(job, job["current_stage"] or "upload", "Error", "done", message)
