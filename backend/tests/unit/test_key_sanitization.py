import httpx
import pytest

from app.core.errors import InvalidInputError
from app.modules.aiconfig.service import verify_provider_key
from app.providers.base import sanitize_api_key

# --- sanitize_api_key: every classic paste mistake ---


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("sk-or-v1-abc123", "sk-or-v1-abc123"),
        ("  sk-or-v1-abc123\n", "sk-or-v1-abc123"),  # trailing newline
        ('"sk-or-v1-abc123"', "sk-or-v1-abc123"),  # surrounding quotes
        ("'sk-ant-xyz'", "sk-ant-xyz"),
        ("Bearer sk-or-v1-abc123", "sk-or-v1-abc123"),  # copied Bearer prefix
        ("bearer sk-or-v1-abc123", "sk-or-v1-abc123"),
        ("\tsk-proj-abc\r\n", "sk-proj-abc"),
        ("sk-or-v1-abc ", "sk-or-v1-abc"),  # trailing NBSP is stripped, not rejected
    ],
)
def test_sanitize_fixes_paste_artifacts(raw, expected):
    assert sanitize_api_key(raw) == expected


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "   \n",
        "sk-or v1-abc",  # internal space - truncated/split paste
        "sk-or v1",  # non-breaking space mid-key
        "sk-​abc",  # zero-width space mid-key
    ],
)
def test_sanitize_rejects_broken_keys(bad):
    with pytest.raises(ValueError):
        sanitize_api_key(bad)


# --- verify_provider_key: provider rejection vs network trouble ---


class _FakeResponse:
    def __init__(self, status_code: int, text: str = ""):
        self.status_code = status_code
        self.text = text


def test_rejected_key_raises(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _FakeResponse(401, "Invalid credentials"))
    with pytest.raises(InvalidInputError, match="rejected this API key"):
        verify_provider_key("openrouter", "sk-or-v1-bad")


def test_network_error_returns_warning(monkeypatch):
    def boom(*args, **kwargs):
        raise httpx.ConnectError("no route to host")

    monkeypatch.setattr(httpx, "get", boom)
    warning = verify_provider_key("openai", "sk-x")
    assert warning is not None and "Could not verify" in warning


def test_valid_key_passes_silently(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _FakeResponse(200, "{}"))
    assert verify_provider_key("anthropic", "sk-ant-good") is None


def test_provider_5xx_warns_but_allows(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: _FakeResponse(503))
    warning = verify_provider_key("openrouter", "sk-or-v1-x")
    assert warning is not None and "saved anyway" in warning
