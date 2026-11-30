"""Document endpoints: upload, list, delete, view chunks.

After every upload or delete the TF-IDF index is re-fit on all
remaining chunks, so search always matches the current documents.
"""

import os
import uuid

from fastapi import APIRouter, File, HTTPException, UploadFile

from .. import config, state
from ..rag.chunker import chunk_text
from ..rag.loader import extract_text

router = APIRouter()

ALLOWED = {".pdf", ".txt", ".md", ".docx"}


def _chunk_settings():
    # Chunk settings live on the doc so the UI can show what was used.
    return {"chunk_size": 1000, "overlap": 200}


@router.post("/documents/upload")
async def upload(file: UploadFile = File(...), chunk_size: int = 1000, overlap: int = 200):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED:
        raise HTTPException(400, f"Only PDF, TXT, MD and DOCX files are allowed, got {ext}")
    content = await file.read()
    try:
        extracted = extract_text(file.filename, content)
    except Exception as e:
        raise HTTPException(400, f"Could not read this file: {e}")

    doc_id = uuid.uuid4().hex[:12]
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    safe_name = f"{doc_id}_{file.filename}"
    with open(os.path.join(config.UPLOAD_DIR, safe_name), "wb") as f:
        f.write(content)

    chunks = chunk_text(extracted["text"], file.filename, chunk_size, overlap)
    doc = {
        "id": doc_id,
        "name": file.filename,
        "pages": extracted["pages"],
        "chars": len(extracted["text"]),
        "chunk_count": len(chunks),
        "chunk_size": chunk_size,
        "overlap": overlap,
        "file": safe_name,
    }
    state.documents[doc_id] = doc
    state.doc_chunks[doc_id] = chunks
    state.rebuild_store()
    state.save_meta()
    return doc


@router.get("/documents")
def list_documents():
    return list(state.documents.values())


@router.get("/documents/{doc_id}/chunks")
def get_chunks(doc_id: str):
    if doc_id not in state.documents:
        raise HTTPException(404, "Document not found")
    return state.doc_chunks.get(doc_id, [])


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    if doc_id not in state.documents:
        raise HTTPException(404, "Document not found")
    doc = state.documents.pop(doc_id)
    state.doc_chunks.pop(doc_id, None)
    path = os.path.join(config.UPLOAD_DIR, doc["file"])
    if os.path.exists(path):
        os.remove(path)
    state.rebuild_store()
    state.save_meta()
    return {"deleted": doc_id}
