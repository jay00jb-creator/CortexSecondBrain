"""Heading-aware markdown chunking. Pure functions — deterministic and unit-tested.

Strategy: split the document into heading-scoped sections, then greedily pack
paragraphs into chunks of ~CHUNK_TARGET chars with a tail overlap. Each chunk
remembers its heading path ("Chapter 2 > Setup") for retrieval context.
"""

import re
from dataclasses import dataclass

APPROX_CHARS_PER_TOKEN = 4


@dataclass
class ChunkDraft:
    seq: int
    heading_path: str | None
    text: str

    @property
    def token_count(self) -> int:
        return max(1, len(self.text) // APPROX_CHARS_PER_TOKEN)


_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def chunk_markdown(
    markdown: str, target_chars: int = 1800, overlap_chars: int = 200
) -> list[ChunkDraft]:
    if not markdown.strip():
        return []

    # Pass 1: split into (heading_path, paragraph) pairs
    heading_stack: list[tuple[int, str]] = []
    paragraphs: list[tuple[str | None, str]] = []
    buffer: list[str] = []
    in_code_fence = False

    def flush_buffer() -> None:
        if buffer:
            text = "\n".join(buffer).strip()
            if text:
                path = " > ".join(h for _, h in heading_stack) or None
                paragraphs.append((path, text))
            buffer.clear()

    for line in markdown.splitlines():
        if line.lstrip().startswith("```"):
            in_code_fence = not in_code_fence
            buffer.append(line)
            continue
        heading = None if in_code_fence else _HEADING.match(line)
        if heading:
            flush_buffer()
            level = len(heading.group(1))
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading.group(2)))
        elif line.strip() == "" and not in_code_fence:
            flush_buffer()
        else:
            buffer.append(line)
    flush_buffer()

    # Pass 2: greedily pack paragraphs into chunks, splitting oversize paragraphs
    chunks: list[ChunkDraft] = []
    current: list[str] = []
    current_path: str | None = None
    current_len = 0

    def emit() -> None:
        nonlocal current, current_len
        if current:
            chunks.append(
                ChunkDraft(seq=len(chunks), heading_path=current_path, text="\n\n".join(current))
            )
            # Overlap: carry the tail of the emitted chunk into the next one
            tail = chunks[-1].text[-overlap_chars:]
            current = [tail] if overlap_chars > 0 else []
            current_len = len(tail) if overlap_chars > 0 else 0

    for path, paragraph in paragraphs:
        pieces = (
            [paragraph[i : i + target_chars] for i in range(0, len(paragraph), target_chars)]
            if len(paragraph) > target_chars
            else [paragraph]
        )
        for piece in pieces:
            if current and (current_len + len(piece) > target_chars or path != current_path):
                emit()
            if not current or current_path != path:
                current_path = path
            current.append(piece)
            current_len += len(piece)
    if current and current_len > (overlap_chars if chunks else 0):
        chunks.append(
            ChunkDraft(seq=len(chunks), heading_path=current_path, text="\n\n".join(current))
        )
    return chunks
