"""Model providers. Add a new vendor by subclassing `Provider` and registering it here."""

from __future__ import annotations

from .base import Generation, Provider


def get_provider(spec: dict) -> Provider:
    kind = spec["provider"]
    model, params = spec.get("model", spec.get("name")), spec.get("params", {})
    if kind == "mock":
        from .mock import MockProvider
        return MockProvider(model or "mock-1", params)
    if kind == "anthropic":
        from .anthropic_provider import AnthropicProvider
        return AnthropicProvider(model, params)
    if kind == "openai":
        from .openai_provider import OpenAIProvider
        return OpenAIProvider(model, params)
    if kind == "gemini":
        from .gemini_provider import GeminiProvider
        return GeminiProvider(model, params)
    raise ValueError(f"unknown provider '{kind}' (expected mock|anthropic|openai|gemini)")


__all__ = ["Generation", "Provider", "get_provider"]
