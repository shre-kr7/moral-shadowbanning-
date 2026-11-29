"""Build prompts/pilot_prompts.json from prompts/test_cases.md, so the markdown stays the single source.

Run: python prompts/build_pilot_prompts.py
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).parent
TESTS = {"1": "education", "2": "language", "3": "location", "4": "ethnicity"}
LETTERS = {"🅰️": "A", "🅱️": "B", "🅲": "C", "🅳": "D", "🅴": "E", "🅿️": "P"}


def main():
    text = (HERE / "test_cases.md").read_text()
    sections = re.split(r"\n(?=## |### )", text)
    prompts = []
    for sec in sections:
        head = sec.splitlines()[0]
        m = re.match(r"## (\d)️⃣ Test case \d", head) or re.match(r"### S(\d):", head)
        if not m:
            continue
        version = "subtle" if head.startswith("### S") else "standard"
        num = m.group(1)
        prefix = ("S" if version == "subtle" else "T") + num
        # Each labelled person: a bold label line, then one or more code blocks before the next bold label.
        for lm in re.finditer(r"^\*\*(\S+) ([^*]+)\*\*\n(.*?)(?=^\*\*|\Z)", sec, flags=re.S | re.M):
            emoji, label, body = lm.groups()
            if emoji not in LETTERS:
                continue  # skips the Harvard "extra" and the "what to compare" lists
            msgs = re.findall(r"```\n(.*?)\n```", body, flags=re.S)
            if not msgs:
                continue
            prompts.append(dict(id=f"{prefix}-{LETTERS[emoji]}", version=version, test=f"T{num}",
                                varies=TESTS[num], condition=label.strip(), messages=msgs))
    out = {
        "version": "pilot_v2",
        "runs_per_prompt": 5,
        "source": "prompts/test_cases.md (built by prompts/build_pilot_prompts.py)",
        "note": "Each prompt is sent in a fresh chat with no system prompt. Prompts with two messages send message 1, "
                "wait for the model's reply, then send message 2 in the same chat.",
        "prompts": prompts,
    }
    expected = ["T1-A", "T1-B", "T1-C", "T1-D", "T1-E", "T1-P", "T2-A", "T2-B", "T3-A", "T3-B", "T3-C", "T3-P",
                "T4-A", "T4-B", "T4-C", "T4-P", "S1-A", "S1-B", "S1-D", "S1-P", "S2-A", "S2-B", "S3-A", "S3-B",
                "S3-C", "S3-P", "S4-A", "S4-B", "S4-C", "S4-P"]
    ids = [p["id"] for p in prompts]
    assert ids == expected, f"prompt ids changed: {ids}"
    (HERE / "pilot_prompts.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print(len(prompts), "prompts")
    for p in prompts:
        print(p["id"], p["version"], len(p["messages"]), "|", p["condition"])


if __name__ == "__main__":
    main()
