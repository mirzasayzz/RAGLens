"""Turn text into numbers (vectors) so search can compare meaning.

LEARNING VERSION: this uses TF-IDF from scikit-learn. It counts
which words appear in each chunk and turns that into a vector.
Two chunks with many words in common get vectors that point in
a similar direction. It is simple, free, runs locally, and is
good enough to learn how RAG works.

In production, this one function is swapped for a real embedding
model (for example OpenAI embeddings or a local sentence
transformer). A real embedding model understands meaning, not
just shared words, so "car" and "automobile" would match. No
other code needs to change: fit() and transform() keep the same
shape, only the numbers inside get better.
"""

from sklearn.feature_extraction.text import TfidfVectorizer


class Embedder:
    def __init__(self):
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.fitted = False

    def fit(self, texts: list[str]):
        if not texts:
            self.fitted = False
            return
        self.vectorizer.fit(texts)
        self.fitted = True

    def transform(self, texts: list[str]):
        return self.vectorizer.transform(texts)
