"""Chaos drills for the local fallback runner (ops/fallback.py) against a local bare 'GitHub'.

- GitHub down for a whole day (Actions *and* git): the fallback trades from its local copy, keeps its
  commits, and pushes them when GitHub is back; GitHub's own late run places zero new orders.
- A conflict on one job (GitHub's late run of the same slot) must not drop the other jobs' commits.
- paper-reports missing entirely: fail closed (no engine runs without the state).
- Alpaca calendar down: fail closed.

Orders go only to FakeBroker, through the engine's public entrypoint (LiveEngine.run).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys as _sys
from collections import Counter
from datetime import date, datetime, time
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from alpha_bot.execution.fake import FakeBroker, FakeData, weekday_sessions
from alpha_bot.execution.live import LiveConfig, LiveEngine
from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import fallback as fb


@pytest.fixture(autouse=True)
def _no_github_api(monkeypatch):
    """Never call the real GitHub API: no workflow run is in progress unless a test says so."""
    monkeypatch.setattr(fb, "github_checker", lambda *a, **k: (lambda workflow: False))

# The fallback runs only on Jeff's Mac (launchd). These git-race tests pass on macOS but not on GitHub's
# Linux runners (git push/rev-list behaviour differs there); run them where the feature runs.
MAC_ONLY = pytest.mark.skipif(_sys.platform != "darwin", reason="fallback git-race drill: macOS only")

NY = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[1]
CFG = load_slots()
GIT = shutil.which("git") or "/usr/bin/git"
FRI, MON, TUE = date(2026, 10, 30), date(2026, 11, 2), date(2026, 11, 3)
SLOT1_KEYS = {"ALPACA_API_KEY": "k1", "ALPACA_SECRET_KEY": "s1"}
SLOT12_KEYS = {**SLOT1_KEYS, "ALPACA_PAPER2_API_KEY": "k2", "ALPACA_PAPER2_SECRET_KEY": "s2"}


def at(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), NY)


def sess(d: date) -> fb.Session:
    return fb.Session(d, at(d, 9, 30), at(d, 16, 0))


def cal(*days: date):
    rows = [sess(d) for d in days]
    return lambda a, b: [s for s in rows if a <= s.date <= b]


def _git(cwd: Path, *args: str, check: bool = True) -> str:
    p = subprocess.run([GIT, "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       capture_output=True, text=True)
    if check and p.returncode != 0:
        raise AssertionError(f"git {args}: {p.stderr}")
    return p.stdout


@pytest.fixture
def remote(tmp_path):
    bare = tmp_path / "remote.git"
    subprocess.run([GIT, "init", "-q", "--bare", str(bare)], check=True)
    seed = tmp_path / "seed"
    subprocess.run([GIT, "init", "-q", "-b", "paper-reports", str(seed)], check=True)
    (seed / "reports/slot1").mkdir(parents=True)
    (seed / "reports/slot1/runs.log").write_text("2026-10-30T08:50:00-04:00 buy_and_hold dry-run ok: x\n")
    (seed / "health.json").write_text("{}")
    _git(seed, "add", "-A")
    _git(seed, "commit", "-qm", "init")
    _git(seed, "remote", "add", "origin", str(bare))
    _git(seed, "push", "-q", "origin", "paper-reports")
    return bare


def _clone(bare: Path, dst: Path) -> Path:
    subprocess.run([GIT, "clone", "-q", "--branch", "paper-reports", str(bare), str(dst)], check=True)
    return dst


def _paths(tmp_path: Path) -> fb.Paths:
    return fb.Paths(home=tmp_path / "home", python=Path("/py"), log_file=tmp_path / "logs/fallback.log",
                    env_file=tmp_path / ".env", code_dir=REPO)


# ---------------------------------------------------------------- engine world (FakeBroker, public entrypoint)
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


def _engine(broker, data, root: Path, slot: str, when: datetime, execute=True):
    cfg = LiveConfig(strategy="buy_and_hold", params={}, execute=execute, state_dir=root / "state" / slot,
                     report_dir=root / "reports" / slot, slot=slot, retry_wait_s=0.0)
    broker.now = when
    with patch.dict(os.environ, {"ALPHA_BOT_KILL_SWITCH": ""}):
        return LiveEngine(cfg, broker, data, log=None).run()


def _settle(broker, bars, d: date) -> None:
    """The session happens: the opening auction fills, then the close."""
    broker.fill_at_open({s: float(df.at[pd.Timestamp(d), "open"]) for s, df in bars.items()})
    broker.set_close({s: float(df.at[pd.Timestamp(d), "close"]) for s, df in bars.items()})


def _runner(broker, data, when, calls):
    def run(argv, env, cwd, timeout, out):
        calls.append(argv)
        if "alpha_bot.execution.live" not in argv:
            return 0
        root = Path(argv[argv.index("--root") + 1])
        rep = _engine(broker, data, root, argv[argv.index("--slot") + 1], when, execute="--execute" in argv)
        return 1 if rep["status"] == "error" else 0
    return run


def _no_duplicate_ids(broker) -> None:
    ids = Counter(o.client_order_id for o in broker.submitted)
    assert all(n == 1 for n in ids.values()), [k for k, n in ids.items() if n > 1]


def _set_origin(repo: Path, url: str) -> None:
    _git(repo, "remote", "set-url", "origin", url)


# ====================================================================== drills
def test_github_down_all_day_fallback_trades_then_github_returns_late(remote, tmp_path, bars):
    """Monday: GitHub (Actions and git) is down. The fallback trades slot1 from its local copy, can't push,
    keeps the commit. GitHub comes back at 09:20 and its late run starts from the branch WITHOUT the
    fallback's record: it must place zero new orders. The fallback's next run pushes or (on conflict) yields
    to GitHub's record; Tuesday's normal GitHub run trades normally with no duplicate order id."""
    broker, data = _broker(bars), FakeData(bars)
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    _set_origin(repo.path, str(tmp_path / "github-is-down.git"))            # every fetch/push fails
    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=SLOT1_KEYS, cfg=CFG, calendar=cal(FRI, MON),
                    runner=_runner(broker, data, at(MON, 9, 13), []), repo=repo, update_code=False)
    res = f.run()
    assert res["status"] == "ok" and "paper:slot1" in res["ran"]
    j = {x.name: x for x in f.jobs}["paper:slot1"]
    assert j.rc == 0 and "not pushed" in j.pushed
    n_mon = len(broker.submitted)
    assert n_mon >= 1
    assert repo.local_commits()                                             # kept locally, never thrown away

    # a second launchd start the same morning, GitHub still down: its own local record is evidence
    f2 = fb.Fallback(paths, "morning", now=at(MON, 9, 20), env=SLOT1_KEYS, cfg=CFG, calendar=cal(FRI, MON),
                     runner=_runner(broker, data, at(MON, 9, 20), []), repo=repo, update_code=False)
    f2.run()
    assert {x.name: x for x in f2.jobs}["paper:slot1"].action == "present" and len(broker.submitted) == n_mon

    # GitHub is back at 09:20; its late run checks out the branch (no fallback record on it) and runs
    gh = _clone(remote, tmp_path / "gh")
    rep = _engine(broker, data, gh, "slot1", at(MON, 9, 21))
    assert len(broker.submitted) == n_mon                                   # zero new orders
    assert rep["status"] in ("ok", "halted") and all(
        o["status"].startswith("already") for o in rep.get("orders") or [])
    _git(gh, "add", "-A")
    _git(gh, "commit", "-qm", "paper: slot1 (late)")
    _git(gh, "push", "-q", "origin", "HEAD:paper-reports")

    # the fallback's evening run: git works again; the local commit is replayed (GitHub's record wins)
    _set_origin(repo.path, str(remote))
    msg = repo.sync()
    assert "unpushed local commits" in msg
    assert not repo.local_commits()
    _settle(broker, bars, MON)

    # Tuesday: GitHub runs normally from the merged branch
    _git(gh, "pull", "-q", "--rebase", "origin", "paper-reports")
    tue = _engine(broker, data, gh, "slot1", at(TUE, 8, 52))
    assert tue["status"] in ("ok", "noop"), tue.get("error") or tue.get("checks")
    _no_duplicate_ids(broker)


@MAC_ONLY
def test_conflict_on_one_job_does_not_drop_the_other_jobs(remote, tmp_path):
    """GitHub's late slot1 run lands while the fallback runs slot1 and slot2. Only slot1's fallback commit
    may be discarded; slot2's must reach the remote (both commits also append reports/fallback/runs.log,
    which used to make the second cherry-pick conflict too and silently drop slot2's state)."""
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None, rejected_dir=paths.rejected)
    gh = _clone(remote, tmp_path / "gh")
    pushed = {}

    def runner(argv, env, cwd, timeout, out):
        if "alpha_bot.execution.live" not in argv:
            return 0
        root, slot = Path(argv[argv.index("--root") + 1]), argv[argv.index("--slot") + 1]
        if not pushed:                                  # GitHub's late slot1 run lands first
            with (gh / "reports/slot1/runs.log").open("a") as fh:
                fh.write("2026-11-02T09:12:30-05:00 buy_and_hold execute ok: fill 2026-11-02\n")
            _git(gh, "commit", "-qam", "paper: slot1")
            _git(gh, "pull", "-q", "--rebase", "origin", "paper-reports")   # lease-less run: rebases onto the claim
            _git(gh, "push", "-q", "origin", "HEAD:paper-reports")
            pushed["gh"] = True
        (root / "reports" / slot).mkdir(parents=True, exist_ok=True)
        with (root / "reports" / slot / "runs.log").open("a") as fh:
            fh.write(f"2026-11-02T09:13:00-05:00 buy_and_hold execute ok: fallback {slot}\n")
        (root / "state" / slot).mkdir(parents=True, exist_ok=True)
        (root / "state" / slot / "buy_and_hold.json").write_text(json.dumps({"last_completed": str(MON)}))
        return 0

    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=SLOT12_KEYS, cfg=CFG, calendar=cal(FRI, MON),
                    runner=runner, repo=repo, update_code=False, parallel=1)
    f.run()
    jobs = {x.name: x for x in f.jobs}
    assert jobs["paper:slot1"].pushed.startswith("discarded")
    assert jobs["paper:slot2"].pushed.startswith("pushed"), jobs["paper:slot2"].pushed
    v = _clone(remote, tmp_path / "v")
    assert json.loads((v / "state/slot2/buy_and_hold.json").read_text())["last_completed"] == str(MON)
    assert "fallback slot2" in (v / "reports/slot2/runs.log").read_text()
    assert "job=paper:slot2" in (v / "reports/fallback/runs.log").read_text()
    assert "09:12:30" in (v / "reports/slot1/runs.log").read_text()          # GitHub's record kept


def test_paper_reports_missing_entirely_fails_closed(tmp_path):
    """A remote without the branch (fresh repo) and a local clone that never saw it: the fallback must not
    run an engine without the state (it would bootstrap from nothing and buy everything again)."""
    bare = tmp_path / "empty.git"
    subprocess.run([GIT, "init", "-q", "--bare", str(bare)], check=True)
    paths = _paths(tmp_path)
    local = paths.home / "paper-reports"
    subprocess.run([GIT, "init", "-q", "-b", "paper-reports", str(local)], check=True)
    _git(local, "remote", "add", "origin", str(bare))
    f = fb.Fallback(paths, "morning", now=at(MON, 9, 13), env=SLOT1_KEYS, cfg=CFG, calendar=cal(FRI, MON),
                    runner=lambda *a: pytest.fail("must not run"), repo=fb.Repo(local, sleep=lambda s: None),
                    update_code=False)
    res = f.run()
    assert res["status"] == "git_unavailable"


def test_setup_on_a_fresh_repo_reports_the_missing_branch(tmp_path):
    bare = tmp_path / "empty.git"
    subprocess.run([GIT, "init", "-q", "--bare", str(bare)], check=True)
    with pytest.raises(subprocess.CalledProcessError):
        fb.setup(_paths(tmp_path), origin=str(bare))


@pytest.mark.parametrize("err", [RuntimeError("alpaca 500"), TimeoutError("read timed out"),
                                 PermissionError("403 forbidden")])
def test_calendar_api_down_fails_closed(tmp_path, err):
    def boom(a, b):
        raise err
    f = fb.Fallback(_paths(tmp_path), "morning", now=at(MON, 9, 13), env=SLOT1_KEYS, cfg=CFG, calendar=boom,
                    runner=lambda *a: pytest.fail("must not run"))
    assert f.run()["status"] == "no_calendar"


def test_engine_with_calendar_api_down_places_no_order(bars, tmp_path):
    """The engine's own calendar call failing (every retry) must never lead to an order."""
    from alpha_bot.execution.base import BrokerError
    broker, data = _broker(bars), FakeData(bars)
    broker.fail["get_calendar"] = [BrokerError("calendar 503")] * 20
    rep = _engine(broker, data, tmp_path, "slot1", at(MON, 9, 0))
    assert broker.submitted == [] and rep["status"] in ("noop", "error", "aborted")
