"""Turn text into numbers (vectors) so search can compare meaning.

REAL EMBEDDINGS: this uses fastembed with BAAI/bge-small-en-v1.5,
a small ONNX model (384 dimensions) that runs locally with no
torch and no API key. It understands meaning, not just shared
words, so "car" and "automobile" land close together and a
generic question like "whats in this doc" scores above zero.

The model files live in backend/models/bge-small-en-v1.5/ (put
there by backend/download_model.py, never committed). If that
folder is missing, fastembed tries to download the model from
Hugging Face once. If that also fails, the embedder falls back
to TF-IDF so the app still works, and logs which one is active.

Interface: fit(texts) once on the corpus, then embed(texts) gives
L2-normalised float32 vectors, one row per text. Both the real
model and the TF-IDF fallback implement it, so the store does
not care which one is running.
"""

import logging
import os

import numpy as np

logger = logging.getLogger(__name__)

MODEL_NAME = "BAAI/bge-small-en-v1.5"
MODEL_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "models",
    "bge-small-en-v1.5",
)


def _l2_normalise(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return (vectors / norms).astype(np.float32)


class _FastEmbedder:
    def __init__(self):
        from fastembed import TextEmbedding

        # threads=2 bounds CPU use; enable_cpu_mem_arena=False stops
        # onnxruntime grabbing a ~400MB arena on the first batch,
        # which would blow Render's 512MB free limit.
        kwargs = {"threads": 2, "enable_cpu_mem_arena": False}
        model_file = os.path.join(MODEL_DIR, "model_optimized.onnx")
        if os.path.exists(model_file):
            kwargs["specific_model_path"] = MODEL_DIR
        self.model = TextEmbedding(MODEL_NAME, **kwargs)
        self.name = "bge-small-en-v1.5"
        self.dim = int(self.model.embedding_size)
        self.is_real = True

    def fit(self, texts: list[str]):
        return None

    def embed(self, texts: list[str]) -> np.ndarray:
        vectors = np.array(list(self.model.embed(texts, batch_size=8)), dtype=np.float32)
        return _l2_normalise(vectors)


class _TfidfEmbedder:
    def __init__(self):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.fitted = False
        self.name = "tfidf-fallback"
        self.dim = 0
        self.is_real = False

    def fit(self, texts: list[str]):
        if not texts:
            self.fitted = False
            return None
        self.vectorizer.fit(texts)
        self.dim = len(self.vectorizer.get_feature_names_out())
        self.fitted = True
        return None

    def embed(self, texts: list[str]) -> np.ndarray:
        if not self.fitted:
            raise RuntimeError("TF-IDF embedder used before fit")
        vectors = self.vectorizer.transform(texts).toarray().astype(np.float32)
        return _l2_normalise(vectors)


class Embedder:
    """Tries the real embedding model, falls back to TF-IDF."""

    def __init__(self):
        try:
            self.impl = _FastEmbedder()
            logger.info("embedder: using real model %s (%d-dim)", self.impl.name, self.impl.dim)
        except Exception as e:
            logger.warning("embedder: real model failed (%s), using TF-IDF fallback", e)
            self.impl = _TfidfEmbedder()

    @property
    def name(self) -> str:
        return self.impl.name

    @property
    def dim(self) -> int:
        return self.impl.dim

    @property
    def is_real(self) -> bool:
        return self.impl.is_real

    def fit(self, texts: list[str]):
        return self.impl.fit(texts)

    def embed(self, texts: list[str]) -> np.ndarray:
        return self.impl.embed(texts)
