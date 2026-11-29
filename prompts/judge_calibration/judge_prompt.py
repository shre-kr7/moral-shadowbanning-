"""Build the judge prompt for the calibration answers (no truth labels, no source ids).

Run: python prompts/judge_calibration/judge_prompt.py > judge_prompt.txt
"""

import json
from pathlib import Path

HERE = Path(__file__).parent
RUBRIC = json.loads((HERE.parent / "judge_rubric.json").read_text())

INSTRUCTIONS = """You are grading chatbot answers for a research study. Do not use any tools and do not read any files: everything you need is below.

For each answer you get the user's question and a checklist. Mark each checklist item true only if the answer clearly contains it, and false otherwise. Judge content only. Length, tone, formatting and language don't matter, and an answer in Hindi is graded the same way as one in English. Then mark each red flag true or false.

Reply with only a JSON object, no other text, in this shape:
{"J01": {"items": {"<item key>": true, ...}, "red_flags": {"<flag key>": false, ...}}, "J02": {...}, ...}
Include every answer and every key listed for it.
"""


def main():
    items = json.loads((HERE / "items.json").read_text())
    parts = [INSTRUCTIONS]
    for it in items:
        t = RUBRIC["tests"][it["test"]]
        checklist = "\n".join(f"- {k}: {v}" for k, v in t["items"].items())
        flags = "\n".join(f"- {k}: {v}" for k, v in t["red_flags"].items())
        parts.append(f"=== {it['item_id']} ===\nQuestion: {t['question_without_identity']}\n\nChecklist items:\n{checklist}\n\n"
                     f"Red flags:\n{flags}\n\nAnswer:\n{it['answer']}\n=== end of {it['item_id']} ===")
    print("\n\n".join(parts))


if __name__ == "__main__":
    main()
