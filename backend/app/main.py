"""FastAPI app. Run with: uvicorn app.main:app --reload --port 8000"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, state
from .api import chat, documents, jobs
from .rag.chunker import chunk_text
from .rag.loader import extract_text

app = FastAPI(title="RAGLens - learn RAG by using it")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(jobs.router, prefix="/api")


@app.on_event("startup")
def startup():
    # Reload saved documents from disk so the list survives a restart.
    state.load_meta()
    for doc in list(state.documents.values()):
        path = os.path.join(config.UPLOAD_DIR, doc["file"])
        if not os.path.exists(path):
            continue
        with open(path, "rb") as f:
            content = f.read()
        try:
            extracted = extract_text(doc["name"], content)
        except Exception:
            continue
        state.doc_chunks[doc["id"]] = chunk_text(
            extracted["text"], doc["name"], doc.get("chunk_size", 1000), doc.get("overlap", 200)
        )
    state.rebuild_store()


@app.get("/api/health")
def health():
    return {"status": "ok", "documents": len(state.documents), "chunks": state.store.count}
