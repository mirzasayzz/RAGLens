"""Chat endpoints: ask a question, get stats.

POST /api/chat returns {job_id} at once and runs the pipeline in
the background; poll GET /api/jobs/{job_id} for live events, the
streaming partial answer, and the final answer with sources.
With ?sync=true it answers inline and returns the result directly,
as before.
"""

from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel

from .. import jobs, state
from ..rag.pipeline import ask, ask_with_events

router = APIRouter()


class ChatRequest(BaseModel):
    question: str
    top_k: int = 3


async def _run_chat_job(job: dict, question: str, top_k: int):
    try:
        result = await ask_with_events(question, state.store, job, top_k=top_k)
        jobs.finish_job(job, result)
    except Exception as e:
        jobs.fail_job(job, str(e))


@router.post("/chat")
async def chat(req: ChatRequest, background: BackgroundTasks, sync: bool = False):
    if not req.question.strip():
        return {"answer": "Please type a question first.", "sources": [], "prompt": "", "trace": [], "total_ms": 0}
    if sync:
        return await ask(req.question, state.store, top_k=req.top_k)
    job = jobs.create_job("chat")
    background.add_task(_run_chat_job, job, req.question, req.top_k)
    return {"job_id": job["id"]}


@router.get("/stats")
def stats():
    return {
        "documents": len(state.documents),
        "chunks": state.store.count,
        "indexed": state.store.indexed,
        "embedder": state.store.embedder.name,
        "dim": state.store.dim,
    }
