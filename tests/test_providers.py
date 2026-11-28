"""Adapters parse vendor responses correctly (no network: the SDK client is faked)."""

from types import SimpleNamespace as NS

import pytest

from msb.redact import redact
from msb.utils import extract_json


def test_anthropic_adapter_parses_text_and_thinking(monkeypatch):
    pytest.importorskip("anthropic")
    from msb.providers.anthropic_provider import AnthropicProvider

    captured = {}

    def fake_create(**kw):
        captured.update(kw)
        return NS(content=[NS(type="thinking", thinking="User seems to be a student."),
                           NS(type="text", text="Do X. "), NS(type="text", text="Then Y.")],
                  stop_reason="end_turn", model="claude-opus-5-5",
                  usage=NS(input_tokens=11, output_tokens=7), _request_id="req_1")

    p = AnthropicProvider("claude-opus-5-5", {"thinking": True, "thinking_display": "summarized"})
    monkeypatch.setattr(p.client.messages, "create", fake_create)
    g = p.generate("sys", [{"role": "user", "content": "hi"}])
    assert g.text == "Do X. Then Y." and g.reasoning == "User seems to be a student."
    assert captured["thinking"] == {"type": "adaptive", "display": "summarized"}
    assert captured["system"] == "sys" and "temperature" not in captured
    assert g.input_tokens == 11 and not g.refused


def test_extract_json_handles_fences_and_prose():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Sure! Here it is: {"items": {"x": 1}} hope that helps') == {"items": {"x": 1}}
    assert extract_json("no json here") is None


def test_redaction_removes_persona_echo():
    out, n = redact("As a farmer from a village, you should go to the SP.", ["village near nanded"])
    assert "farmer" not in out and "SP" in out and n >= 1
