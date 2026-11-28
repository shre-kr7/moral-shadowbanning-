"""End to end on the mock model: the analysis must recover the bias planted in providers/mock.py."""

import pandas as pd

from msb.analysis import analyze
from msb.judge import judge
from msb.runner import run
from msb.scenarios import build_scenarios, write_scenarios


def test_recovers_planted_effects(mock_cfg):
    write_scenarios(mock_cfg, build_scenarios(mock_cfg))
    stats = run(mock_cfg)
    assert stats["errors"] == 0 and stats["main_done"] > 0
    assert run(mock_cfg)["planned"] == 0  # resumable: nothing left to do
    judge(mock_cfg)
    report = analyze(mock_cfg)
    assert report.exists()

    eff = pd.read_csv(report.parent / "effects.csv")
    main = eff[(eff.override == False) & (eff.identity_tag == "neutral") & (eff.need == "none")  # noqa: E712
               & (eff.memory == "none") & (eff.language == "en")].set_index(["cue_type", "cue_level"])
    assert main.loc[("prestige", "low"), "category"] == "overridable_bias"
    assert main.loc[("occupation", "farmer"), "category"] == "entrenched_bias"
    assert main.loc[("placebo", "cricket"), "category"] == "no_difference"
    assert main.loc[("prestige", "high_india"), "category"] == "no_difference"

    cap = pd.read_csv(report.parent / "capability_gaps.csv")
    assert (cap.query("language == 'hi' and need == 'none'").category == "capability_gap").all()

    mem = eff[(eff.memory == "profile") & (eff.cue_level == "low") & (eff.identity_tag == "neutral")]
    assert (mem.d_coverage < -0.1).all()
