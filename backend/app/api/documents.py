"""Document endpoints: upload, list, delete, view chunks.

Uploads run as jobs so the UI can watch each real stage happen.
POST /api/documents/upload returns {job_id} at once; poll
GET /api/jobs/{job_id} for live events. With ?sync=true the upload
runs inline and returns the document directly, as before.

After every upload or delete the FAISS index is rebuilt on all
remaining chunks, so search always matches the current documents.
"""

import os
import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from .. import config, jobs, state
from ..rag.chunker import chunk_text
from ..rag.loader import extract_text, extract_text_with_progress

router = APIRouter()

ALLOWED = {".pdf", ".txt", ".md", ".docx"}


def _chunk_preview(chunk: dict) -> dict:
    words = chunk["text"].split()
    return {
        "chunk_index": chunk["chunk_index"],
        "chunk_id": chunk["id"],
        "start_char": chunk["start_char"],
        "end_char": chunk["end_char"],
        "preview": " ".join(words[:12]),
    }


async def _run_index_job(job: dict, content: bytes, filename: str, chunk_size: int, overlap: int, doc: dict):
    """Shared core of upload and reindex: extract, chunk, embed,
    store. The caller saves the file and builds the doc record
    first; this fills in pages, chars and chunk_count, rebuilds
    the FAISS store and finishes the job with the doc."""
    jobs.add_event(job, "extract", "Extract Text", "start", f"Reading text from {filename}")

    def on_page(page: int, total: int, chars: int):
        jobs.add_event(
            job, "extract", "Extract Text", "progress",
            f"Extracted page {page} of {total}, {chars} characters so far",
        )

    try:
        extracted = extract_text_with_progress(filename, content, on_page=on_page)
    except Exception as e:
        raise HTTPException(400, f"Could not read this file: {e}")
    jobs.add_event(
        job, "extract", "Extract Text", "done",
        f"{extracted['extractor']}, {len(extracted['text'])} chars from {extracted['pages']} pages",
        data={"pages": extracted["pages"], "chars": len(extracted["text"]), "extractor": extracted["extractor"]},
    )

    jobs.add_event(job, "chunk", "Chunk", "start", f"Cutting text into chunks of {chunk_size} characters, overlap {overlap}")
    made = [0]

    def on_chunk(chunk: dict):
        made[0] += 1
        jobs.add_event(
            job, "chunk", "Chunk", "progress",
            f"Chunk {made[0]} cut, chars {chunk['start_char']} to {chunk['end_char']}",
            data={"chunk": _chunk_preview(chunk)},
        )

    chunks = chunk_text(extracted["text"], filename, chunk_size, overlap, on_chunk=on_chunk)
    jobs.add_event(
        job, "chunk", "Chunk", "done",
        f"Cut into {len(chunks)} chunks, {chunk_size} characters each, overlap {overlap}",
        data={"chunks": len(chunks), "chunk_size": chunk_size, "overlap": overlap},
    )

    jobs.add_event(job, "embed", "Embed", "start", f"Turning {len(chunks)} chunks into vectors")
    doc["pages"] = extracted["pages"]
    doc["chars"] = len(extracted["text"])
    doc["chunk_count"] = len(chunks)
    doc["chunk_size"] = chunk_size
    doc["overlap"] = overlap
    state.documents[doc["id"]] = doc
    state.doc_chunks[doc["id"]] = chunks
    state.rebuild_store()
    jobs.add_event(
        job, "embed", "Embed", "done",
        f"Embedded {len(chunks)} chunks with {state.store.embedder.name}, {state.store.dim}-dim vectors",
        data={"chunks": len(chunks), "dim": state.store.dim, "embedder": state.store.embedder.name},
    )

    jobs.add_event(job, "store", "Store", "start", f"Storing {len(chunks)} chunks and their vectors")
    for chunk in chunks:
        numbers = state.store.vector_first_numbers(chunk["id"])
        jobs.add_event(
            job, "store", "Store", "progress",
            f"Stored {chunk['id']}",
            data={"vector": {"chunk_id": chunk["id"], "numbers": numbers}},
        )
    state.save_meta()
    jobs.add_event(
        job, "store", "Store", "done",
        f"Indexed {state.store.count} chunks in total, ready to search",
        data={"chunks": state.store.count},
    )
    jobs.finish_job(job, doc)


async def _run_upload_job(job: dict, content: bytes, filename: str, chunk_size: int, overlap: int):
    try:
        jobs.add_event(job, "upload", "Upload", "start", f"Receiving {filename} ({len(content)} bytes)")
        doc_id = uuid.uuid4().hex[:12]
        os.makedirs(config.UPLOAD_DIR, exist_ok=True)
        safe_name = f"{doc_id}_{filename}"
        with open(os.path.join(config.UPLOAD_DIR, safe_name), "wb") as f:
            f.write(content)
        jobs.add_event(job, "upload", "Upload", "done", f"File received, {len(content)} bytes saved",
                       data={"bytes": len(content)})
        doc = {
            "id": doc_id,
            "name": filename,
            "pages": 0,
            "chars": 0,
            "chunk_count": 0,
            "chunk_size": chunk_size,
            "overlap": overlap,
            "file": safe_name,
        }
        await _run_index_job(job, content, filename, chunk_size, overlap, doc)
    except HTTPException as e:
        jobs.fail_job(job, e.detail)
    except Exception as e:
        jobs.fail_job(job, str(e))


async def _run_reindex_job(job: dict, doc_id: str):
    """Re-read the stored file for an existing document and run it
    through the same extract, chunk, embed and store stages, so a
    document that extracted almost no text can be fixed without
    uploading it again."""
    try:
        doc = state.documents[doc_id]
        path = os.path.join(config.UPLOAD_DIR, doc["file"])
        with open(path, "rb") as f:
            content = f.read()
        jobs.add_event(job, "upload", "Upload", "start", f"Re-reading stored file {doc['name']} ({len(content)} bytes)")
        jobs.add_event(job, "upload", "Upload", "done", f"Stored file read, {len(content)} bytes",
                       data={"bytes": len(content)})
        await _run_index_job(
            job, content, doc["name"],
            doc.get("chunk_size", 1000), doc.get("overlap", 200), doc,
        )
    except HTTPException as e:
        jobs.fail_job(job, e.detail)
    except Exception as e:
        jobs.fail_job(job, str(e))


def _do_upload_sync(content: bytes, filename: str, chunk_size: int, overlap: int) -> dict:
    extracted = extract_text(filename, content)
    doc_id = uuid.uuid4().hex[:12]
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    safe_name = f"{doc_id}_{filename}"
    with open(os.path.join(config.UPLOAD_DIR, safe_name), "wb") as f:
        f.write(content)
    chunks = chunk_text(extracted["text"], filename, chunk_size, overlap)
    doc = {
        "id": doc_id,
        "name": filename,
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


@router.post("/documents/upload")
async def upload(
    background: BackgroundTasks,
    file: UploadFile = File(...),
    chunk_size: int = 1000,
    overlap: int = 200,
    sync: bool = False,
):
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED:
        raise HTTPException(400, f"Only PDF, TXT, MD and DOCX files are allowed, got {ext}")
    content = await file.read()
    if sync:
        try:
            return _do_upload_sync(content, file.filename, chunk_size, overlap)
        except Exception as e:
            raise HTTPException(400, f"Could not read this file: {e}")
    job = jobs.create_job("upload")
    background.add_task(_run_upload_job, job, content, file.filename, chunk_size, overlap)
    return {"job_id": job["id"]}


@router.post("/documents/sample")
async def load_sample(background: BackgroundTasks):
    """Re-index the bundled sample document, as an upload job so
    the UI can watch the same stages. One tap, no file needed."""
    if not os.path.exists(config.SAMPLE_DOC):
        raise HTTPException(404, "Sample document not bundled")
    for doc_id, doc in list(state.documents.items()):
        if doc["name"] == config.SAMPLE_DOC_NAME:
            state.documents.pop(doc_id, None)
            state.doc_chunks.pop(doc_id, None)
            path = os.path.join(config.UPLOAD_DIR, doc["file"])
            if doc.get("file") and os.path.exists(path):
                os.remove(path)
    state.rebuild_store()
    state.save_meta()
    with open(config.SAMPLE_DOC, "rb") as f:
        content = f.read()
    job = jobs.create_job("upload")
    background.add_task(_run_upload_job, job, content, config.SAMPLE_DOC_NAME, 1000, 200)
    return {"job_id": job["id"]}


@router.post("/documents/{doc_id}/reindex")
async def reindex_document(doc_id: str, background: BackgroundTasks):
    """Re-extract the stored file for an existing document and run
    it through the same stages as an upload, so a document that
    extracted almost no text (scanned PDF, odd encoding) can be
    fixed without uploading it again. Returns {job_id}; poll
    GET /api/jobs/{job_id} for live events."""
    if doc_id not in state.documents:
        raise HTTPException(404, "Document not found")
    doc = state.documents[doc_id]
    path = os.path.join(config.UPLOAD_DIR, doc["file"]) if doc.get("file") else ""
    if not path or not os.path.exists(path):
        raise HTTPException(404, "Stored file is gone, upload the document again")
    job = jobs.create_job("reindex")
    background.add_task(_run_reindex_job, job, doc_id)
    return {"job_id": job["id"]}


@router.get("/documents")
def list_documents():
    return list(state.documents.values())


@router.get("/documents/{doc_id}/chunks")
def get_chunks(doc_id: str):
    if doc_id not in state.documents:
        raise HTTPException(404, "Document not found")
    out = []
    for chunk in state.doc_chunks.get(doc_id, []):
        item = dict(chunk)
        # Same first-6-weights strip the upload job shows, so the
        # flow panels can show stored vectors after a reload too.
        item["numbers"] = state.store.vector_first_numbers(chunk["id"])
        out.append(item)
    return out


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
