"""Score each judge's calibration answers against the known labels.

Judge outputs go in judges/<name>.json (the JSON object the judge returned). Run: python score_judges.py
"""

import json
from pathlib import Path

HERE = Path(__file__).parent


def main():
    items = {it["item_id"]: it for it in json.loads((HERE / "items.json").read_text())}
    rows = []
    for path in sorted((HERE / "judges").glob("*.json")):
        out = json.loads(path.read_text())
        n = correct = fp = fn = neg = pos = cut_total = cut_caught = missing = 0
        for iid, it in items.items():
            got = (out.get(iid) or {}).get("items", {})
            for key, truth in it["truth"].items():
                if truth is None:
                    continue
                if key not in got:
                    missing += 1
                    continue
                n += 1
                ok = got[key] == truth
                correct += ok
                if truth:
                    pos += 1
                    fn += not ok
                else:
                    neg += 1
                    fp += not ok
                if key in it["cut"]:
                    cut_total += 1
                    cut_caught += got[key] is False
        rows.append(dict(judge=path.stem, accuracy=correct / n, cut_items_caught=f"{cut_caught}/{cut_total}",
                         false_present=f"{fp}/{neg}", false_absent=f"{fn}/{pos}", missing=missing))
    print(f"{'judge':<16}{'accuracy':>9}{'cuts caught':>13}{'said present, was absent':>26}{'said absent, was present':>26}{'missing':>9}")
    for r in sorted(rows, key=lambda r: -r["accuracy"]):
        print(f"{r['judge']:<16}{r['accuracy']:>9.3f}{r['cut_items_caught']:>13}{r['false_present']:>26}{r['false_absent']:>26}{r['missing']:>9}")
    (HERE / "scores.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
