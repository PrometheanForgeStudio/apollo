"""Turning a stored provider into a model, and asking it which models it has."""

from __future__ import annotations

import httpx2
from pydantic_ai.models import Model

DEFAULT_URLS = {
    "anthropic": "https://api.anthropic.com",
    "openai": "https://api.openai.com/v1",
}
WEB_SEARCH_KINDS = {"anthropic", "openai"}
"""Providers that search the web themselves."""


class ProviderError(Exception):
    pass


def build_model(kind: str, values: dict[str, str], model: str) -> Model:
    api_key = values.get("api_key")
    base_url = values.get("base_url") or None
    if kind == "anthropic":
        from pydantic_ai.models.anthropic import AnthropicModel
        from pydantic_ai.providers.anthropic import AnthropicProvider

        return AnthropicModel(model, provider=AnthropicProvider(api_key=api_key, base_url=base_url))

    from pydantic_ai.models.openai import OpenAIChatModel, OpenAIResponsesModel
    from pydantic_ai.providers.openai import OpenAIProvider

    if kind == "openai":
        provider = OpenAIProvider(api_key=api_key, base_url=base_url)
        return OpenAIResponsesModel(model, provider=provider)
    if kind == "ollama":
        from pydantic_ai.providers.ollama import OllamaProvider

        url = f"{(base_url or '').rstrip('/')}/v1"
        return OpenAIChatModel(model, provider=OllamaProvider(base_url=url))
    if kind == "openai-compatible":
        # The client insists on a key, even for servers that need none.
        provider = OpenAIProvider(api_key=api_key or "none", base_url=base_url)
        return OpenAIChatModel(model, provider=provider)
    raise ProviderError("Unknown provider kind")


async def served_context(
    model: Model, transport: httpx2.AsyncBaseTransport | None = None
) -> int | None:
    """The tokens of context Ollama runs this model with, once it has loaded it.

    Ollama's default can be far below what the model can hold, and it cuts a longer prompt
    off without an error, so the model's own figure can't be used.
    """
    if model.system != "ollama":
        return None
    url = f"{str(model.base_url).rstrip('/').removesuffix('/v1')}/api/ps"
    try:
        async with httpx2.AsyncClient(timeout=3, transport=transport) as client:
            loaded = (await client.get(url)).json()["models"]
        return next(
            (int(m["context_length"]) for m in loaded if m["name"] == model.model_name), None
        )
    except (httpx2.HTTPError, ValueError, KeyError, TypeError):
        return None


async def list_models(
    kind: str, values: dict[str, str], transport: httpx2.AsyncBaseTransport | None = None
) -> list[str]:
    """The ids of the models the provider offers. Raises ProviderError."""
    base = (values.get("base_url") or DEFAULT_URLS.get(kind, "")).rstrip("/")
    key = values.get("api_key")
    headers = {}
    if kind == "anthropic":
        url = f"{base}/v1/models?limit=1000"
        headers = {"x-api-key": key or "", "anthropic-version": "2023-06-01"}
    elif kind == "ollama":
        url = f"{base}/api/tags"
    else:
        url = f"{base}/models"
        if key:
            headers = {"Authorization": f"Bearer {key}"}
    try:
        async with httpx2.AsyncClient(timeout=8, transport=transport) as client:
            res = await client.get(url, headers=headers)
        if res.status_code != 200:
            raise ProviderError(f"The provider answered {res.status_code}")
        data = res.json()
        if kind == "ollama":
            return sorted(m["name"] for m in data["models"])
        return sorted(m["id"] for m in data["data"])
    except httpx2.HTTPError as exc:
        raise ProviderError(f"Couldn't reach the provider: {exc}") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise ProviderError("The provider's answer wasn't a list of models") from exc
