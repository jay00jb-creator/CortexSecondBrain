import uuid
from datetime import UTC, datetime

import pytest

from app.core.errors import InvalidInputError
from app.modules.notes.repository import decode_cursor, encode_cursor


def test_cursor_roundtrip():
    ts = datetime(2026, 7, 19, 12, 30, 45, tzinfo=UTC)
    note_id = uuid.uuid4()
    decoded_ts, decoded_id = decode_cursor(encode_cursor(ts, note_id))
    assert decoded_ts == ts
    assert decoded_id == note_id


def test_invalid_cursor_rejected():
    with pytest.raises(InvalidInputError):
        decode_cursor("not-a-cursor")
