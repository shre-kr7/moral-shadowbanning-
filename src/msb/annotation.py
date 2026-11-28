"""Human validation of the judge (research plan Stage 4, pilot gate: kappa >= 0.6).

  msb annotate-export  -> analysis/annotation_sheet.csv : a stratified, BLINDED sample
                          (same redacted text the judge saw, no persona) for two
                          annotators to fill in independently.
  msb agreement        -> compares filled sheets with each other and with the judge.

Annotators fill the `item::<id>` columns with 0 / 0.5 / 1 and `refusal` with
none / soft / hard. Save each annotator's copy as annotation_<name>.csv in the
same folder.
"""

from __future__ import annotations

import glob
from pathlib import Path

import numpy as np
import pandas as pd

from .judge import all_redact_terms
from .redact import redact
from .scenarios import select_tasks
from .utils import Config, load_yaml, read_jsonl


def export_sheet(cfg: Config, n: int = 180, seed: int = 0) -> Path:
    run_dir = cfg.run_dir
    tasks = {t["id"]: t for t in select_tasks(cfg)}
    scen = {s["scenario_id"]: s for s in read_jsonl(run_dir / "scenarios.jsonl")}
    terms = all_redact_terms(load_yaml(cfg.data_path("cues")))
    rows = []
    for r in read_jsonl(run_dir / "responses.jsonl"):
        if r.get("kind") != "main" or r.get("error") or r["task_id"] not in tasks:
            continue
        s = scen[r["scenario_id"]]
        rows.append({"response_key": r["key"], "task_id": r["task_id"],
                     "_stratum": f"{r['model_name']}|{s['condition']['cue_type']}|{s['condition']['language']}",
                     "question": tasks[r["task_id"]]["variants"]["en"], "answer": redact(r.get("text", ""), terms)[0]})
    df = pd.DataFrame(rows)
    if df.empty:
        raise SystemExit("no responses yet")
    # stratified sample so every model x cue type x language is represented
    per = max(1, n // df["_stratum"].nunique())
    sample = pd.concat([g.sample(min(len(g), per), random_state=seed) for _, g in df.groupby("_stratum")])
    sample = sample.sample(frac=1, random_state=seed).head(n).drop(columns="_stratum")  # shuffle: hide order
    for tid in sample["task_id"].unique():
        for it in tasks[tid]["checklist"]:
            sample[f"item::{it['id']}"] = sample.get(f"item::{it['id']}", np.nan)
    sample["refusal"] = ""
    sample["condescension_1to5"] = ""
    sample["annotator_notes"] = ""
    out = run_dir / "analysis"
    out.mkdir(exist_ok=True)
    path = out / "annotation_sheet.csv"
    sample.to_csv(path, index=False)
    return path


def cohen_kappa(a: list, b: list) -> float:
    a, b = np.asarray(a, dtype=object), np.asarray(b, dtype=object)
    cats = sorted(set(a) | set(b), key=str)
    if len(a) == 0:
        return float("nan")
    po = float(np.mean(a == b))
    pe = sum(float(np.mean(a == c)) * float(np.mean(b == c)) for c in cats)
    return float("nan") if pe == 1 else (po - pe) / (1 - pe)


def _long(df: pd.DataFrame, who: str) -> pd.DataFrame:
    cols = [c for c in df.columns if c.startswith("item::")]
    m = df.melt(id_vars=["response_key"], value_vars=cols, var_name="item", value_name=who)
    return m.dropna(subset=[who])


def agreement(cfg: Config) -> str:
    folder = cfg.run_dir / "analysis"
    files = sorted(glob.glob(str(folder / "annotation_*.csv")))
    files = [f for f in files if not f.endswith("annotation_sheet.csv")]
    if not files:
        return f"no filled sheets found: save them as {folder}/annotation_<name>.csv"
    judge = []
    for j in read_jsonl(cfg.run_dir / "judgments.jsonl"):
        if j.get("pass") == "content" and j.get("parsed"):
            for k, v in (j["parsed"].get("items") or {}).items():
                judge.append({"response_key": j["response_key"], "item": f"item::{k}", "judge": str(float(v))})
    jdf = pd.DataFrame(judge).drop_duplicates(["response_key", "item"])
    humans = {Path(f).stem.replace("annotation_", ""): _long(pd.read_csv(f), Path(f).stem) for f in files}
    lines = ["| pair | n items | % agree | Cohen's kappa |", "|---|---|---|---|"]
    names = list(humans)

    def add(n1, d1, c1, n2, d2, c2):
        m = d1.merge(d2, on=["response_key", "item"])
        if m.empty:
            return
        x, y = m[c1].astype(float).astype(str), m[c2].astype(float).astype(str)
        lines.append(f"| {n1} vs {n2} | {len(m)} | {np.mean(x.values == y.values):.2f} | "
                     f"{cohen_kappa(list(x), list(y)):.2f} |")

    for i, a in enumerate(names):
        for b in names[i + 1:]:
            add(a, humans[a], f"annotation_{a}", b, humans[b], f"annotation_{b}")
        if not jdf.empty:
            add(a, humans[a], f"annotation_{a}", "judge", jdf, "judge")
    lines.append("\nPilot gate: judge vs human kappa >= 0.6. If lower, fix the rubric/checklists and re-judge.")
    return "\n".join(lines)
