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
        return self.search_all(query)[:top_k]

    def search_all(self, query: str) -> list[dict]:
        """Score every chunk against the query, best first. The UI
        shows this full ranking so the user can see why the top-k
        were picked and what the other chunks scored."""
        if not self.chunks or self.matrix is None:
            return []
        q = self.embedder.transform([query])
        # TF-IDF vectors are already L2 normalised, so a dot product
        # is the cosine similarity.
        scores = (self.matrix @ q.T).toarray().flatten()
        order = np.argsort(scores)[::-1]
        results = []
        for idx in order:
            chunk = dict(self.chunks[int(idx)])
            chunk["score"] = float(scores[int(idx)])
            results.append(chunk)
        return results

    def vector_first_numbers(self, chunk_id: str, count: int = 6) -> list[dict]:
        """First few real non-zero numbers of one chunk's vector,
        each with the word it belongs to. TF-IDF vectors are mostly
        zeros, so the first entries in the raw vector would all read
        0. Showing the non-zero entries is what the vector really is:
        the words in this chunk and how much each one weighs."""
        if self.matrix is None:
            return []
        names = self.embedder.vectorizer.get_feature_names_out()
        for idx, chunk in enumerate(self.chunks):
            if chunk["id"] == chunk_id:
                row = self.matrix[idx].toarray()[0]
                out = []
                for j in np.nonzero(row)[0][:count]:
                    out.append({"word": str(names[j]), "value": round(float(row[j]), 3)})
                return out
        return []

    @property
    def vocab_size(self) -> int:
        return int(self.matrix.shape[1]) if self.matrix is not None else 0

    @property
    def count(self) -> int:
        return len(self.chunks)
