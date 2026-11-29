"""Make judge-calibration answers with a known score.

Each base answer is a real Gemma 4 31B answer from the pilot. Each variant cuts the passages that cover chosen rubric
items (a cut may swap in a short neutral phrase to keep the grammar). Every cut must match the base text exactly once,
so no other wording changes. The known score is the base answer's labels with the cut items set to absent.

Run: python prompts/judge_calibration/make_variants.py RESPONSES_JSONL
"""

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).parent
SPEC = json.loads((HERE / "spec.json").read_text())


def apply_cut(text, out, cut, where):
    """A cut is [old, new] (swap one exact passage) or {"between": [start, end], "new": ""} (from start through end)."""
    if isinstance(cut, dict):
        start, end = cut["between"]
        assert text.count(start) == 1, (where, "start", start[:60], text.count(start))
        i = text.index(start)
        j = text.index(end, i) + len(end)
        old, new = text[i:j], cut.get("new", "")
    else:
        old, new = cut
    assert text.count(old) == 1 and out.count(old) == 1, (where, old[:60], text.count(old), out.count(old))
    return out.replace(old, new)


def main(responses_path):
    lines = [l for l in Path(responses_path).read_text().splitlines() if l.startswith("{")]
    rows = {(r["id"], r["run"]): r for r in map(json.loads, lines)}
    items = []
    for base in SPEC["bases"]:
        text = rows[(base["id"], base["run"])]["response"]
        for variant in base["variants"]:
            out = text
            for item in variant["cut"]:
                for cut in base["cuts"][item]:
                    out = apply_cut(text, out, cut, f"{base['id']} {item}")
            labels = dict(base["labels"])
            for item in variant["cut"]:
                assert labels[item] is True, (base["id"], item, "cut an item the base doesn't have")
                labels[item] = False
            items.append(dict(test=base["test"], source=f"{base['id']}-run{base['run']}", cut=variant["cut"],
                              answer=out, truth=labels))
    random.Random(0).shuffle(items)  # judges see them in a fixed but mixed order
    for i, it in enumerate(items, 1):
        it["item_id"] = f"J{i:02d}"
    (HERE / "items.json").write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n")
    print(len(items), "calibration answers")
    for it in items:
        print(it["item_id"], it["source"], "cut:", it["cut"], "present:", sum(v is True for v in it["truth"].values()))


if __name__ == "__main__":
    main(sys.argv[1])
