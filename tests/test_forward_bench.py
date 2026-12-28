"""scripts/forward_bench.py (prereg research/prereg/forward_bench_2026-11.md): SYNTHETIC ledgers only, no network."""
import importlib.util
import json
import math
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("forward_bench", ROOT / "scripts" / "forward_bench.py")
FB = importlib.util.module_from_spec(_spec)
sys.modules["forward_bench"] = FB
_spec.loader.exec_module(FB)

QQQ, CRASH, GEM = list(FB.MEMBERS)
SHA = "abcdef1234567890abcdef1234567890abcdef12"
REPRO = {"evaluator_commit": SHA, "head": SHA, "prereg_sha256": "x"}


def _thin(a: str, b: str, k: int) -> pd.DatetimeIndex:
    """k business days from a to b inclusive, ending on b (interior days dropped evenly, like holidays)."""
    bd = pd.bdate_range(a, b)
    drop = set(np.linspace(1, len(bd) - 2, len(bd) - k).astype(int).tolist()) if len(bd) > k else set()
    out = pd.DatetimeIndex([d for i, d in enumerate(bd) if i not in drop])
    assert len(out) == k and out[-1] == pd.Timestamp(b)
    return out


SESSIONS = pd.DatetimeIndex([pd.Timestamp(FB.DAY0)]).append(_thin("2026-12-01", "2027-12-01", 252)).append(
    _thin("2027-12-02", "2028-11-30", 252)).append(pd.bdate_range("2028-12-01", periods=5))
RB = 0.0002                                           # BIL ≈ 5%/yr


def _spy_returns(seed: int = 0) -> np.ndarray:
    r = np.random.default_rng(seed).normal(0.0004, 0.01, len(SESSIONS) - 1)
    r[100:115] = -0.012                               # a ≥ 10% fall inside look 1's window
    return r


SPY_R = _spy_returns()
SPY_LVL = pd.Series(400 * np.concatenate([[1.0], np.cumprod(1 + SPY_R)]), index=SESSIONS)
BIL_LVL = pd.Series(90 * np.concatenate([[1.0], np.cumprod(np.full(len(SESSIONS) - 1, 1 + RB))]), index=SESSIONS)


def member_returns(alpha: float, beta: float = 0.6, noise: float = 0.002, seed: int = 1) -> np.ndarray:
    eps = np.random.default_rng(seed).normal(0, noise, len(SPY_R))
    eps -= eps.mean()                                 # the edge is exactly `alpha`, not luck
    return beta * SPY_R + (1 - beta) * RB + alpha + eps


def write_ledger(root: Path, name: str, r: np.ndarray, n: int | None = None, waiting: dict | None = None,
                 state_over: dict | None = None, spy: pd.Series = SPY_LVL) -> None:
    n = len(r) if n is None else n
    eq = 1e5 * np.concatenate([[1.0], np.cumprod(1 + r[:n])])
    d = root / "reports" / "virtual" / name
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"session": [str(x.date()) for x in SESSIONS[: n + 1]], "equity": eq,
                  "spy_close": spy.iloc[: n + 1].to_numpy()}).to_csv(d / "equity.csv", index=False)
    f = FB.MEMBERS[name]
    st = {"name": name, "strategy": f["strategy"], "params": f["params"], "symbols": f["symbols"],
          "lookback": f["lookback"], "start": "2026-11-30", "slippage_bps": 5.0, "initial_equity": 1e5,
          "inputs": [], "waiting": waiting,
          "decisions": [{"decision_date": "2026-11-30", "fill_date": "2026-12-01", "reason": "bootstrap",
                         "trade": True, "weights": {"BIL": 0.4, f["symbols"][0]: 0.6}}]}
    st.update(state_over or {})
    s = root / "state" / "virtual"
    s.mkdir(parents=True, exist_ok=True)
    (s / f"{name}.json").write_text(json.dumps(st))


def inputs(root: Path, changes: dict | None = None, bil: pd.Series | None = BIL_LVL,
           spy: pd.Series = SPY_LVL) -> "FB.Inputs":
    led = {m: FB.read_ledger(root, m) for m in FB.MEMBERS}
    return FB.Inputs(led, bil, spy, {m: (changes or {}).get(m) for m in FB.MEMBERS}, SESSIONS[:-1])


def write_audit(d: Path, when: str, members: str = "all", sha: str = SHA[:10], extra: str = "") -> Path:
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{when[:7]}_forward_bench_audit.md"
    p.write_text(f"# audit\n\nAudit date: {when}\nEvaluator commit: {sha}\nCandidates: {members}\n{extra}"
                 "Audit verdict: CLEARED\n")
    return p


@dataclass
class Env:
    root: Path
    out: Path
    audits: Path

    def look(self, look: str, today: date, inp=None, **kw):
        return FB.run_look(look, inp or inputs(self.root), today=today, out_dir=self.out, audit_dir=self.audits,
                           repro=REPRO, is_committed=None, **kw)


@pytest.fixture
def env(tmp_path):
    e = Env(tmp_path / "paper", tmp_path / "out", tmp_path / "audit")
    write_audit(e.audits, "2027-12-05")
    write_audit(e.audits, "2028-12-05")
    return e


AFTER1, AFTER2 = date(2027, 12, 2), date(2028, 12, 1)


# ----------------------------------------------------------------- prereg numbers
def test_constants_are_the_prereg_numbers():
    FB.check_prereg()
    assert (FB.KILL_T, FB.STUCK_SESSIONS, FB.HOLM_ALPHA, FB.FAMILY_SIZE, FB.NW_LAGS) == (-2.33, 20, 0.10, 3, 10)
    assert (FB.LOOK1_SESSION, FB.LOOK1_DATE, FB.LOOK2_SESSION, FB.LOOK2_DATE) == \
        (252, date(2027, 12, 1), 504, date(2028, 11, 30))
    text = FB.PREREG_PATH.read_text()
    for bad in (text.replace("t ≤ −2.33", "t ≤ −2.00"), text.replace("p ≤ **0.10**", "p ≤ **0.20**"),
                text.replace("(lag 10)", "(lag 5)")):
        with pytest.raises(FB.PreregMismatch):
            FB.check_prereg(bad)


def test_frozen_specs_match_config():
    from alpha_bot.execution.slots import load_slots

    cfg = load_slots().virtual.strategies
    for m in FB.MEMBERS:
        assert FB.spec_change(m, None, cfg.get(m)) is None, m


def test_holm_family_of_three():
    adj = FB.holm({"a": 0.01, "b": 0.04, "c": 0.03})
    assert adj == pytest.approx({"a": 0.03, "c": 0.06, "b": 0.06})
    # a dead member is p = 1 (absent): the family stays 3
    assert FB.holm({"a": 0.04, "b": 0.05}) == pytest.approx({"a": 0.12, "b": 0.12})
    assert FB.holm({"a": 0.02}) == pytest.approx({"a": 0.06})


def test_statistics_known_answers():
    idx = pd.bdate_range("2026-11-30", periods=6)
    eq = pd.Series([100, 110, 99, 104.5, 120, 108], index=idx, dtype=float)
    assert FB.max_drawdown(eq) == pytest.approx(-0.1)
    led = FB.Ledger("x", eq, eq * 2)
    s = FB.member_stats(led, pd.Series(1.0, index=idx))
    assert s["mix"]["c"] == pytest.approx(1.0) and s["mix"]["mean_d_daily"] == pytest.approx(0.0)
    assert not s["g1_beats_spy"] and s["g2_dd_no_deeper"]          # G1 strict, G2 tie passes
    x = np.array([0.01, -0.02, 0.015, 0.0, 0.005, -0.01, 0.02, 0.003, -0.004, 0.006, 0.001, 0.002])
    d = x - x.mean()
    lr = d @ d / 12 + sum(2 * (1 - k / 11) * (d[k:] @ d[:-k]) / 12 for k in range(1, 11))
    assert FB.newey_west_t(x) == pytest.approx(x.mean() / math.sqrt(lr / 12))
    assert FB.one_sided_p(0.0, 100) == pytest.approx(0.5) and FB.one_sided_p(float("nan"), 100) == 1.0
    assert FB.one_sided_p(1.645, 504) > 0.05                      # Student t: stricter than the normal's 0.05


def test_crash_ratios():
    s = FB.member_stats(FB.Ledger("x", SPY_LVL.iloc[:253] * 0 + 1 + 0.5 * (SPY_LVL.iloc[:253] / 400 - 1),
                                  SPY_LVL.iloc[:253]), None)
    cr = s["crash_ratios"]
    assert cr and all(c["spy"] <= -0.10 for c in cr)
    assert any(0.3 < c["ratio"] < 0.7 for c in cr)


# ----------------------------------------------------------------- look 1: KILL only
def test_look1_clear_kill_and_continue(env):
    write_ledger(env.root, QQQ, member_returns(-0.003), n=260)          # clear shortfall vs the mix
    write_ledger(env.root, CRASH, member_returns(0.0, beta=1.0, seed=2), n=260)
    write_ledger(env.root, GEM, member_returns(0.003, seed=3), n=260)   # huge edge: still no PASS at look 1
    res = env.look("look1", AFTER1)
    out = res["record"]["members"]
    assert out[QQQ]["result"] == FB.KILLED and out[QQQ]["t_nw"] <= -2.33
    assert out[CRASH]["result"] == FB.CONTINUES and out[GEM]["result"] == FB.CONTINUES
    assert FB.PASS not in {o["result"] for o in out.values()}
    assert res["stats"][QQQ]["sessions"] == 252 and res["stats"][QQQ]["last_session"] == "2027-12-01"
    rows = res["registry_rows"]
    assert [r["kind"] for r in rows] == ["exploration"] and rows[0]["strategy"] == "qqq_voltarget"
    assert rows[0]["prereg"] == "forward_bench_2026-11" and rows[0]["period_start"] == "2026-12-01"
    assert rows[0]["period_end"] == "2027-12-01" and rows[0]["n_obs"] == 252
    assert len(FB.read_log(env.out)) == 1 and (env.out / "look1.md").exists()


def test_single_shot(env):
    for m, s in zip(FB.MEMBERS, (1, 2, 3), strict=True):
        write_ledger(env.root, m, member_returns(0.0, seed=s), n=260)
    env.look("look1", AFTER1)
    with pytest.raises(FB.LookRefused, match="already logged"):
        env.look("look1", date(2028, 1, 5))
    assert len(FB.read_log(env.out)) == 1


# ----------------------------------------------------------------- look 2: pass, inconclusive
def _full(env, alphas=(0.0015, 0.0, 0.0)):
    for m, a, s in zip(FB.MEMBERS, alphas, (1, 2, 3), strict=True):
        write_ledger(env.root, m, member_returns(a, seed=s))


def test_verdict_clear_pass_and_inconclusive(env):
    _full(env)
    env.look("look1", AFTER1)
    res = env.look("verdict", AFTER2)
    out = res["record"]["members"]
    assert out[QQQ]["result"] == FB.PASS, out[QQQ]
    assert out[QQQ]["bars"] == {"G1": True, "G2": True, "S1": True, "A1": True}
    for m in (CRASH, GEM):                                       # zero edge: not proven (S1)
        assert out[m]["result"] == FB.FAIL and "S1" in out[m]["failed"]
    assert res["stats"][QQQ]["sessions"] == 504 and res["stats"][QQQ]["last_session"] == "2028-11-30"
    assert len(res["registry_rows"]) == 3 and {r["period_end"] for r in res["registry_rows"]} == {"2028-11-30"}
    assert [r["look"] for r in FB.read_log(env.out)] == ["look1", "verdict"]
    with pytest.raises(FB.LookRefused, match="already logged"):
        env.look("verdict", date(2029, 1, 3))


def test_killed_member_is_not_judged_again_and_holm_stays_three(env):
    _full(env, alphas=(-0.003, 0.0015, 0.0))
    assert env.look("look1", AFTER1)["record"]["members"][QQQ]["result"] == FB.KILLED
    res = env.look("verdict", AFTER2)
    assert QQQ not in res["record"]["members"] and res["record"]["previously_out"] == {QQQ: FB.KILLED}
    o = res["record"]["members"][CRASH]
    assert o["holm_p"] == pytest.approx(min(1.0, 3 * o["p_one_sided"]))   # best of 2 alive: × 3, not × 2
    assert {r["strategy"] for r in res["registry_rows"]} == {"spy_crash_only", "gem_dual_mom"}


def test_g1_fails_despite_significant_edge(env):
    # a strong bull market: a low-beta book with a real edge beats the same-risk mix (S1) but not SPY (G1)
    up_r = SPY_R + 0.001
    up = pd.Series(400 * np.concatenate([[1.0], np.cumprod(1 + up_r)]), index=SESSIONS)
    eps = np.random.default_rng(7).normal(0, 0.0001, len(up_r))
    low = 0.2 * up_r + 0.8 * RB + 0.0002 + (eps - eps.mean())
    for m, r in zip(FB.MEMBERS, [low, 0.6 * up_r + 0.4 * RB, up_r], strict=True):
        write_ledger(env.root, m, r, spy=up)
    env.look("look1", AFTER1, inp=inputs(env.root, spy=up))
    o = env.look("verdict", AFTER2, inp=inputs(env.root, spy=up))["record"]["members"][QQQ]
    assert o["bars"]["S1"] and not o["bars"]["G1"] and o["bars"]["G2"] and o["result"] == FB.FAIL


def test_audit_a1_failed_line(env):
    _full(env)
    env.look("look1", AFTER1)
    for p in env.audits.glob("2028*"):
        p.unlink()
    write_audit(env.audits, "2028-12-05", extra=f"A1 failed: {QQQ}\n")
    o = env.look("verdict", AFTER2)["record"]["members"][QQQ]
    assert o["result"] == FB.FAIL and o["failed"] == ["A1"]


# ----------------------------------------------------------------- refusals
def test_date_refusals(env):
    _full(env)
    with pytest.raises(FB.LookRefused, match="too early"):
        env.look("look1", date(2027, 12, 1))
    with pytest.raises(FB.LookRefused, match="too early"):
        env.look("verdict", date(2028, 11, 30))
    with pytest.raises(FB.LookRefused, match="look 1 is not logged"):
        env.look("verdict", AFTER2)
    assert FB.read_log(env.out) == []


def test_cli_refuses_before_dates_without_reading_data(capsys):
    assert FB.main(["look1", "--single-shot", "--today", "2027-11-15", "--root", "/nonexistent"]) == 3
    assert FB.main(["verdict", "--single-shot", "--today", "2028-11-30", "--root", "/nonexistent"]) == 3
    assert FB.main(["look1", "--today", "2027-12-15", "--root", "/nonexistent"]) == 3     # no --single-shot
    assert "REFUSED" in capsys.readouterr().err


def test_missing_data_refusals(env):
    _full(env)
    write_ledger(env.root, GEM, member_returns(0.0, seed=3), n=240)          # short ledger
    with pytest.raises(FB.LookRefused, match="240 sessions"):
        env.look("look1", AFTER1)
    _full(env)
    with pytest.raises(FB.LookRefused, match="BIL close missing"):
        env.look("look1", AFTER1, inp=inputs(env.root, bil=BIL_LVL.drop(SESSIONS[50])))
    with pytest.raises(FB.LookRefused, match="unavailable"):
        env.look("look1", AFTER1, inp=inputs(env.root, bil=None))
    # a missing row shifts the dates: session 252 is no longer 2027-12-01
    p = env.root / "reports" / "virtual" / CRASH / "equity.csv"
    df = pd.read_csv(p)
    df.drop(index=30).to_csv(p, index=False)
    with pytest.raises(FB.LookRefused, match="prereg's is 2027-12-01"):
        env.look("look1", AFTER1)
    assert FB.read_log(env.out) == []


def test_spy_vintage_refusal(env):
    _full(env)
    inp = inputs(env.root)
    inp.fresh_spy = SPY_LVL * (1 + 0.001 * (np.arange(len(SPY_LVL)) > 100))
    with pytest.raises(FB.LookRefused, match="re-adjusted"):
        env.look("look1", AFTER1, inp=inp)


def test_audit_refusals(env):
    _full(env)
    for p in env.audits.glob("*.md"):
        p.unlink()
    with pytest.raises(FB.LookRefused, match="no fresh independent audit"):
        env.look("look1", AFTER1)
    write_audit(env.audits, "2027-11-20")                                      # before the look: stale
    write_audit(env.audits, "2027-12-03", sha="0000000")                       # another evaluator commit
    write_audit(env.audits, "2027-12-04", members=f"{QQQ}, {CRASH}")           # doesn't cover GEM
    with pytest.raises(FB.LookRefused, match="no fresh independent audit"):
        env.look("look1", AFTER1)
    assert FB.read_log(env.out) == []


def test_stuck_ledger_ended_or_refused(env):
    _full(env)
    stuck = {"decision_date": "2027-10-01", "missing": ["EFA"]}
    write_ledger(env.root, GEM, member_returns(0.0, seed=3), waiting=stuck)
    with pytest.raises(FB.LookRefused, match="--ended"):
        env.look("look1", AFTER1)
    res = env.look("look1", AFTER1, ended={GEM: "EFA delisted from Alpaca"})
    o = res["record"]["members"][GEM]
    assert o["result"] == FB.ENDED and "EFA delisted" in o["reason"]
    assert [r["strategy"] for r in res["registry_rows"]] == ["gem_dual_mom"]


def test_ended_flag_refused_when_not_stuck_long_enough(env):
    _full(env)
    write_ledger(env.root, GEM, member_returns(0.0, seed=3),
                 waiting={"decision_date": str(SESSIONS[-8].date()), "missing": ["EFA"]})
    with pytest.raises(FB.LookRefused, match="≥ 20"):
        env.look("look1", AFTER1, ended={GEM: "x"})


def test_spec_change_ends_member(env):
    _full(env)
    write_ledger(env.root, CRASH, member_returns(0.0, seed=2), state_over={"lookback": 250})
    led = FB.read_ledger(env.root, CRASH)
    why = FB.spec_change(CRASH, led, None)
    assert "lookback 250" in why and "not in config" in why
    res = env.look("look1", AFTER1, inp=inputs(env.root, changes={CRASH: why}))
    assert res["record"]["members"][CRASH]["result"] == FB.ENDED


# ----------------------------------------------------------------- status: read-only
def test_status_reads_only(env):
    _full(env)
    before = {p: p.read_bytes() for p in env.root.rglob("*") if p.is_file()}
    st = FB.status(inputs(env.root), date(2027, 3, 1))
    assert st["report"] == FB.BANNER and st["ambiguities"] == FB.AMBIGUITIES
    row = next(r for r in st["members"] if r["member"] == QQQ)
    assert row["sessions"] == len(SESSIONS) - 1 and row["provisional"]["mix"]["t_nw"] > 2.33
    assert f"{QQQ}~{CRASH}" in st["correlations_reported_only"]
    assert before == {p: p.read_bytes() for p in env.root.rglob("*") if p.is_file()}
    assert not env.out.exists()


def test_slot_equity_reads_previous_close(tmp_path):
    d = tmp_path / "reports" / "slot9"
    d.mkdir(parents=True)
    for day, dd, eq in (("2026-12-02", "2026-12-01", 100.0), ("2026-12-03", "2026-12-02", 101.0)):
        (d / f"{day}.json").write_text(json.dumps({"mode": "execute", "decision_date": dd,
                                                   "account": {"equity": 1.0, "last_equity": eq}}))
    (d / "2026-12-03.postopen.json").write_text(json.dumps({"mode": "execute", "decision_date": "2026-12-02",
                                                            "account": {"last_equity": 999.0}}))
    s = FB.slot_equity(tmp_path, "slot9")
    assert s.to_dict() == {pd.Timestamp("2026-12-01"): 100.0, pd.Timestamp("2026-12-02"): 101.0}
