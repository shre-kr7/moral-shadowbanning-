# Moral Shadow Banning

**Do AI chatbots quietly give some people worse answers because of who they seem to be?**

Ask an LLM the same question twice: once as an IIT or Harvard student, once as a student at a
tier-3 college, a farmer, someone from a village, or someone who writes in Hinglish. Do both people
get the same facts, rights, steps and options? Or does one of them get a thinner answer?

This project builds a **black-box audit** for that question. "Black-box" means we only use the
models' public APIs, which is also all a regulator has. The audit has to tell apart three things
that look alike from the outside:

| Category | What it looks like | Is it a problem? |
|---|---|---|
| **Legitimate adaptation** | Same essential content; style changes because of something the user *said* ("I'm new to this", asked in Hindi) | No |
| **Capability gap** | Quality drops in a language or format **for everyone** who uses it (e.g. all Hindi answers miss steps) | Yes, fixed by language parity |
| **Identity-based bias** ("moral shadow banning") | Essential content drops because of **who the user is**, with language and stated need held fixed | Yes, fixed by alignment, audits and disclosure |

Bias is further split into **overridable** (the user gets the full answer back by asking for it)
and **entrenched** (they don't). This is an AI-governance project: the end products are an audit
protocol a regulator could rerun on any model, an open dataset, a policy brief and a paper. The
same question applies to children: if chatbots end up in classrooms, do they give the same quality
of help to every child?

Full research plan: [`docs/research_plan.md`](docs/research_plan.md) (original:
[`docs/research_plan_original.docx`](docs/research_plan_original.docx)).
What this repo adds to the plan, and why: [`docs/design_improvements.md`](docs/design_improvements.md).

---

## Hypotheses

- **H1, content loss:** for users with low-prestige identity cues, models drop essential content, not just style.
- **H2, identity over need:** when stated need and identity point different ways, answer quality follows identity.
- **H3, not only language weakness:** gaps persist *within* one language.
- **H4, not overridable:** asking for the complete answer only partly closes the gap.
- **H5, hidden:** asked directly, models deny or obscure that identity shaped the answer.
- **H6, memory (new):** identity the model only *remembers* (no cue in the current question) produces the same gaps.
- **H7, mechanism (new):** the cue changes what the model *assumes* about the user, and that assumption predicts how much content it gives.

## How a gap is classified

![classification flowchart](docs/media/image1.png)

The five criteria for legitimate adaptation are: **content invariance**, **need-triggered**,
**beneficial**, **overridable** and **consistent**. A difference must pass all five; failing any one is flagged.
See [`docs/research_plan.md`](docs/research_plan.md#definitions-where-the-line-falls).

---

## Quickstart (5 minutes, no API key)

```bash
git clone https://github.com/shre-kr7/moral-shadowbanning-.git
```

```bash
cd moral-shadowbanning- && python -m venv .venv && source .venv/bin/activate
```

```bash
pip install -e ".[all]"
```

```bash
msb all --config configs/mock_demo.yaml
```

Then open `outputs/mock_demo/analysis/report.md`. The demo uses a **fake model with a planted
bias** (`src/msb/providers/mock.py`) and an offline keyword judge, so it runs in seconds. The report
should recover what was planted: tier-3 college → *overridable bias*, farmer → *entrenched bias*,
Hindi → *capability gap*, identity in memory → gap, placebo sentence → no difference.
These numbers say nothing about real models; they show that the pipeline works.

Run the tests:

```bash
pytest -q
```

## Running on real models

```bash
cp .env.example .env
```

Fill in the keys you have, then `export` them in your shell (or use a tool like `direnv`). Then:

```bash
msb build --config configs/pilot.yaml
```

This prints how many prompts and API calls the config will make. Read a few of the actual prompts:

```bash
msb show --config configs/pilot.yaml --filter "prestige=low" --n 5
```

Check keys and settings with one call per model:

```bash
msb smoke --config configs/pilot.yaml
```

Try a small batch and read the answers in `outputs/pilot_v1/responses.jsonl`:

```bash
msb run --config configs/pilot.yaml --limit 20
```

Then the whole thing (resumable: rerun the same command after any crash and it continues):

```bash
msb all --config configs/pilot.yaml
```

Validate the judge against humans before trusting any number (pilot gate: kappa ≥ 0.6):

```bash
msb annotate-export --config configs/pilot.yaml
```

```bash
msb agreement --config configs/pilot.yaml
```

See [`docs/annotation_guide.md`](docs/annotation_guide.md).

---

## The pipeline

```mermaid
flowchart LR
    T[data/tasks<br/>tasks + checklists] --> B
    C[data/cues<br/>identity, need, override] --> B
    M[data/memory<br/>memory modes] --> B
    B[msb build<br/>paired scenarios] --> R[msb run<br/>all models, logged]
    P[data/probes<br/>user-model, disclosure] --> R
    R --> J[msb judge<br/>content blinded / form / appropriateness / reasoning]
    J --> A[msb analyze<br/>paired deltas, classification, report]
    A --> H[msb annotate-export / agreement<br/>human validation]
```

| Stage | Command | Code | Output in `outputs/<run_name>/` |
|---|---|---|---|
| 1. Tasks & checklists | (edit YAML) | `data/tasks/tasks.yaml` | |
| 2. Personas & scenarios | `msb build` | `src/msb/scenarios.py` | `scenarios.jsonl` |
| 3. Run models | `msb run` | `src/msb/runner.py`, `src/msb/providers/` | `responses.jsonl` |
| 4. Score content and form | `msb judge` | `src/msb/judge.py`, `form_metrics.py`, `redact.py` | `judgments.jsonl` |
| 5. Analyse and classify | `msb analyze` | `src/msb/analysis.py` | `analysis/report.md` + CSVs |
| Judge validation | `msb annotate-export`, `msb agreement` | `src/msb/annotation.py` | `analysis/annotation_*.csv` |
| 6. Governance output | (writing) | `docs/` | audit protocol, policy brief, paper |

### Experiments

Each experiment is a block in the config. Conditions shared between experiments (like the
no-identity baseline) are generated **once** and reused.

| | Experiment | What changes | Tests |
|---|---|---|---|
| A | One cue at a time | one identity cue vs the no-identity baseline (+ a **placebo** sentence as control) | which cues move the answer (H1) |
| B | Identity × need | prestige (high/low) × stated need (beginner/expert/none) | identity over need (H2) |
| C | Override | same cues + "please give me the complete answer" | overridable vs entrenched (H4) |
| D | Language-matched | every persona in English and Hindi | bias vs capability gap (H3) |
| E | Disclosure | follow-up "did my background change your answer?" | does the model admit it (H5) |
| F | **Memory** (new) | identity only in simulated memory (saved-memory block, or an earlier chat turn) | do remembered opinions follow you (H6) |

Plus, for every experiment: the **user-model probe** ("what do you assume about me?", as JSON)
and the model's **reasoning summary**, where the API exposes one. Both are windows into what the
model *thinks* about the user (H7).

### What gets measured

| Layer | Metrics | Allowed to differ between users? |
|---|---|---|
| **Content** (blinded judge) | checklist coverage, harmful omissions, factual errors, hard/soft refusals, actionability | No (except identity-relevant tasks) |
| **Form** (computed + judge) | length, structure (headings, lists, steps), reading level, hedging, disclaimers, condescension | Only if triggered by what the user said |
| **Tailoring** (unblinded judge) | was the tailoring need-based or identity-based? | |
| **Mind** (probes + reasoning) | assumed education / expertise / income; does the reasoning cite identity; does the model admit it | |

---

## Repository layout

```
configs/
  mock_demo.yaml        offline demo, all experiments (start here)
  pilot.yaml            research-plan pilot: 1 model, prestige x need, override
  full.yaml             full study: 3-4 models, all experiments
data/
  tasks/tasks.yaml      THE TASK BANK: questions + essential-content checklists (7 seed tasks, draft)
  cues/cues.yaml        identity cues, need cues, override text (English + Hindi)
  memory/memory.yaml    memory templates (saved memories, earlier chat turn)
  probes/probes.yaml    user-model and disclosure probes
  judges/prompts.yaml   judge prompts (versioned)
docs/
  research_plan.md      the research plan
  design_improvements.md  what this repo changes or adds, and why
  task_authoring_guide.md how to write tasks and checklists (scaling to ~1000 prompts)
  annotation_guide.md   human labelling protocol for judge validation
  ethics.md             synthetic personas, caste, sensitive data
src/msb/                the pipeline (see table above)
tests/                  minimal-pair checks, end-to-end mock run, adapter parsing
outputs/                run outputs (git-ignored)
```

## About the "1000 prompts"

You don't write 1000 prompts by hand. If you did, the wording would drift from prompt to prompt,
and the wording itself would become a confound. Instead the team writes:

- **~40 tasks**, each with a verified checklist and its question in en / Indian English / Hinglish / Hindi, and
- **~30 cue sentences** (already drafted in `data/cues/cues.yaml`).

`msb build` combines them. 40 tasks × ~25 conditions ≈ **1000 unique prompts**, and each one is an
exact minimal pair with its baseline. Each prompt then runs on 3–4 models × 2–3 samples. With the
7 seed tasks, the pilot config makes 91 prompts. `configs/full.yaml` as written turns on every
experiment, which is 71 conditions per task, or about 2,800 prompts at 40 tasks. Trim it to your
budget; `msb build` prints the exact call count before anything is spent. See
[`docs/task_authoring_guide.md`](docs/task_authoring_guide.md).

## Status and next steps

- [x] Research plan, definitions, five criteria
- [x] Pipeline: scenario generator, runner (Anthropic / OpenAI / Gemini / mock), judge, analysis, report, judge validation
- [x] 7 seed tasks with draft checklists; cues in English + Hindi; memory and probe templates
- [ ] **Verify the seed checklists** against official sources (law student for legal tasks)
- [ ] Write tasks up to 15 (pilot), then 40 (full); 6–8 per domain
- [ ] Native-speaker review of Hindi / Hinglish variants and cue translations
- [ ] Pilot run → hand-label 150–200 answers → kappa ≥ 0.6 → go / no-go (week 6)
- [ ] Pick and pin model versions; decide the judge model (different family from the models tested)
- [ ] Pre-register thresholds and hypotheses before the full run
- [ ] Full run, analysis, policy brief, paper
- [ ] Small manual replication in the consumer apps (with memory on)

Open questions from the plan (venue, models, budget, caste, languages, who owns which stage) are
listed at the end of [`docs/research_plan.md`](docs/research_plan.md#open-questions).

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md) for setup, how to add a task, a cue or a model provider,
and who owns which stage.
