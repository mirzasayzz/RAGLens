"""The full RAG pipeline: retrieve, then generate.

ask() runs every stage and records how long each stage took,
so the UI can light up the pipeline diagram step by step and
show the exact prompt that was sent to the LLM.
"""

import time

from .. import jobs
from .llm import ask_llm, ask_llm_stream
from .store import VectorStore


def _source_list(retrieved: list[dict]) -> list[dict]:
    return [
        {
            "number": n,
            "doc_name": c["doc_name"],
            "chunk_index": c["chunk_index"],
            "chunk_id": c["id"],
            "score": round(c["score"], 3),
            "text": c["text"],
            "start_char": c["start_char"],
            "end_char": c["end_char"],
        }
        for n, c in enumerate(retrieved, start=1)
    ]


async def ask_with_events(question: str, store: VectorStore, job: dict, top_k: int = 3) -> dict:
    """Same pipeline as ask(), but every real stage writes an event
    into the job as it happens, and answer tokens stream into
    job["partial_answer"] as they arrive."""
    trace: list[dict] = []
    total_start = time.perf_counter()

    jobs.add_event(job, "ask", "Ask Question", "start", f"Question received: {question[:60]}")
    jobs.add_event(job, "ask", "Ask Question", "done", "Question received")
    _stage(trace, "ask", total_start, "Question received")

    t0 = time.perf_counter()
    jobs.add_event(job, "retrieve", "Retrieve Top-K", "start", "Turning the question into a vector")
    ranked = store.search_all(question)
    retrieved = ranked[:top_k]
    sources = _source_list(retrieved)
    job["sources"] = sources
    job["ranked"] = [
        {
            "chunk_id": c["id"],
            "doc_name": c["doc_name"],
            "chunk_index": c["chunk_index"],
            "score": round(c["score"], 3),
            "text": c["text"][:200],
        }
        for c in ranked[:20]
    ]
    job["ranked_total"] = len(ranked)
    best = f", best score {retrieved[0]['score']:.2f} from {retrieved[0]['doc_name']}" if retrieved else ""
    jobs.add_event(
        job,
        "retrieve",
        "Retrieve Top-K",
        "done",
        f"Scored {len(ranked)} chunks, picked top {len(retrieved)}{best}",
        data={
            "scored": len(ranked),
            "picked": len(retrieved),
            "best": round(retrieved[0]["score"], 3) if retrieved else 0,
        },
    )
    _stage(trace, "retrieve", t0, f"Found {len(retrieved)} chunks for top-k={top_k}")

    t0 = time.perf_counter()
    context_parts = []
    for n, chunk in enumerate(retrieved, start=1):
        context_parts.append(f"[{n}] (from {chunk['doc_name']}, chunk {chunk['chunk_index']}):\n{chunk['text']}")
    context = "\n\n".join(context_parts)
    prompt = (
        "Context from the uploaded documents:\n\n"
        f"{context}\n\n"
        f"Question: {question}\n\n"
        "Answer using only the context above. Cite chunk numbers like [1]."
    )
    job["prompt"] = prompt
    _stage(trace, "build_prompt", t0, f"Prompt has {len(prompt)} characters, {len(retrieved)} chunks")

    t0 = time.perf_counter()
    if retrieved:
        jobs.add_event(
            job,
            "generate",
            "Generate Answer",
            "start",
            f"Prompt built with {len(retrieved)} chunks, {len(prompt)} characters. Calling the LLM.",
        )
        answer = ""
        streamed = False
        try:
            async for token in ask_llm_stream(prompt):
                streamed = True
                answer += token
                job["partial_answer"] = answer
        except Exception:
            answer = ""
        if not streamed or not answer:
            jobs.add_event(job, "generate", "Generate Answer", "progress", "Streaming not available, waiting for the full answer")
            answer = await ask_llm(prompt)
            job["partial_answer"] = answer
    else:
        answer = "No documents are uploaded yet, so I have no context to answer from. Upload a document first."
        job["partial_answer"] = answer
    _stage(trace, "generate", t0, "LLM call to AgentRouter")
    jobs.add_event(
        job,
        "generate",
        "Generate Answer",
        "done",
        f"Answer received, {len(answer.split())} words",
        data={"words": len(answer.split())},
    )

    total_ms = round((time.perf_counter() - total_start) * 1000, 1)
    job["answer"] = answer
    job["trace"] = trace
    job["total_ms"] = total_ms
    return {
        "answer": answer,
        "sources": sources,
        "prompt": prompt,
        "trace": trace,
        "total_ms": total_ms,
    }


def _stage(trace: list[dict], name: str, started: float, detail: str = ""):
    trace.append(
        {
            "stage": name,
            "ms": round((time.perf_counter() - started) * 1000, 1),
            "detail": detail,
        }
    )


async def ask(question: str, store: VectorStore, top_k: int = 3) -> dict:
    trace: list[dict] = []
    total_start = time.perf_counter()

    t0 = time.perf_counter()
    retrieved = store.search(question, top_k=top_k)
    _stage(trace, "retrieve", t0, f"Found {len(retrieved)} chunks for top-k={top_k}")

    t0 = time.perf_counter()
    context_parts = []
    for n, chunk in enumerate(retrieved, start=1):
        context_parts.append(f"[{n}] (from {chunk['doc_name']}, chunk {chunk['chunk_index']}):\n{chunk['text']}")
    context = "\n\n".join(context_parts)
    prompt = (
        "Context from the uploaded documents:\n\n"
        f"{context}\n\n"
        f"Question: {question}\n\n"
        "Answer using only the context above. Cite chunk numbers like [1]."
    )
    _stage(trace, "build_prompt", t0, f"Prompt has {len(prompt)} characters, {len(retrieved)} chunks")

    t0 = time.perf_counter()
    if retrieved:
        answer = await ask_llm(prompt)
    else:
        answer = "No documents are uploaded yet, so I have no context to answer from. Upload a document first."
    _stage(trace, "generate", t0, "LLM call to AgentRouter")

    sources = [
        {
            "number": n,
            "doc_name": c["doc_name"],
            "chunk_index": c["chunk_index"],
            "chunk_id": c["id"],
            "score": round(c["score"], 3),
            "text": c["text"],
            "start_char": c["start_char"],
            "end_char": c["end_char"],
        }
        for n, c in enumerate(retrieved, start=1)
    ]

    total_ms = round((time.perf_counter() - total_start) * 1000, 1)
    return {
        "answer": answer,
        "sources": sources,
        "prompt": prompt,
        "trace": trace,
        "total_ms": total_ms,
    }
