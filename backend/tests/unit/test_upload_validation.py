import io
import zipfile

import pytest

from app.core.errors import InvalidInputError
from app.modules.ingestion.service import _safe_filename, _sniff_and_validate


def _fake_docx() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        zf.writestr("word/document.xml", "<w:document/>")
    return buffer.getvalue()


def test_pdf_magic_accepted():
    _sniff_and_validate(b"%PDF-1.7 rest of file", "pdf")


def test_fake_pdf_rejected():
    with pytest.raises(InvalidInputError):
        _sniff_and_validate(b"<html>not a pdf</html>", "pdf")


def test_docx_accepted():
    _sniff_and_validate(_fake_docx(), "docx")


def test_fake_docx_rejected():
    with pytest.raises(InvalidInputError):
        _sniff_and_validate(b"PK-but-not-a-zip", "docx")


def test_safe_filename_strips_paths_and_specials():
    assert _safe_filename("../../etc/passwd") == "passwd"
    assert _safe_filename("..\\..\\evil.pdf") == "evil.pdf"
    assert _safe_filename("we!rd @name.md") == "we_rd _name.md"
    assert _safe_filename("") == "upload"
