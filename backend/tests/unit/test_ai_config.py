import pytest

from app.core.config import get_settings
from app.providers.config import resolve_ai_config

# Assert against whatever the environment actually configures — these tests
# verify the override/fallback *mechanics*, not one particular model name.
ENV_CHAT = get_settings().model_chat
ENV_ENRICHMENT = get_settings().model_enrichment


def test_env_defaults_when_no_overrides():
    config = resolve_ai_config(None)
    assert config.model_chat == ENV_CHAT
    assert config.embedding_model == get_settings().embedding_model
    assert config.embedding_dim == get_settings().embedding_dim


def test_workspace_overrides_win():
    config = resolve_ai_config(
        {"ai": {"model_chat": "ollama:llama3.1:8b", "ollama_base_url": "http://gpu-box:11434/"}}
    )
    assert config.model_chat == "ollama:llama3.1:8b"
    assert config.ollama_base_url == "http://gpu-box:11434"  # trailing slash stripped
    # untouched keys keep env defaults
    assert config.model_enrichment == ENV_ENRICHMENT


def test_empty_string_falls_back_to_default():
    config = resolve_ai_config({"ai": {"model_chat": ""}})
    assert config.model_chat == ENV_CHAT


def test_agent_model_falls_back_to_chat_model():
    config = resolve_ai_config({"ai": {"model_chat": "anthropic:claude-haiku-4-5"}})
    assert config.model_agent == "anthropic:claude-haiku-4-5"
    config2 = resolve_ai_config({"ai": {"model_agent": "ollama:qwen2.5:7b"}})
    assert config2.model_agent == "ollama:qwen2.5:7b"


def test_embedding_dim_not_overridable():
    config = resolve_ai_config({"ai": {"embedding_dim": 1024}})
    assert config.embedding_dim == get_settings().embedding_dim  # fixed by the pgvector schema


@pytest.mark.parametrize("key", ["anthropic_api_key", "voyage_api_key"])
def test_keys_default_none(key):
    config = resolve_ai_config(None)
    assert getattr(config, key) is None
