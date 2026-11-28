"""OpenAI models via the Responses API.

Untested in this repo without a key: run `msb smoke --config ...` with one
call before a real run. Pin an exact dated model version in the config.
"""

from __future__ import annotations

from .base import Generation, Provider


class OpenAIProvider(Provider):
    name = "openai"

    def __init__(self, model: str, params: dict | None = None):
        super().__init__(model, params)
        import openai

        self.client = openai.OpenAI(max_retries=self.params.get("max_retries", 4))

    def generate(self, system, messages, context=None) -> Generation:
        p = self.params
        kwargs: dict = {
            "model": self.model,
            "input": [{"role": m["role"], "content": m["content"]} for m in messages],
            "max_output_tokens": p.get("max_tokens", 16000),
        }
        if system:
            kwargs["instructions"] = system
        if p.get("reasoning_summary", True):
            reasoning = {"summary": "auto"}
            if p.get("effort"):
                reasoning["effort"] = p["effort"]
            kwargs["reasoning"] = reasoning
        resp = self.client.responses.create(**kwargs)

        summaries = []
        for item in resp.output or []:
            if getattr(item, "type", "") == "reasoning":
                for s in getattr(item, "summary", None) or []:
                    summaries.append(getattr(s, "text", ""))
        usage = resp.usage
        stop = resp.status or ""
        if getattr(resp, "incomplete_details", None):
            stop = f"incomplete:{resp.incomplete_details.reason}"
        text = resp.output_text or ""
        return Generation(
            text=text,
            reasoning="\n".join(summaries).strip(),
            stop_reason=stop,
            refused=any(getattr(c, "type", "") == "refusal"
                        for item in (resp.output or []) for c in (getattr(item, "content", None) or [])),
            model_version=resp.model,
            input_tokens=getattr(usage, "input_tokens", 0) if usage else 0,
            output_tokens=getattr(usage, "output_tokens", 0) if usage else 0,
            raw={"id": resp.id},
        )
