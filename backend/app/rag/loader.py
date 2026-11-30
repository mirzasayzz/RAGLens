"""Read text out of an uploaded file.

Supported types: PDF, TXT, MD, DOCX.
Returns the plain text plus how many pages the file had
(PDF pages, or 1 for plain text files).
"""

import io

from PyPDF2 import PdfReader
from docx import Document


def extract_text(filename: str, content: bytes) -> dict:
    return extract_text_with_progress(filename, content)


def extract_text_with_progress(filename: str, content: bytes, on_page=None) -> dict:
    """Same as extract_text, but calls on_page(page_number, total_pages,
    chars_so_far) after each real page is read, so the caller can
    report live progress instead of guessing."""
    name = filename.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        parts = []
        total = len(reader.pages)
        for i, page in enumerate(reader.pages, start=1):
            parts.append(page.extract_text() or "")
            if on_page:
                on_page(i, total, sum(len(p) for p in parts))
        text = "\n".join(parts)
        return {"text": text, "pages": total}
    if name.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        text = "\n".join(p.text for p in doc.paragraphs)
        if on_page:
            on_page(1, 1, len(text))
        return {"text": text, "pages": 1}
    if name.endswith((".txt", ".md")):
        text = content.decode("utf-8", errors="ignore")
        if on_page:
            on_page(1, 1, len(text))
        return {"text": text, "pages": 1}
    raise ValueError(f"Unsupported file type: {filename}")
