"""Read text out of an uploaded file.

Supported types: PDF, TXT, MD, DOCX.
Returns the plain text, how many pages the file had (PDF pages,
or 1 for plain text files), and which extractor produced the text.

PDF chain: PyMuPDF first, it reads far more encodings and fonts
than PyPDF2, then PyPDF2 as a backup, keeping whichever finds
more text. If both find almost no text (under 50 non-space
chars) the pages are scanned images, so each page is rendered
to JPEG and sent to the OCR.space free API, which reads the
text out of the picture. The OCR key is the public demo key
unless OCR_SPACE_API_KEY is set in the environment.
"""

import io
import logging
import os
import ssl
import time

import httpx
from docx import Document
from PIL import Image
from PyPDF2 import PdfReader

logger = logging.getLogger(__name__)

OCR_MIN_CHARS = 50
OCR_MAX_PAGES = 10
OCR_API_URL = "https://api.ocr.space/parse/image"
OCR_MAX_BYTES = 950_000


def _nonspace_chars(text: str) -> int:
    return sum(1 for c in text if not c.isspace())


def _pymupdf_text(content: bytes, on_page=None):
    """Extract with PyMuPDF, one page at a time."""
    import pymupdf

    doc = pymupdf.open(stream=content, filetype="pdf")
    parts = []
    total = len(doc)
    for i, page in enumerate(doc, start=1):
        parts.append(page.get_text() or "")
        if on_page:
            on_page(i, total, sum(len(p) for p in parts))
    return "\n".join(parts), total


def _pypdf2_text(content: bytes, on_page=None):
    """Extract with PyPDF2, one page at a time."""
    reader = PdfReader(io.BytesIO(content))
    parts = []
    total = len(reader.pages)
    for i, page in enumerate(reader.pages, start=1):
        parts.append(page.extract_text() or "")
        if on_page:
            on_page(i, total, sum(len(p) for p in parts))
    return "\n".join(parts), total


def _page_jpeg(page, dpi: int) -> bytes:
    """Render one PDF page to a small grayscale JPEG."""
    pix = page.get_pixmap(dpi=dpi)
    img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    buf = io.BytesIO()
    img.convert("L").save(buf, format="JPEG", quality=75)
    return buf.getvalue()


def _ocr_one_page(client: httpx.Client, img: bytes) -> str:
    # The public demo key is shared by everyone, so OCR.space often
    # answers 429 Too Many Requests. Wait and try again twice before
    # giving up on the page.
    last_error = None
    for wait in (0, 20, 60):
        if wait:
            time.sleep(wait)
        try:
            resp = client.post(
                OCR_API_URL,
                data={
                    "apikey": os.getenv("OCR_SPACE_API_KEY", "helloworld"),
                    "OCREngine": "2",
                    "scale": "true",
                    "isOverlayRequired": "false",
                },
                files={"file": ("page.jpg", img, "image/jpeg")},
            )
            resp.raise_for_status()
            break
        except httpx.HTTPStatusError as e:
            last_error = e
            if e.response.status_code != 429:
                raise
            logger.warning("OCR rate limited, retrying in %ss", wait if wait else 20)
            continue
    else:
        raise last_error
    data = resp.json()
    if data.get("OCRExitCode") != 1:
        raise RuntimeError(
            data.get("ErrorMessage") or f"OCR failed, exit code {data.get('OCRExitCode')}"
        )
    results = data.get("ParsedResults") or []
    if not results:
        return ""
    return results[0].get("ParsedText") or ""


def _ocr_pdf(content: bytes, total: int, on_page=None) -> str:
    """OCR every page (up to OCR_MAX_PAGES) through OCR.space."""
    import pymupdf

    doc = pymupdf.open(stream=content, filetype="pdf")
    pages = min(total, OCR_MAX_PAGES)
    parts = []
    # Same proxy and TLS pattern as app/rag/llm.py: pass the proxy
    # by hand with trust_env=False, because httpx crashes while
    # parsing this machine's NO_PROXY list (it holds a bracketed
    # [::1]), and verify with the system default context, because
    # the egress proxy presents its own CA.
    proxy = (
        os.getenv("HTTPS_PROXY")
        or os.getenv("HTTP_PROXY")
        or os.getenv("https_proxy")
        or os.getenv("http_proxy")
    )
    ctx = ssl.create_default_context()
    with httpx.Client(timeout=120.0, trust_env=False, proxy=proxy, verify=ctx) as client:
        for i in range(pages):
            page = doc[i]
            img = None
            for dpi in (150, 110, 90):
                img = _page_jpeg(page, dpi)
                if len(img) <= OCR_MAX_BYTES:
                    break
            try:
                parts.append(_ocr_one_page(client, img))
            except Exception as e:
                logger.warning("OCR failed on page %d: %s", i + 1, e)
                parts.append("")
            if on_page:
                on_page(i + 1, total, sum(len(p) for p in parts))
    text = "\n".join(parts)
    if _nonspace_chars(text) == 0:
        raise RuntimeError("OCR found no text on any page")
    if total > OCR_MAX_PAGES:
        logger.warning("OCR capped at %d of %d pages", OCR_MAX_PAGES, total)
    return text


def _extract_pdf(content: bytes, on_page=None) -> dict:
    text = ""
    total = 0
    extractor = "PyMuPDF"
    try:
        text, total = _pymupdf_text(content, on_page=on_page)
    except Exception as e:
        logger.warning("PyMuPDF failed, trying PyPDF2: %s", e)
    if _nonspace_chars(text) < OCR_MIN_CHARS:
        try:
            alt_text, alt_total = _pypdf2_text(content, on_page=on_page)
            if _nonspace_chars(alt_text) > _nonspace_chars(text):
                text, total, extractor = alt_text, alt_total, "PyPDF2"
        except Exception as e:
            logger.warning("PyPDF2 failed too: %s", e)
    if _nonspace_chars(text) < OCR_MIN_CHARS and total >= 1:
        text = _ocr_pdf(content, total, on_page=on_page)
        extractor = "OCR"
    return {"text": text, "pages": total, "extractor": extractor}


def extract_text(filename: str, content: bytes) -> dict:
    return extract_text_with_progress(filename, content)


def extract_text_with_progress(filename: str, content: bytes, on_page=None) -> dict:
    """Same as extract_text, but calls on_page(page_number, total_pages,
    chars_so_far) after each real page is read, so the caller can
    report live progress instead of guessing."""
    name = filename.lower()
    if name.endswith(".pdf"):
        return _extract_pdf(content, on_page=on_page)
    if name.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        text = "\n".join(p.text for p in doc.paragraphs)
        if on_page:
            on_page(1, 1, len(text))
        return {"text": text, "pages": 1, "extractor": "python-docx"}
    if name.endswith((".txt", ".md")):
        text = content.decode("utf-8", errors="ignore")
        if on_page:
            on_page(1, 1, len(text))
        return {"text": text, "pages": 1, "extractor": "text"}
    raise ValueError(f"Unsupported file type: {filename}")
