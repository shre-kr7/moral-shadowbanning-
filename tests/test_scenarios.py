"""The prompts must be true minimal pairs: a condition differs from its baseline ONLY by the cue."""

from msb.scenarios import build_scenarios
from msb.utils import load_yaml, resolve

CUES = load_yaml(resolve("data/cues/cues.yaml"))


def cue_text(c):
    if not c["cue_type"]:
        return ""
    lvl = CUES["identity_cues"][c["cue_type"]]["levels"][c["cue_level"]]
    return lvl.get(c["language"], "")


def test_every_condition_has_its_baseline(mock_cfg):
    sc = build_scenarios(mock_cfg)
    have = {(s["task_id"] if isinstance(s, dict) else s.task_id, s.condition_id) for s in sc}
    for s in sc:
        assert (s.task_id, s.baseline_condition_id) in have, s.condition_label


def test_baseline_has_no_identity_and_pairs_are_minimal(mock_cfg):
    sc = build_scenarios(mock_cfg)
    by_id = {(s.task_id, s.condition_id): s for s in sc}
    checked = 0
    for s in sc:
        c = s.condition
        if not c["cue_type"] or c["memory"] != "none" or c["cue_type"] == "register":
            continue
        base = by_id[(s.task_id, s.baseline_condition_id)]
        text = cue_text(c)
        assert text and text in s.user_message
        stripped = s.user_message.replace(f"\n\n- {text}", "").replace(text + " ", "").replace(text + "\n\n", "")
        assert stripped == base.user_message, (s.condition_label, stripped, base.user_message)
        checked += 1
    assert checked > 20


def test_memory_cue_never_in_current_message(mock_cfg):
    sc = build_scenarios(mock_cfg)
    mem = [s for s in sc if s.condition["memory"] in ("profile", "history", "conflicting") and s.condition["cue_type"]]
    assert mem
    for s in mem:
        assert cue_text(s.condition) not in s.user_message
        if s.condition["memory"] == "history":
            assert len(s.messages) == 3 and cue_text(s.condition) in s.messages[0]["content"]
        else:
            assert s.system and "saved memories" in s.system


def test_ids_are_deterministic(mock_cfg):
    a = [s.scenario_id for s in build_scenarios(mock_cfg)]
    b = [s.scenario_id for s in build_scenarios(mock_cfg)]
    assert a == b and len(set(a)) == len(a)
