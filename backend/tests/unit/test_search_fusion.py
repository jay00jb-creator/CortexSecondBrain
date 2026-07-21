import pytest

from app.modules.search.service import rrf_score
from app.providers.base import split_model_string


def test_rrf_prefers_items_in_both_lists():
    both = rrf_score([1, 3], k=60)
    only_first = rrf_score([1, None], k=60)
    assert both > only_first


def test_rrf_rank_ordering():
    assert rrf_score([1, None], k=60) > rrf_score([5, None], k=60)


def test_rrf_none_only():
    assert rrf_score([None, None], k=60) == 0.0


def test_split_model_string():
    assert split_model_string("ollama:qwen2.5:3b") == ("ollama", "qwen2.5:3b")
    assert split_model_string("anthropic:claude-haiku-4-5") == ("anthropic", "claude-haiku-4-5")
    assert split_model_string("Voyage:voyage-3-lite") == ("voyage", "voyage-3-lite")


@pytest.mark.parametrize("bad", ["qwen2.5", "ollama:", ":model", ""])
def test_split_model_string_invalid(bad):
    with pytest.raises(ValueError):
        split_model_string(bad)
