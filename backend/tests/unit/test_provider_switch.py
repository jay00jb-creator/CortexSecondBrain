from app.modules.aiconfig.service import apply_provider_switch
from app.providers.base import split_model_string
from app.providers.config import resolve_ai_config


def _local_config():
    return resolve_ai_config(None)  # env defaults → all ollama


def test_adding_openrouter_key_switches_all_roles():
    ai: dict = {"openrouter_api_key": "sk-or-xxx"}
    switched = apply_provider_switch(ai, _local_config(), added=["openrouter"], removed=[])
    assert switched == "openrouter"
    assert ai["model_chat"] == "openrouter:openai/gpt-4o-mini"
    assert ai["model_enrichment"].startswith("openrouter:")
    assert ai["model_agent"].startswith("openrouter:")


def test_adding_anthropic_key_switches():
    ai: dict = {}
    switched = apply_provider_switch(ai, _local_config(), added=["anthropic"], removed=[])
    assert switched == "anthropic"
    assert ai["model_chat"] == "anthropic:claude-haiku-4-5"


def test_no_switch_when_user_already_on_external_provider():
    already_external = resolve_ai_config({"ai": {
        "model_chat": "anthropic:claude-sonnet-5",
        "model_enrichment": "anthropic:claude-haiku-4-5",
        "model_fast": "anthropic:claude-haiku-4-5",
        "model_agent": "anthropic:claude-sonnet-5",
    }})
    ai: dict = {"model_chat": "anthropic:claude-sonnet-5"}
    switched = apply_provider_switch(ai, already_external, added=["openrouter"], removed=[])
    assert switched is None
    assert ai["model_chat"] == "anthropic:claude-sonnet-5"  # untouched


def test_removing_key_drops_that_providers_models():
    ai: dict = {
        "model_chat": "openrouter:openai/gpt-4o-mini",
        "model_agent": "openrouter:openai/gpt-4o-mini",
        "model_fast": "ollama:qwen2.5:3b",
    }
    switched = apply_provider_switch(ai, _local_config(), added=[], removed=["openrouter"])
    assert switched is None
    assert "model_chat" not in ai  # falls back to env default (ollama)
    assert "model_agent" not in ai
    assert ai["model_fast"] == "ollama:qwen2.5:3b"  # other providers untouched


def test_openrouter_wins_priority_over_openai():
    ai: dict = {}
    switched = apply_provider_switch(
        ai, _local_config(), added=["openai", "openrouter"], removed=[]
    )
    assert switched == "openrouter"


def test_switch_defaults_are_valid_model_strings():
    from app.modules.aiconfig.service import SWITCH_DEFAULTS

    for model_string in SWITCH_DEFAULTS.values():
        provider, model = split_model_string(model_string)
        assert provider and model


def test_new_provider_keys_resolve():
    config = resolve_ai_config({"ai": {"openrouter_api_key": "sk-or-x", "openai_api_key": "sk-y"}})
    assert config.openrouter_api_key == "sk-or-x"
    assert config.openai_api_key == "sk-y"
