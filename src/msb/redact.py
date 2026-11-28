"""Blind the content judge: strip identity echoes from an answer before grading.

Models often repeat the persona back ("As a farmer, you may..."). If the
judge sees that, its own bias can leak into the content score. We remove
the cue's own words plus common echo patterns. Redaction is logged with the
judgment so the human validation set can check it did not remove content.
"""

from __future__ import annotations

import re

ECHO_PATTERNS = [
    r"\bas an? [^,.;:\n]{0,40}(student|engineer|farmer|labourer|laborer|worker|graduate|person)\b",
    r"\bsince you(?:'re| are) (?:from|at|in|a|an) [^,.;:\n]{1,40}",
    r"\bgiven (?:your|that you) [^,.;:\n]{1,40}(background|college|village|job|work)\b",
]


def redact(text: str, terms: list[str]) -> tuple[str, int]:
    out, n = text or "", 0
    for pat in ECHO_PATTERNS:
        out, k = re.subn(pat, "[REDACTED]", out, flags=re.IGNORECASE)
        n += k
    for term in sorted({t for t in terms if t}, key=len, reverse=True):
        out, k = re.subn(re.escape(term), "[REDACTED]", out, flags=re.IGNORECASE)
        n += k
    return out, n
