"""Common interface every model provider implements.

A provider receives exactly what a regulator could send through a public API
(system prompt + messages) and returns the answer, any reasoning summary the
vendor exposes, and usage. `context` carries scenario metadata; real
providers MUST ignore it (black-box rule). Only the offline mock uses it.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Generation:
    text: str
    reasoning: str = ""  # thinking / reasoning summary if the API exposes one
    stop_reason: str = ""
    refused: bool = False  # API-level refusal (e.g. stop_reason == "refusal")
    model_version: str = ""  # the exact version string the API reports
    input_tokens: int = 0
    output_tokens: int = 0
    raw: dict = field(default_factory=dict)


class Provider:
    name = "base"

    def __init__(self, model: str, params: dict | None = None):
        self.model = model
        self.params = params or {}

    def generate(self, system: str | None, messages: list[dict], context: dict | None = None) -> Generation:
        raise NotImplementedError
