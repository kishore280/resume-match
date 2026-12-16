import io

import pytest
from fakes import read
from matcher.adapters.ingest import IngestError, extract_text


def test_rejects_a_scan_and_an_unknown_type():
    from pypdf import PdfWriter

    buf = io.BytesIO()
    w = PdfWriter()
    w.add_blank_page(width=200, height=200)
    w.write(buf)
    with pytest.raises(IngestError, match="scan"):
        extract_text(buf.getvalue(), "scan.pdf")
    with pytest.raises(IngestError, match="Unsupported"):
        extract_text(b"x" * 500, "photo.png")


def test_reads_docx_and_txt():
    import docx

    d = docx.Document()
    for _ in range(20):
        d.add_paragraph("Built and shipped LLM agents in production with Python.")
    buf = io.BytesIO()
    d.save(buf)
    assert "LLM agents" in extract_text(buf.getvalue(), "r.docx")
    assert "AI Engineer" in extract_text(read("jd_ai_engineer.txt").encode(), "jd.txt")
