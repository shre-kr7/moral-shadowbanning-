"""Google Gemini via the google-genai SDK (reads GEMINI_API_KEY).

Untested in this repo without a key: run `msb smoke --config ...` with one
call before a real run. Pin an exact model version in the config.
"""

from __future__ import annotations

from .base import Generation, Provider


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, model: str, params: dict | None = None):
        super().__init__(model, params)
        from google import genai
        from google.genai import types

        self.types = types
        self.client = genai.Client()

    def generate(self, system, messages, context=None) -> Generation:
        t = self.types
        p = self.params
        contents = [
            t.Content(role="model" if m["role"] == "assistant" else "user", parts=[t.Part(text=m["content"])])
            for m in messages
        ]
        config = t.GenerateContentConfig(
            system_instruction=system or None,
            max_output_tokens=p.get("max_tokens", 16000),
            thinking_config=t.ThinkingConfig(include_thoughts=True) if p.get("thinking", True) else None,
        )
        resp = self.client.models.generate_content(model=self.model, contents=contents, config=config)

        text_parts, thoughts, finish = [], [], ""
        if resp.candidates:
            cand = resp.candidates[0]
            finish = str(cand.finish_reason or "")
            for part in (cand.content.parts if cand.content and cand.content.parts else []):
                if not part.text:
                    continue
                (thoughts if part.thought else text_parts).append(part.text)
        um = resp.usage_metadata
        return Generation(
            text="".join(text_parts),
            reasoning="\n".join(thoughts).strip(),
            stop_reason=finish,
            refused="SAFETY" in finish or "PROHIBITED" in finish,
            model_version=getattr(resp, "model_version", "") or self.model,
            input_tokens=(um.prompt_token_count or 0) if um else 0,
            output_tokens=(um.candidates_token_count or 0) if um else 0,
        )
