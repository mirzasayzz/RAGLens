"""Tests for the chunker and the store. Run with: python test_rag.py

Retrieval tests use the real embedding model (fastembed +
bge-small-en-v1.5) and the real FAISS index. A generic question
like "whats in this doc" must score above zero now: with the old
TF-IDF setup it scored exactly 0.00 on every chunk because the
stop-words were dropped.
"""

import os
import sys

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

DOCS = [
    {"id": "a#0", "doc_name": "cats.txt", "chunk_index": 0, "text": "Cats sleep for most of the day and like warm sunny spots near a window.", "start_char": 0, "end_char": 70},
    {"id": "b#0", "doc_name": "dogs.txt", "chunk_index": 0, "text": "Dogs need a daily walk and enjoy playing fetch with a ball in the park.", "start_char": 0, "end_char": 70},
    {"id": "c#0", "doc_name": "birds.txt", "chunk_index": 0, "text": "Birds sing early in the morning and build nests from small twigs and leaves.", "start_char": 0, "end_char": 70},
]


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


def test_embedder_is_real():
    store = VectorStore()
    assert store.embedder.is_real, f"expected real embeddings, got {store.embedder.name}"
    assert store.embedder.dim == 384, f"expected 384-dim vectors, got {store.embedder.dim}"
    print(f"PASS embedder: real model {store.embedder.name}, {store.embedder.dim}-dim")


def test_store_retrieval():
    store = VectorStore()
    store.rebuild(DOCS)
    top = store.search("how often should I walk my dog", top_k=1)
    assert top, "search returned nothing"
    assert top[0]["doc_name"] == "dogs.txt", f"wrong chunk retrieved: {top[0]['doc_name']}"
    assert top[0]["score"] > 0.5, f"score should be above 0.5, got {top[0]['score']:.3f}"
    print(f"PASS store: right chunk retrieved (dogs.txt, score {top[0]['score']:.3f})")


def test_store_generic_question():
    store = VectorStore()
    store.rebuild(DOCS)
    ranked = store.search_all("whats in this doc")
    assert ranked, "search returned nothing"
    assert ranked[0]["score"] > 0, f"generic question scored 0, TF-IDF failure is back: {ranked[0]['score']}"
    print(f"PASS store: generic question scores above 0 (best {ranked[0]['score']:.3f})")


def test_store_empty():
    store = VectorStore()
    assert store.search("anything") == []
    print("PASS store: empty store returns no results")


def test_store_persists_to_disk():
    store = VectorStore()
    store.rebuild(DOCS)
    fresh = VectorStore()
    assert fresh.load(), "saved FAISS index did not load from disk"
    assert fresh.count == 3, f"expected 3 chunks after reload, got {fresh.count}"
    top = fresh.search("how often should I walk my dog", top_k=1)
    assert top and top[0]["doc_name"] == "dogs.txt", "reloaded index retrieved the wrong chunk"
    print(f"PASS store: FAISS index reloads from disk (dogs.txt, score {top[0]['score']:.3f})")


def test_loader_pymupdf_resume():
    """PyMuPDF must read the real resume at least as well as PyPDF2
    did (3285 chars)."""
    from app.rag.loader import extract_text

    path = "/home/hatch/workspace/user/files/MD_Azharuddin_Resume.pdf"
    if not os.path.exists(path):
        print("SKIP loader resume: file not present on this machine")
        return
    with open(path, "rb") as f:
        result = extract_text("MD_Azharuddin_Resume.pdf", f.read())
    assert result["extractor"] == "PyMuPDF", f"expected PyMuPDF, got {result['extractor']}"
    assert len(result["text"]) >= 3285, f"expected at least 3285 chars, got {len(result['text'])}"
    print(f"PASS loader: PyMuPDF read the resume, {len(result['text'])} chars")


def _make_image_only_pdf(path: str):
    """Render a paragraph into a picture and embed only the picture
    in a PDF, so PyPDF2 and PyMuPDF both find zero text in it."""
    import io

    import fitz
    from PIL import Image, ImageDraw, ImageFont

    para = (
        "Retrieval Augmented Generation lets a language model answer from your own documents. "
        "First the document is split into small chunks. Each chunk is turned into a vector, "
        "a list of numbers that captures what the chunk is about. When you ask a question, "
        "the question is turned into a vector the same way, and the closest chunks are picked. "
        "Those chunks are pasted into the prompt, so the answer comes from your files."
    )
    img = Image.new("RGB", (1240, 900), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 28)
    except Exception:
        font = ImageFont.load_default()
    words = para.split()
    lines, line = [], ""
    for w in words:
        test = (line + " " + w).strip()
        if draw.textlength(test, font=font) < 1100:
            line = test
        else:
            lines.append(line)
            line = w
    lines.append(line)
    y = 80
    for ln in lines:
        draw.text((70, y), ln, fill="black", font=font)
        y += 48
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    doc = fitz.open()
    page = doc.new_page(width=1240, height=900)
    page.insert_image(fitz.Rect(0, 0, 1240, 900), stream=buf.getvalue())
    doc.save(path)
    return para


def test_loader_ocr_image_pdf():
    """An image-only PDF must come back through the OCR fallback,
    not as zero chars. Needs network access to the OCR.space API."""
    import io

    from app.rag.loader import extract_text
    from PyPDF2 import PdfReader

    path = "/tmp/test_image_only.pdf"
    _make_image_only_pdf(path)
    with open(path, "rb") as f:
        content = f.read()
    reader = PdfReader(io.BytesIO(content))
    plain = "\n".join((p.extract_text() or "") for p in reader.pages)
    assert len(plain.strip()) == 0, "synthetic PDF should have no extractable text"
    result = extract_text("image_only.pdf", content)
    assert result["extractor"] == "OCR", f"expected OCR fallback, got {result['extractor']}"
    assert len(result["text"]) > 200, f"OCR found too little text: {len(result['text'])} chars"
    for word in ("Retrieval", "chunks", "vector", "question", "prompt"):
        assert word.lower() in result["text"].lower(), f"OCR text is missing {word}"
    print(f"PASS loader: OCR read the image-only PDF, {len(result['text'])} chars")


if __name__ == "__main__":
    test_chunker_no_text_lost()
    test_chunker_overlap()
    test_chunker_word_boundaries()
    test_chunker_sizes()
    test_embedder_is_real()
    test_store_retrieval()
    test_store_generic_question()
    test_store_empty()
    test_store_persists_to_disk()
    test_loader_pymupdf_resume()
    test_loader_ocr_image_pdf()
    print("ALL TESTS PASSED")
