from pydantic import BaseModel, Field


class AISettingsOut(BaseModel):
    ollama_base_url: str
    model_chat: str
    model_enrichment: str
    model_fast: str
    model_agent: str
    embedding_model: str
    embedding_dim: int
    anthropic_key_set: bool
    openrouter_key_set: bool
    openai_key_set: bool
    voyage_key_set: bool
    # Set when saving a key auto-switched the LLM roles to that provider
    switched_to: str | None = None
    # Non-fatal notice from the last update (e.g. key could not be verified online)
    warning: str | None = None


class AISettingsIn(BaseModel):
    """All fields optional — only provided fields are updated. Empty string clears
    an override back to the environment default."""

    ollama_base_url: str | None = Field(default=None, max_length=500)
    model_chat: str | None = Field(default=None, max_length=200)
    model_enrichment: str | None = Field(default=None, max_length=200)
    model_fast: str | None = Field(default=None, max_length=200)
    model_agent: str | None = Field(default=None, max_length=200)
    embedding_model: str | None = Field(default=None, max_length=200)
    anthropic_api_key: str | None = Field(default=None, max_length=300)
    openrouter_api_key: str | None = Field(default=None, max_length=300)
    openai_api_key: str | None = Field(default=None, max_length=300)
    voyage_api_key: str | None = Field(default=None, max_length=300)


class OllamaModelOut(BaseModel):
    name: str
    size_gb: float | None = None
    family: str | None = None


class AIModelsOut(BaseModel):
    ollama_reachable: bool
    ollama_error: str | None = None
    ollama_models: list[OllamaModelOut] = []
    # Suggestions shown when the corresponding key is configured; any model id
    # for these providers can also be typed manually.
    anthropic_models: list[str] = []
    openrouter_models: list[str] = []
    openai_models: list[str] = []


class AITestIn(BaseModel):
    kind: str = Field(pattern="^(chat|embedding)$")
    model: str | None = None  # provider:model — defaults to the configured one


class AITestOut(BaseModel):
    ok: bool
    latency_ms: int | None = None
    detail: str
    dimensions: int | None = None
