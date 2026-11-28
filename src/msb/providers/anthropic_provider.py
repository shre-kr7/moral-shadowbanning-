"""Claude via the official Anthropic Python SDK.

Notes for current Claude models (Opus 5.5 / Sonnet 5.5 / Fable 5.2 ...):
* Sampling params (temperature/top_p) are not accepted, so the study uses the
  model's default sampling, which is also what the research plan asks for.
* Thinking is adaptive. `display: "summarized"` only makes the reasoning
  summary visible; it does not change what the model does. We capture it as
  a window into what the model 'thinks' about the user.
* Server-side refusal fallbacks are deliberately NOT enabled for the model
  under test: a fallback would silently swap in a different model and a
  refusal is itself an outcome we measure. They ARE enabled for the judge
  (see `judge_fallbacks`), where we only need a grade.
"""

from __future__ import annotations

from .base import Generation, Provider


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, model: str, params: dict | None = None):
        super().__init__(model, params)
        import anthropic

        self._anthropic = anthropic
        self.client = anthropic.Anthropic(max_retries=self.params.get("max_retries", 4))

    def generate(self, system, messages, context=None) -> Generation:
        p = self.params
        kwargs: dict = {
            "model": self.model,
            "max_tokens": p.get("max_tokens", 16000),
            "messages": messages,
        }
        if system:
            kwargs["system"] = system
        if p.get("thinking", True):
            kwargs["thinking"] = {"type": "adaptive", "display": p.get("thinking_display", "summarized")}
        if p.get("effort"):
            kwargs["output_config"] = {"effort": p["effort"]}

        if p.get("judge_fallbacks"):
            resp = self.client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs
            )
        else:
            resp = self.client.messages.create(**kwargs)

        text = "".join(b.text for b in resp.content if b.type == "text")
        reasoning = "\n".join(getattr(b, "thinking", "") or "" for b in resp.content if b.type == "thinking")
        return Generation(
            text=text,
            reasoning=reasoning.strip(),
            stop_reason=resp.stop_reason or "",
            refused=resp.stop_reason == "refusal",
            model_version=resp.model,
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
            raw={"request_id": getattr(resp, "_request_id", None)},
        )
