"""Research runner (src/alpha_bot/research/): front-matter schema, refusals (holdout, uncommitted, edited after a
run, > 3 free params), the RESEARCH_ONLY broker lock, an end-to-end run on synthetic data, and research-run.yml.
Offline: data comes from a fake provider, git from a throwaway repo."""
from __future__ import annotations

import csv
import json
import os
import subprocess
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_bot.backtest.vector import FIELDS, Panels
from alpha_bot.research import prereg as P
from alpha_bot.research import runner as RR

REPO = Path(__file__).resolve().parents[1]
WF = REPO / ".github" / "workflows" / "research-run.yml"

BASE = {
    "schema": 1, "id": "t-crash", "kind": "exploration", "family": "t_crash",
    "strategy": "alpha_bot.strategies.round6:SpyCrashOnly", "params": {"cash_symbol": "CASH"},
    "free_params": ["v_hi"], "plateau": False,
    "data": {"source": "longhist", "symbols": ["SPY", "CASH"], "extend": True}, "benchmark": "SPY",
    "costs": {"base_bps": 5, "stress_bps": [10], "gate_bps": 10}, "speed_limit_basis": "absolute",
    "windows": ["DEV", {"name": "PRE_DEV", "start": "1995-01-03"}],
    "comparators": [{"label": "b1", "strategy": "alpha_bot.strategies.library:SpyVolTarget",
                     "params": {"cash_symbol": "CASH"}}],
    "bars": [{"window": "DEV", "metric": "psr_excess", "op": ">=", "value": 0.0},
             {"window": "DEV", "metric": "spa_p", "op": "<=", "value": 1.0},
             {"window": "PRE_DEV", "metric": "sharpe", "op": ">=", "ref": "b1.sharpe", "plus": -10},
             {"window": "DEV", "metric": "speed_limit_pass", "op": "==", "value": 1}],
}


def write_prereg(path: Path, fm: dict, body: str = "# prose\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n" + yaml.safe_dump(fm, sort_keys=False) + "---\n" + body)
    return path


# ====================================================================== synthetic data + fake provider
def _panels(start="1988-01-04", end="2022-12-30", seed=3, sym="SPY") -> Panels:
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    vol = 0.01 * np.exp(np.cumsum(rng.normal(0, 0.05, len(idx))).clip(-1, 1))     # clustered volatility
    r = rng.normal(0.0003, 1, len(idx)) * vol
    px = 100 * np.cumprod(1 + r)
    cash = 100 * np.cumprod(np.full(len(idx), 1 + 0.02 / 252))
    o = np.r_[px[0], px[:-1]] * (1 + rng.normal(0, 0.001, len(idx)))
    spy = pd.DataFrame({"open": o, "high": np.maximum(o, px), "low": np.minimum(o, px), "close": px,
                        "volume": 1e6}, index=idx)
    csh = pd.DataFrame({"open": cash, "high": cash, "low": cash, "close": cash, "volume": 0.0}, index=idx)
    fields = {f: pd.DataFrame({sym: spy[f], "CASH": csh[f]}) for f in FIELDS}
    return Panels(**fields, benchmark=spy, meta={"calendar": idx})


class FakeProvider:
    def __init__(self, leak_holdout: bool = False):
        self.full = _panels(end="2023-06-30" if leak_holdout else "2022-12-30")
        self.leak = leak_holdout

    def longhist(self, symbols, end, extend):
        d = self.full if self.leak else self.full.clip(end=end)
        d.meta = {"calendar": d.index}
        return d.select(list(symbols))

    def country(self, country, end, extend):
        d = _panels(seed=sum(map(ord, country)), sym=country).clip(end=end)
        return replace(d, meta={"calendar": d.index})

    def alpaca(self, n):
        raise AssertionError("not used")

    def deep(self, end):
        raise AssertionError("not used")


# ====================================================================== git sandbox
def _git(repo: Path, *a: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, env=env, check=True).stdout


@pytest.fixture(autouse=True)
def _restore_research_only(monkeypatch):
    """The runner sets ALPHA_BOT_RESEARCH_ONLY=1 for its process; undo it after each test so other test modules'
    broker tests aren't locked."""
    monkeypatch.setenv(RR.RESEARCH_ONLY_ENV, "0")


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "init")
    rd = repo / "research"
    rd.mkdir()
    monkeypatch.setenv(RR.RESEARCH_ONLY_ENV, "0")     # restored after the test (the runner sets it to 1)
    monkeypatch.delenv("ALPHA_BOT_RETURNS_DIR", raising=False)

    def commit(path: Path, msg="prereg"):
        _git(repo, "add", str(path))
        _git(repo, "commit", "-q", "-m", msg)

    def runner(path: Path, provider=None, **kw) -> RR.Runner:
        return RR.Runner(path, provider=provider or FakeProvider(), registry=rd / "trials.csv", research_dir=rd,
                         repo=repo, log=lambda _m: None, spa_boot=200, check_code=False, **kw)

    return {"repo": repo, "rd": rd, "commit": commit, "runner": runner}


# ====================================================================== schema
def test_valid_front_matter_parses_with_defaults(tmp_path):
    pr = P.parse(write_prereg(tmp_path / "a.md", BASE))
    assert pr.id == "t-crash" and pr.free_params == ("v_hi",) and pr.base_bps == 5.0
    dev, pre = pr.windows
    assert dev.name == "DEV" and dev.start == pd.Timestamp("2016-01-01") and dev.end == pd.Timestamp("2022-12-31")
    assert dev.bps == (5.0, 10.0) and pre.start == pd.Timestamp("1995-01-03") and pre.end.year == 2015
    assert pr.sha256 == P.file_sha256(tmp_path / "a.md")
    assert P.validate(tmp_path / "a.md") == []


@pytest.mark.parametrize("patch, needle", [
    ({"free_params": ["v_hi", "v_target", "vol_window", "band"]}, "4 > 3 free parameters"),
    ({"windows": [{"name": "DEV", "end": "2023-03-01"}]}, "holdout"),
    ({"windows": ["HOLDOUT"]}, "not allowed"),
    ({"windows": [{"name": "PRE_DEV", "start": "1995-01-03", "end": "2024-01-01"}]}, "holdout"),
    ({"params": {"cash_symbol": "CASH", "until": "2024-05-01"}}, "inside the locked holdout"),
    ({"costs": {"base_bps": 2}}, "≥ 5 bps"),
    ({"strategy": "os:system"}, "alpha_bot.strategies"),
    ({"bogus": 1}, "unknown keys"),
    ({"bars": [{"window": "DEV", "metric": "alpha_magic", "op": ">", "value": 0}]}, "metric 'alpha_magic'"),
    ({"bars": [{"window": "DEV", "metric": "sharpe", "op": ">", "ref": "zz.sharpe"}]}, "ref"),
    ({"bars": [{"window": "INTL", "metric": "sharpe", "op": ">", "value": 0}]}, "not in this prereg"),
    ({"kind": "trial"}, "must include"),            # BASE has SPA + speed limit bars: drop them below
    ({"kind": "rerun"}, "rerun_of"),
    ({"benchmark": "QQQ"}, "only SPY"),
    ({"data": {"source": "alpaca_universe", "universe_size": 500}}, "only the DEV window"),
    ({"data": {"source": "alpaca_universe", "universe_tag": "v9"}}, "data.universe_tag"),
    ({"data": {"source": "alpaca_universe", "delisting": "crsp"}}, "data.delisting"),
])
def test_schema_refusals(tmp_path, patch, needle):
    fm = {**BASE, **patch}
    if patch.get("kind") == "trial":
        fm["bars"] = [b for b in BASE["bars"] if b["metric"] not in ("spa_p",)]
    errs = P.validate(write_prereg(tmp_path / "x.md", fm))
    assert errs and any(needle in e for e in errs), errs


def test_alpaca_universe_accepts_survivorship_keys(tmp_path):
    fm = {**BASE, "windows": [w for w in BASE["windows"] if (w if isinstance(w, str) else w["name"]) == "DEV"],
          "data": {"source": "alpaca_universe", "universe_size": 500, "universe_tag": "v2", "delisting": "edgar"}}
    fm["bars"] = [b for b in BASE["bars"] if b.get("window", "DEV") == "DEV"]
    errs = P.validate(write_prereg(tmp_path / "v2.md", fm))
    assert not any("data" in e for e in errs), errs


def test_load_research_panels_rejects_unknown_delisting_rule():
    from alpha_bot.backtest.research import load_research_panels
    with pytest.raises(ValueError):
        load_research_panels(500, delisting="crsp")


def test_missing_front_matter_and_missing_keys(tmp_path):
    p = tmp_path / "plain.md"
    p.write_text("# just prose\n")
    with pytest.raises(P.PreregError, match="no front-matter"):
        P.parse(p)
    fm = {k: v for k, v in BASE.items() if k != "bars"}
    assert any("missing required key 'bars'" in e for e in P.validate(write_prereg(tmp_path / "m.md", fm)))


def test_template_and_proof_prereg_front_matter():
    tmpl = REPO / "research" / "prereg" / "TEMPLATE.md"
    raw, _ = P.split_front_matter(tmpl.read_text())
    assert raw["schema"] == 1 and "bars" in raw          # the template carries the block (placeholders invalid)
    assert P.validate(REPO / "research" / "prereg" / "rerun_r6_1_crash_only.md") == []


# ====================================================================== refusals
def test_uncommitted_prereg_is_refused_and_nothing_logged(sandbox):
    p = write_prereg(sandbox["repo"] / "research" / "prereg" / "a.md", BASE)
    with pytest.raises(RR.RunnerRefused, match="not committed"):
        sandbox["runner"](p).run()
    sandbox["commit"](p)
    p.write_text(p.read_text() + "\nlate edit\n")
    with pytest.raises(RR.RunnerRefused, match="uncommitted changes"):
        sandbox["runner"](p).run()
    assert not (sandbox["rd"] / "trials.csv").exists()


def test_prereg_outside_git_is_refused(tmp_path):
    p = write_prereg(tmp_path / "loose" / "a.md", BASE)
    with pytest.raises(RR.RunnerRefused, match="git"):
        RR.Runner(p, provider=FakeProvider(), research_dir=tmp_path, check_code=False, log=lambda _m: None).run()


def test_holdout_window_refused_before_any_data(sandbox):
    p = write_prereg(sandbox["repo"] / "research" / "prereg" / "h.md",
                     {**BASE, "windows": [{"name": "DEV", "end": "2023-06-30"}]})
    sandbox["commit"](p)
    with pytest.raises(P.PreregError, match="holdout"):
        sandbox["runner"](p).run()


def test_data_reaching_the_holdout_is_refused(sandbox):
    """Even if a loader leaked 2023+ rows, no non-DEV window may see them (DEV is hard-clipped by run_dev)."""
    fm = {**BASE, "windows": [{"name": "PRE_DEV", "start": "1995-01-03"}],
          "bars": [{"window": "PRE_DEV", "metric": "sharpe", "op": ">", "value": -9}]}
    p = write_prereg(sandbox["repo"] / "research" / "prereg" / "leak.md", fm)
    sandbox["commit"](p)
    with pytest.raises(RR.RunnerRefused, match="holdout"):
        sandbox["runner"](p, FakeProvider(leak_holdout=True)).run()
    assert not (sandbox["rd"] / "trials.csv").exists()


def test_more_than_three_free_params_refused(sandbox):
    p = write_prereg(sandbox["repo"] / "research" / "prereg" / "f.md",
                     {**BASE, "free_params": ["v_hi", "v_target", "vol_window", "band"]})
    sandbox["commit"](p)
    with pytest.raises(P.PreregError, match="free parameters"):
        sandbox["runner"](p).run()


def test_unknown_params_and_non_strategy_refused(sandbox):
    p = write_prereg(sandbox["repo"] / "research" / "prereg" / "u.md", {**BASE, "params": {"nope": 1}})
    sandbox["commit"](p)
    with pytest.raises(RR.RunnerRefused, match="unknown params"):
        sandbox["runner"](p).run()
    p2 = write_prereg(sandbox["repo"] / "research" / "prereg" / "u2.md",
                      {**BASE, "strategy": "alpha_bot.strategies.signal:market_trend_filter"})
    sandbox["commit"](p2)
    with pytest.raises(RR.RunnerRefused, match="SignalStrategy"):
        sandbox["runner"](p2).run()


# ====================================================================== end to end
def test_end_to_end_run_logs_gates_verdict_and_refuses_edits_after_the_run(sandbox):
    fm = {**BASE, "plateau": True}
    p = write_prereg(sandbox["repo"] / "research" / "prereg" / "e2e.md", fm)
    sandbox["commit"](p)
    res = sandbox["runner"](p).run()
    assert os.environ[RR.RESEARCH_ONLY_ENV] == "1"                  # the run locked the broker
    rows = list(csv.DictReader((sandbox["rd"] / "trials.csv").open()))
    # DEV: 5 bps (main, 2 plateau, b1) + 10 bps stress (main, 2 plateau, b1); PRE_DEV: main + b1 at 5 and 10
    assert len(rows) == 12 and res["rows_logged"] == 12
    kinds = [(r["strategy"], r["kind"], r["slippage_bps"]) for r in rows]
    assert kinds.count(("spy_crash_only", "exploration", "5.0")) == 3            # main + 2 plateau neighbours
    assert all(k == "rerun" for s, k, _ in kinds if s == "spy_voltarget")        # comparators never count
    assert ("spy_crash_only", "robustness_predev", "5.0") in kinds and ("spy_crash_only", "stress", "10.0") in kinds
    assert all("[family:t_crash]" in r["notes"] and f"[prereg:t-crash@{res['prereg_sha256'][:12]}]" in r["notes"]
               for r in rows)
    assert all(r["period_end"] <= "2022-12-31" for r in rows) and all(r["returns_hash"] for r in rows)
    assert res["gates"]["n_trials"] == 8                              # true registry N after logging
    spa = res["gates"]["spa"]["DEV"]
    assert spa["p"] is not None and len(spa["members"]) == 4          # main + 2 plateau + b1
    main_dev = next(r for r in res["runs"] if r["label"] == "main" and r["window"] == "DEV" and r["bps"] == 5)
    assert main_dev["metrics"]["dsr"] is not None and main_dev["metrics"]["psr_excess"] is not None
    assert res["verdict"] in ("PASS", "FAIL") and len(res["bars"]) == len(BASE["bars"]) + 1   # + plateau bar
    assert res["bars"][2]["ok"]                                       # sharpe >= b1 - 10: always true
    assert (sandbox["rd"] / "results" / "t-crash.md").read_text().startswith("# Research result: `t-crash`")
    saved = json.loads((sandbox["rd"] / "results" / "t-crash.json").read_text())
    assert saved["verdict"] == res["verdict"] and saved["prereg_commit"]
    reg = list(csv.DictReader((sandbox["rd"] / "prereg_runs.csv").open()))
    assert reg[0]["id"] == "t-crash" and reg[0]["sha256"] == res["prereg_sha256"] and reg[0]["runs"] == "1"

    # identical re-run: deterministic, every row kind="rerun", registry match reproduced
    res2 = sandbox["runner"](p).run()
    rows2 = list(csv.DictReader((sandbox["rd"] / "trials.csv").open()))[12:]
    assert len(rows2) == 12 and all(r["kind"] == "rerun" for r in rows2)
    assert res2["reproduced"] is True and res2["gates"]["n_trials"] == 8
    assert [r["metrics"]["sharpe"] for r in res2["runs"]] == [r["metrics"]["sharpe"] for r in res["runs"]]
    assert res2["gates"]["spa"]["DEV"]["p"] == res["gates"]["spa"]["DEV"]["p"]

    # edited after its first run (even if committed): refused, nothing logged
    p.write_text(p.read_text().replace("# prose", "# prose, tweaked after seeing the result"))
    sandbox["commit"](p, "edit")
    n = len(list(csv.DictReader((sandbox["rd"] / "trials.csv").open())))
    with pytest.raises(RR.RunnerRefused, match="edited after its first run"):
        sandbox["runner"](p).run()
    assert len(list(csv.DictReader((sandbox["rd"] / "trials.csv").open()))) == n


@pytest.mark.parametrize("window, bar, needle", [
    ({"name": "INTL"}, {"window": "INTL", "metric": "spa_p", "op": "<=", "value": 0.1}, "spa_p in INTL"),
    ({"name": "DEEPHIST", "start": "1928-01-31", "end": "1960-12-31"},
     {"window": "DEEPHIST", "metric": "spa_p_volmatched", "op": "<=", "value": 0.1}, "spa_p_volmatched in DEEPHIST"),
    ({"name": "DEEPHIST"}, {"window": "DEEPHIST", "metric": "speed_limit_pass", "op": "==", "value": 1},
     "speed_limit_pass in DEEPHIST"),
    ({"name": "DEEPHIST"}, {"window": "DEEPHIST", "metric": "psr_excess", "op": ">=", "value": 0.8}, "psr_excess"),
    ({"name": "DEEPHIST"}, {"window": "DEEPHIST", "metric": "sharpe", "op": ">", "ref": "b1.dsr"}, "dsr in DEEPHIST"),
])
def test_bars_the_runner_never_computes_are_refused(tmp_path, window, bar, needle):
    """A bar on a metric the runner never computes in that window (no SPA on INTL/DEEPHIST; no PSR/DSR/speed limit
    on DEEPHIST) would be a guaranteed FAIL: the schema refuses it, so the engineer fixes the prereg before
    committing it (queue entry r31-oos has INTL + DEEPHIST windows only)."""
    fm = {**BASE, "windows": ["DEV", window], "bars": [BASE["bars"][0], bar]}
    errs = P.validate(write_prereg(tmp_path / "x.md", fm))
    assert any(needle in e and "could never pass" in e for e in errs), errs


def test_metrics_the_runner_computes_on_intl_and_deephist_still_validate(tmp_path):
    fm = {**BASE, "windows": [{"name": "INTL"}, {"name": "DEEPHIST", "start": "1928-01-31", "end": "1960-12-31"}],
          "comparators": [],
          "bars": [{"window": "INTL", "metric": "sharpe_tbill", "op": ">", "ref": "bench.sharpe_tbill", "min_count": 5},
                   {"window": "INTL", "metric": "speed_limit_pass", "op": "==", "value": 1, "min_count": 7},
                   {"window": "INTL", "metric": "psr_excess", "op": ">=", "value": 0.5},
                   {"window": "DEEPHIST", "metric": "abs_max_drawdown", "op": "<=", "ref": "bench.abs_max_drawdown",
                    "times": 0.7}]}
    assert P.validate(write_prereg(tmp_path / "ok.md", fm)) == []


def test_family_spa_refuses_when_earlier_family_trials_have_no_saved_returns(sandbox, monkeypatch, tmp_path):
    """A fresh venue (GitHub runner, the routine's sandbox) has an empty return store. Without a rebuild, a second
    idea of a family with an SPA bar would get an SPA over a silently smaller family (p biased down): the runner
    refuses before running (nothing logged). Without an SPA bar it runs, and the gate fails closed."""
    first = write_prereg(sandbox["repo"] / "research" / "prereg" / "f1.md", BASE)
    sandbox["commit"](first)
    sandbox["runner"](first).run()                                   # family t_crash: trials with saved returns
    n0 = len(list(csv.DictReader((sandbox["rd"] / "trials.csv").open())))
    empty = tmp_path / "fresh_runner_returns"
    empty.mkdir()
    monkeypatch.setenv("ALPHA_BOT_RETURNS_DIR", str(empty))          # the new venue: no saved series

    second = write_prereg(sandbox["repo"] / "research" / "prereg" / "f2.md", {**BASE, "id": "t-crash-two"})
    sandbox["commit"](second)
    with pytest.raises(RR.RunnerRefused, match="no saved return series on this venue"):
        sandbox["runner"](second, rebuild_family=False).run()
    assert len(list(csv.DictReader((sandbox["rd"] / "trials.csv").open()))) == n0      # nothing logged
    monkeypatch.delenv("ALPHA_BOT_RETURNS_DIR")                       # back on the venue that has them
    assert sandbox["runner"](second).family_returns_missing(P.parse(second)) == []
    monkeypatch.setenv("ALPHA_BOT_RETURNS_DIR", str(empty))

    # another spec (else its own saved series would share f1's content hashes and refill the store)
    no_spa = {**BASE, "id": "t-crash-three", "params": {"cash_symbol": "CASH", "band": 0.2},
              "bars": [b for b in BASE["bars"] if b["metric"] != "spa_p"]}
    third = write_prereg(sandbox["repo"] / "research" / "prereg" / "f3.md", no_spa)
    sandbox["commit"](third)
    res = sandbox["runner"](third, rebuild_family=False).run()
    dev = res["gates"]["spa"]["DEV"]
    assert dev["p"] is None and "fail closed" in dev["why"] and dev["missing"]
    assert "had no saved returns here" in (sandbox["rd"] / "results" / "t-crash-three.md").read_text()


def test_family_returns_are_rebuilt_from_committed_preregs_on_a_fresh_venue(sandbox, monkeypatch, tmp_path):
    """The routine's sandbox starts empty every day: the runner re-executes the earlier family members' own,
    unchanged preregs, stores a series only if it reproduces the registry hash bit for bit, logs nothing for them,
    and then runs the new prereg with the complete family SPA."""
    first = write_prereg(sandbox["repo"] / "research" / "prereg" / "f1.md", BASE)
    sandbox["commit"](first)
    r1 = sandbox["runner"](first).run()
    monkeypatch.setenv("ALPHA_BOT_RETURNS_DIR", str(tmp_path / "day1"))
    second = write_prereg(sandbox["repo"] / "research" / "prereg" / "f2.md",
                          {**BASE, "id": "t-crash-two", "params": {"cash_symbol": "CASH", "band": 0.2}})
    sandbox["commit"](second)
    n0 = len(list(csv.DictReader((sandbox["rd"] / "trials.csv").open())))
    runs0 = (sandbox["rd"] / "prereg_runs.csv").read_text()
    res = sandbox["runner"](second).run()
    rb = res["family_rebuild"]
    assert rb["rebuilt"] and not rb["unresolved"] and {x["prereg"] for x in rb["rebuilt"]} == {"t-crash"}
    want = {r["returns_hash"] for r in r1["runs"]}
    assert {x["returns_hash"] for x in rb["rebuilt"]} <= want
    assert all((tmp_path / "day1" / f"{h}.parquet").is_file() for h in want)   # the whole family is back
    rows = list(csv.DictReader((sandbox["rd"] / "trials.csv").open()))
    assert len(rows) == n0 + res["rows_logged"]                                  # only the new prereg's rows
    assert all("[prereg:t-crash-two@" in r["notes"] for r in rows[n0:])
    assert (sandbox["rd"] / "prereg_runs.csv").read_text().startswith(runs0.rstrip("\n").split("\n")[0])
    dev = res["gates"]["spa"]["DEV"]
    assert dev["p"] is not None and not dev["missing"] and any(m.startswith("registry:") for m in dev["members"])

    # a member prereg edited after its run can't be trusted to rebuild: unresolved, and the SPA bar refuses
    monkeypatch.setenv("ALPHA_BOT_RETURNS_DIR", str(tmp_path / "day2"))
    first.write_text(first.read_text().replace("# prose", "# prose, edited"))
    sandbox["commit"](first, "edit")
    third = write_prereg(sandbox["repo"] / "research" / "prereg" / "f3.md",
                         {**BASE, "id": "t-crash-three", "params": {"cash_symbol": "CASH", "band": 0.3}})
    sandbox["commit"](third)
    rr = sandbox["runner"](third)
    with pytest.raises(RR.RunnerRefused, match="did not reproduce them"):
        rr.run()
    assert any("differs" in u["why"] for u in rr.rebuild_report["unresolved"])


def test_venue_label(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv(RR.VENUE_ENV, "routine_sandbox")
    assert RR.venue() == "routine_sandbox"
    monkeypatch.setenv(RR.VENUE_ENV, "Bad Venue; rm")
    assert RR.venue() == "github_actions"
    monkeypatch.delenv(RR.VENUE_ENV)
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert RR.venue() == "local"


def test_intl_window_counts_countries(sandbox):
    fm = {**BASE, "windows": [{"name": "INTL", "countries": ["EWJ", "EWG", "EWU"]}], "comparators": [],
          "bars": [{"window": "INTL", "metric": "sharpe", "op": ">", "value": -99, "min_count": 2},
                   {"window": "INTL", "metric": "sharpe", "op": ">", "value": 99, "min_count": 1}]}
    p = write_prereg(sandbox["repo"] / "research" / "prereg" / "intl.md", fm)
    sandbox["commit"](p)
    res = sandbox["runner"](p).run()
    assert [b["ok"] for b in res["bars"]] == [True, False] and res["verdict"] == "FAIL"
    assert {r["country"] for r in res["runs"]} == {"EWJ", "EWG", "EWU"}
    assert all(r["kind"] == "robustness_intl" for r in res["runs"])


def test_dry_run_checks_everything_and_logs_nothing(sandbox):
    p = write_prereg(sandbox["repo"] / "research" / "prereg" / "d.md", BASE)
    sandbox["commit"](p)
    out = sandbox["runner"](p).run(dry_run=True)
    assert out["valid"] and out["windows"] == ["DEV", "PRE_DEV"] and not out["would_be_rerun"]
    assert not (sandbox["rd"] / "trials.csv").exists()


def test_cli_refusal_exit_code(tmp_path, capsys):
    p = write_prereg(tmp_path / "a.md", {**BASE, "windows": ["HOLDOUT"]})
    assert RR.main(["validate", str(p)]) == 2
    assert RR.main(["run", str(p)]) == 3
    assert "REFUSED" in capsys.readouterr().err


# ====================================================================== RESEARCH_ONLY broker lock
class _Client:
    def __init__(self):
        self.calls = []

    def submit_order(self, req):
        self.calls.append("submit")
        return {"id": "x"}

    def cancel_order_by_id(self, oid):
        self.calls.append("cancel")


def test_research_only_lock_blocks_submit_and_cancel(monkeypatch):
    from alpha_bot.config import load_settings
    from alpha_bot.core.types import OrderRequest, Side
    from alpha_bot.execution.alpaca_broker import AlpacaBroker, ResearchOnlyRefused, research_only

    c = _Client()
    b = AlpacaBroker(load_settings({}), client=c, sleep=lambda s: None)
    order = OrderRequest("SPY", 1, Side.BUY, "opg", "ab-x")
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_ONLY", "1")
    assert research_only()
    with pytest.raises(ResearchOnlyRefused):
        b.submit_order(order)
    with pytest.raises(ResearchOnlyRefused):
        b.cancel_order("abc")
    assert c.calls == []                                   # the client was never reached
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_ONLY", "0")
    assert b.submit_order(order) == "x"
    b.cancel_order("abc")
    assert c.calls == ["submit", "cancel"]


def test_runner_cli_sets_research_only(monkeypatch, tmp_path):
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_ONLY", "0")
    RR.main(["validate", str(write_prereg(tmp_path / "a.md", BASE))])
    assert os.environ["ALPHA_BOT_RESEARCH_ONLY"] == "1"


# ====================================================================== research-run.yml
def _wf():
    return yaml.safe_load(WF.read_text())


def test_research_workflow_guard_first_research_only_and_never_main():
    wf = _wf()
    on = wf[True]
    assert set(on) == {"workflow_dispatch"} and set(on["workflow_dispatch"]["inputs"]) == {"prereg", "ref"}
    assert wf["env"]["ALPHA_BOT_RESEARCH_ONLY"] == "1"
    assert list(wf["jobs"]) == ["research", "publish"]
    job = wf["jobs"]["research"]
    pub = wf["jobs"]["publish"]
    steps = job["steps"]
    # 1st: trusted checkout of the default branch; 2nd: the guard (no install before it)
    assert steps[0]["uses"].startswith("actions/checkout") and "default_branch" in steps[0]["with"]["ref"]
    g = steps[1]
    assert g["name"] == "Budget guard" and g["id"] == "budget" and g["working-directory"] == "trusted"
    assert "--job research" in g["run"] and "--config config/budget.yml" in g["run"] and "--github-output" in g["run"]
    for s in steps[2:]:
        assert "steps.budget.outputs.run == 'true'" in str(s.get("if", "")), s.get("name", s.get("uses"))
    run = next(s for s in steps if s.get("id") == "run")
    assert run["env"]["ALPHA_BOT_RESEARCH_ONLY"] == "1" and "alpha_bot.research.runner run" in run["run"]
    assert run["run"].count("ALPHA_BOT_RESEARCH_ONLY=1") == 2 and "env -u SLOT_KEY -u SLOT_SECRET" in run["run"]
    # secrets only in the runner step, and the Alpaca keys reach the runner only for alpaca_universe preregs
    for s in [*steps, *pub["steps"]]:
        if s is not run:
            # only the minute guard's read-only Actions-usage token may appear outside the runner step
            assert "secrets." not in json.dumps(s).replace("${{ secrets.ACCOUNT_ACTIONS_TOKEN }}", ""), s.get("name")
    for k in ("SLOT_KEY", "SLOT_SECRET"):
        v = run["env"][k]
        assert v.startswith("${{ steps.src.outputs.alpaca == 'true' && secrets.") and v.endswith("|| '' }}")
    src = next(s for s in steps if s.get("id") == "src")
    assert steps.index(src) < steps.index(run) and "alpaca_universe" in src["run"]
    work = next(s for s in steps if s.get("with", {}).get("path") == "work")
    assert work["with"]["ref"] == "${{ inputs.ref }}" and work["with"]["fetch-depth"] == 0
    assert work["with"]["persist-credentials"] is False                 # branch code never sees a push token
    # branch code runs with a read-only token; the push happens in a fresh job that runs no branch code
    assert job["permissions"] == {"contents": "read", "actions": "read"}
    assert pub["permissions"] == {"contents": "write"} and pub["needs"] == "research"
    assert "needs.research.outputs.rc == '0'" in pub["if"]
    assert not any("pip install" in s.get("run", "") or "python" in s.get("run", "") for s in pub["steps"])
    assert any(s.get("uses", "").startswith("actions/download-artifact") for s in pub["steps"])
    # results go back to the research branch only; the default branch is refused twice (validate + push)
    text = WF.read_text()
    push_lines = [ln for ln in text.splitlines() if "git push" in ln]
    assert push_lines and all('HEAD:refs/heads/$REF' in ln for ln in push_lines)
    assert "push origin main" not in text and "HEAD:main" not in text
    val = next(s for s in steps if s.get("name") == "Validate inputs")
    val2 = next(s for s in pub["steps"] if s.get("name") == "Validate inputs")
    commit = next(s for s in pub["steps"] if s.get("name", "").startswith("Commit results"))
    for s in (val, val2, commit):
        assert 'main|master|"$DEFAULT"' in s["run"]
    assert "research/prereg/" in val["run"]
    assert any(s.get("uses", "").startswith("actions/upload-artifact") for s in steps)
    # never trades: no engine / broker entry points in the workflow
    assert "alpha_bot.execution" not in text and "--execute" not in text
    assert wf["permissions"] == {"contents": "read"}


def test_research_workflow_timeout_matches_the_budget_estimate():
    from alpha_bot.ops import budget as B

    task = next(t for t in B.load_tasks(REPO / "config" / "budget.yml") if t["name"] == B.RESEARCH_TASK)
    assert task["enabled"] is True and task["workflow"] == "research-run.yml"       # on since 2026-11-02 (surplus only)
    job = _wf()["jobs"]["research"]
    assert job["timeout-minutes"] <= B.OVERRUN * B.task_cost(task, 0) + 1e-9
    g = job["steps"][1]["run"]
    assert f"--cost {task['cost_minutes']:.0f}" in g
    assert B.task_enabled((REPO / "config" / "budget.yml").read_text(), B.RESEARCH_TASK) is True
