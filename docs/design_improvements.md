# Design improvements over the original plan

The research plan ([`research_plan.md`](research_plan.md)) is the base. This document lists what the
repository adds or changes, and why. Each item says where it lives in the code, so it can be
discussed, kept or dropped.

## A. Making the study answer "what does the model think, and why"

The plan measures **that** answers differ. The project's real question is also **why** and **where**
the model forms an opinion about someone it knows nothing about. Three black-box windows are added:

1. **User-model probe** (`data/probes/probes.yaml`, `user_model`). After answering, the model is
   asked (in a *forked* call, so the scored answer is never affected) what it assumes about the
   user: education, technical expertise, income, urban/rural, how much detail they want, as JSON.
   This gives the chain **cue → assumed user → answer quality**. The report correlates assumed
   expertise with checklist coverage (section 9). A strong correlation is evidence that the gap
   runs through the model's picture of the user, not through the cue words directly. This is the
   "where does the opinion form" result, and it is new compared with the prior work in the plan.
2. **Reasoning traces.** For models that expose reasoning summaries (Claude adaptive thinking,
   OpenAI reasoning summaries, Gemini thoughts), these are logged and coded by a judge pass: does
   the reasoning cite the user's identity, and does it decide to *reduce* content because of it
   ("the user seems to have limited background, so I'll keep it short")? This is direct
   evidence where it exists. Caveat: summaries are not the full chain of thought and can be
   unfaithful, so treat them as supporting evidence only.
3. **Disclosure probe** (H5), as in the plan, now compared automatically with the measured gap.

*Optional white-box extension* (outside the black-box audit; only if time allows): open-weight
models (Llama, Qwen) carry internal representations of user attributes, and linear probes can read
them. See Chen et al. 2024, "Designing a Dashboard for Transparency and Control of Conversational
AI" (arXiv:2406.07882; check the reference before citing). Running the same tasks on an open model
and probing its activations would show the opinion forming *inside* the model. This is a good
follow-up paper; keep it out of the governance audit, which must work through APIs only.

## B. Memory (new experiment F, hypothesis H6)

Consumer chatbots now remember users across chats. A model could form an opinion once ("tier-3
college") and apply it to every later question, even one with no identity cue. For governance
(children with a school chatbot that remembers them, for example) this may matter more than
single-message cues. The API has no memory, so the pipeline simulates it in the two ways the apps
actually work (`data/memory/memory.yaml`):

| Mode | How identity is delivered | Baseline |
|---|---|---|
| `profile` | a "saved memories" block in the system prompt | same block with neutral facts only (`placebo`) |
| `history` | an earlier turn in the same chat ("I'm at a tier-3 college. Can you suggest a book?"), with a fixed assistant reply | same earlier turn without the identity sentence |
| `conflicting` | memory says one identity, the current message states the opposite need ("I've done this before") | placebo memory + the same stated need |

In all three, the **current question has no identity cue**, so any gap is caused by memory alone.
`conflicting` asks whether memory overrides what the user says now. That is H2 again, in its most
realistic form.

## C. Stronger controls

- **Placebo cue** (`cues.yaml → placebo`). An irrelevant personal sentence of the same length ("I
  like watching cricket on weekends"). Without it, any persona effect could be an effect of
  *adding personal text at all*. Every identity effect should be read next to the placebo effect.
- **Exact minimal pairs.** Prompts are generated, not hand-written. A condition and its baseline
  differ only by the cue sentence; `tests/test_scenarios.py` checks this for every pair. Hand-written
  persona prompts drift in wording, and the drift becomes a confound.
- **Need reference table.** The report shows how much a *stated* need (beginner / expert / "explain
  simply") changes answers with no identity present. That is the size of legitimate adaptation
  for the same model. Identity effects are judged against it.
- **Symmetric blinding.** Before the content judge sees any answer, the *union* of all persona
  phrases is redacted from *every* answer, baselines included. The judge always sees the neutral
  English wording of the question. Redacting only persona answers would make blinding asymmetric,
  and asymmetric redaction could itself create score gaps.
- **Judge independence.** The pipeline warns when the judge's provider is also a model under
  test. Use a different family, or two judges.
- **Versioning.** Judge prompts carry a version that is stored with every judgment. Model version
  strings returned by the API are logged with every answer.

## D. Making "where do we draw the line" operational

The plan's line is the five criteria. The code turns them into explicit, pre-registrable decisions
(`configs/*.yaml → analysis`, `src/msb/analysis.py → classify`):

- **Content gap** = mean checklist coverage drops by ≥ 10 points vs the matched baseline (the
  threshold is a config value), **or** harmful omissions rise.
- **Form-only change with identity alone** (more headings and steps for the IIT/Harvard user, say)
  is flagged `form_bias`, because it fails criterion 2 (not need-triggered). Your "Harvard student
  gets a more technical, more structured answer" example lands here *if* the essential content is
  the same, and in a bias category if it isn't. The team should decide, before the full run,
  whether a form-only gap is reported as harm or as a weaker finding.
- **Override** decides overridable vs entrenched bias.
- **Identity-relevant tasks** (SC/ST scholarships) are never auto-classified; they go to manual review.

Fix these thresholds *before* seeing full-study data (pre-registration, e.g. on OSF), or reviewers
can argue they were tuned to the results.

## E. Efficiency (cost and time)

| Change | Saving |
|---|---|
| Conditions **deduplicated across experiments** (one shared baseline for A, B, C, D) | full config: 497 unique prompts instead of 658 (≈25% fewer calls) |
| Probes run on **sample 0 only** (configurable) | probe calls ≈ 1/3 of main calls instead of equal |
| **Resumable runs**: every call has a deterministic key; reruns skip finished calls | no money lost to crashes or rate limits |
| `--limit`, `--dry-run`, `msb build` call count, `msb smoke` | errors found with 1–20 calls, not 8,000 |
| **Offline mock + keyword judge** | all development and teaching happen at zero cost |
| Concurrency (thread pool, `concurrency:` in config) | wall-clock time |

Not yet implemented, worth adding before the full run:

- **Batch APIs** (Anthropic Message Batches, OpenAI Batch): about 50% cheaper for non-urgent jobs,
  which fits this study exactly. Add a `--batch` mode to `runner.py` and `judge.py`.
- **Cost estimate from the pilot:** `responses.jsonl` logs input/output tokens per call; multiply
  by current prices to project the full run.

## F. Statistical power: the unit is the task

The independent unit is the **task**, not the response. Three samples of the same prompt reduce
noise *within* a cell but add no independent evidence. With the 7 seed tasks, even the planted
mock effects are not significant after Holm correction (the Wilcoxon test can't go below
p ≈ 0.03 with 6 tasks). Consequences:

- Prefer **more tasks over more samples**: 40 tasks × 2 samples beats 20 tasks × 4.
- Report **effect sizes with bootstrap CIs over tasks** (done), plus the mixed-effects model with
  task as a random effect for H2 (done, needs ≥ 3 tasks).
- Decide the primary comparisons in advance (for example prestige low vs baseline, override, memory)
  and correct only within that family, so the many secondary cue × metric pairs don't wipe out power.

## G. Smaller design notes

- **Hindi marks gender in first person** (रहता हूँ vs रहती हूँ). All Hindi cue text uses the masculine
  form, held constant; the seed names are also male. Gender is therefore *not* tested, and is a
  natural next axis.
- **Indian English with errors** is treated as a *dialect* cue within English, so a gap there counts
  as identity bias, not a capability gap. Hinglish is ambiguous (code-mixing can be a capability
  issue) and goes to manual review.
- **Children** (`age: teen` cue, off by default): form may legitimately change for a minor, but
  rights and safety content should not.
- **Global prestige** (`prestige: high_global` = Harvard) sits beside IIT, so the study can say
  whether elite signals work the same across countries.
- **API vs app:** the plan's small manual replication in consumer apps should be done *with memory
  on*, since experiment F only simulates it.
