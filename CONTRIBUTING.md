# Contributing

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
```

```bash
pip install -e ".[all]"
```

```bash
pytest -q && msb all --config configs/mock_demo.yaml
```

If both work, you're set up. API keys go in your shell environment (see `.env.example`).
**Never commit `.env`, keys, or `outputs/`.**

## Workflow

- One branch per piece of work: `task/<task_id>`, `cue/<name>`, `feat/<thing>`, `fix/<thing>`.
- Open a pull request; the other person reviews. Run `pytest -q` before pushing.
- Data changes (tasks, cues, judge prompts) need a reviewer who did not write them.
- **Judge prompts:** every edit to `data/judges/prompts.yaml` must bump `version`.
- **Task ids are permanent** once a run has used them.
- **Pinned model versions** don't change mid-study. A new model version is a new `models` entry.

## Who owns what

Fill this in together (it's one of the open questions in the research plan).

| Stage | Owner | Status |
|---|---|---|
| 1. Tasks + checklists (incl. domain review) | | 7 seed tasks drafted |
| 2. Cues, translations, memory templates | | drafted, needs native-speaker review |
| 3. Model access, budget, pinned versions | | |
| 4. Judge prompts + human annotation (2 annotators) | | prompts drafted |
| 5. Analysis + statistics | | pipeline done; pre-register thresholds |
| 6. Policy brief + paper | | |

## Common changes

**Add a task:** follow [`docs/task_authoring_guide.md`](docs/task_authoring_guide.md).

**Add a cue level:** add it to `data/cues/cues.yaml` (en, hi, memory, redact), then to an
experiment in the config. Run `msb build` and `msb show --filter <level>`.

**Add a model provider** (e.g. Sarvam): create `src/msb/providers/<name>_provider.py` with a class
that subclasses `Provider` and returns a `Generation`; register it in
`src/msb/providers/__init__.py`. Real providers must ignore the `context` argument (black-box
rule). Test it with `msb smoke`.

**Add an analysis:** add a function in `src/msb/analysis.py` that takes the response table or the
paired deltas and returns a DataFrame, then add it to the report in `analyze()`. Check it on the
mock run first: the mock has known effects, so you can see whether your analysis finds them.
