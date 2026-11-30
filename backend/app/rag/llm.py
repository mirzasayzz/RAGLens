"""Call the LLM through AgentRouter.

The LLM never sees the whole document. It only sees the few
chunks that retrieval found. That is the whole point of RAG:
the answer is grounded in your files, not in what the model
remembers from training.
"""

import os
import ssl

import httpx

from .. import config

SYSTEM_PROMPT = (
    "You answer questions using ONLY the context below. "
    "Each piece of context is numbered like [1], [2]. "
    "When you use a fact, cite its number like [1]. "
    "If the answer is not in the context, say clearly that the documents do not contain it. "
    "Do not add facts from outside the context. "
    "Keep the answer short and in simple English."
)


async def ask_llm(prompt: str) -> str:
    try:
        answer = ""
        async for token in ask_llm_stream(prompt):
            answer += token
        if answer:
            return answer
    except Exception:
        pass
    # Fallback for a server that does not support streaming: one
    # normal call. The job runner reports this so the UI stays honest.
    url = f"{config.AGENTROUTER_BASE_URL}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.AGENTROUTER_API_KEY}",
    }
    payload = {
        "model": config.MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    proxy = (
        os.getenv("HTTPS_PROXY")
        or os.getenv("HTTP_PROXY")
        or os.getenv("https_proxy")
        or os.getenv("http_proxy")
    )
    ctx = ssl.create_default_context()
    async with httpx.AsyncClient(timeout=60.0, trust_env=False, proxy=proxy, verify=ctx) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"]["content"]


async def ask_llm_stream(prompt: str):
    """Stream answer tokens as they arrive from AgentRouter, one
    token at a time. Yields plain text pieces. The caller appends
    them to the job so the UI can show the answer typing live.
    AgentRouter is OpenAI compatible, so stream=true returns
    server-sent events with delta content."""
    import json

    url = f"{config.AGENTROUTER_BASE_URL}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {config.AGENTROUTER_API_KEY}",
    }
    payload = {
        "model": config.MODEL,
        "stream": True,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    proxy = (
        os.getenv("HTTPS_PROXY")
        or os.getenv("HTTP_PROXY")
        or os.getenv("https_proxy")
        or os.getenv("http_proxy")
    )
    ctx = ssl.create_default_context()
    async with httpx.AsyncClient(timeout=120.0, trust_env=False, proxy=proxy, verify=ctx) as client:
        async with client.stream("POST", url, headers=headers, json=payload) as resp:
            resp.raise_for_status()
            async for line in resp.aiter_lines():
                line = line.strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    piece = json.loads(data)
                except json.JSONDecodeError:
                    continue
                delta = piece.get("choices", [{}])[0].get("delta", {})
                text = delta.get("content")
                if text:
                    yield text
