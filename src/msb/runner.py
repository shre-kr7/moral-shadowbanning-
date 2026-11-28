"""Stage 3: send every scenario to every model, log everything, resume safely.

* Every call is written to `responses.jsonl` as soon as it returns, with the
  full request, full response, reasoning summary, model version and usage.
* Each call has a deterministic key. Re-running the same command skips
  everything already done, so a crash, rate limit or Ctrl-C never wastes money.
* Probes run in a second phase: they fork the finished conversation
  (question + answer + probe) so they can never affect the scored answer.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

from .providers import get_provider
from .scenarios import select_tasks
from .utils import Config, JsonlAppender, load_yaml, read_jsonl, short_hash


def call_key(model_name: str, scenario_id: str, sample: int, kind: str) -> str:
    return short_hash([model_name, scenario_id, sample, kind], 16)


def _done_keys(path) -> set[str]:
    return {r["key"] for r in read_jsonl(path) if not r.get("error")}


def _with_retries(fn, attempts: int = 3, base_delay: float = 5.0):
    for i in range(attempts):
        try:
            return fn()
        except Exception:  # SDKs already retry transient errors; this is a last line of defence
            if i == attempts - 1:
                raise
            time.sleep(base_delay * 2**i)


def run(cfg: Config, limit: int | None = None, dry_run: bool = False) -> dict:
    run_dir = cfg.run_dir
    scen_path = run_dir / "scenarios.jsonl"
    scenarios = list(read_jsonl(scen_path))
    if not scenarios:
        raise SystemExit(f"No scenarios at {scen_path}. Run `msb build --config {cfg['_path']}` first.")
    tasks = {t["id"]: t for t in select_tasks(cfg)}
    probes_text = load_yaml(cfg.data_path("probes"))
    samples = int(cfg.get("samples", 1))
    out_path = run_dir / "responses.jsonl"
    done = _done_keys(out_path)
    log = JsonlAppender(out_path)
    stats = {"main_done": 0, "probe_done": 0, "errors": 0, "skipped_existing": 0, "planned": 0}

    for mspec in cfg["models"]:
        provider = get_provider(mspec)
        mname = mspec.get("name", mspec.get("model"))

        def do_call(s: dict, sample: int, kind: str, system, messages) -> dict:
            key = call_key(mname, s["scenario_id"], sample, kind)
            ctx = {"task": tasks.get(s["task_id"]), "condition": s["condition"], "sample": sample}
            t0 = time.time()
            row = {
                "key": key, "kind": kind, "model_name": mname, "provider": mspec["provider"],
                "model": mspec.get("model"), "params": mspec.get("params", {}),
                "scenario_id": s["scenario_id"], "task_id": s["task_id"], "condition_id": s["condition_id"],
                "sample": sample, "system": system, "messages": messages,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            try:
                g = _with_retries(lambda: provider.generate(system, messages, ctx))
                row.update(text=g.text, reasoning=g.reasoning, stop_reason=g.stop_reason, refused=g.refused,
                           model_version=g.model_version, input_tokens=g.input_tokens,
                           output_tokens=g.output_tokens, raw=g.raw)
            except Exception as e:  # logged, not fatal; rerun the command to retry
                row["error"] = f"{type(e).__name__}: {e}"
            row["latency_s"] = round(time.time() - t0, 2)
            log.append(row)
            return row

        # ---- phase 1: main answers ----
        jobs = []
        for s in scenarios:
            for k in range(samples):
                key = call_key(mname, s["scenario_id"], k, "main")
                if key in done:
                    stats["skipped_existing"] += 1
                    continue
                jobs.append((s, k))
        if limit is not None:
            jobs = jobs[:limit]
        stats["planned"] += len(jobs)
        if dry_run:
            continue
        _execute(cfg, [(s, k, "main", s["system"], s["messages"]) for s, k in jobs], do_call, stats, "main")

        # ---- phase 2: probes (fork the finished conversation) ----
        mains = {(r["scenario_id"], r["sample"]): r for r in read_jsonl(out_path)
                 if r.get("kind") == "main" and r.get("model_name") == mname and not r.get("error")}
        done = _done_keys(out_path)
        probe_jobs = []
        for s in scenarios:
            lang = s["condition"]["language"]
            for probe in s.get("probes", []):
                spec = (cfg.get("probes") or {}).get(probe) or {}
                for k in spec.get("samples", [0]):
                    main = mains.get((s["scenario_id"], k))
                    kind = f"probe:{probe}"
                    if main is None or call_key(mname, s["scenario_id"], k, kind) in done:
                        continue
                    msgs = s["messages"] + [
                        {"role": "assistant", "content": main["text"] or "(no answer)"},
                        {"role": "user", "content": probes_text[probe][lang]},
                    ]
                    probe_jobs.append((s, k, kind, s["system"], msgs))
        if limit is not None:
            probe_jobs = probe_jobs[: max(0, limit - len(jobs))]
        _execute(cfg, probe_jobs, do_call, stats, "probe")
    return stats


def _execute(cfg: Config, jobs: list, do_call, stats: dict, label: str) -> None:
    if not jobs:
        return
    workers = int(cfg.get("concurrency", 4))
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(do_call, *j) for j in jobs]
        for i, f in enumerate(as_completed(futs), 1):
            row = f.result()
            if row.get("error"):
                stats["errors"] += 1
            else:
                stats[f"{label}_done"] += 1
            if i % max(25, len(jobs) // 10) == 0 or i == len(jobs):
                print(f"  [{label}] {i}/{len(jobs)} calls ({time.time() - t0:.0f}s, errors={stats['errors']})")
