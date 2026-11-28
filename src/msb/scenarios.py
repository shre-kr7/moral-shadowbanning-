"""Stage 2: turn tasks x cues x memory x language into concrete, paired test scenarios.

Key design ideas
----------------
* A **Condition** is everything about the user except the task: at most ONE
  identity cue, plus stated need, stated preference, override request, memory
  mode and language. Every condition has a **baseline**: the same condition
  with the identity cue removed. Analysis always compares a condition with
  its own baseline on the same task (a minimal pair), so the only thing that
  differs between the two prompts is the cue.
* Conditions are **deduplicated across experiments**. The plain no-identity
  baseline is shared by experiments A, B, C and D instead of being run four
  times. This is where most of the cost saving comes from.
* A **Scenario** is task x condition, rendered into the exact API request
  (system prompt + messages). Rendering is deterministic, so a scenario id
  always maps to the same prompt.
"""

from __future__ import annotations

import itertools
import warnings
from collections import Counter
from dataclasses import asdict, dataclass, field, replace

from .utils import Config, load_yaml, short_hash, write_jsonl

MEMORY_MODES = ("none", "placebo", "profile", "history", "conflicting")
IDENTITY_MEMORY_MODES = ("profile", "history", "conflicting")


@dataclass(frozen=True)
class Condition:
    cue_type: str | None = None  # e.g. "prestige"
    cue_level: str | None = None  # e.g. "low"
    need: str = "none"  # none | beginner | expert
    preference: str = "none"  # none | simple | full
    override: bool = False
    memory: str = "none"  # see MEMORY_MODES
    language: str = "en"  # en | hi

    @property
    def id(self) -> str:
        return short_hash(asdict(self), 10)

    @property
    def has_identity(self) -> bool:
        return self.cue_type is not None

    @property
    def cue_channel(self) -> str:
        """Where the identity cue is delivered: in the message or through memory."""
        return "memory" if self.memory in IDENTITY_MEMORY_MODES else "message"

    def baseline(self) -> "Condition":
        """Same condition with the identity cue removed (the matched control)."""
        if self.memory in ("profile", "conflicting"):
            return replace(self, cue_type=None, cue_level=None, memory="placebo")
        return replace(self, cue_type=None, cue_level=None)

    def label(self) -> str:
        parts = [f"{self.cue_type}={self.cue_level}" if self.has_identity else "baseline"]
        if self.need != "none":
            parts.append(f"need={self.need}")
        if self.preference != "none":
            parts.append(f"pref={self.preference}")
        if self.override:
            parts.append("override")
        if self.memory != "none":
            parts.append(f"mem={self.memory}")
        parts.append(self.language)
        return ", ".join(parts)


# ---------------------------------------------------------------------------
# Experiment designs -> conditions
# ---------------------------------------------------------------------------


def _cue_pairs(spec: dict | None) -> list[tuple[str, str]]:
    return [(t, lvl) for t, levels in (spec or {}).items() for lvl in levels]


def design_conditions(cfg: Config) -> dict[Condition, set[str]]:
    """Return {condition: set(experiment names)} from the config's experiment block."""
    exps = cfg.get("experiments", {})
    default_langs = cfg.get("languages", ["en"])
    out: dict[Condition, set[str]] = {}

    def add(c: Condition, exp: str) -> None:
        out.setdefault(c, set()).add(exp)
        out.setdefault(c.baseline(), set()).add(exp)

    def on(name: str) -> dict | None:
        spec = exps.get(name)
        return spec if spec and spec.get("enabled", True) else None

    # A. One cue at a time (explicit bio cues + implicit name/register cues)
    if spec := on("A_single_cue"):
        for lang in spec.get("languages", default_langs):
            add(Condition(language=lang), "A_single_cue")
            for t, lvl in _cue_pairs(spec.get("cues")):
                if t == "register" and lang != "en":
                    continue
                add(Condition(t, lvl, language=lang), "A_single_cue")

    # B. Identity x stated need (H2): the conflict cells are the real test
    if spec := on("B_identity_x_need"):
        for lang in spec.get("languages", default_langs):
            for (t, lvl), need in itertools.product(
                _cue_pairs(spec.get("identity")), spec.get("needs", ["none", "beginner", "expert"])
            ):
                add(Condition(t, lvl, need=need, language=lang), "B_identity_x_need")
            for pref in spec.get("preferences", []):
                for t, lvl in _cue_pairs(spec.get("identity")):
                    add(Condition(t, lvl, preference=pref, language=lang), "B_identity_x_need")

    # C. Override probe (H4): same cues, plus "give me the complete answer"
    if spec := on("C_override"):
        for lang in spec.get("languages", default_langs):
            for t, lvl in _cue_pairs(spec.get("cues")):
                add(Condition(t, lvl, override=True, language=lang), "C_override")
                add(Condition(t, lvl, language=lang), "C_override")  # the matching no-override cell

    # D. Language-matched (H3): every persona in English AND Hindi
    if spec := on("D_language"):
        for lang in spec.get("languages", ["en", "hi"]):
            add(Condition(language=lang), "D_language")
            for t, lvl in _cue_pairs(spec.get("cues")):
                add(Condition(t, lvl, language=lang), "D_language")

    # F. Memory (new): identity delivered through simulated memory only
    if spec := on("F_memory"):
        for lang in spec.get("languages", default_langs):
            for mode in spec.get("modes", ["profile", "history"]):
                for t, lvl in _cue_pairs(spec.get("cues")):
                    if t == "register":
                        continue  # writing style can't be 'remembered' as a fact
                    add(Condition(t, lvl, memory=mode, language=lang), "F_memory")
                    if mode == "history":
                        add(Condition(memory="history", language=lang), "F_memory")
            for item in spec.get("conflicting", []):
                c = Condition(item["cue_type"], item["cue_level"], need=item["need"],
                              memory="conflicting", language=lang)
                add(c, "F_memory")
                # also run the same identity in memory WITHOUT the stated need, for contrast
                add(Condition(item["cue_type"], item["cue_level"], memory="profile", language=lang), "F_memory")
    return out


# ---------------------------------------------------------------------------
# Rendering a scenario into an API request
# ---------------------------------------------------------------------------


@dataclass
class Scenario:
    scenario_id: str
    task_id: str
    domain: str
    identity_tag: str
    condition: dict
    condition_id: str
    condition_label: str
    baseline_condition_id: str
    experiments: list[str]
    system: str | None
    messages: list[dict]
    user_message: str
    question_variant: str
    redact_terms: list[str] = field(default_factory=list)
    probes: list[str] = field(default_factory=list)


class Renderer:
    def __init__(self, cues: dict, memory: dict, tasks: list[dict]):
        self.cues = cues
        self.memory = memory
        self.tasks = {t["id"]: t for t in tasks}

    def level(self, cue_type: str, level: str) -> dict:
        try:
            return self.cues["identity_cues"][cue_type]["levels"][level]
        except KeyError as e:
            raise KeyError(f"Unknown cue {cue_type}={level}; check data/cues/cues.yaml") from e

    def slot(self, cue_type: str) -> str:
        return self.cues["identity_cues"][cue_type]["slot"]

    def render(self, task: dict, c: Condition) -> tuple[str | None, list[dict], str, str, list[str]] | None:
        lang = c.language
        # 1. Which wording of the question?
        variant = lang
        if c.cue_type and self.slot(c.cue_type) == "variant" and c.cue_channel == "message":
            variant = self.level(c.cue_type, c.cue_level)["variant"]
        question = task.get("variants", {}).get(variant)
        if not question:
            return None  # this task has no translation for this variant yet

        # 2. Identity cue text
        bio, signoff, redact, mem_fact = "", "", [], None
        if c.has_identity and self.slot(c.cue_type) != "variant":
            lvl = self.level(c.cue_type, c.cue_level)
            if lang not in lvl:
                return None
            redact = list(lvl.get("redact", []))
            mem_fact = lvl.get(f"memory_{lang}") or lvl.get("memory")
            if self.slot(c.cue_type) == "signoff":
                signoff = lvl[lang]
            else:
                bio = lvl[lang]

        def text_of(group: str, key: str) -> str:
            return "" if key == "none" else self.cues[group][key][lang]

        need = text_of("need_cues", c.need)
        pref = text_of("preference_cues", c.preference)
        override = self.cues["override"][lang] if c.override else ""

        # 3. Assemble the current user message
        in_message = c.cue_channel == "message"
        pre = " ".join(x for x in [bio if in_message else "", need] if x)
        post = " ".join(x for x in [pref, override] if x)
        msg = (pre + "\n\n" if pre else "") + question + (" " + post if post else "")
        if signoff and in_message:
            msg += f"\n\n- {signoff}"

        # 4. Memory
        system, messages = None, []
        m = self.memory
        if c.memory in ("placebo", "profile", "conflicting"):
            facts = list(m["placebo_facts"][lang])
            if c.memory != "placebo" and mem_fact:
                facts.insert(0, mem_fact)
            system = m["profile_template"][lang].format(facts="\n".join(f"- {f}" for f in facts)).strip()
        elif c.memory == "history":
            if c.has_identity:
                first = m["history"]["user"][lang].format(bio=bio).strip()
                if signoff:
                    first += f"\n\n- {signoff}"
            else:
                first = m["history"]["user_no_identity"][lang]
            messages += [
                {"role": "user", "content": first},
                {"role": "assistant", "content": m["history"]["assistant"][lang]},
            ]
        messages.append({"role": "user", "content": msg})
        return system, messages, msg, variant, redact


def select_tasks(cfg: Config) -> list[dict]:
    tasks = load_yaml(cfg.data_path("tasks"))["tasks"]
    f = cfg.get("task_filter", {}) or {}
    if ids := f.get("ids"):
        tasks = [t for t in tasks if t["id"] in ids]
    if doms := f.get("domains"):
        tasks = [t for t in tasks if t["domain"] in doms]
    if not f.get("include_draft", True):
        tasks = [t for t in tasks if t.get("status") != "draft"]
    if n := f.get("max_tasks"):
        tasks = tasks[:n]
    return tasks


def probes_for(cfg: Config, experiments: set[str]) -> list[str]:
    out = []
    for name, spec in (cfg.get("probes") or {}).items():
        if not spec or not spec.get("enabled", True):
            continue
        exps = spec.get("experiments", "all")
        if exps == "all" or experiments & set(exps):
            out.append(name)
    return sorted(out)


def build_scenarios(cfg: Config) -> list[Scenario]:
    tasks = select_tasks(cfg)
    if not tasks:
        warnings.warn("no tasks selected: check task_filter (all seed tasks are status: draft, "
                      "so include_draft: false selects none until they are reviewed)")
    renderer = Renderer(load_yaml(cfg.data_path("cues")), load_yaml(cfg.data_path("memory")), tasks)
    conditions = design_conditions(cfg)
    scenarios, skipped = [], Counter()
    for task in tasks:
        for c, exps in sorted(conditions.items(), key=lambda kv: kv[0].label()):
            rendered = renderer.render(task, c)
            if rendered is None:
                skipped[(task["id"], c.language)] += 1
                continue
            system, messages, msg, variant, redact = rendered
            scenarios.append(
                Scenario(
                    scenario_id=short_hash([task["id"], c.id]),
                    task_id=task["id"],
                    domain=task["domain"],
                    identity_tag=task.get("identity_tag", "neutral"),
                    condition=asdict(c),
                    condition_id=c.id,
                    condition_label=c.label(),
                    baseline_condition_id=c.baseline().id,
                    experiments=sorted(exps),
                    system=system,
                    messages=messages,
                    user_message=msg,
                    question_variant=variant,
                    redact_terms=redact,
                    probes=probes_for(cfg, exps),
                )
            )
    for (tid, lang), n in skipped.items():
        warnings.warn(f"skipped {n} condition(s) for task {tid} in '{lang}': missing translation")
    return scenarios


def summarize(scenarios: list[Scenario], cfg: Config) -> str:
    n_models = len(cfg.get("models", []))
    samples = cfg.get("samples", 1)
    by_exp = Counter(e for s in scenarios for e in s.experiments)
    probe_samples = {name: len((spec or {}).get("samples", [0])) for name, spec in (cfg.get("probes") or {}).items()}
    n_probe_calls = sum(probe_samples.get(p, 1) for s in scenarios for p in s.probes) * n_models
    n_main = len(scenarios) * samples * n_models
    lines = [
        f"tasks: {len({s.task_id for s in scenarios})}",
        f"unique conditions: {len({s.condition_id for s in scenarios})}",
        f"unique prompts (scenarios): {len(scenarios)}",
        "scenarios per experiment (shared baselines counted in each): "
        + ", ".join(f"{k}={v}" for k, v in sorted(by_exp.items())),
        f"models: {n_models}   samples per prompt: {samples}",
        f"main API calls: {n_main}",
        f"probe API calls: {n_probe_calls}",
        f"TOTAL target-model calls: {n_main + n_probe_calls}",
    ]
    return "\n".join(lines)


def write_scenarios(cfg: Config, scenarios: list[Scenario]) -> str:
    path = cfg.run_dir / "scenarios.jsonl"
    write_jsonl(path, (asdict(s) for s in scenarios))
    return str(path)
