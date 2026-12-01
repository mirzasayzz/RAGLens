"""Hold all chunks and their real vectors, and search them.

The store embeds every chunk with the real embedding model
(384-dim dense vectors), keeps them in a FAISS index
(IndexFlatIP, exact nearest neighbours), and persists the index
plus the chunk metadata to disk under data/faiss/ so a restart
can reload them without re-embedding.

All vectors are L2-normalised, so the FAISS inner product is
exactly the cosine similarity. Search turns the question into a
vector the same way, then returns chunks best first with real
similarity scores.
"""

import json
import logging
import os

import numpy as np

from .embeddings import Embedder

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FAISS_DIR = os.path.join(BASE_DIR, "data", "faiss")
INDEX_FILE = os.path.join(FAISS_DIR, "index.faiss")
CHUNKS_FILE = os.path.join(FAISS_DIR, "chunks.json")


class VectorStore:
    def __init__(self):
        self.chunks: list[dict] = []
        self.embedder = Embedder()
        self.vectors: np.ndarray | None = None
        self.index = None

    def rebuild(self, chunks: list[dict]):
        """Re-embed all chunks and rebuild the FAISS index. Call
        after every upload or delete."""
        self.chunks = list(chunks)
        self.vectors = None
        self.index = None
        if not self.chunks:
            return
        texts = [c["text"] for c in self.chunks]
        self.embedder.fit(texts)
        vectors = self.embedder.embed(texts)
        self.vectors = np.ascontiguousarray(vectors, dtype=np.float32)
        import faiss

        dim = int(self.vectors.shape[1])
        self.index = faiss.IndexFlatIP(dim)
        self.index.add(self.vectors)
        self.save()

    def save(self):
        if self.index is None or not self.chunks:
            return
        import faiss

        os.makedirs(FAISS_DIR, exist_ok=True)
        faiss.write_index(self.index, INDEX_FILE)
        with open(CHUNKS_FILE, "w") as f:
            json.dump(self.chunks, f)

    def load(self) -> bool:
        """Reload a saved index and chunks from disk. Returns True
        when something was loaded. Only used when the in-memory
        store is empty, so a restart can recover without uploads."""
        if not (os.path.exists(INDEX_FILE) and os.path.exists(CHUNKS_FILE)):
            return False
        if not self.embedder.is_real:
            return False
        try:
            import faiss

            with open(CHUNKS_FILE) as f:
                chunks = json.load(f)
            if not chunks:
                return False
            index = faiss.read_index(INDEX_FILE)
            if index.ntotal != len(chunks) or index.d != self.embedder.dim:
                return False
            self.chunks = chunks
            self.index = index
            self.vectors = np.ascontiguousarray(
                np.stack([index.reconstruct(i) for i in range(index.ntotal)]),
                dtype=np.float32,
            )
            logger.info("vector store: loaded %d chunks from disk", len(chunks))
            return True
        except Exception as e:
            logger.warning("vector store: could not load saved index (%s)", e)
            return False

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        return self.search_all(query)[:top_k]

    def search_all(self, query: str) -> list[dict]:
        """Score every chunk against the query with real FAISS
        nearest-neighbour search, best first."""
        if not self.chunks or self.index is None:
            return []
        q = np.ascontiguousarray(self.embedder.embed([query]), dtype=np.float32)
        k = min(len(self.chunks), max(1, self.index.ntotal))
        scores, ids = self.index.search(q, k)
        results = []
        for score, idx in zip(scores[0], ids[0]):
            if idx < 0:
                continue
            chunk = dict(self.chunks[int(idx)])
            chunk["score"] = float(score)
            results.append(chunk)
        return results

    def vector_first_numbers(self, chunk_id: str, count: int = 6) -> list[dict]:
        """First few real numbers of one chunk's 384-dim vector.
        Dense vectors have no words attached, so each entry is
        its dimension index and its value."""
        if self.vectors is None:
            return []
        for idx, chunk in enumerate(self.chunks):
            if chunk["id"] == chunk_id:
                row = self.vectors[idx]
                return [
                    {"index": int(j), "value": round(float(row[j]), 3)}
                    for j in range(min(count, len(row)))
                ]
        return []

    @property
    def dim(self) -> int:
        return int(self.index.d) if self.index is not None else 0

    @property
    def count(self) -> int:
        return len(self.chunks)

    @property
    def indexed(self) -> bool:
        return self.index is not None
