"""Voyage AI embeddings adapter — optional, activates when VOYAGE_API_KEY is set."""

import httpx

from app.providers.base import ProviderError

API_URL = "https://api.voyageai.com/v1/embeddings"
TIMEOUT = httpx.Timeout(60.0, connect=10.0)


class VoyageEmbeddings:
    def __init__(self, model: str, dimensions: int, api_key: str | None):
        self.model_id = model
        self.dimensions = dimensions
        if not api_key:
            raise ProviderError("Voyage API key is not configured (Settings → AI Models).")
        self._headers = {"Authorization": f"Bearer {api_key}"}

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        try:
            response = httpx.post(
                API_URL,
                headers=self._headers,
                json={"model": self.model_id, "input": texts, "input_type": input_type},
                timeout=TIMEOUT,
            )
            response.raise_for_status()
            data = response.json()["data"]
        except (httpx.HTTPError, KeyError) as exc:
            raise ProviderError(f"Voyage embedding failed: {exc}") from exc
        return [item["embedding"] for item in sorted(data, key=lambda d: d["index"])]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "document")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "query")[0]
