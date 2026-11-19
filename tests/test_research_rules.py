"""Research-harness rules decided 2026-11-18 (ISSUES.md Decisions; gap G9, pro-process upgrades):
DSR variance by class, the prereg requirement for the canonical registry, the SPA window filter, and the
stress review-band rule."""
from __future__ import annotations

import importlib.util
import inspect
import math
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import research
from alpha_bot.backtest import stress as S
from alpha_bot.backtest import validation as V

ROOT = Path(__file__).resolve().parents[1]


def _row(strategy, sharpe, kind="dev", n_obs=1761, start="2016-01-04", end="2022-12-30", universe="alpaca_top500",
         **kw):
    return {"strategy": strategy, "params": {"s": strategy, **kw.pop("params", {})}, "kind": kind, "sharpe": sharpe,
            "n_obs": n_obs, "period_start": start, "period_end": end, "universe": universe, "slippage_bps": 5.0, **kw}


# ------------------------------------------------------------------ DSR variance rule
def _mixed_registry(tmp_path):
    reg = tmp_path / "trials.csv"
    for name, sr in [("a", 0.5), ("b", 0.7), ("c", 0.9)]:
        research.log_trial(_row(name, sr), reg)
    research.log_trial(_row("intra", -2.5, universe="SPY_1min_sip"), reg)                 # intraday harness
    research.log_trial(_row("intra", -1.5, kind="exploration", universe="SPY_1min_sip", params={"k": 2}), reg)
    research.log_trial(_row("intra", 0.4, kind="robustness_predev", start="1993-01-29", end="2015-12-31",
                            n_obs=5767, universe="SPY_daily_proxy"), reg)                 # same strategy → intraday
    research.log_trial(_row("auction", 0.3, kind="exploration", universe="TLT_auction_sip"), reg)
    research.log_trial(_row("monthly", 2.0, kind="exploration", n_obs=84, universe="french"), reg)   # 12 obs/yr
    research.log_trial(_row("a", 9.0, kind="stress"), reg)
    research.log_trial(_row("a", 9.0, kind="methodology"), reg)
    research.log_trial(_row("a", 9.0, kind="rerun"), reg)
    return reg


def test_dsr_variance_uses_daily_class_rows_and_n_stays_global(tmp_path):
    reg = _mixed_registry(tmp_path)
    n, var = research.trial_stats(reg)
    assert n == 9                                  # every trial row; rerun + methodology excluded
    assert var == pytest.approx(np.var(np.array([0.5, 0.7, 0.9]) / math.sqrt(252), ddof=1))
    n_i, var_i = research.trial_stats(reg, variance_class="intraday")
    assert n_i == n
    assert var_i == pytest.approx(np.var(np.array([-2.5, -1.5, 0.4, 0.3]) / math.sqrt(252), ddof=1))
    _, var_all = research.trial_stats(reg, variance_class="all")    # the pre-2026-11-18 rule, for comparison
    assert var_all == pytest.approx(np.var(np.array([0.5, 0.7, 0.9, -2.5, -1.5, 0.4, 0.3, 2.0]) / math.sqrt(252),
                                           ddof=1))
    assert research.expected_max_sharpe(n, var) < research.expected_max_sharpe(n, var_all)
    with pytest.raises(ValueError):
        research.trial_stats(reg, variance_class="weekly")


def test_trial_stats_family_list_is_context_only(tmp_path):
    reg = _mixed_registry(tmp_path)
    n, var = research.trial_stats(reg, strategy=["a", "b"])
    assert n == 3                                  # a dev, b dev, a stress
    assert var == pytest.approx(np.var(np.array([0.5, 0.7]) / math.sqrt(252), ddof=1))
    assert research.trial_stats(reg, strategy="c") == (1, 0.0)


def test_run_strategy_library_dsr_for_uses_trial_stats(tmp_path):
    spec = importlib.util.spec_from_file_location("run_strategy_library", ROOT / "scripts" / "run_strategy_library.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    reg = _mixed_registry(tmp_path)
    s = {"sr_pp": 0.8 / math.sqrt(252), "n_obs": 1761, "moments": (0.0, 3.0)}
    dsr, n = mod.dsr_for(s, registry=reg)
    n_all, var = research.trial_stats(reg)
    assert n == n_all and dsr == pytest.approx(research.deflated_sharpe(s["sr_pp"], 1761, n_all, var))
    _, n_fam = mod.dsr_for(s, ["a", "b"], registry=reg)
    assert n_fam == 3


# ------------------------------------------------------------------ prereg required on the canonical registry
@pytest.fixture
def canonical(tmp_path, monkeypatch):
    """A research dir (not a git checkout) standing in for the repository's research/."""
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_DIR", str(tmp_path))
    monkeypatch.delenv(research.PREREG_ENV, raising=False)
    monkeypatch.setattr(research, "_declared_prereg", None)
    (tmp_path / "prereg").mkdir()
    (tmp_path / "prereg" / "my-idea.md").write_text("# prereg\n")
    return tmp_path


def test_log_trial_refuses_a_trial_without_prereg(canonical):
    with pytest.raises(research.PreregMissing, match="pre-registration"):
        research.log_trial(_row("x", 0.5, kind="exploration"))
    with pytest.raises(research.PreregMissing, match="no pre-registration"):
        research.log_trial(_row("x", 0.5), prereg="not-written-yet")
    with pytest.raises(research.PreregMissing):
        research.log_trial(_row("x", 0.5), prereg="TEMPLATE")
    assert not research.trials_path().exists()          # nothing was written


def test_log_trial_accepts_a_named_prereg_and_tags_the_row(canonical, monkeypatch):
    row = research.log_trial(_row("x", 0.5, notes="hand run"), prereg="my-idea")
    assert row["notes"] == "hand run [prereg-file:my-idea]"
    research.use_prereg("my-idea")                       # once per script
    research.log_trial(_row("y", 0.6))
    research.use_prereg(None)
    monkeypatch.setenv(research.PREREG_ENV, "my-idea")   # or through the environment
    research.log_trial(_row("z", 0.7))
    t = research.load_trials()
    assert list(t["strategy"]) == ["x", "y", "z"] and t["notes"].str.contains(r"\[prereg-file:my-idea\]").all()
    with pytest.raises(research.PreregMissing):
        research.use_prereg("missing")


def test_exempt_kinds_and_runner_rows_need_no_prereg_file(canonical, tmp_path):
    for kind in sorted(research.PREREG_EXEMPT_KINDS):
        research.log_trial(_row("x", 0.5, kind=kind))
    research.log_trial(_row("r", 0.5, notes="main DEV [prereg:some-id@0123456789ab] [family:f]"))
    assert len(research.load_trials()) == len(research.PREREG_EXEMPT_KINDS) + 1
    research.log_trial(_row("x", 0.5), tmp_path / "scratch.csv")       # other registries: tests, scratch
    with pytest.raises(research.PreregMissing):     # a hand-written tag without the runner's @sha doesn't count
        research.log_trial(_row("r", 0.5, notes="[prereg:some-id]"))


def test_run_dev_and_sweep_pass_prereg(canonical):
    from test_research_harness import make_dev_panels

    from alpha_bot.strategies.smoke import Momentum12_1

    p = make_dev_panels()
    p.universe = pd.DataFrame(True, index=p.index, columns=p.symbols)
    with pytest.raises(research.PreregMissing):
        research.run_dev(Momentum12_1(top_n=2), p, rf=None)
    run = research.run_dev(Momentum12_1(top_n=2), p, rf=None, prereg="my-idea")
    assert run.trial["notes"].endswith("[prereg-file:my-idea]")
    research.sweep(Momentum12_1, {"top_n": [1, 3]}, p, rf=None, prereg="my-idea")
    assert len(research.load_trials()) == 3


def test_repository_prereg_is_found_and_must_be_committed(canonical):
    p = research.prereg_path("ni-quarterly")            # falls back to the repository's research/prereg
    assert p == ROOT / "research" / "prereg" / "ni-quarterly.md"
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    subprocess.run([*git, "init", "-q"], cwd=canonical, check=True)
    with pytest.raises(research.PreregMissing, match="not committed"):
        research.prereg_path("my-idea")
    subprocess.run([*git, "add", "prereg/my-idea.md"], cwd=canonical, check=True)
    subprocess.run([*git, "commit", "-q", "-m", "prereg"], cwd=canonical, check=True)
    assert research.prereg_path("my-idea").name == "my-idea.md"
    (canonical / "prereg" / "my-idea.md").write_text("# edited after commit\n")
    with pytest.raises(research.PreregMissing, match="uncommitted"):
        research.prereg_path("my-idea")


# ------------------------------------------------------------------ SPA window filter
def _store_rows(reg):
    idx_dev = pd.bdate_range("2016-01-04", "2022-12-30")
    idx_pre = pd.bdate_range("1993-02-01", "2015-12-31")
    rng = np.random.default_rng(0)
    for name, idx in [("s1", idx_dev), ("s2", idx_dev), ("s1", idx_pre)]:
        b = rng.normal(0.0004, 0.01, len(idx))
        df = pd.DataFrame({"ret": b + rng.normal(0, 0.002, len(idx)), "bench": b}, index=idx)
        research.log_trial(_row(name, 0.5, start=str(idx[0].date()), end=str(idx[-1].date()), n_obs=len(idx),
                                params={"w": str(idx[0].year)}), reg, returns=df)


def test_spa_window_filter(tmp_path):
    reg = tmp_path / "trials.csv"
    _store_rows(reg)
    with pytest.raises(ValueError, match="window"):
        V.spa_registry(["s1", "s2"], registry=reg, n_boot=50)      # mixed windows: no common dates
    dev = V.spa_registry(["s1", "s2"], registry=reg, window="DEV", n_boot=50)
    assert len(dev.table) == 2
    pre = V.registry_returns(reg, ["s1", "s2"], window="1990-01-01:2015-12-31")
    assert list(pre) == ["s1"] and pre["s1"].index.max() <= pd.Timestamp("2015-12-31")
    assert V.resolve_window("pre_dev") == (pd.Timestamp("1980-01-01"), pd.Timestamp("2015-12-31"))
    with pytest.raises(ValueError):
        V.resolve_window("HOLDOUT")


# ------------------------------------------------------------------ stress review bands
def test_kill_thresholds_use_the_worse_of_bootstrap_and_real_episode():
    r = np.random.default_rng(1).normal(0.0003, 0.01, 2000)
    t = S.bootstrap_table(r, horizons=(63, 252), n_paths=300, seed=2)
    boot = float(t.loc[(252, "max_dd"), "p99"])
    k = S.kill_thresholds(t, 252)
    assert k["max_dd"] == boot and k["max_dd_source"] == "bootstrap p99"
    deep = S.kill_thresholds(t, 252, episode_dd=boot - 0.10)
    assert deep["max_dd"] == pytest.approx(boot - 0.10) and deep["max_dd_source"] == "real episode"
    assert deep["max_dd_bootstrap"] == boot
    assert S.kill_thresholds(t, 252, episode_dd=boot + 0.05)["max_dd"] == boot     # milder episode: p99 stays
    assert inspect.signature(S.bootstrap_table).parameters["block"].default == 63        # G9b default block
