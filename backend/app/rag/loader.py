"""Read text out of an uploaded file.

Supported types: PDF, TXT, MD, DOCX.
Returns the plain text plus how many pages the file had
(PDF pages, or 1 for plain text files).
"""

import io

from PyPDF2 import PdfReader
from docx import Document


def extract_text(filename: str, content: bytes) -> dict:
    name = filename.lower()
    if name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        parts = []
        for page in reader.pages:
            parts.append(page.extract_text() or "")
        text = "\n".join(parts)
        return {"text": text, "pages": len(reader.pages)}
    if name.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        text = "\n".join(p.text for p in doc.paragraphs)
        return {"text": text, "pages": 1}
    if name.endswith((".txt", ".md")):
        return {"text": content.decode("utf-8", errors="ignore"), "pages": 1}
    raise ValueError(f"Unsupported file type: {filename}")
