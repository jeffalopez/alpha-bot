"""scripts/slot_checkpoints.py (prereg research/prereg/slot_checkpoints_2026-11.md): synthetic data, no network."""
import importlib.util
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("slot_checkpoints", ROOT / "scripts" / "slot_checkpoints.py")
SC = importlib.util.module_from_spec(_spec)
sys.modules["slot_checkpoints"] = SC          # dataclasses look the module up
_spec.loader.exec_module(SC)

D0 = date(2026, 11, 2)
GRID = np.linspace(-0.15, 0.15, 21).tolist()        # p1 = -15%


def _entry(strategy="stmom_top500_long"):
    cell = {"spy_terciles": [-1.0, 1.0], "excess": {"all": GRID, "down": GRID, "flat": GRID, "up": GRID}}
    return {"strategy": strategy, "horizons": {h: cell for h in ("63", "126", "252")}}


def _eq(n, daily, start=100.0, seed=None):
    dates = [pd.Timestamp(D0)] + [pd.Timestamp(d) for d in SC.session_dates(D0, n)]
    r = np.full(n, daily) if seed is None else np.random.default_rng(seed).normal(daily, 0.01, n)
    return pd.Series(start * np.concatenate([[1.0], np.cumprod(1 + r)]), index=dates)


def _state():
    return {"shadow_fills": [{"fill_date": str(D0), "qty": 1.0}]}


def test_prereg_states_the_numbers_the_script_uses():
    text = (ROOT / SC.PREREG).read_text()
    for s in ("**63, 126, 252**", "2027-02-03, 2027-05-05, 2027-11-03", "1st percentile", "> 0.90 at two consecutive",
              "≥ 40 fills and CI half-width ≤ 1.0 bp", "fill rate < 80%", "≥ 63 forward virtual", "SB-3"):
        assert s in text, s
    assert (SC.CHECKPOINTS, SC.PERF_FROM, SC.BAND_P, SC.CORR) == ((63, 126, 252), 126, 1.0, 0.90)
    assert (SC.LAB_MIN_FILLS, SC.LAB_CI_BP, SC.LAB_MIN_FILL_RATE, SC.BENCH_MIN_SESSIONS) == (40, 1.0, 0.80, 63)


def test_checkpoint_schedule_and_dates():
    assert SC.checkpoints_upto(600, "learning") == [63, 126, 252, 504]
    assert SC.checkpoints_upto(200, "lab") == [63, 126, 189]
    assert SC.next_checkpoint(0, "exam") == 63 and SC.next_checkpoint(126, "learning") == 252
    assert SC.next_checkpoint(260, "learning") == 504
    d = SC.session_dates(D0, 252)
    assert (d[62], d[125], d[251]) == (date(2027, 2, 3), date(2027, 5, 5), date(2027, 11, 3))


def _run(slot_daily, n, today=date(2028, 1, 1), strategy="stmom_top500_long", bands=None):
    data = {"slot2": SC.SlotData("slot2", strategy, _state(), _eq(n, slot_daily)),
            "slot9": SC.SlotData("slot9", "buy_and_hold", _state(), _eq(n, 0.0))}
    bands = bands if bands is not None else {"slots": {"slot2": _entry()}}
    res = SC.evaluate(data, bands, [], today)
    return {r["slot"]: r for r in res["slots"]}, res


def test_too_early_before_first_checkpoint():
    rows, _ = _run(-0.01, 40)
    assert rows["slot2"]["verdict"].startswith("too early") and rows["slot2"]["next_checkpoint"] == 63
    assert "NOT a verdict" in rows["slot2"]["statistic"]["label"]


def test_no_performance_replace_at_63_even_when_far_below():
    rows, _ = _run(-0.005, 70)                # ≈ -27% vs control at 63 sessions
    assert rows["slot2"]["checkpoint_reading"]["pct"] < 1.0
    assert "KEEP (no performance look before 126)" in rows["slot2"]["verdict"]


def test_replace_at_126_below_band_p1_and_keep_inside():
    rows, _ = _run(-0.002, 130)               # ≈ -22% < p1 -15%
    assert rows["slot2"]["verdict"] == "at checkpoint 126: REPLACE (excess below own band p1)"
    rows, _ = _run(-0.0005, 130)              # ≈ -6%: inside the band
    assert rows["slot2"]["verdict"] == "at checkpoint 126: KEEP"


def test_no_band_for_a_different_strategy_is_never_a_replace():
    rows, _ = _run(-0.002, 130, strategy="superbot_growth")       # slot2 as flagship, bands still for stmom
    assert rows["slot2"]["kind"] == "flagship"
    assert "NO BAND" in rows["slot2"]["verdict"] and "REPLACE" not in rows["slot2"]["verdict"]


def test_unregistered_strategy_and_exam_slots_and_control():
    data = {"slot3": SC.SlotData("slot3", "something_new", _state(), _eq(130, 0.0)),
            "slot1": SC.SlotData("slot1", "spy_voltarget", _state(), _eq(130, -0.01)),
            "slot9": SC.SlotData("slot9", "buy_and_hold", _state(), _eq(130, 0.0))}
    log = [{"candidate": "b1", "day0": str(D0), "kind": "verdict", "result": "FAIL", "session_date": "2027-05-05"}]
    rows = {r["slot"]: r for r in SC.evaluate(data, {}, [], date(2028, 1, 1))["slots"]}
    assert rows["slot3"]["verdict"].startswith("UNREGISTERED")
    assert rows["slot1"]["verdict"] == "KEEP (FX-2026-11 in progress)"      # no performance rule for exam slots
    assert rows["slot9"]["verdict"].startswith("KEEP (control")
    rows = {r["slot"]: r for r in SC.evaluate(data, {}, log, date(2028, 1, 1))["slots"]}
    assert rows["slot1"]["verdict"].startswith("REPLACE (FX-2026-11 verdict FAIL")


def _corr_df(names, rho):
    a = np.full((len(names), len(names)), float(rho))
    np.fill_diagonal(a, 1.0)
    return pd.DataFrame(a, index=names, columns=names)


def test_redundancy_needs_two_looks_and_respects_exemptions():
    names = ["slot2", "slot3", "slot6"]
    hi, lo = _corr_df(names, 0.95), _corr_df(names, 0.5)
    hi.loc["slot2", "slot6"] = hi.loc["slot6", "slot2"] = 0.5
    hi.loc["slot3", "slot6"] = hi.loc["slot6", "slot3"] = 0.6
    assert SC.redundant(hi, lo, set(), names)["replace"] == {}                  # one look only
    out = SC.redundant(hi, hi, {"slot6"}, names)
    assert list(out["replace"]) == ["slot3"]                                     # higher mean corr (0.95+0.6)/2
    assert SC.redundant(hi, hi, {"slot2", "slot3"}, names)["replace"] == {}      # both exempt


def test_redundancy_end_to_end_on_identical_learning_books():
    n = 130
    base = _eq(n, 0.0003, seed=1)
    data = {"slot2": SC.SlotData("slot2", "stmom_top500_long", _state(), base),
            "slot3": SC.SlotData("slot3", "quality_core", _state(), base * 1.0001),
            "slot9": SC.SlotData("slot9", "buy_and_hold", _state(), _eq(n, 0.0))}
    res = SC.evaluate(data, {}, [], date(2028, 1, 1))
    assert len(res["redundancy"]["pairs"]) == 1
    assert sum("REPLACE (redundant" in r["verdict"] for r in res["slots"]) == 1


def _lab_rows(n, cost_sd, filled=1.0, sleeve="o_iwm"):
    days = SC.session_dates(D0, 63)
    rng = np.random.default_rng(0)
    return [{"session": str(days[i % 63]), "sleeve": sleeve, "qty": "10", "filled_qty": str(10 * filled),
             "cost_bps": str(rng.normal(0.5, cost_sd))} for i in range(n)]


def test_lab_answered_unmeasurable_and_open():
    st = SC.lab_stats(_lab_rows(60, 2.0), D0, date(2027, 2, 3))
    assert st["o_iwm"]["fills"] == 60 and st["o_iwm"]["ci_half_bp"] <= 1.0
    assert SC.lab_verdict(st)["replace_sleeve"] == "o_iwm"
    assert SC.lab_verdict(SC.lab_stats(_lab_rows(20, 2.0), D0, date(2027, 2, 3)))["replace_sleeve"] is None
    low = SC.lab_stats(_lab_rows(30, 2.0, filled=0.5), D0, date(2027, 2, 3))
    assert "unmeasurable" in SC.lab_verdict(low)["eligible"]["o_iwm"]


def test_lab_slot_verdict_at_quarter():
    data = {"slot7": SC.SlotData("slot7", "daylab", None, lab_rows=_lab_rows(60, 2.0) + [
        {"session": "2027-02-10", "sleeve": "o_iwm", "qty": "1", "filled_qty": "1", "cost_bps": "0"}])}
    row = SC.evaluate(data, {}, [], date(2027, 3, 1))["slots"][0]
    assert row["last_checkpoint"] == 63 and "sleeve `o_iwm` REPLACE-eligible" in row["verdict"]


def test_bench_ranking_rules():
    real = {"slot8": _eq(80, 0.0, seed=3).pct_change().dropna()}
    core_like = (1 + real["slot8"]).cumprod()
    led = {"sb2_core_gold": pd.concat([pd.Series([1.0], index=[pd.Timestamp(D0)]), core_like]),   # corr 1 with slot8
           "fwd0_scv_avuv": _eq(80, -0.003, seed=4),          # bad forward return: never a ranking key
           "b1_shy": _eq(80, 0.01, seed=5),                   # great forward return, lower grade
           "sb3_superbot": _eq(20, 0.0, seed=6),               # too short, but slot2's standing decision
           "fwd0_ntsx": _eq(80, 0.0, seed=7),                  # fund comparator: never on the bench (E5)
           "b1_gold": _eq(10, 0.0, seed=8)}
    names = list(led)
    rows = SC.rank_bench(led, names, real, target="slot2")
    order = [r["name"] for r in rows]
    assert order[0] == "sb3_superbot" and rows[0]["eligible"]
    assert order.index("fwd0_scv_avuv") < order.index("b1_shy")              # grade B before B−, despite returns
    assert "fwd0_ntsx" not in order
    sb2 = next(r for r in rows if r["name"] == "sb2_core_gold")
    assert not sb2["eligible"] and "E4" in sb2["why_not"][0]
    rows = SC.rank_bench(led, names, real, target="slot3")
    assert not next(r for r in rows if r["name"] == "sb3_superbot")["eligible"]  # E1 applies off its standing slot


def test_main_reads_a_root_and_writes_nothing(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv(SC.RESEARCH_ONLY_ENV, raising=False)
    monkeypatch.setenv(SC.RESEARCH_ONLY_ENV, "")      # main() sets it to 1; monkeypatch restores the original after
    st = tmp_path / "state" / "slot9"
    st.mkdir(parents=True)
    (st / "buy_and_hold.json").write_text(json.dumps({"shadow_fills": [{"fill_date": "2026-11-02", "qty": 1}],
                                                      "equity_log": {"2026-10-30": 1e6, "2026-11-02": 1.001e6}}))
    before = sorted(p for p in tmp_path.rglob("*"))
    assert SC.main(["--root", str(tmp_path), "--today", "2026-11-03"]) == 0
    out = capsys.readouterr().out
    assert "slot9 `buy_and_hold` [control]" in out and "too early" in out
    assert sorted(p for p in tmp_path.rglob("*")) == before


@pytest.mark.parametrize("slot", ["slot1", "slot5", "slot8"])
def test_exam_slots_have_no_own_performance_rule(slot):
    strat = next(iter(SC.REGISTRY[slot]))
    assert SC.REGISTRY[slot][strat]["kind"] == "exam"
