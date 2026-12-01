"""Tests for the chunker and the store. Run with: python test_rag.py"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.rag.chunker import chunk_text
from app.rag.store import VectorStore

SAMPLE = (
    "Retrieval Augmented Generation is a way to let a language model answer from your own documents. "
    "First, the documents are split into small chunks. "
    "Each chunk is turned into a vector, which is a list of numbers that captures what the chunk is about. "
    "When you ask a question, the question is turned into a vector in the same way. "
    "The system finds the chunks whose vectors are closest to the question vector. "
    "Those chunks are pasted into the prompt, and the model answers using only that text. "
    "This reduces hallucination, because the model is not guessing from memory. "
    "It is reading from your files. "
    "Chunk size matters a lot. If chunks are too big, the model gets too much text. "
    "If chunks are too small, the meaning is cut in half. "
    "Overlap helps because a sentence on the edge of a cut still appears in the next chunk. "
    "Embeddings matter too. A good embedding model knows that car and automobile mean almost the same thing. "
    "TF-IDF is simpler. It only matches the exact same words. "
    "That is why this project uses TF-IDF to learn, and a real embedding model in production. "
    "The vector store holds all the chunks and their vectors in memory. "
    "Search is a cosine similarity score between the question vector and each chunk vector. "
    "The top-k chunks with the highest scores are sent to the model. "
)


def test_chunker_no_text_lost():
    chunks = chunk_text(SAMPLE, "sample.txt", chunk_size=300, overlap=50)
    assert len(chunks) > 1, "sample should split into more than one chunk"
    # Every sentence from the original text must appear in at least one chunk.
    joined = " ".join(c["text"] for c in chunks)
    for sentence in SAMPLE.split(". "):
        sentence = sentence.strip()
        if sentence:
            assert sentence[:40] in joined, f"lost text: {sentence[:40]}"
    print("PASS chunker: no text lost")


def test_chunker_overlap():
    chunks = chunk_text(SAMPLE, "sample.txt", chunk_size=300, overlap=50)
    for a, b in zip(chunks, chunks[1:]):
        # The next chunk starts with the tail of the previous chunk,
        # snapped to a word boundary, so it never starts mid-word.
        prev = a["text"]
        start = max(0, len(prev) - 50)
        tail = prev[start:]
        if start > 0 and prev[start] != " " and prev[start - 1] != " ":
            space = tail.find(" ")
            if space != -1 and space + 1 < len(tail):
                tail = tail[space + 1:]
        tail = tail.lstrip()
        assert b["text"].startswith(tail), "next chunk must start with the tail of the previous chunk"
    print("PASS chunker: overlap is correct")


def test_chunker_word_boundaries():
    import re

    words = set(re.findall(r"[A-Za-z]+", SAMPLE))
    chunks = chunk_text(SAMPLE, "sample.txt", chunk_size=300, overlap=50)
    for c in chunks:
        first = c["text"].split()[0].strip(".,!?\"'")
        assert first in words, f"chunk starts mid-word: {first}"
    print("PASS chunker: chunks start on word boundaries")


def test_chunker_sizes():
    chunks = chunk_text(SAMPLE, "sample.txt", chunk_size=300, overlap=50)
    for c in chunks:
        assert len(c["text"]) <= 300 + 60, f"chunk too big: {len(c['text'])}"
        assert c["start_char"] < c["end_char"]
    print("PASS chunker: sizes and char ranges look right")


def test_store_retrieval():
    store = VectorStore()
    docs = [
        {"id": "a#0", "doc_name": "cats.txt", "chunk_index": 0, "text": "Cats sleep for most of the day and like warm sunny spots near a window.", "start_char": 0, "end_char": 70},
        {"id": "b#0", "doc_name": "dogs.txt", "chunk_index": 0, "text": "Dogs need a daily walk and enjoy playing fetch with a ball in the park.", "start_char": 0, "end_char": 70},
        {"id": "c#0", "doc_name": "birds.txt", "chunk_index": 0, "text": "Birds sing early in the morning and build nests from small twigs and leaves.", "start_char": 0, "end_char": 70},
    ]
    store.rebuild(docs)
    top = store.search("how often should I walk my dog", top_k=1)
    assert top, "search returned nothing"
    assert top[0]["doc_name"] == "dogs.txt", f"wrong chunk retrieved: {top[0]['doc_name']}"
    assert top[0]["score"] > 0, "score should be above 0"
    print(f"PASS store: right chunk retrieved (dogs.txt, score {top[0]['score']:.3f})")


def test_store_empty():
    store = VectorStore()
    assert store.search("anything") == []
    print("PASS store: empty store returns no results")


if __name__ == "__main__":
    test_chunker_no_text_lost()
    test_chunker_overlap()
    test_chunker_word_boundaries()
    test_chunker_sizes()
    test_store_retrieval()
    test_store_empty()
    print("ALL TESTS PASSED")
