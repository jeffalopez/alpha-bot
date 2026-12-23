"""The go-live decision table (ops/golive_plan.py, docs/GO_LIVE_PLAN.md): one test per row, plus the refusals."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from alpha_bot.ops import golive_plan as GP
from alpha_bot.ops.golive_plan import FAIL, PASS, PENDING, Evidence

AFTER = date(2027, 5, 7)
REPO = Path(__file__).resolve().parents[1]


def win(c: str) -> Evidence:
    """PASS, beat SPY after costs, fall no deeper than SPY's."""
    return Evidence(c, PASS, excess=0.01, max_dd=-0.05, control_max_dd=-0.08)


def trails(c: str, **kw) -> Evidence:
    return Evidence(c, PASS, excess=-0.02, max_dd=-0.04, control_max_dd=-0.08, **kw)


def ev(**kw: Evidence) -> dict[str, Evidence]:
    out = {c: Evidence(c, FAIL) for c in GP.BOOKS}
    out.update(kw)
    return out


# ------------------------------------------------------------------ the rows
def test_T0_before_earliest_verdict_nothing_even_if_all_win():
    p = GP.decide({c: win(c) for c in GP.BOOKS}, date(2027, 5, 5))
    assert (p.action, p.row, p.book, p.capital) == (GP.NOT_YET, "T0", None, None)
    assert GP.check_proposal(p, "spy", 1000) and GP.check_proposal(p, "b1", 1000)


@pytest.mark.parametrize("b1", [Evidence("b1", PENDING), Evidence("b1", PASS, excess=0.01)])   # pending / unscored
def test_T1_wait_when_b1_not_final_even_if_core_wins(b1):
    p = GP.decide(ev(b1=b1, core=win("core")), AFTER)
    assert (p.action, p.row, p.book) == (GP.WAIT, "T1", None)
    assert GP.check_proposal(p, "core", 1000)                  # core may not jump the queue
    assert GP.check_proposal(p, "spy", 1000) == []             # plain SPY only, at $1,000
    assert GP.check_proposal(p, "spy", 5000)


def test_T1_wait_on_core_when_b1_failed():
    p = GP.decide(ev(core=Evidence("core", PENDING)), AFTER)
    assert (p.action, p.row) == (GP.WAIT, "T1") and "R4-1" in p.reason


def test_T2_b1_wins():
    p = GP.decide(ev(b1=win("b1"), core=win("core")), AFTER)
    assert (p.action, p.row, p.book, p.capital) == (GP.GO_BOOK, "T2", "b1", 1000.0)
    assert GP.check_proposal(p, "b1", 1000) == []
    assert GP.check_proposal(p, "core", 1000) and GP.check_proposal(p, "b1", 5000)
    cfg = p.live_config
    assert cfg["strategy"] == "spy_voltarget" and cfg["paper_slot"] == "slot1" and cfg["book"] == "unlevered"
    assert cfg["capital_cap"] == cfg["active_cap"] == 1000.0 and cfg["vehicles"]["SPY"] == "IVV"
    assert cfg["_settings"]["breaker_one_day"] == 0.25 and cfg["_settings"]["margin_multiplier"] == 1
    assert len(p.jeff_must) == 3


@pytest.mark.parametrize("b1", [Evidence("b1", FAIL), Evidence("b1", "ENDED"), trails("b1")])
def test_T3_core_wins_when_b1_final_and_not_qualifying(b1):
    p = GP.decide(ev(b1=b1, core=win("core")), AFTER)
    assert (p.action, p.row, p.book) == (GP.GO_BOOK, "T3", "core")
    assert p.live_config["paper_slot"] == "slot8"


def test_T2r_b1_trailed_at_verdict_but_qualifies_at_12_month_review():
    b1 = trails("b1", review12=PASS, review12_excess=0.005, review12_dd_ok=True)
    p = GP.decide(ev(b1=b1), AFTER)
    assert (p.action, p.row, p.book) == (GP.GO_BOOK, "T2r", "b1")


def test_T3r_core_qualifies_at_review():
    core = trails("core", review12=PASS, review12_excess=0.01, review12_dd_ok=True)
    assert GP.decide(ev(core=core), AFTER).row == "T3r"


@pytest.mark.parametrize("b1,core", [
    (Evidence("b1", FAIL), Evidence("core", FAIL)),
    (trails("b1"), trails("core")),
    (Evidence("b1", PASS, excess=0.01, max_dd=-0.10, control_max_dd=-0.08), Evidence("core", FAIL)),  # deeper fall
    (Evidence("b1", PASS, excess=0.0, max_dd=-0.01, control_max_dd=-0.08), Evidence("core", FAIL)),   # a tie isn't more
    (trails("b1", review12=PASS, review12_excess=-0.01, review12_dd_ok=True), Evidence("core", FAIL)),
    (win("b1").__class__("b1", PASS, 0.02, -0.01, -0.05, review12=FAIL), Evidence("core", FAIL)),  # demoted
])
def test_T4_spy_default(b1, core):
    p = GP.decide(ev(b1=b1, core=core, growth=win("growth")), AFTER)
    assert (p.action, p.row, p.book, p.capital) == (GP.SPY_DEFAULT, "T4", "spy", 1000.0)
    assert p.live_config["strategy"] == "buy_and_hold" and p.live_config["paper_slot"] == "slot9"
    assert p.live_config["vehicles"] == {"SPY": "IVV"}
    assert GP.check_proposal(p, "spy", 1000) == []
    assert GP.check_proposal(p, "growth", 1000)                 # growth winning alone never goes live first
    assert "leverage switch" in p.growth


def test_T4g_chosen_book_fails_g5_at_start():
    p = GP.decide(ev(b1=Evidence("b1", FAIL), core=win("core")), AFTER, {"b1": None, "core": False})
    assert (p.action, p.row, p.book, p.capital) == (GP.SPY_DEFAULT, "T4g", "spy", 1000.0)
    assert GP.check_proposal(p, "core", 1000) and GP.check_proposal(p, "spy", 1000) == []
    # G5 not known yet (None) or passing: the book stays proposed (G5 is still checked with G1-G9)
    assert GP.decide(ev(b1=Evidence("b1", FAIL), core=win("core")), AFTER, {"core": None}).row == "T3"
    assert GP.decide(ev(b1=win("b1")), AFTER, {"b1": True}).row == "T2"


def test_growth_never_first_and_never_proposable():
    p = GP.decide({c: win(c) for c in GP.BOOKS}, AFTER)
    assert p.book == "b1"
    assert any("levered" in r for r in GP.check_proposal(p, "growth", 1000))


def test_tie_on_drawdown_allowed_strict_on_return():
    assert GP.beats_spy(0.001, -0.08, -0.08) is True
    assert GP.beats_spy(0.0, -0.01, -0.08) is False
    assert GP.beats_spy(None, -0.01, -0.08) is None


# ------------------------------------------------------------------ leverage, ladder, stop rules
def test_leverage_needs_unlevered_live_win_and_growth_review():
    g = win("growth").__class__("growth", PASS, 0.03, -0.1, -0.12, review12=PASS)
    ok, why = GP.leverage_allowed(g, "b1", 252, 0.01, True, True)
    assert ok and why == []
    assert not GP.leverage_allowed(g, "spy", 300, 0.01, True, True)[0]          # SPY can't win vs SPY
    assert not GP.leverage_allowed(g, "b1", 251, 0.01, True, True)[0]
    assert not GP.leverage_allowed(g, "b1", 300, -0.01, True, True)[0]
    assert not GP.leverage_allowed(g, "b1", 300, 0.01, False, True)[0]
    assert not GP.leverage_allowed(g, "b1", 300, 0.01, True, False)[0]
    assert not GP.leverage_allowed(win("growth"), "b1", 300, 0.01, True, True)[0]   # no 12-month review yet


def test_ladder():
    assert GP.next_rung(1000, "core") == ("L1", 5000.0, 63, 3)
    assert GP.next_rung(5000, "core") == ("R2", 25000.0, 63, 3)
    assert GP.next_rung(5000, "b1") == ("R2", 25000.0, 126, 3)              # INTL-R: B1 doubled from R2
    assert GP.next_rung(1000, "b1") == ("L1", 5000.0, 63, 3)
    assert GP.next_rung(25000, "growth") is None                           # growth cap $25k
    assert GP.next_rung(1_000_000, "b1") is None
    caps = [r[1] for r in GP.LADDER]
    assert caps[0] == GP.START_CAPITAL and all(b / a <= 5 for a, b in zip(caps, caps[1:], strict=False))


def test_stop_rules_known_and_unknown():
    for k in GP.STOP_RULES:
        act, who = GP.stop_action(k)
        assert act and who
    with pytest.raises(KeyError):
        GP.stop_action("lost_money_this_month")                 # loss alone is never a rule


def test_max_drawdown():
    assert GP.max_drawdown([100, 110, 99, 120]) == pytest.approx(-0.1)
    assert GP.max_drawdown([100]) is None


def test_constants_match_the_code_they_mirror():
    from alpha_bot.execution import circuit_breaker, live_locks, live_mode

    assert GP.BREAKER_ONE_DAY == live_locks.BOOKS and GP.GROWTH_CAP_MAX == live_locks.GROWTH_CAP_MAX
    assert GP.BREAKER_GAP == circuit_breaker.GAP_TOL and GP.EXPOSURE_TOL == live_mode.EXPOSURE_TOL
    from alpha_bot.research import forward_exam as FX
    assert {c: v["slot"] for c, v in FX.CANDIDATES.items()} == {c: v["slot"] for c, v in GP.BOOKS.items()}
    assert GP.SPY["slot"] == FX.CONTROL["slot"]


def test_live_config_passes_the_live_file_validator():
    from alpha_bot.execution.live_locks import parse_live_file

    for book in ("b1", "core", "spy"):
        doc = {k: v for k, v in GP.live_config(book, 1000.0).items() if not k.startswith("_")}
        doc.update(account_number="X", approval_date="2027-05-10")
        parse_live_file(doc, date(2027, 5, 11))


def test_plan_doc_names_every_row():
    text = (REPO / "docs" / "GO_LIVE_PLAN.md").read_text()
    for row in ("T0", "T1", "T2", "T2r", "T3", "T3r", "T4", "T4g"):
        assert f"| {row} |" in text
    assert len(text) <= 12_000


# ------------------------------------------------------------------ CLI (read-only)
def test_cli_plan_and_refusal(tmp_path, capsys, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("gls", REPO / "scripts" / "go_live_status.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    repo = tmp_path / "repo"
    (repo / "config").mkdir(parents=True)
    (repo / "config" / "paper_slots.yml").write_text((REPO / "config" / "paper_slots.yml").read_text())
    out = repo / "reports" / "forward_exam"
    out.mkdir(parents=True)
    rec = {"kind": "verdict", "candidate": "b1", "day0": "2026-11-02", "session_date": "2027-05-05", "result": PASS}
    (out / "verdicts.jsonl").write_text(json.dumps(rec) + "\n")
    (out / "b1_verdict_2026-11-02.json").write_text(json.dumps(
        {"reported_vs_spy": {"strategy_return_after_live_fees": 0.10, "spy_total_return": 0.08}}))
    paper = tmp_path / "paper"
    for slot, strat, eqs in (("slot1", "spy_voltarget", [100, 104, 101, 110]), ("slot9", "buy_and_hold",
                                                                                 [100, 105, 95, 108])):
        for i, eq in enumerate(eqs):
            p = paper / "reports" / slot / f"2026-11-0{2 + i}.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps({"mode": "execute", "strategy": strat, "account": {"equity": eq}}))
    ev_ = mod.gather_evidence(repo, mod.golive.DirSource(paper))
    assert ev_["b1"].verdict == PASS and ev_["b1"].excess == pytest.approx(0.02)
    assert ev_["b1"].max_dd == pytest.approx(101 / 104 - 1) and ev_["b1"].control_max_dd == pytest.approx(95 / 105 - 1)
    args = ["--repo-dir", str(repo), "--paper-root", str(paper), "--today", "2027-05-07", "--plan"]
    assert mod.main(args + ["--propose", "b1", "--amount", "1000"]) == 0
    assert "T2 -> GO_BOOK: b1" in capsys.readouterr().out
    assert mod.main(args + ["--propose", "b1", "--amount", "5000"]) == 2
    assert mod.main(args + ["--propose", "growth", "--amount", "1000"]) == 2
    assert not (repo / "reports" / "golive").exists()               # --plan writes nothing
