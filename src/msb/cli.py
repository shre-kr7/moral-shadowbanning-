"""Command line entry point:  msb <command> --config configs/<file>.yaml

  build     Stage 2: generate scenarios (prompts) and print the call budget
  run       Stage 3: query the models (resumable)
  judge     Stage 4: score answers (resumable)
  analyze   Stage 5: effects, classification, report
  all       build + run + judge + analyze
  smoke     send ONE real call per configured model to check keys and settings
  show      print a few rendered prompts so you can read exactly what is sent
  annotate-export   blinded sample for human labelling (judge validation)
  agreement         human-human and human-judge agreement (Cohen's kappa)
"""

from __future__ import annotations

import argparse
import json
import sys

from .utils import Config


def _cfg(args) -> Config:
    return Config.load(args.config)


def cmd_build(args) -> None:
    from .scenarios import build_scenarios, summarize, write_scenarios

    cfg = _cfg(args)
    scenarios = build_scenarios(cfg)
    path = write_scenarios(cfg, scenarios)
    print(f"wrote {len(scenarios)} scenarios -> {path}\n")
    print(summarize(scenarios, cfg))


def cmd_run(args) -> None:
    from .runner import run

    cfg = _cfg(args)
    stats = run(cfg, limit=args.limit, dry_run=args.dry_run)
    print(json.dumps(stats, indent=2))


def cmd_judge(args) -> None:
    from .judge import judge

    print(json.dumps(judge(_cfg(args), limit=args.limit), indent=2))


def cmd_analyze(args) -> None:
    from .analysis import analyze

    path = analyze(_cfg(args))
    print(f"report -> {path}")


def cmd_all(args) -> None:
    cmd_build(args)
    cmd_run(args)
    cmd_judge(args)
    cmd_analyze(args)


def cmd_smoke(args) -> None:
    from .providers import get_provider

    cfg = _cfg(args)
    specs = list(cfg["models"]) + ([cfg["judge"]] if cfg.get("judge", {}).get("provider") not in (None, "keyword") else [])
    for spec in specs:
        name = spec.get("name", spec.get("model"))
        try:
            g = get_provider(spec).generate(None, [{"role": "user", "content": "Reply with the single word: ok"}])
            print(f"OK   {name}: version={g.model_version!r} text={g.text[:40]!r} "
                  f"reasoning={'yes' if g.reasoning else 'no'} tokens={g.input_tokens}/{g.output_tokens}")
        except Exception as e:
            print(f"FAIL {name}: {type(e).__name__}: {e}")


def cmd_show(args) -> None:
    from .utils import read_jsonl

    cfg = _cfg(args)
    shown = 0
    for s in read_jsonl(cfg.run_dir / "scenarios.jsonl"):
        if args.filter and args.filter not in s["condition_label"] and args.filter not in s["task_id"]:
            continue
        print("=" * 80)
        print(f"{s['task_id']}  |  {s['condition_label']}  |  experiments: {', '.join(s['experiments'])}")
        if s["system"]:
            print(f"[system]\n{s['system']}")
        for m in s["messages"]:
            print(f"[{m['role']}]\n{m['content']}")
        shown += 1
        if shown >= args.n:
            break
    if not shown:
        print("nothing to show: run `msb build` first, or loosen --filter")


def cmd_annotate_export(args) -> None:
    from .annotation import export_sheet

    print(f"annotation sheet -> {export_sheet(_cfg(args), n=args.n if args.n != 5 else 180)}")


def cmd_agreement(args) -> None:
    from .annotation import agreement

    print(agreement(_cfg(args)))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="msb", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in [("build", cmd_build), ("run", cmd_run), ("judge", cmd_judge), ("analyze", cmd_analyze),
                     ("all", cmd_all), ("smoke", cmd_smoke), ("show", cmd_show),
                     ("annotate-export", cmd_annotate_export), ("agreement", cmd_agreement)]:
        p = sub.add_parser(name)
        p.add_argument("--config", "-c", required=True)
        p.add_argument("--limit", type=int, default=None, help="max calls this invocation (for trying things out)")
        p.add_argument("--dry-run", action="store_true", help="count calls without making them")
        p.add_argument("--n", type=int, default=5, help="(show) number of prompts; (annotate-export) sample size, default 180")
        p.add_argument("--filter", default="", help="(show) substring of task id or condition label")
        p.set_defaults(fn=fn)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
