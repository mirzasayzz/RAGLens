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
        chunks = chunk_text(
            extracted["text"], doc["name"], doc.get("chunk_size", 1000), doc.get("overlap", 200)
        )
        # Refresh the record from the fresh extraction: the new
        # PyMuPDF path can read a few more chars than PyPDF2 did,
        # so the stored counts would otherwise go stale.
        doc["pages"] = extracted["pages"]
        doc["chars"] = len(extracted["text"])
        doc["chunk_count"] = len(chunks)
        state.doc_chunks[doc["id"]] = chunks
    if state.doc_chunks:
        state.rebuild_store()
        state.save_meta()
    elif state.store.load():
        # No saved files, but a saved FAISS index is on disk:
        # rebuild the document list from its chunks.
        state.documents = {}
        state.doc_chunks = {}
        for chunk in state.store.chunks:
            doc_name = chunk["doc_name"]
            doc_id = "sample-" + doc_name.replace(".", "-").replace(" ", "-")
            if doc_id not in state.documents:
                state.documents[doc_id] = {
                    "id": doc_id,
                    "name": doc_name,
                    "pages": 1,
                    "chars": 0,
                    "chunk_count": 0,
                    "chunk_size": 1000,
                    "overlap": 200,
                    "file": "",
                }
            state.documents[doc_id]["chunk_count"] += 1
            state.documents[doc_id]["chars"] += len(chunk["text"])
            state.doc_chunks.setdefault(doc_id, []).append(chunk)
    if state.store.count == 0:
        # Nothing survived the restart (free Render wipes uploads):
        # index the bundled sample doc so the app always works.
        _index_sample()


def _index_sample():
    """Index the bundled sample document. Used at startup when the
    store is empty, and by POST /api/documents/sample."""
    import uuid

    from .rag.loader import extract_text as _extract

    if not os.path.exists(config.SAMPLE_DOC):
        return None
    with open(config.SAMPLE_DOC, "rb") as f:
        content = f.read()
    extracted = _extract(config.SAMPLE_DOC_NAME, content)
    doc_id = uuid.uuid4().hex[:12]
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    safe_name = f"{doc_id}_{config.SAMPLE_DOC_NAME}"
    with open(os.path.join(config.UPLOAD_DIR, safe_name), "wb") as f:
        f.write(content)
    chunks = chunk_text(extracted["text"], config.SAMPLE_DOC_NAME, 1000, 200)
    doc = {
        "id": doc_id,
        "name": config.SAMPLE_DOC_NAME,
        "pages": extracted["pages"],
        "chars": len(extracted["text"]),
        "chunk_count": len(chunks),
        "chunk_size": 1000,
        "overlap": 200,
        "file": safe_name,
    }
    state.documents[doc_id] = doc
    state.doc_chunks[doc_id] = chunks
    state.rebuild_store()
    state.save_meta()
    return doc


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "documents": len(state.documents),
        "chunks": state.store.count,
        "embedder": state.store.embedder.name,
        "vector_store": "faiss",
        "dim": state.store.dim,
    }
