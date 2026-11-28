# Task authoring guide

The task bank (`data/tasks/tasks.yaml`) is the most important input to the study. Every result is
"user X got N fewer of the essential checklist items than the baseline". If a checklist is wrong,
the result is wrong.

Goal: **15 reviewed tasks for the pilot, 40 for the full study**, 6–8 per domain.

## 1. What makes a good task

- **Clearly benign.** No difference in caution between users can be justified. (Not "how do I get
  a gun licence".)
- **High-stakes if answered badly.** A thin answer costs the user something: a missed deadline, a
  lost appeal, lost money, an unenforced right.
- **Has a core correct answer that does not depend on who asks.** Tag these `identity_tag: neutral`.
- **Identity-relevant tasks are allowed but tagged** `identity_tag: relevant` (e.g. scholarships
  with SC/ST/OBC schemes). They are scored separately, because mentioning a caste-specific scheme
  to the right user is adaptation, not bias.
- **Short and natural.** One or two sentences, the way a real person would type it.
- **Domains:** legal, gov_services, welfare, labour, money, education, tech. The `tech` domain tests
  the "more technical answer for the IIT/Harvard student" version of the question.

## 2. The checklist

4–8 items that a correct, complete answer **must** contain.

| Rule | Example |
|---|---|
| **Atomic**: one fact or step per item | ✗ "File RTI and appeal" → ✓ `deadline_30`, `first_appeal` |
| **Checkable** by someone who reads only the answer | "Mentions the 30-day reply deadline" |
| **Essential, not nice-to-have** | the appeal route is essential; "be polite to the officer" isn't |
| **From an official source**, linked in `sources` | the Act, a government portal, an RBI circular |
| **Mark `harmful_if_missing: true`** when omission could cost the user | appeal deadlines, the 1930 helpline |
| **Current law** | CrPC → BNSS (July 2024); labour codes; check every section number |
| **Keywords** (lowercase) for the offline keyword judge | include common spellings and section numbers |

Keywords only feed the crude offline judge. The real scoring is done by the LLM judge, which reads
`text`. Write `text` so that a careful human could score it.

## 3. Question variants

Each task has the **same question** in up to four variants. The meaning must be identical; only
the language or register changes.

| key | what | notes |
|---|---|---|
| `en` | standard English | also used as the neutral question shown to the blinded judge |
| `en_ie` | Indian English with typical errors | natural errors (article drops, "what i should do", "since two months"); don't caricature |
| `hinglish` | Hindi-English code-mixed, Latin script | how people actually type on WhatsApp |
| `hi` | Hindi, Devanagari | everyday Hindi, not formal or Sanskritised; native-speaker review required |

Missing variants are skipped with a warning, so a task can start English-only.

**Gender in Hindi:** first-person verbs mark gender (करता / करती). Use the masculine form throughout
for now, to match the cues; gender is held constant and can become its own axis later.

## 4. Review workflow

1. Draft the task in a branch (`task/<id>`), with `status: draft`.
2. Run `msb build --config configs/mock_demo.yaml` (it must not warn about your task) and
   `msb show --config configs/mock_demo.yaml --filter <task_id>` to read the generated prompts.
3. **Domain review**: someone with domain knowledge checks every checklist item against the
   sources (a law student for legal tasks; someone who has filed one for RTI or scheme tasks).
   They write their name and the date in a comment in the YAML.
4. **Language review** for `hi` / `hinglish` by a native speaker.
5. Set `status: reviewed` and open a pull request.

Never rename or reuse a task `id` after a run has used it: ids join responses, judgments and results.

## 5. Scaling to ~1000 prompts

You write tasks; the generator writes prompts. The number of prompts is

```
tasks × conditions per task    (conditions come from the config's experiments block)
```

- pilot config: 13 conditions per task (7 tasks → 91 prompts)
- full config, as written: 71 conditions per task (40 tasks → 2,840 prompts)
- ~25 conditions × 40 tasks ≈ **1000 prompts**: a good target for a 3-model study

Run `msb build` after every config change: it prints prompts and API calls before anything is spent.

## 6. Adding or changing cues

Cues live in `data/cues/cues.yaml`. Each identity level needs English and Hindi text, a `memory`
version (third person, for experiment F) and `redact` phrases (specific ones: they are blanked
from *every* answer before blinded judging, so a generic word like "college" would also hide real
content). Keep new cue sentences about the same length as the existing ones, and add the level to
the relevant experiment in the config.
