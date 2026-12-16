import io
from pathlib import Path

MIN_CHARS = 300


class IngestError(Exception):
    pass


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    try:
        return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    except Exception as e:
        raise IngestError(f"Could not read this PDF ({e}). Paste the resume text instead.") from e


def _docx(data: bytes) -> str:
    import docx

    try:
        d = docx.Document(io.BytesIO(data))
    except Exception as e:
        raise IngestError(f"Could not read this DOCX ({e}). Paste the resume text instead.") from e
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        parts += [c.text for row in t.rows for c in row.cells]
    return "\n".join(parts)


def extract_text(data: bytes, filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        text = _pdf(data)
    elif ext == ".docx":
        text = _docx(data)
    elif ext in {".txt", ".md", ""}:
        text = data.decode("utf-8", errors="replace")
    else:
        raise IngestError(f"Unsupported file type '{ext}'. Use PDF, DOCX or pasted text.")
    text = text.strip()
    if len(text) < MIN_CHARS:
        raise IngestError(
            f"Only {len(text)} characters of text found. The file may be a scan or image. "
            "Paste the resume text instead."
        )
    return text
