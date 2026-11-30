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
    # Use the proxy from the environment when one is set, but do not let
    # httpx parse the full env (some no_proxy entries break its parser).
    # On Render there is normally no proxy, so this is None and the call
    # goes direct.
    proxy = (
        os.getenv("HTTPS_PROXY")
        or os.getenv("HTTP_PROXY")
        or os.getenv("https_proxy")
        or os.getenv("http_proxy")
    )
    # Use the system CA bundle (not certifi) so egress proxies with a
    # local CA are trusted. create_default_context reads SSL_CERT_FILE
    # and the OS store, which is also right on Render.
    ctx = ssl.create_default_context()
    async with httpx.AsyncClient(timeout=60.0, trust_env=False, proxy=proxy, verify=ctx) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    return data["choices"][0]["message"]["content"]
