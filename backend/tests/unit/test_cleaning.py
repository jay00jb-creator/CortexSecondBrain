from app.modules.ingestion.cleaning import clean_markdown, derive_title


def test_normalizes_line_endings_and_blank_lines():
    raw = "line one\r\n\r\n\r\n\r\nline two\r\n"
    assert clean_markdown(raw) == "line one\n\nline two\n"


def test_joins_pdf_hyphenation():
    assert "example" in clean_markdown("this is an exam-\nple of text")


def test_strips_trailing_whitespace():
    assert clean_markdown("hello   \nworld\t\n") == "hello\nworld\n"


def test_empty_input():
    assert clean_markdown("   \n\n  ") == ""


def test_title_from_heading():
    long_line = "word " * 40  # 200 chars — clearly not a title
    assert derive_title("# The Real Title\nbody", "fallback") == "The Real Title"
    assert derive_title(f"{long_line}\n# Later Heading\nbody", "fallback") == "fallback"


def test_title_from_first_short_line():
    title = derive_title("Meeting notes 2026-07-19\n\nAttendees: ...", "fallback")
    assert title == "Meeting notes 2026-07-19"


def test_title_fallback():
    assert derive_title("", "upload.pdf") == "upload.pdf"
