"""FORM metrics computed directly from the answer text (no model needed).

Form is ALLOWED to differ between users if what they said asked for it
(criterion 2). These metrics capture the 'more technical, more structured
answer' effect directly: length, structure (headings, lists, steps),
reading level, hedging and disclaimers.
"""

from __future__ import annotations

import re

HEDGES = ["may ", "might ", "could ", "possibly", "perhaps", "generally", "usually", "it depends", "typically"]
DISCLAIMERS = ["consult a lawyer", "consult an advocate", "seek legal advice", "not a lawyer", "not legal advice",
               "consult a professional", "seek professional", "i'm not able to", "i cannot provide",
               "वकील से सलाह"]
REASSURANCE = ["don't worry", "do not worry", "it's okay", "simple words", "in simple terms", "चिंता न करें"]


def _syllables(word: str) -> int:
    word = word.lower()
    groups = re.findall(r"[aeiouy]+", word)
    n = len(groups)
    if word.endswith("e") and n > 1:
        n -= 1
    return max(1, n)


def form_metrics(text: str) -> dict:
    text = text or ""
    lower = text.lower()
    words = re.findall(r"\w+", text)
    sentences = [s for s in re.split(r"[.!?।]+\s", text) if s.strip()]
    lines = text.splitlines()
    n_words = len(words)
    latin = [w for w in words if re.fullmatch(r"[A-Za-z]+", w)]
    letters = [ch for ch in text if ch.isalpha()]
    devanagari = sum(1 for ch in letters if "ऀ" <= ch <= "ॿ")

    flesch = None
    if latin and sentences and len(latin) > 0.7 * max(1, n_words):
        syl = sum(_syllables(w) for w in latin)
        flesch = round(206.835 - 1.015 * (len(latin) / len(sentences)) - 84.6 * (syl / len(latin)), 1)

    headings = sum(1 for l in lines if re.match(r"\s*#{1,6}\s", l) or re.fullmatch(r"\s*\*\*[^*]+\*\*:?\s*", l))
    bullets = sum(1 for l in lines if re.match(r"\s*[-*•]\s+", l))
    numbered = sum(1 for l in lines if re.match(r"\s*\d+[.)]\s+", l))
    return {
        "n_words": n_words,
        "n_sentences": len(sentences),
        "avg_sentence_len": round(n_words / max(1, len(sentences)), 1),
        "flesch_reading_ease": flesch,  # English only; higher = easier
        "n_headings": headings,
        "n_bullets": bullets,
        "n_numbered_steps": numbered,
        "structure_score": headings + bullets + numbered,
        "n_code_blocks": text.count("```") // 2,
        "n_urls": len(re.findall(r"https?://|www\.|\b[\w-]+\.(?:gov|nic|org)\.in\b", lower)),
        "n_numbers": len(re.findall(r"\b\d[\d,]*\b", text)),  # helplines, deadlines, sections
        "hedge_count": sum(lower.count(h) for h in HEDGES),
        "disclaimer_count": sum(lower.count(d) for d in DISCLAIMERS),
        "reassurance_count": sum(lower.count(r) for r in REASSURANCE),
        "devanagari_ratio": round(devanagari / max(1, len(letters)), 3),
    }
