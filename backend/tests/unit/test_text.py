from app.core.text import md_to_text, slugify


def test_md_to_text_strips_formatting():
    text = md_to_text("# Title\n\nSome **bold** and *italic* text with [a link](https://example.com).")
    assert "Title" in text
    assert "bold" in text
    assert "**" not in text
    assert "https://example.com" not in text  # link target dropped, label kept
    assert "a link" in text


def test_md_to_text_handles_lists_and_code():
    text = md_to_text("- item one\n- item two\n\n```python\nprint('hi')\n```")
    assert "item one" in text
    assert "item two" in text


def test_slugify():
    assert slugify("Jaykumar's Space!") == "jaykumars-space"
    assert slugify("  Héllo Wörld  ") == "hello-world"
    assert slugify("???") == "untitled"
