"""Split long text into overlapping chunks.

Why chunking: an LLM cannot read a whole book at once, and search
works better on short pieces. So we cut the text into pieces of
about chunk_size characters, with an overlap so a sentence that
sits on a cut is not lost.

Split order: paragraphs first, then sentences, then words.
Each chunk keeps its doc name, its number, its text, and the
character range it came from in the original text.
"""


def _split_sentences(paragraph: str) -> list[str]:
    sentences = []
    current = ""
    for ch in paragraph:
        current += ch
        if ch in ".!?":
            sentences.append(current.strip())
            current = ""
    if current.strip():
        sentences.append(current.strip())
    return [s for s in sentences if s]


def _units_with_pos(text: str, chunk_size: int) -> list[tuple[str, int]]:
    """Break text into small units (sentence or smaller), each with its start position."""
    units: list[tuple[str, int]] = []
    cursor = 0
    for para in text.split("\n"):
        stripped = para.strip()
        if not stripped:
            cursor += len(para) + 1
            continue
        para_start = text.find(stripped, cursor)
        offset = 0
        for sent in _split_sentences(stripped):
            sent_start = para_start + stripped.find(sent, offset)
            offset = sent_start - para_start + len(sent)
            if len(sent) <= chunk_size:
                units.append((sent, sent_start))
            else:
                # Very long sentence: split on words, keep positions.
                word_pos = sent_start
                piece = ""
                piece_start = sent_start
                for word in sent.split(" "):
                    w_start = sent.find(word, word_pos - sent_start)
                    w_start = sent_start + w_start
                    if piece and len(piece) + len(word) + 1 > chunk_size:
                        units.append((piece.strip(), piece_start))
                        piece = word
                        piece_start = w_start
                    else:
                        piece = (piece + " " + word).strip() if piece else word
                        if len(piece) == len(word):
                            piece_start = w_start
                    word_pos = w_start + len(word)
                if piece:
                    units.append((piece.strip(), piece_start))
        cursor = para_start + len(stripped) + 1
    return units


def chunk_text(text: str, doc_name: str, chunk_size: int = 1000, overlap: int = 200, on_chunk=None) -> list[dict]:
    """on_chunk, when given, is called with each real chunk dict as
    soon as it is cut, so the caller can report live progress."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be above 0")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be 0 or more and smaller than chunk_size")

    units = _units_with_pos(text, chunk_size)
    chunks: list[dict] = []
    i = 0
    while i < len(units):
        current = ""
        start_char = units[i][1]
        added_any = False
        # Overlap: start this chunk with the tail of the previous chunk.
        if chunks and overlap > 0:
            prev = chunks[-1]["text"]
            start = max(0, len(prev) - overlap)
            tail = prev[start:]
            if start > 0 and prev[start] != " " and prev[start - 1] != " ":
                # The slice starts in the middle of a word, so drop
                # the partial word. A chunk must start on a word
                # boundary, never mid-word.
                space = tail.find(" ")
                if space != -1 and space + 1 < len(tail):
                    tail = tail[space + 1:]
            current = tail.lstrip()
            start_char = max(0, chunks[-1]["end_char"] - len(current))
        end_char = start_char
        while i < len(units):
            unit, unit_start = units[i]
            candidate = (current + " " + unit) if current else unit
            if added_any and current and len(candidate) > chunk_size:
                break
            current = candidate
            end_char = unit_start + len(unit)
            added_any = True
            i += 1
        chunk = {
            "id": f"{doc_name}#{len(chunks)}",
            "doc_name": doc_name,
            "chunk_index": len(chunks),
            "text": current,
            "start_char": start_char,
            "end_char": end_char,
        }
        chunks.append(chunk)
        if on_chunk:
            on_chunk(chunk)
    return chunks
