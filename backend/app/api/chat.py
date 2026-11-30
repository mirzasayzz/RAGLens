"""Chat endpoints: ask a question, get stats."""

from fastapi import APIRouter
from pydantic import BaseModel

from .. import state
from ..rag.pipeline import ask

router = APIRouter()


class ChatRequest(BaseModel):
    question: str
    top_k: int = 3


@router.post("/chat")
async def chat(req: ChatRequest):
    if not req.question.strip():
        return {"answer": "Please type a question first.", "sources": [], "prompt": "", "trace": [], "total_ms": 0}
    return await ask(req.question, state.store, top_k=req.top_k)


@router.get("/stats")
def stats():
    return {
        "documents": len(state.documents),
        "chunks": state.store.count,
        "indexed": state.store.matrix is not None,
    }
