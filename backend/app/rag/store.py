"""Hold all chunks in memory and search them by similarity.

The store keeps the list of chunks and the TF-IDF matrix for them.
Search turns the question into a vector the same way, then uses
cosine similarity to rank chunks. Top-k most similar chunks win.
"""

import numpy as np

from .embeddings import Embedder


class VectorStore:
    def __init__(self):
        self.chunks: list[dict] = []
        self.embedder = Embedder()
        self.matrix = None

    def rebuild(self, chunks: list[dict]):
        """Re-fit TF-IDF on all chunks. Call after every upload or delete."""
        self.chunks = list(chunks)
        if not self.chunks:
            self.matrix = None
            self.embedder.fitted = False
            return
        self.embedder.fit([c["text"] for c in self.chunks])
        self.matrix = self.embedder.transform([c["text"] for c in self.chunks])

    def search(self, query: str, top_k: int = 3) -> list[dict]:
        if not self.chunks or self.matrix is None:
            return []
        q = self.embedder.transform([query])
        # TF-IDF vectors are already L2 normalised, so a dot product
        # is the cosine similarity.
        scores = (self.matrix @ q.T).toarray().flatten()
        order = np.argsort(scores)[::-1][:top_k]
        results = []
        for idx in order:
            chunk = dict(self.chunks[int(idx)])
            chunk["score"] = float(scores[int(idx)])
            results.append(chunk)
        return results

    @property
    def count(self) -> int:
        return len(self.chunks)
