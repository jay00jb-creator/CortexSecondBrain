from app.modules.enrichment.chunking import chunk_markdown


def test_empty_input():
    assert chunk_markdown("") == []
    assert chunk_markdown("   \n\n  ") == []


def test_small_doc_single_chunk():
    chunks = chunk_markdown("# Title\n\nA short paragraph.")
    assert len(chunks) == 1
    assert chunks[0].heading_path == "Title"
    assert "short paragraph" in chunks[0].text


def test_heading_path_nesting():
    md = "# Book\n\nintro\n\n## Chapter 1\n\nchapter one text\n\n### Section 1.1\n\ndeep text"
    chunks = chunk_markdown(md, target_chars=40, overlap_chars=0)
    paths = [c.heading_path for c in chunks]
    assert "Book" in paths
    assert "Book > Chapter 1" in paths
    assert "Book > Chapter 1 > Section 1.1" in paths


def test_heading_pop_on_sibling():
    md = "## A\n\ntext a\n\n## B\n\ntext b"
    chunks = chunk_markdown(md, target_chars=30, overlap_chars=0)
    paths = {c.heading_path for c in chunks}
    assert paths == {"A", "B"}


def test_oversize_paragraph_is_split():
    huge = "x" * 5000
    chunks = chunk_markdown(huge, target_chars=1800, overlap_chars=100)
    assert len(chunks) >= 3
    assert all(len(c.text) <= 1800 + 200 for c in chunks)


def test_overlap_carries_tail():
    md = "para one " * 50 + "\n\n" + "para two " * 50
    chunks = chunk_markdown(md, target_chars=400, overlap_chars=50)
    assert len(chunks) >= 2
    # the head of chunk 2 should repeat the tail of chunk 1
    assert chunks[0].text[-30:] in chunks[1].text


def test_deterministic():
    md = "# H\n\n" + "content paragraph. " * 100
    assert [c.text for c in chunk_markdown(md)] == [c.text for c in chunk_markdown(md)]


def test_code_fence_not_treated_as_heading():
    md = "```python\n# not a heading\nprint('hi')\n```\n\nreal text"
    chunks = chunk_markdown(md)
    assert all("not a heading" not in (c.heading_path or "") for c in chunks)
