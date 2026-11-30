"""Shared in-memory state: the document list and the vector store.

Documents metadata is also saved to a small JSON file so the list
survives a restart. Uploaded files stay on disk under data/uploads.
Chunks are rebuilt from the saved files on startup.
"""

import json
import os

from . import config
from .rag.store import VectorStore

store = VectorStore()
documents: dict[str, dict] = {}  # id -> metadata
doc_chunks: dict[str, list[dict]] = {}  # doc id -> its chunks


def save_meta():
    os.makedirs(os.path.dirname(config.META_FILE), exist_ok=True)
    with open(config.META_FILE, "w") as f:
        json.dump(list(documents.values()), f, indent=2)


def load_meta():
    if os.path.exists(config.META_FILE):
        with open(config.META_FILE) as f:
            for doc in json.load(f):
                documents[doc["id"]] = doc


def rebuild_store():
    all_chunks = []
    for doc_id in documents:
        all_chunks.extend(doc_chunks.get(doc_id, []))
    store.rebuild(all_chunks)
