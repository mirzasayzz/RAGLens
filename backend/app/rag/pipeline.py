"""The full RAG pipeline: retrieve, then generate.

ask() runs every stage and records how long each stage took,
so the UI can light up the pipeline diagram step by step and
show the exact prompt that was sent to the LLM.
"""

import time

from .llm import ask_llm
from .store import VectorStore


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
