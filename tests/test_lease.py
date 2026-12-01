"""Per-slot leases on paper-reports (ops/lease.py; pre-flight review 2026-11-02, M5).

Before: a GitHub run and the Mac fallback trading the same slot at the same time both pushed state/<slot>/ and
reports/<slot>/runs.log from the same base; the second pusher's rebase conflicted and its whole commit was thrown
away (GitHub: push_paper_reports.sh exit 1; the fallback: dropped as a patch). Now the second runner sees the
first's lease and does nothing, in either order of arrival, so no run's state is lost and no unknown-order halt
follows. The GitHub side is driven exactly as the workflow drives it (lease CLI, engine, lease release,
scripts/push_paper_reports.sh); orders go only to FakeBroker through LiveEngine.run.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys as _sys
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_bot.execution.fake import FakeBroker, FakeData, weekday_sessions
from alpha_bot.execution.live import LiveConfig, LiveEngine
from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import fallback as fb
from alpha_bot.ops import lease

NY = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[1]
CFG = load_slots()
FRI, MON, TUE = date(2026, 10, 30), date(2026, 11, 2), date(2026, 11, 3)
SLOT1_KEYS = {"ALPACA_API_KEY": "k1", "ALPACA_SECRET_KEY": "s1"}
GH = "github:42.1:slot1"
# Like the other fallback git drills: the fallback runs only on Jeff's Mac.
MAC_ONLY = pytest.mark.skipif(_sys.platform != "darwin", reason="fallback git-race drill: macOS only")


@pytest.fixture(autouse=True)
def _no_github_api(monkeypatch):
    monkeypatch.setattr(fb, "github_checker", lambda *a, **k: (lambda workflow: False))


def at(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), NY)


def sess(d: date) -> fb.Session:
    return fb.Session(d, at(d, 9, 30), at(d, 16, 0))


def cal(*days: date):
    rows = [sess(d) for d in days]
    return lambda a, b: [s for s in rows if a <= s.date <= b]


def _git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       capture_output=True, text=True)
    if check and p.returncode:
        raise AssertionError(f"git {args}: {p.stderr}")
    return p


@pytest.fixture
def remote(tmp_path):
    bare = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", str(bare)], check=True)
    seed = tmp_path / "seed"
    subprocess.run(["git", "init", "-q", "-b", "paper-reports", str(seed)], check=True)
    (seed / "reports/slot1").mkdir(parents=True)
    (seed / "reports/slot1/runs.log").write_text("2026-10-30T08:50:00-04:00 buy_and_hold dry-run ok: x\n")
    (seed / "health.json").write_text("{}")
    _git(seed, "add", "-A")
    _git(seed, "commit", "-qm", "init")
    _git(seed, "remote", "add", "origin", str(bare))
    _git(seed, "push", "-q", "origin", "paper-reports")
    return bare


def _clone(bare: Path, dst: Path) -> Path:
    subprocess.run(["git", "clone", "-q", "--branch", "paper-reports", str(bare), str(dst)], check=True)
    return dst


def _remote_file(bare: Path, rel: str) -> str | None:
    p = subprocess.run(["git", "--git-dir", str(bare), "show", f"paper-reports:{rel}"], capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else None


def _remote_log(bare: Path) -> str:
    return subprocess.run(["git", "--git-dir", str(bare), "log", "--format=%s", "paper-reports"],
                          capture_output=True, text=True, check=True).stdout


# ---------------------------------------------------------------- the workflow's steps, as paper-trade.yml runs them
def gh_claim(clone: Path, now: datetime, key: str = "slot1", holder: str = GH) -> bool:
    out = clone.parent / f"{clone.name}-github-output.txt"
    out.write_text("")
    with patch.dict(os.environ, {"GITHUB_OUTPUT": str(out), "LEASE_SLEEP_S": "0"}):
        assert lease.main(["claim", "--root", str(clone), "--key", key, "--holder", holder, "--ttl-min", "30",
                           "--github-output", "--now", now.isoformat()]) == 0
    txt = out.read_text()
    assert txt.strip() in ("run=true", "run=false"), txt
    return "run=false" not in txt


def gh_commit(clone: Path, now: datetime, key: str = "slot1", holder: str = GH) -> subprocess.CompletedProcess:
    lease.main(["release", "--root", str(clone), "--key", key, "--holder", holder, "--now", now.isoformat()])
    return subprocess.run(["bash", str(REPO / "scripts/push_paper_reports.sh"), f"paper: {key}", "state", "reports",
                           "alerts", "leases"], cwd=clone, capture_output=True, text=True,
                          env={**os.environ, "PUSH_SLEEP_S": "0"})


# ---------------------------------------------------------------- engine world
SESSIONS = weekday_sessions(date(2025, 6, 2), date(2026, 11, 13))


@pytest.fixture
def bars():
    idx = pd.DatetimeIndex(SESSIONS)
    out = {}
    for i, s in enumerate(["SPY", "AAA", "BBB"]):
        rng = np.random.default_rng(i)
        c = pd.Series([500.0, 50.0, 80.0][i] * np.cumprod(1 + 0.0003 + 0.01 * rng.standard_normal(len(idx))),
                      index=idx)
        o = c.shift(1).fillna(c.iloc[0]) * 1.001
        out[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                               "volume": 1e6})
    return out


def _broker(bars) -> FakeBroker:
    b = FakeBroker(cash=100_000.0)
    b.set_close({s: float(df["close"].loc[:pd.Timestamp(FRI)].iloc[-1]) for s, df in bars.items()})
    return b


def _engine(broker, data, root: Path, when: datetime, slot: str = "slot1"):
    cfg = LiveConfig(strategy="buy_and_hold", params={}, execute=True, state_dir=root / "state" / slot,
                     report_dir=root / "reports" / slot, slot=slot, retry_wait_s=0.0)
    broker.now = when
    with patch.dict(os.environ, {"ALPHA_BOT_KILL_SWITCH": ""}):
        return LiveEngine(cfg, broker, data, log=None).run()


def _settle(broker, bars, d: date) -> None:
    broker.fill_at_open({s: float(df.at[pd.Timestamp(d), "open"]) for s, df in bars.items()})
    broker.set_close({s: float(df.at[pd.Timestamp(d), "close"]) for s, df in bars.items()})


def _no_duplicate_ids(broker) -> None:
    ids = Counter(o.client_order_id for o in broker.submitted)
    assert all(n == 1 for n in ids.values()), [k for k, n in ids.items() if n > 1]


def _paths(tmp_path: Path) -> fb.Paths:
    return fb.Paths(home=tmp_path / "home", python=Path("/py"), log_file=tmp_path / "logs/fallback.log",
                    env_file=tmp_path / ".env", code_dir=REPO)


def _tuesday_is_clean(remote: Path, tmp_path: Path, broker, data, bars) -> None:
    """The next morning's run reconciles against what survived on paper-reports: no unknown order, no halt."""
    _settle(broker, bars, MON)
    tue = _engine(broker, data, _clone(remote, tmp_path / "tuesday"), at(TUE, 8, 52))
    assert tue["status"] in ("ok", "noop"), tue.get("checks")
    assert not tue.get("reconciliation", {}).get("unknown_orders")
    _no_duplicate_ids(broker)


# ====================================================================== pure rules
def test_verdict_rules():
    now = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
    live = {"holder": "github:1.1:slot1", "acquired": "2026-11-02T13:55:00+00:00",
            "expires": "2026-11-02T14:25:00+00:00", "released": None}
    assert lease.verdict(None, "me", now) == (True, "free")
    assert lease.verdict(live, "github:1.1:slot1", now) == (True, "ours")
    assert lease.verdict(live, "me", now)[0] is False
    assert lease.verdict({**live, "released": "2026-11-02T13:59:00+00:00"}, "me", now)[0] is True
    assert lease.verdict(live, "me", now + timedelta(minutes=26))[0] is True          # expired: holder died
    assert lease.verdict(live, "me", now, alive=lambda c: False)[0] is True         # GitHub: not running any more
    assert lease.verdict(live, "me", now, alive=lambda c: None)[0] is False         # unknown: respect it
    assert lease.verdict({**live, "expires": "garbage"}, "me", now)[0] is True
    with pytest.raises(ValueError):
        lease.path(Path("."), "../state")


def _mac_claim(clone: Path, now: datetime, holder: str, github_running: bool) -> bool:
    """The fallback's claim (lease.claim + its alive rule: a github: holder lives only while the API sees it)."""
    git = lease._git_in(clone)
    r = lease.claim(clone, ["slot1"], holder, ttl=timedelta(minutes=40), git=git,
                    resync=lease._resync(git, "paper-reports", "origin"), now=lambda: now, sleep=lambda s: None,
                    alive=lambda c: github_running if str(c.get("holder")).startswith("github:") else False)["slot1"]
    return r.status != "held"


def test_same_base_two_claimers_exactly_one_wins_either_order(remote, tmp_path):
    for first in ("github:1.1:slot1", "fallback:9@y"):
        a, b = _clone(remote, tmp_path / f"a-{first[:3]}"), _clone(remote, tmp_path / f"b-{first[:3]}")
        now = at(MON, 9, 15) + timedelta(hours=1 if first.startswith("f") else 0)   # 2nd round: after the 1st's TTL
        if first.startswith("github"):
            assert gh_claim(a, now, holder=first) is True
            assert _mac_claim(b, now + timedelta(seconds=5), "fallback:9@x", github_running=True) is False
        else:
            assert _mac_claim(a, now, first, github_running=False) is True
            assert gh_claim(b, now + timedelta(seconds=5), holder="github:2.1:slot1") is False
        assert json.loads(lease.path(b, "slot1").read_text())["holder"] == first  # b was re-synced to the remote
        assert not _git(b, "status", "--porcelain").stdout.strip()               # and left clean


def test_claims_of_different_slots_from_the_same_base_both_land(remote, tmp_path):
    a, b = _clone(remote, tmp_path / "a"), _clone(remote, tmp_path / "b")
    now = at(MON, 9, 15)
    assert gh_claim(a, now, key="slot1", holder="github:1.1:slot1")
    assert gh_claim(b, now, key="slot2", holder="github:1.1:slot2")           # rejected once, re-synced, claimed
    assert "slot1" in _remote_file(remote, "leases/slot1.json")
    assert "slot2" in _remote_file(remote, "leases/slot2.json")


def test_released_lease_hands_over_with_the_latest_state(remote, tmp_path):
    a, b = _clone(remote, tmp_path / "a"), _clone(remote, tmp_path / "b")      # b checked out before a ran
    assert gh_claim(a, at(MON, 9, 0))
    (a / "state/slot1").mkdir(parents=True)
    (a / "state/slot1/x.json").write_text('{"last_completed": "2026-11-02"}')
    assert gh_commit(a, at(MON, 9, 5)).returncode == 0
    assert json.loads(_remote_file(remote, "leases/slot1.json"))["released"]
    assert gh_claim(b, at(MON, 9, 10), holder="github:43.1:slot1")
    assert (b / "state/slot1/x.json").exists()                                # the claim brought a's results


def test_remote_unreachable_fails_open(tmp_path):
    c = tmp_path / "c"
    subprocess.run(["git", "init", "-q", "-b", "paper-reports", str(c)], check=True)
    (c / "f").write_text("x")
    _git(c, "add", "-A")
    _git(c, "commit", "-qm", "init")
    _git(c, "remote", "add", "origin", str(tmp_path / "nowhere.git"))
    assert gh_claim(c, at(MON, 9, 0)) is True                                 # run=true: as before the lease
    assert not _git(c, "status", "--porcelain").stdout.strip()


def test_every_trading_job_claims_before_the_engine_and_releases_in_its_commit():
    """paper-trade.yml's paper job and daylab.yml's two labs: claim → engine gated on it → release + push leases."""
    for wf, jobs in (("paper-trade.yml", ("paper",)), ("daylab.yml", ("lab", "lab7"))):
        doc = yaml.safe_load((REPO / ".github/workflows" / wf).read_text())
        for name in jobs:
            steps = doc["jobs"][name]["steps"]
            ids = [s.get("id") for s in steps]
            assert "lease" in ids, (wf, name)
            i = ids.index("lease")
            assert steps[i].get("continue-on-error") is True and "ops.lease claim" in steps[i]["run"]
            assert steps[i]["timeout-minutes"] <= 3                       # review #4: within the job's budget (31.5/33)
            if name == "paper":     # setup ~2 + claim 2 + engine + cache 1 + push 4.5 must fit the job's timeout
                eng = next(s for s in steps if "alpha_bot.execution.live" in (s.get("run") or ""))
                assert 2 + steps[i]["timeout-minutes"] + eng["timeout-minutes"] + 1 + 4.5 <= \
                    doc["jobs"][name]["timeout-minutes"]
            engine = [k for k, s in enumerate(steps) if "alpha_bot.execution." in (s.get("run") or "")
                      and "postopen gate" not in s.get("run", "")]
            commit = [k for k, s in enumerate(steps) if "push_paper_reports.sh" in (s.get("run") or "")]
            assert engine and commit and all(k > i for k in engine + commit)
            for k in engine + commit:
                assert "steps.lease.outputs.run != 'false'" in steps[k]["if"], (wf, name, steps[k]["name"])
            run = steps[commit[0]]["run"]
            assert run.index("ops.lease release") < run.index("push_paper_reports.sh")
            assert " leases" in run.split("push_paper_reports.sh")[1]


# ====================================================================== both orders of arrival, end to end
@MAC_ONLY
def test_github_first_fallback_arrives_mid_run_waits_and_finds_its_results(remote, tmp_path, bars):
    """GitHub's (late / dispatched) run claims slot1 at 09:19 and is trading when the fallback acts at 09:21
    (the gate's Actions API read missed it: it started just after; the claim's fresh read sees it running). The
    fallback sees the lease, waits, re-reads the branch once GitHub pushed, and finds the run done: it runs no
    engine and drops nothing."""
    broker, data = _broker(bars), FakeData(bars)
    gh = _clone(remote, tmp_path / "gh")
    assert gh_claim(gh, at(MON, 9, 19))
    rep = _engine(broker, data, gh, at(MON, 9, 19))
    assert rep["status"] == "ok" and broker.submitted
    n = len(broker.submitted)

    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    calls: list = []
    api: list = []          # Actions API reads: the gate's (missed the run), then the claim's (running)

    def sleep(_s):          # while the fallback waits, GitHub's run finishes: release + push in one commit
        if not calls:
            calls.append("gh")
            assert gh_commit(gh, at(MON, 9, 21)).returncode == 0

    f = fb.Fallback(paths, "morning", now=at(MON, 9, 21), env=SLOT1_KEYS, cfg=CFG, calendar=cal(FRI, MON),
                    runner=lambda argv, *a: 0 if "alpha_bot.execution.live" not in argv else pytest.fail(
                        f"must not run {argv}"), repo=repo, update_code=False,
                    sleep=sleep, github_active=lambda wf: len(api.append(wf) or api) > 1 and not calls)
    res = f.run()
    j = {x.name: x for x in f.jobs}["paper:slot1"]
    assert "paper:slot1" not in res["ran"] and j.action == "present", j.reason
    assert calls == ["gh"] and len(broker.submitted) == n
    assert not list(paths.rejected.rglob("*.patch"))
    lz = json.loads(_remote_file(remote, "leases/slot1.json"))
    assert lz["holder"] == GH and lz["released"]
    assert json.loads(_remote_file(remote, "state/slot1/buy_and_hold.json"))["last_completed"] == str(MON)
    _tuesday_is_clean(remote, tmp_path, broker, data, bars)


@MAC_ONLY
def test_fallback_first_github_arrives_mid_run_does_nothing_then_a_later_run_is_a_clean_noop(remote, tmp_path, bars):
    """The fallback claims slot1 at 09:13 and trades; GitHub's dispatched run (checked out before the claim)
    starts meanwhile: its claim is rejected, it re-syncs, sees the fallback's lease and does nothing (no engine,
    no push, green). The fallback's commit lands whole. GitHub's 13:50 retry later finds the lease released and
    the fallback's state, and its engine places zero new orders; Tuesday reconciles cleanly."""
    broker, data = _broker(bars), FakeData(bars)
    gh = _clone(remote, tmp_path / "gh")                                     # GitHub's checkout: before the claim
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    seen: dict = {}

    def runner(argv, env, cwd, timeout, out):
        if "alpha_bot.execution.live" not in argv:
            return 0
        seen["gh_runs"] = gh_claim(gh, at(MON, 9, 14))                       # GitHub arrives mid-run
        rep = _engine(broker, data, Path(argv[argv.index("--root") + 1]), at(MON, 9, 13))
        return 1 if rep["status"] == "error" else 0

    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=SLOT1_KEYS, cfg=CFG, calendar=cal(FRI, MON),
                    runner=runner, repo=repo, update_code=False, sleep=lambda s: pytest.fail(f"waited {s}s"))
    res = f.run()
    j = {x.name: x for x in f.jobs}["paper:slot1"]
    assert "paper:slot1" in res["ran"] and j.pushed == "pushed", j.pushed
    assert seen["gh_runs"] is False                                          # GitHub skipped the engine
    assert not _git(gh, "status", "--porcelain").stdout.strip()             # and has nothing to push
    assert "paper: slot1" not in _remote_log(remote)
    lz = json.loads(_remote_file(remote, "leases/slot1.json"))
    assert lz["holder"].startswith("fallback:") and lz["released"]
    n = len(broker.submitted)
    assert n >= 1

    # GitHub's 13:50 UTC retry (09:50 ET): a fresh checkout (as every Actions run has; the fallback's lease, TTL 55 min
    # since 2026-12-01, would otherwise still look live in this stale clone) → lease released → claimed, on the
    # fallback's state → zero new orders
    _git(gh, "fetch", "-q", "origin")
    _git(gh, "reset", "-q", "--hard", "origin/paper-reports")
    assert gh_claim(gh, at(MON, 9, 50), holder="github:43.1:slot1")
    assert json.loads((gh / "state/slot1/buy_and_hold.json").read_text())["last_completed"] == str(MON)
    rep = _engine(broker, data, gh, at(MON, 9, 50))
    assert rep["status"] in ("ok", "noop") and len(broker.submitted) == n
    assert gh_commit(gh, at(MON, 9, 51), holder="github:43.1:slot1").returncode == 0
    _tuesday_is_clean(remote, tmp_path, broker, data, bars)


@MAC_ONLY
def test_fallback_takes_over_a_lease_whose_github_run_is_gone(remote, tmp_path, bars):
    """GitHub claimed, then its run died (or its push failed) without releasing. The Actions API shows no run
    in progress, so the fallback takes the lease over instead of waiting out the TTL past its window."""
    broker, data = _broker(bars), FakeData(bars)
    gh = _clone(remote, tmp_path / "gh")
    assert gh_claim(gh, at(MON, 9, 10))
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)

    def runner(argv, env, cwd, timeout, out):
        if "alpha_bot.execution.live" in argv:
            _engine(broker, data, Path(argv[argv.index("--root") + 1]), at(MON, 9, 13))
        return 0

    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=SLOT1_KEYS, cfg=CFG, calendar=cal(FRI, MON),
                    runner=runner, repo=repo, update_code=False, github_active=lambda wf: False,
                    sleep=lambda s: pytest.fail(f"waited {s}s on a dead holder's lease"))
    res = f.run()
    assert "paper:slot1" in res["ran"] and broker.submitted
    assert json.loads(_remote_file(remote, "leases/slot1.json"))["holder"].startswith("fallback:")


# ====================================================================== review fixes (2026-11-03)
def _seed_lease(remote: Path, tmp_path: Path, holder: str, now: datetime, ttl_min: int = 60) -> None:
    c = _clone(remote, tmp_path / f"seed-{holder.replace(':', '-').replace('@', '-')}")
    p = lease.path(c, "slot1")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"key": "slot1", "holder": holder, "acquired": now.isoformat(),
                             "expires": (now + timedelta(minutes=ttl_min)).isoformat(), "released": None}))
    _git(c, "add", "-A")
    _git(c, "commit", "-qm", "lease")
    _git(c, "push", "-q", "origin", "HEAD:paper-reports")


def _fallback(paths, repo, runner, now, **kw):
    return fb.Fallback(paths, "morning", now=now, env=SLOT1_KEYS, cfg=CFG, calendar=cal(FRI, MON), runner=runner,
                       repo=repo, update_code=False, sleep=lambda s: pytest.fail(f"waited {s}s on a dead lease"),
                       **kw)


def _live_runner(broker, data, when):
    def run(argv, env, cwd, timeout, out):
        if "alpha_bot.execution.live" in argv:
            _engine(broker, data, Path(argv[argv.index("--root") + 1]), when)
        return 0
    return run


@MAC_ONLY
def test_a_dead_fallbacks_lease_never_blocks_the_next_fallback(remote, tmp_path, bars):
    """Review #1: a fallback that claimed at 09:12 and died. A running fallback holds the instance lock, so any
    other fallback: lease is a dead process's: taken over at once, not after its 54-85 min TTL."""
    broker, data = _broker(bars), FakeData(bars)
    dead = "fallback:111@20261102T141200Z"
    _seed_lease(remote, tmp_path, dead, at(MON, 9, 12), ttl_min=85)
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    f = _fallback(paths, repo, _live_runner(broker, data, at(MON, 9, 14)), at(MON, 9, 14))
    assert "paper:slot1" in f.run()["ran"] and broker.submitted
    lz = json.loads(_remote_file(remote, "leases/slot1.json"))
    assert lz["holder"].startswith("fallback:") and lz["holder"] != dead and lz["released"]


@MAC_ONLY
def test_a_crashing_job_still_releases_its_lease(remote, tmp_path):
    """Review #1: an exception between the claim and the result commit must not leave the lease held."""
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)

    def boom(argv, env, cwd, timeout, out):
        if "alpha_bot.execution.live" in argv:
            raise RuntimeError("runner crashed")
        return 0

    with pytest.raises(RuntimeError, match="runner crashed"):
        _fallback(paths, repo, boom, at(MON, 9, 14)).run()
    lz = json.loads(_remote_file(remote, "leases/slot1.json"))
    assert lz["holder"].startswith("fallback:") and lz["released"]


@MAC_ONLY
def test_github_status_unknown_counts_a_github_lease_as_stale(remote, tmp_path, bars):
    """Review #3: no gh token / API down. The gate already decided to act (past 09:20), so an unreleased github:
    lease the API can't confirm is treated as stale instead of blocking the morning past its window."""
    broker, data = _broker(bars), FakeData(bars)
    _seed_lease(remote, tmp_path, "github:7.1:slot1", at(MON, 9, 5), ttl_min=30)
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    f = _fallback(paths, repo, _live_runner(broker, data, at(MON, 9, 21)), at(MON, 9, 21),
                  github_active=lambda wf: None)
    assert "paper:slot1" in f.run()["ran"] and broker.submitted


def test_a_github_run_takes_over_an_earlier_github_runs_lease(remote, tmp_path):
    """Review #2: attempt 1 died holding the lease (or its push failed); attempt 2 / a re-dispatch / the 14:45 run
    must trade, not finish green doing nothing. Same-slot GitHub runs are serialized by their concurrency groups,
    so a github: holder seen by a GitHub run has always finished. A fallback's lease still stops it."""
    gh1 = _clone(remote, tmp_path / "gh1")
    assert gh_claim(gh1, at(MON, 9, 0), holder="github:42.1:slot1")
    gh2 = _clone(remote, tmp_path / "gh2")
    assert gh_claim(gh2, at(MON, 9, 5), holder="github:42.2:slot1") is True
    assert json.loads(_remote_file(remote, "leases/slot1.json"))["holder"] == "github:42.2:slot1"
    _seed_lease(remote, tmp_path, "fallback:5@x", at(MON, 9, 7))
    gh3 = _clone(remote, tmp_path / "gh3")
    assert gh_claim(gh3, at(MON, 9, 8), holder="github:43.1:slot1") is False


def test_leased_github_jobs_are_serialized_per_slot_by_concurrency_groups():
    """What review #2's rule relies on: every leased GitHub job runs in a concurrency group that is per slot (or
    per workflow) and never cancels a running job, across all its triggers (morning, retry, post-open, lab)."""
    pt = yaml.safe_load((REPO / ".github/workflows/paper-trade.yml").read_text())
    c = pt["jobs"]["paper"]["concurrency"]
    assert c["group"] == "paper-trade-${{ matrix.slot }}" and c["cancel-in-progress"] is False
    dl = yaml.safe_load((REPO / ".github/workflows/daylab.yml").read_text())
    assert dl["concurrency"] == {"group": "daylab", "cancel-in-progress": False}
    assert not any("concurrency" in dl["jobs"][j] for j in ("lab", "lab7"))   # nothing overrides the workflow group
    paper_slots = {s["slot"] for s in pt["jobs"]["paper"]["strategy"]["matrix"]["include"]}
    assert not paper_slots & {"slot4", "slot7"}               # no slot is leased by both workflows


def test_a_failed_claim_commit_leaves_no_lease_behind(tmp_path):
    """Review #5: commit fails → 'unavailable', and the lease files it wrote are restored (a later sync of the
    fallback's TRACKED paths must not push a live, unreleased lease)."""
    root = tmp_path / "r"
    subprocess.run(["git", "init", "-q", "-b", "paper-reports", str(root)], check=True)
    old = {"key": "slot2", "holder": "github:1.1:slot2", "acquired": "2026-11-02T13:00:00+00:00",
           "expires": "2026-11-02T13:30:00+00:00", "released": "2026-11-02T13:10:00+00:00"}
    p2 = lease.path(root, "slot2")
    p2.parent.mkdir(parents=True)
    p2.write_text(json.dumps(old))
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "init")

    def git(*args):
        if "commit" in args:
            return subprocess.CompletedProcess(args, 1, "", "no identity")
        return _git(root, *args, check=False)

    res = lease.claim(root, ["slot1", "slot2"], "fallback:1@x", ttl=timedelta(minutes=30), git=git,
                      resync=lambda: True, now=lambda: datetime(2026, 11, 2, 14, 0, tzinfo=UTC))
    assert {r.status for r in res.values()} == {"unavailable"}
    assert not lease.path(root, "slot1").exists()
    assert json.loads(p2.read_text()) == old
    assert not _git(root, "status", "--porcelain").stdout.strip()


def test_contended_claim_retries_soon_with_wide_jitter_until_the_deadline(tmp_path):
    """2026-11-04 post-open: 9 jobs claiming on paper-reports at once left slot2 and slot8 'unavailable' after 9
    attempts in 75 s (waits grew to 8-10 s). Waits now stay short (<= 4 x base) and the deadline, not the
    attempt count, caps the loop."""
    (tmp_path / "leases").mkdir()
    waits: list[float] = []
    clock = [0.0]

    def git(*args):
        if "reset" in args:                                           # drop the unpushed claim, like git would
            lease.path(tmp_path, "slot2").unlink(missing_ok=True)
        return subprocess.CompletedProcess(args, 1 if "push" in args else 0, "", "")

    def sleep(s):
        waits.append(s)
        clock[0] += s

    with patch.object(lease._time, "monotonic", lambda: clock[0]):
        r = lease.claim(tmp_path, ["slot2"], "github:1.1:slot2", ttl=timedelta(minutes=35), git=git,
                        resync=lambda: True, now=lambda: datetime(2026, 11, 4, 15, 2, tzinfo=UTC),
                        sleep=sleep, deadline_s=105)["slot2"]
    assert r.status == "unavailable"                                  # still fails open, never "held"
    assert lease.ATTEMPTS >= 20
    assert waits and max(waits) <= 4 * 2.0
    assert sum(waits) <= 105
    assert len(waits) >= 15                                           # ~2x the tries the old backoff allowed


def test_a_rejected_claim_resyncs_after_its_wait_so_the_next_push_has_a_fresh_base(tmp_path):
    """2026-11-18 (13:06 claims of 54-85 s): the re-sync ran BEFORE the 2-8 s wait, so the next push almost always
    left from a base another contender had already moved. Now: reject -> undo -> wait -> fetch/rebase -> push."""
    (tmp_path / "leases").mkdir()
    events: list[str] = []
    pushes = [1, 1, 0]                                                # rejected twice, then lands

    def git(*args):
        if "reset" in args:
            lease.path(tmp_path, "slot3").unlink(missing_ok=True)
        if "push" in args:
            events.append("push")
            return subprocess.CompletedProcess(args, pushes.pop(0), "", "")
        return subprocess.CompletedProcess(args, 0, "", "")

    r = lease.claim(tmp_path, ["slot3"], "github:1.1:slot3", ttl=timedelta(minutes=35), git=git,
                    resync=lambda: events.append("resync") or True, sleep=lambda s: events.append("sleep"),
                    now=lambda: datetime(2026, 11, 18, 13, 6, tzinfo=UTC), deadline_s=105)["slot3"]
    assert r.status == "claimed" and "attempt 3" in r.why
    assert events == ["push", "sleep", "resync", "push", "sleep", "resync", "push"]


def test_concurrent_claims_of_nine_slots_all_land_quickly(remote, tmp_path):
    """Nine jobs claiming their own slot's lease at once against one paper-reports (a local bare repo): every claim
    lands, none is 'unavailable', each slot's lease is on the remote."""
    import threading

    clones = [_clone(remote, tmp_path / f"c{i}") for i in range(9)]
    res: dict[int, lease.Result] = {}

    def go(i: int) -> None:
        git = lease._git_in(clones[i])
        res[i] = lease.claim(clones[i], [f"slot{i}"], f"github:1.1:slot{i}", ttl=timedelta(minutes=35), git=git,
                             resync=lease._resync(git, "paper-reports", "origin"), base_sleep=0.05,
                             deadline_s=105)[f"slot{i}"]
    ts = [threading.Thread(target=go, args=(i,)) for i in range(9)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert {r.status for r in res.values()} == {"claimed"}
    for i in range(9):
        assert f"slot{i}" in _remote_file(remote, f"leases/slot{i}.json")
