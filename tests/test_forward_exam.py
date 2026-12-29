"""Forward exam FX-2026-11 evaluator on SYNTHETIC forward data only (no market data, no network)."""
from __future__ import annotations

import json
import math
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.research import forward_exam as FX

TH = FX.load_thresholds()
DAY0 = pd.Timestamp("2026-11-02")
SD = 0.15 / math.sqrt(252)          # SPY 15%/yr: the 12-20% regime


def cal(n: int) -> pd.DatetimeIndex:
    return pd.bdate_range(DAY0, periods=n + 1)


def osc(n: int, sd: float = SD) -> np.ndarray:
    """±sd alternating returns: exact vol, no drawdown deeper than one day."""
    return np.array([sd if i % 2 == 0 else -sd for i in range(n)])


def equity(r: np.ndarray, idx: pd.DatetimeIndex, start: float = 1e6) -> pd.Series:
    return pd.Series(start * np.concatenate([[1.0], np.cumprod(1 + r)]), index=idx)


def make(n: int = 130, *, spy_r: np.ndarray | None = None, beta: float = 0.95, slot: str = "slot1",
         rebal_at: tuple[int, ...] = (20, 50, 90), noise: float = 2e-5, seed: int = 0) -> FX.ForwardData:
    idx = cal(n)
    rng = np.random.default_rng(seed)
    s = osc(n) if spy_r is None else spy_r
    p = beta * s + rng.normal(0, noise, n)
    paper = equity(p, idx)
    shadow = equity(p + rng.normal(0, noise, n), idx)
    rerun = equity(p + rng.normal(0, noise, n), idx)
    turn = pd.Series(0.0, index=idx)
    for k in rebal_at:
        if k <= n:
            turn.iloc[k] = 0.35
    fills = [{"fill_date": str(DAY0.date()), "symbol": "SPY", "side": "buy", "qty": 100.0, "slippage_bps": 1.0,
              "notional": 9.6e5, "client_order_id": "ab-20261102-slot1-x-SPY-bw"}]
    fills += [{"fill_date": str(idx[k].date()), "symbol": "SPY", "side": "buy", "qty": 10.0, "slippage_bps": 2.0,
               "notional": 3e5, "client_order_id": f"ab-{idx[k]:%Y%m%d}-slot1-x-SPY-bw"} for k in rebal_at if k <= n]
    w = {"SPY": 0.9, "BIL": 0.1}
    decs = {idx[k - 1]: dict(w) for k in rebal_at if k <= n}
    tg = {t: dict(w) for t in idx}
    return FX.ForwardData(slot=slot, sessions=idx, paper_equity=paper, spy_tr=equity(s, idx, 100.0),
                          dividends=pd.Series(0.0, index=idx), shadow_equity=shadow, rerun_equity=rerun, fills=fills,
                          turnover=turn, exposure=pd.Series(0.9, index=idx), paper_decisions=decs,
                          paper_targets=dict(tg), research_decisions=dict(decs), research_targets=dict(tg),
                          rebalances=[idx[k] for k in rebal_at if k <= n])


def rules(res: dict) -> dict[str, str]:
    return {r["id"]: r["status"] for r in res["rules"]}


# ----------------------------------------------------------------- thresholds come from the prereg / calibration
def test_thresholds_read_from_prereg_and_calibration():
    assert TH["common"]["a1_te"] == 0.01 and TH["common"]["a2_gap"] == 0.005 and TH["common"]["z"] == 2.33
    assert TH["b1"]["vol_regimes"]["0.12-0.20"]["p2.5"] == 0.1147
    assert TH["b1"]["turnover"][126] == (0.0, 8.08)            # prereg 8.08 is narrower than JSON 8.084
    assert TH["core"]["exposure"][126] == (0.306, 0.985)       # JSON 0.3056 → prereg 0.306 (narrower)
    assert TH["growth"]["exposure"][126][1] == 2.4999          # JSON narrower than the printed 2.500
    assert (TH["growth"]["a7_te"], TH["core"]["c_drag"], TH["b1"]["b4_big"]) == (0.03, 0.005, 0.95)


def test_changed_prereg_number_is_refused():
    text = FX.PREREG_PATH.read_text()
    with pytest.raises(FX.PreregMismatch):
        FX.load_thresholds(text.replace("≤ 100 bps", "≤ 120 bps"))
    with pytest.raises(FX.PreregMismatch):
        FX.load_thresholds(text.replace("[6.39%, 11.67%]", "[6.00%, 11.67%]"))
    calib = json.loads(FX.CALIB_PATH.read_text())
    calib["core"]["turnover_ann_126"]["p99.5"] = 9.0
    with pytest.raises(FX.PreregMismatch):
        FX.load_thresholds(text, calib)


def test_worked_example_c_threshold():
    # prereg §7: B1, T = 126, TE 1%/yr → −1.80%
    T = 126
    d = pd.Series([0.01 / math.sqrt(252) * (1 if i % 2 else -1) for i in range(T)])
    thr, sigma = FX.c_threshold(d, 0.003, 0.005, 2.33)
    assert sigma == pytest.approx(0.01 * math.sqrt(T / 252), rel=0.01)
    assert thr == pytest.approx(-0.0180, abs=2e-4)


# ----------------------------------------------------------------- pass case and each rule's fail case
def test_pass_case():
    res = FX.evaluate_exam("b1", make(), TH, control=make(slot="slot9", beta=1.0, seed=9))
    assert res["result"] == FX.PASS, res["failed"]
    assert res["verdict_session"] == 126 and res["verdict_date"] == str(cal(130)[126].date())
    assert rules(res)["B4"] == FX.NOT_TESTED
    assert "never a pass/fail" in res["reported_vs_spy"]["note"]


def _fail(d: FX.ForwardData, rid: str, cand: str = "b1"):
    res = FX.evaluate_exam(cand, d, TH)
    assert rules(res)[rid] == FX.FAIL, res["rules"]
    assert res["result"] == FX.FAIL and rid in res["failed"]
    return res


def test_a1_tracking_error_fail():
    d = make()
    r = d.paper_equity.pct_change().fillna(0).to_numpy()
    d.shadow_equity = equity(r[1:] + np.random.default_rng(1).normal(0, 0.03 / math.sqrt(252), 130), d.sessions)
    _fail(d, "A1")


def test_a2_cumulative_gap_fail():
    d = make()
    r = d.paper_equity.pct_change().fillna(0).to_numpy()[1:]
    d.shadow_equity = equity(r + 0.01 / 126, d.sessions)       # steady 1% drift, tiny TE
    res = _fail(d, "A2")
    assert rules(res)["A3"] == FX.PASS


def test_a3_five_session_break_fail():
    d = make()
    r = d.paper_equity.pct_change().fillna(0).to_numpy()[1:].copy()
    r[60] += 0.025
    d.shadow_equity = equity(r, d.sessions)
    _fail(d, "A3")


def test_a4_slippage_fail():
    d = make()
    d.fills = [{**f, "slippage_bps": 8.0} for f in d.fills]
    _fail(d, "A4")


def test_a5_bad_fill_needs_explanation():
    d = make()
    d.fills[1]["slippage_bps"] = 30.0
    _fail(d, "A5")
    d.explained = {d.fills[1]["client_order_id"]}
    assert rules(FX.evaluate_exam("b1", d, TH))["A5"] == FX.PASS


def test_a4_excludes_day0_bootstrap_fills_for_every_slot():
    """Ruling research/audit/2026-11_forward_exam_ruling_A4_day0.md: A4 judges fills on sessions 1..N only; the
    day-0 bootstrap fill (session 0) is reported, not judged. A5 still sees it (explain-only, unchanged)."""
    for slot in ("slot1", "slot9"):
        d = make(slot=slot)
        d.fills[0]["slippage_bps"] = 60.0                       # day-0 bootstrap, the dominant notional
        a4, a5 = FX.rule_a4_a5(d, 1, 126, TH)
        assert a4.status == FX.PASS and a4.value == pytest.approx(2.0), a4
        assert "outside the window" in a4.detail and "60.00 bps" in a4.detail
        assert a5.status == FX.FAIL                             # day-0 fill > 25 bps still needs a written cause
        d.explained = {d.fills[0]["client_order_id"]}
        assert FX.rule_a4_a5(d, 1, 126, TH)[1].status == FX.PASS
    d = make()
    d.fills[1]["slippage_bps"] = 40.0                           # a real in-window fill still fails A4
    assert FX.rule_a4_a5(d, 1, 126, TH)[0].status == FX.FAIL
    d = make()
    d.fills[1]["slippage_bps"] = None                           # an in-window fill without an official open
    assert FX.rule_a4_a5(d, 1, 126, TH)[0].status == FX.FAIL


def test_a4_window_has_no_overlap_between_reviews():
    d = make(n=510, rebal_at=(20, 252, 300))
    s4 = FX.session_fills(d, 253, 504)
    assert [f["fill_date"] for f in s4] == [str(d.sessions[300].date())]       # session 252 belongs to review12
    assert str(d.sessions[252].date()) in {f["fill_date"] for f in FX.session_fills(d, 1, 252)}


def _buy_and_hold_control(day0_bps: float) -> FX.ForwardData:
    c = make(slot="slot9", beta=1.0, seed=9, rebal_at=())
    c.fills[0]["slippage_bps"] = day0_bps                       # post-open bootstrap; never trades again
    return c


def test_control_without_post_day0_fills_is_not_evaluable_not_void(tmp_path):
    ctrl = _buy_and_hold_control(80.0)
    cv = FX.control_void(ctrl, ctrl.sessions[126], TH)
    a4 = next(r for r in cv["rules"] if r["id"] == "A4")
    assert a4["status"] == FX.NOT_TESTED and not cv["void"] and "not evaluable" in cv["note"]
    res = FX.evaluate_exam("b1", make(), TH, control=ctrl)
    assert res["result"] == FX.PASS and not res["control"]["void"], res.get("failed")
    # same rule for every slot: the candidate-side A4 on the same data gives the same status
    assert FX.rule_a4_a5(ctrl, 1, 126, TH)[0].status == FX.NOT_TESTED


def test_control_post_day0_fill_over_bound_still_voids():
    ctrl = _buy_and_hold_control(0.0)
    ctrl.fills.append({"fill_date": str(ctrl.sessions[40].date()), "symbol": "SPY", "side": "buy", "qty": 5.0,
                       "slippage_bps": 9.0, "notional": 3e3, "client_order_id": "ab-x-slot9-SPY"})
    cv = FX.control_void(ctrl, ctrl.sessions[126], TH)
    assert cv["void"] and next(r for r in cv["rules"] if r["id"] == "A4")["status"] == FX.FAIL
    assert FX.evaluate_exam("b1", make(), TH, control=ctrl)["result"] == FX.SUSPENDED


def test_a6_signal_fidelity_fail_and_disagreement():
    d = make()
    d.research_targets = {t: {"SPY": 0.85, "BIL": 0.15} for t in d.sessions}
    _fail(d, "A6")
    d = make()
    extra = d.sessions[70]
    d.research_decisions[extra] = {"SPY": 0.9, "BIL": 0.1}      # research traded, paper didn't
    _fail(d, "A6")
    d.explained = {f"slot1 {extra.date()}"}
    assert rules(FX.evaluate_exam("b1", d, TH))["A6"] == FX.PASS


def test_a7_rerun_tracking_fail():
    d = make()
    r = d.paper_equity.pct_change().fillna(0).to_numpy()[1:]
    d.rerun_equity = equity(r + np.random.default_rng(2).normal(0, 0.03 / math.sqrt(252), 130), d.sessions)
    _fail(d, "A7")


def test_b1_vol_both_blocks_outside_fail():
    _fail(make(beta=1.25), "B1")                  # 18.75% > the 12-20% regime's p97.5 of 17.21%
    res = FX.evaluate_exam("b1", make(beta=1.13), TH)  # 16.95%: inside
    assert rules(res)["B1"] == FX.PASS


def test_b1_one_block_outside_passes_but_gross_breakage_fails():
    s = osc(130)
    d = make(spy_r=s)
    p = 0.95 * s
    p[:63] *= 1.25 / 0.95                         # block 1 at 18.75%: outside, not gross
    d.paper_equity = equity(p, d.sessions)
    d.shadow_equity = d.rerun_equity = d.paper_equity
    assert rules(FX.evaluate_exam("b1", d, TH))["B1"] == FX.PASS
    p[:63] = 1.9 * s[:63]                         # 28.5% > 1.5 × p99.5 (17.75%) = 26.6%
    d.paper_equity = equity(p, d.sessions)
    d.shadow_equity = d.rerun_equity = d.paper_equity
    _fail(d, "B1")


def test_b1_regime_conditioning():
    """Same strategy vol, different SPY regime: 14.25% passes in 12-20%, fails in the < 12% regime."""
    d = make(spy_r=osc(130, 0.10 / math.sqrt(252)), beta=1.425)
    _fail(d, "B1")
    blocks = FX.vol_blocks(d, 2, TH, "b1")
    assert {b["regime"] for b in blocks} == {"0.00-0.12"}


def test_b2_turnover_fail():
    d = make()
    d.turnover = d.turnover * 15                  # ≈ 31x/yr
    _fail(d, "B2")


def test_b3_exposure_and_hard_limit_fail():
    d = make()
    d.exposure = pd.Series(0.2, index=d.sessions)
    _fail(d, "B3")
    d = make()
    d.hard_limit_breaches = [{"session": 40, "detail": "short position"}]
    _fail(d, "B3")


def _crash(depth_per_day: float, days: int, n: int = 130, at: int = 30) -> np.ndarray:
    s = osc(n)
    s[at:at + days] -= depth_per_day
    s[at + days:at + 2 * days] += depth_per_day
    return s


def test_b4_not_tested_without_10pct_fall():
    res = FX.evaluate_exam("b1", make(), TH)
    b4 = next(r for r in res["rules"] if r["id"] == "B4")
    assert b4["status"] == FX.NOT_TESTED and "not tested" in b4["detail"]


def test_b4_with_10pct_fall_pass_and_fail():
    s = _crash(0.0085, 15)                        # ≈ −12% over 15 sessions
    assert FX.spy_episodes(equity(s, cal(130)), 0.10)
    ok = FX.rule_b4(make(spy_r=s, beta=0.8), 1, 126, TH, "b1")
    assert ok.status == FX.PASS and ok.value[0]["rule"] == "≥10%"
    bad = FX.rule_b4(make(spy_r=s, beta=1.2), 1, 126, TH, "b1")
    assert bad.status == FX.FAIL and bad.value[0]["ratio"] > 1.05


def test_b4_big_fall_uses_stricter_bound():
    s = _crash(0.0105, 25)                        # ≈ −23% over 25 sessions: the 0.95 rule
    r = FX.rule_b4(make(spy_r=s, beta=1.0, noise=0.0), 1, 126, TH, "b1")
    assert r.value[0]["rule"] == "≥20%/≥20 sessions" and r.value[0]["bound"] == 0.95
    assert r.status == FX.FAIL                    # ratio ≈ 1.0 passes the 1.05 rule but not 0.95
    assert FX.rule_b4(make(spy_r=s, beta=0.6), 1, 126, TH, "b1").status == FX.PASS
    s2 = _crash(0.0085, 15)                       # 12% fall, ratio 1.0 → 1.05 rule → PASS
    assert FX.rule_b4(make(spy_r=s2, beta=1.0, noise=0.0), 1, 126, TH, "b1").status == FX.PASS


def test_c_shortfall_fail():
    d = make()
    r = d.paper_equity.pct_change().fillna(0).to_numpy()[1:]
    d.rerun_equity = equity(r + 0.04 / 126, d.sessions)        # re-run earns 4% more: paper falls short
    res = _fail(d, "C")
    assert rules(res)["A7"] == FX.PASS


def test_core_and_growth_bands():
    d = make(beta=0.55, slot="slot8")
    d.exposure = pd.Series(0.7, index=d.sessions)
    assert FX.evaluate_exam("core", d, TH)["result"] == FX.PASS
    g = make(beta=1.3, slot="slot5")
    g.exposure = pd.Series(1.8, index=g.sessions)
    assert FX.evaluate_exam("growth", g, TH)["result"] == FX.PASS
    g.exposure = pd.Series(2.6, index=g.sessions)
    _fail(g, "B3", "growth")


# ----------------------------------------------------------------- timing, refusals, single shot, control
def audit(tmp: Path, sha: str = "abcdef1234567", when: str = "2027-05-06", cands: str = "b1") -> Path:
    a = tmp / "audit"
    a.mkdir(exist_ok=True)
    (a / "2027-05_forward_exam_audit.md").write_text(
        f"# Audit\n\nAudit date: {when}\nEvaluator commit: {sha[:9]}\nCandidates: {cands}\nAudit verdict: CLEARED\n")
    return a


REPRO = {"evaluator_commit": "abcdef1234567890", "prereg_sha256": "x"}


def verdict(d, tmp, *, today=date(2027, 6, 1), control=None, audit_dir=None, kind="verdict"):
    return FX.take_verdict("b1", d, TH, control, today=today, out_dir=tmp / "out",
                           audit_dir=audit_dir if audit_dir is not None else audit(tmp), repro=REPRO,
                           is_committed=lambda p: True, kind=kind)


def test_too_early_refusal(tmp_path):
    with pytest.raises(FX.ExamRefused, match="too early"):
        verdict(make(n=100), tmp_path)
    d = make(n=130)
    with pytest.raises(FX.ExamRefused, match="too early"):          # session 126 hasn't closed yet "today"
        verdict(d, tmp_path, today=d.sessions[126].date())
    assert not (tmp_path / "out" / FX.LOG_NAME).exists()


def test_audit_missing_refusal(tmp_path):
    d = make()
    with pytest.raises(FX.ExamRefused, match="audit"):
        verdict(d, tmp_path, audit_dir=tmp_path / "none")
    stale = audit(tmp_path / "s", when="2027-01-01") if (tmp_path / "s").mkdir() is None else None
    with pytest.raises(FX.ExamRefused, match="audit"):
        verdict(d, tmp_path, audit_dir=stale)
    wrong = audit(tmp_path / "w", sha="1234567aaaa") if (tmp_path / "w").mkdir() is None else None
    with pytest.raises(FX.ExamRefused, match="audit"):
        verdict(d, tmp_path, audit_dir=wrong)
    assert not (tmp_path / "out" / FX.LOG_NAME).exists()


def test_verdict_logged_once(tmp_path):
    d = make()
    res = verdict(d, tmp_path, control=make(slot="slot9", beta=1.0, seed=9))
    assert res["result"] == FX.PASS
    log = FX.read_log(tmp_path / "out")
    assert len(log) == 1 and log[0]["kind"] == "verdict" and log[0]["session"] == 126
    assert (tmp_path / "out" / "b1_verdict_2026-11-02.md").exists()
    with pytest.raises(FX.ExamRefused, match="already logged"):
        verdict(d, tmp_path)
    assert len(FX.read_log(tmp_path / "out")) == 1


def test_b1_rebalance_count_delays_verdict(tmp_path):
    d = make(n=200, rebal_at=(20, 150, 170))
    vs = FX.verdict_session(d, TH)
    assert vs == {"session": 170, "known": True, "extended": True, "rebalances_ok": True}
    res = FX.evaluate_exam("b1", d, TH)
    assert res["verdict_session"] == 170 and rules(res)["A0"] == FX.PASS
    b1 = next(r for r in res["rules"] if r["id"] == "B1")
    assert "of 2 blocks" in b1["detail"]                              # 170 // 63 = 2 blocks so far
    early = make(n=160, rebal_at=(20, 150))                           # 3rd rebalance not yet: can't be pinned
    assert FX.verdict_session(early, TH)["known"] is False
    with pytest.raises(FX.ExamRefused, match="too early"):
        verdict(early, tmp_path)


def test_no_third_rebalance_by_252_fails():
    d = make(n=260, rebal_at=(20, 150))
    vs = FX.verdict_session(d, TH)
    assert vs["session"] == 252 and vs["known"] and not vs["rebalances_ok"]
    res = FX.evaluate_exam("b1", d, TH)
    assert rules(res)["A0"] == FX.FAIL and res["result"] == FX.FAIL


def test_control_failure_suspends(tmp_path):
    ctrl = make(slot="slot9", beta=1.0, seed=9)
    r = ctrl.paper_equity.pct_change().fillna(0).to_numpy()[1:]
    ctrl.shadow_equity = equity(r + 0.02 / 126, ctrl.sessions)       # control's A2 fails: platform-wide
    res = verdict(make(), tmp_path, control=ctrl)
    assert res["result"] == FX.SUSPENDED and res["control"]["void"]
    log = FX.read_log(tmp_path / "out")
    assert log[0]["result"] == FX.SUSPENDED and res["rules"] == []      # candidate rules never computed
    with pytest.raises(FX.ExamRefused, match="suspended"):              # clocks must restart first
        verdict(make(), tmp_path, control=make(slot="slot9", beta=1.0, seed=9))
    assert FX.count_restarts([{"after": "2027-01-04", "kind": "control_void"}, {"after": "2027-02-01"}]) == 1


def test_reviews_need_pass_and_use_beta_bands(tmp_path):
    d = make(n=260, beta=0.95)
    with pytest.raises(FX.ExamRefused, match="PASS"):
        verdict(d, tmp_path, kind="review12", today=date(2028, 1, 1))
    res = FX.evaluate_review("b1", "review12", d, TH)
    assert res["result"] == FX.PASS and rules(res)["BETA"] == FX.PASS
    hi = make(n=260, beta=1.1)                                         # beta 1.1 > 1.000
    res = FX.evaluate_review("b1", "review12", hi, TH)
    assert rules(res)["BETA"] == FX.FAIL and "demote" in res["actions"][0]
    live = FX.evaluate_review("b1", "review12", hi, TH, live=True)
    assert any("Needs Jeff" in a for a in live["actions"])


def test_status_is_never_a_verdict():
    s = FX.status("b1", make(n=80), TH)
    assert "NOT A VERDICT" in s["banner"] and s["sessions_elapsed"] == 80
    assert s["verdict_session"] >= 126 and not s["verdict_session_known"]
    assert all(r["status"] not in (FX.PASS, FX.FAIL) for r in s["provisional"])


def test_forward_window_guard():
    d = make()
    d.paper_equity = pd.concat([pd.Series([1e6], index=[pd.Timestamp("2026-10-30")]), d.paper_equity])
    with pytest.raises(FX.ForwardWindowViolation):
        FX.paper_returns(d, 1, 126)


def test_spec_check_ends_exam():
    from alpha_bot.execution.slots import load_slots

    cfg = load_slots()
    for c, spec in FX.CANDIDATES.items():
        assert FX.spec_check(c, cfg.slots[spec["slot"]]) is None
    assert FX.spec_check("control", cfg.slots["slot9"]) is None
    changed = replace(cfg.slots["slot1"], params={"sigma_target": 0.2})
    assert "params" in FX.spec_check("b1", changed)


# ----------------------------------------------------------------- assembly from synthetic paper records
def _bars(idx, closes, div_at=None, div=0.0):
    split = pd.DataFrame({"open": closes, "high": closes * 1.01, "low": closes * 0.99, "close": closes,
                          "volume": 1e6}, index=idx)
    tr = split.copy()
    if div_at is not None:
        f = np.where(idx < div_at, 1 - div / closes[list(idx).index(div_at) - 1], 1.0)
        for c in ("open", "high", "low", "close"):
            tr[c] = split[c] * f
    return split, tr


def test_assemble_slot_dividends_turnover_exposure_and_shadow():
    idx = pd.bdate_range("2026-10-28", periods=20)
    spy = np.linspace(100, 104, 20)
    bil = np.full(20, 90.0)
    ex = idx[10]
    s_split, s_tr = _bars(idx, spy, ex, 1.5)
    b_split, b_tr = _bars(idx, bil)
    day0 = idx[3]
    fills = [{"fill_date": str(day0.date()), "symbol": "SPY", "side": "buy", "qty": 900.0, "fill_price": spy[3],
              "open": spy[3], "slippage_bps": 0.0, "notional": 900 * spy[3], "client_order_id": "ab-1"},
             {"fill_date": str(idx[6].date()), "symbol": "SPY", "side": "sell", "qty": 100.0, "fill_price": spy[6],
              "open": spy[6], "slippage_bps": 1.0, "notional": 100 * spy[6], "client_order_id": "ab-2"}]
    eq = {str(t.date()): 1e5 + (900 if t >= day0 else 0) * (spy[i] - spy[3]) for i, t in enumerate(idx)}
    state = {"shadow_fills": fills, "equity_log": eq, "baseline": {"positions": {"SPY": 800.0}},   # after all fills
             "start": {"session": str(idx[2].date()), "cash": 1e5, "positions_value": {}},
             "decisions": [{"fill_date": str(day0.date()), "decision_date": str(idx[2].date()), "trade": True,
                            "reason": "bootstrap", "weights": {"SPY": 0.93, "BIL": 0.0}},
                           {"fill_date": str(idx[6].date()), "decision_date": str(idx[5].date()), "trade": True,
                            "reason": "rebalance_day", "weights": {"SPY": 0.83}}]}
    d = FX.assemble_slot("slot1", state, {}, {"SPY": s_split, "BIL": b_split}, {"SPY": s_tr, "BIL": b_tr},
                         cand="b1")
    assert d.day0 == day0 and d.sessions[0] == day0
    assert d.dividends[ex] == pytest.approx(800 * 1.5, rel=1e-6)          # 800 shares held at the prior close
    assert d.dividends.drop(ex).abs().sum() == 0
    assert d.turnover[idx[6]] == pytest.approx(100 * spy[6] / eq[str(idx[5].date())])
    assert d.exposure[idx[4]] == pytest.approx(900 * spy[4] / eq[str(idx[4].date())])
    assert d.rebalances == [idx[6]]
    assert d.hard_limit_breaches == [] and not any("baseline" in p for p in d.problems)
    assert d.shadow_equity is not None and d.shadow_equity.index[0] == day0
    r = FX.paper_returns(d, 1, len(d.sessions) - 1)
    assert r[ex] > FX.paper_returns(d, 1, len(d.sessions) - 1, adjusted=False)[ex]


class FixedAdapter:
    """Decides 60/40 SPY/BIL every 5th session from data ≤ t (asserts no future rows are passed)."""

    def __init__(self):
        self.calls = 0

    def decide(self, bars, symbols, t, calendar, bench):
        from alpha_bot.execution.live import Decision

        assert all(df.index.max() <= t for df in bars.values())
        self.calls += 1
        is_dec = calendar.get_loc(t) % 5 == 0
        return Decision(t, is_dec, t, {"SPY": 0.6, "BIL": 0.4}, pd.Series(dtype=float), "custom dates")


def test_research_rerun_starts_from_day0_weights_and_is_causal():
    idx = pd.bdate_range("2026-09-01", periods=60)
    spy = 100 * np.cumprod(1 + osc(60))
    tr = {"SPY": _bars(idx, spy)[1], "BIL": _bars(idx, np.full(60, 90.0))[1]}
    day0 = idx[41]                                # not a decision day of the fake adapter
    ad = FixedAdapter()
    out = FX.research_rerun(ad, tr, ["SPY", "BIL"], day0, idx[-1], {"SPY": 1.0}, lookback=20)
    eq = out["equity"]
    assert eq.index[0] == day0 and ad.calls == len(idx[(idx >= day0) & (idx < idx[-1])])
    # session 1's return is close-to-close on the day-0 holdings (100% SPY, entered at the day-0 open)
    r1 = eq.iloc[1] / eq.iloc[0] - 1
    assert r1 == pytest.approx(spy[42] / spy[41] - 1, abs=1e-9)
    assert all(t >= day0 for t in out["decisions"])


def test_research_rerun_with_the_real_b1_strategy():
    from alpha_bot.execution.live import LiveConfig, load_live_strategy

    idx = pd.bdate_range("2025-06-02", periods=400)
    rng = np.random.default_rng(0)
    spy = 100 * np.cumprod(1 + rng.normal(0.0003, 0.012, 400))
    tr = {"SPY": _bars(idx, spy)[1], "BIL": _bars(idx, 90 * np.cumprod(np.full(400, 1.00015)))[1]}
    ad = load_live_strategy("spy_voltarget", {}, LiveConfig(strategy="spy_voltarget", symbols=["SPY", "BIL"],
                                                            lookback_sessions=320))
    out = FX.research_rerun(ad, tr, ["SPY", "BIL"], idx[330], idx[-1], {"SPY": 0.9, "BIL": 0.1}, 320)
    assert out["equity"].index[0] == idx[330] and len(out["equity"]) == 70
    assert all(0 <= w["SPY"] <= 1 for w in out["targets"].values())


def _script():
    import importlib.util

    spec = importlib.util.spec_from_file_location("fx_script", FX.ROOT / "scripts" / "forward_exam.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _paper_root(tmp_path: Path) -> Path:
    st = tmp_path / "state" / "slot1"
    st.mkdir(parents=True)
    (st / "spy_voltarget.json").write_text(json.dumps({
        "shadow_fills": [{"fill_date": "2026-11-02", "symbol": "SPY", "side": "buy", "qty": 5.0}],
        "equity_log": {"2026-11-02": 1e5, "2026-11-03": 1e5, "2026-11-04": 1e5}, "decisions": []}))
    return tmp_path


def test_script_offline_status(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_ONLY", "")     # main() sets it to 1; monkeypatch restores it afterwards
    mod = _script()
    root = _paper_root(tmp_path)
    assert mod.main(["status", "--offline", "--root", str(root), "--today", "2026-11-05"]) == 0
    cap = capsys.readouterr()
    out = json.loads(cap.out)
    assert "NOT A VERDICT" in out["report"] and "NOT A VERDICT" in cap.err      # labelled as a dry run
    assert out["ambiguities"] == FX.AMBIGUITIES and out["as_of"] == "2026-11-05"
    b1 = next(r for r in out["candidates"] if r.get("candidate") == "b1")
    assert b1["day0"] == "2026-11-02" and b1["sessions_elapsed"] == 2 and b1["session_126_date"] == "2027-05-05"
    # --paper-root / --as-of are the same options, and the output is deterministic
    assert mod.main(["status", "--offline", "--paper-root", str(root), "--as-of", "2026-11-05"]) == 0
    assert capsys.readouterr().out == cap.out
    assert mod.main(["verdict", "--root", str(root)]) == 3          # one candidate per look


def test_script_verdict_refusals(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_ONLY", "")
    mod = _script()
    root = _paper_root(tmp_path)
    assert mod.main(["verdict", "--candidate", "b1", "--root", str(root), "--as-of", "2027-06-01"]) == 3
    assert "--single-shot" in capsys.readouterr().err                 # the one-time look must be confirmed
    for day in ("2026-11-18", "2027-05-05"):                          # before §8.2's earliest pass
        assert mod.main(["verdict", "--candidate", "b1", "--single-shot", "--root", str(root), "--as-of", day]) == 3
        assert "no verdict before 2027-05-06" in capsys.readouterr().err
    assert mod.earliest_verdict() == date(2027, 5, 6)                 # read from the committed prereg


def test_script_data_end_is_the_last_completed_day():
    mod = _script()
    assert mod.data_end(date(2026, 11, 18), now=date(2026, 11, 18)) == date(2026, 11, 17)
    assert mod.data_end(date(2026, 11, 10), now=date(2026, 11, 18)) == date(2026, 11, 10)


def test_golive_verdict_reads_the_log(tmp_path):
    mod = _script()
    assert mod.golive_verdict("slot1", repo_dir=tmp_path, today=date(2027, 6, 1))["verdict"] == "PENDING"
    assert mod.golive_verdict("slot2", repo_dir=tmp_path, today=date(2027, 6, 1))["verdict"] == "PENDING"
    out = tmp_path / "reports" / "forward_exam"
    FX.append_record({"kind": "verdict", "candidate": "core", "slot": "slot8", "day0": "2026-11-02",
                      "result": FX.SUSPENDED}, out)
    assert mod.golive_verdict("slot8", repo_dir=tmp_path, today=date(2027, 6, 1))["verdict"] == "PENDING"
    FX.append_record({"kind": "verdict", "candidate": "b1", "slot": "slot1", "day0": "2026-11-02",
                      "session_date": "2027-05-05", "result": FX.PASS}, out)
    g = mod.golive_verdict("slot1", repo_dir=tmp_path, today=date(2027, 6, 1))
    assert g["verdict"] == "PASS" and "verdicts.jsonl" in g["evidence"]
    FX.append_record({"kind": "review12", "candidate": "b1", "slot": "slot1", "day0": "2026-11-02",
                      "session_date": "2027-11-03", "result": FX.FAIL}, out)
    assert mod.golive_verdict("slot1", repo_dir=tmp_path, today=date(2027, 12, 1))["verdict"] == "FAIL"
    FX.append_record({"kind": "verdict", "candidate": "growth", "slot": "slot5", "day0": "2026-11-02",
                      "result": FX.FAIL}, out)
    assert mod.golive_verdict("slot5", repo_dir=tmp_path, today=date(2027, 6, 1))["verdict"] == "FAIL"


def test_evaluation_is_deterministic():
    def run():
        return json.dumps(FX._clean(FX.evaluate_exam("b1", make(seed=3), TH, control=make(slot="slot9", beta=1.0,
                                                                                          seed=9))), sort_keys=True)
    assert run() == run()
    st = [json.dumps(FX._clean(FX.status("core", make(slot="slot8"), TH)), sort_keys=True) for _ in range(2)]
    assert st[0] == st[1]


def test_day0_weights_baseline_is_the_position_after_all_fills():
    """Real slot5 shape (paper-reports 2026-11-18): `baseline` is the broker count after EVERY recorded fill, so
    the day-0 holdings are baseline − fills after day 0, not baseline + day-0 fills (that started the A7 research
    re-run at 193% gross for growth: A7 10.7% vs 3%)."""
    idx = pd.bdate_range("2026-10-30", periods=12)
    px = {"SPY": 700.0, "BIL": 90.0}
    rows = [("2026-11-02", "SPY", "buy", 100.0), ("2026-11-02", "BIL", "buy", 300.0),
            ("2026-11-06", "SPY", "sell", 40.0), ("2026-11-06", "BIL", "buy", 300.0)]
    fl = [{"fill_date": d, "symbol": s, "side": sd, "qty": q, "fill_price": px[s], "notional": q * px[s]}
          for d, s, sd, q in rows]
    state = {"shadow_fills": fl, "equity_log": {"2026-11-02": 100_000.0},
             "baseline": {"as_of": "2026-11-18T08:06:53-05:00", "positions": {"SPY": 60.0, "BIL": 600.0}}}
    sb, _ = _bars(idx, np.full(12, px["SPY"]))
    bb, _ = _bars(idx, np.full(12, px["BIL"]))
    w = FX.day0_weights(state, {"SPY": sb, "BIL": bb}, pd.Timestamp("2026-11-02"))
    assert w == pytest.approx({"SPY": 100 * 700 / 1e5, "BIL": 300 * 90 / 1e5})
    # a baseline taken BEFORE day 0's fills (as_of on day 0, pre-open) is the pre-trade holding: + day-0 fills
    state["baseline"] = {"as_of": "2026-11-02T08:06:53-05:00", "positions": {}}
    w2 = FX.day0_weights(state, {"SPY": sb, "BIL": bb}, pd.Timestamp("2026-11-02"))
    assert w2 == pytest.approx(w)


def test_assemble_slot_baseline_is_the_position_after_all_fills():
    """Real slot1 shape (paper-reports 2026-11-18): `baseline` is the broker count after every recorded fill, so
    the holdings are NOT baseline + fills (that doubled them and showed a false 197% gross / SPY > 100%)."""
    idx = pd.bdate_range("2026-10-30", periods=12)
    px = {"SPY": 680.0, "BIL": 91.4}
    rows = [("2026-11-02", "BIL", "buy", 35.646711), ("2026-11-02", "SPY", "buy", 2.077703),
            ("2026-11-02", "SPY", "buy", 124.0), ("2026-11-06", "BIL", "buy", 177.278954),
            ("2026-11-06", "SPY", "sell", 0.90581), ("2026-11-06", "SPY", "sell", 21.14464)]
    fl = [{"fill_date": d, "symbol": s, "side": sd, "qty": q, "fill_price": px[s], "open": px[s], "slippage_bps": 0.0,
           "notional": q * px[s], "client_order_id": f"ab-{i}"} for i, (d, s, sd, q) in enumerate(rows)]

    def sign(f):
        return 1.0 if f["side"] == "buy" else -1.0

    eq = {}
    for t in idx:
        done = [f for f in fl if f["fill_date"] <= str(t.date())]
        eq[str(t.date())] = 1e5 - sum(sign(f) * f["notional"] for f in done) + sum(
            sign(f) * f["qty"] * px[f["symbol"]] for f in done)
    state = {"shadow_fills": fl, "equity_log": eq,
             "baseline": {"as_of": "2026-11-18T08:06:53-05:00", "positions": {"BIL": 212.925665, "SPY": 104.027253}},
             "start": {"session": "2026-10-30", "cash": 1e5, "equity": 1e5, "positions_value": {}}, "decisions": []}
    sb, tb = _bars(idx, np.full(12, px["SPY"]))
    bb, btr = _bars(idx, np.full(12, px["BIL"]))
    d = FX.assemble_slot("slot1", state, {}, {"SPY": sb, "BIL": bb}, {"SPY": tb, "BIL": btr}, cand="b1")
    assert d.hard_limit_breaches == [] and not any("baseline" in p for p in d.problems)
    assert d.exposure[pd.Timestamp("2026-11-03")] == pytest.approx(126.077703 * 680 / eq["2026-11-03"])
    assert d.exposure.max() < 1.0
    state["baseline"]["positions"] = {"BIL": 425.85, "SPY": 208.05}       # inconsistent with the fills: flagged
    d2 = FX.assemble_slot("slot1", state, {}, {"SPY": sb, "BIL": bb}, {"SPY": tb, "BIL": btr}, cand="b1")
    assert any("baseline" in p for p in d2.problems)


def test_offline_progress_runs_on_feb_29_and_keeps_its_numbers():
    """The progress printout asked the calendar for 'one year after today' with date.replace, which raised on
    2028-02-29. Same day 0 and record: Feb 29 now answers, and Feb 28 / Mar 1 give the same session-126 date."""
    state = {"shadow_fills": [{"fill_date": "2027-11-01", "qty": 10}], "equity_log": {"2028-02-28": 1.0}}
    out = {d: FX.offline_progress("b1", state, d) for d in (date(2028, 2, 28), date(2028, 2, 29), date(2028, 3, 1))}
    assert out[date(2028, 2, 29)]["day0"] == "2027-11-01"
    assert len({(o["session_126_date"], o["sessions_elapsed"]) for o in out.values()}) == 1
    assert out[date(2028, 2, 29)]["session_126_date"] is not None
