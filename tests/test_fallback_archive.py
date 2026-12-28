"""The Mac fallback's forward-data archives (ops/fallback.py `ARCHIVE_STEPS`): monitor.yml's fail-soft combined-job
archive steps (borrow fees, FINRA / Form 144 / ETF shares, options, the event log), run after the evening monitors.

GitHub Actions has been billing-blocked since 2026-12-16 and these steps lived only in monitor.yml, so nothing was
archived after 2026-12-15; borrow fees and options snapshots can never be fetched later. Covers: the commands, keys,
timeouts and commit paths mirror the workflow; present/absent detection (a day GitHub archived is not done twice);
key isolation; fail-soft (a raising or failing archive leaves the monitors and the phase's exit code alone, and runs
only after the monitors were pushed); the bounded FINRA / Form 144 catch-up."""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml
from test_fallback import (  # noqa: F401
    CFG,
    KEYS,
    MAC_ONLY,
    REPO,
    _clone,
    _fake_calendar,
    _git,
    _paths,
    at,
    by_name,
    remote,
    sess,
    write,
)

from alpha_bot.ops import fallback as fb

DAY = date(2026, 12, 21)             # Monday (EST): the Mac carried every job
SESSIONS = [d for d in (DAY - timedelta(days=n) for n in range(40, -1, -1)) if d.weekday() < 5
            and d not in (date(2026, 11, 26), date(2026, 12, 25))]
ARCHIVE_MODULES = {"alpha_bot.data.borrow_fees", "alpha_bot.data.forward_archive", "alpha_bot.research.event_log"}
WORKFLOW_STEP = {"borrow_fees": "Borrow-fee archive", "forward": "Forward-data archive",
                 "options": "Options archive", "events": "Event log", "rule605": "Rule 605 archive"}
# Mac steps whose monitor.yml step is written but not yet applied (a session can't edit .github/). Ratchet: once the
# workflow carries the step, the test below fails until the name is removed here, so parity is then fully checked.
PENDING_WORKFLOW: set[str] = set()


@pytest.fixture(autouse=True)
def _no_github_api(monkeypatch):
    monkeypatch.setattr(fb, "github_checker", lambda *a, **k: (lambda workflow: False))


def _combined_steps() -> list[dict]:
    return yaml.safe_load((REPO / ".github/workflows/monitor.yml").read_text())["jobs"]["combined"]["steps"]


# ====================================================================== mirror of monitor.yml
def test_archive_steps_mirror_monitor_yml_commands_keys_caps_and_commit_paths():
    steps = _combined_steps()
    commit = next(s["run"] for s in steps if "push_paper_reports.sh" in s.get("run", ""))
    for name, title in WORKFLOW_STEP.items():
        a = fb.ARCHIVE_BY_NAME[name]
        step = next((s for s in steps if (s.get("name") or "").startswith(title)), None)
        if name in PENDING_WORKFLOW:
            assert step is None, f"monitor.yml now has {title!r}: remove {name!r} from PENDING_WORKFLOW"
            continue
        cmd = "python -m " + " ".join(f'"{x.replace("{out}", "$OUT")}"' if "{out}" in x else x for x in a.argv)
        assert f"timeout {a.timeout} {cmd} || true" in step["run"], name
        assert step.get("continue-on-error") is True and "always()" in step["if"]
        assert a.module in step["run"] or (a.marker and a.marker in step["run"])     # the same inert-safe check
        if a.data_key:     # slot4's pair under the module's names, in this step only
            assert step["env"] == {"ALPACA_DATA_API_KEY": "${{ secrets.ALPACA_PAPER4_API_KEY }}",
                                   "ALPACA_DATA_SECRET_KEY": "${{ secrets.ALPACA_PAPER4_SECRET_KEY }}"}
            assert dict(zip(fb.ARCHIVE_DATA_AS, fb.ARCHIVE_DATA_KEYS, strict=True)) == {
                k: v.split("secrets.")[1].rstrip(" }") for k, v in step["env"].items()}
        else:
            assert step.get("env") is None, name                                     # keyless steps
        for p in a.commit_paths:
            assert f" {p}" in commit, (name, p)
    combined = [s.get("name") for s in steps]       # the workflow runs them after the combined health step too
    assert combined.index("Combined health + weekly digest") < combined.index("Borrow-fee archive (fail-soft)")
    # every data/forward path the workflow commits is committed by one of the Mac's archive jobs
    wf_paths = {w for w in commit.split() if w.startswith("data/forward/")}
    assert wf_paths == {p for a in fb.ARCHIVE_STEPS for p in a.commit_paths if a.name not in PENDING_WORKFLOW}


def test_archive_commands_are_the_workflows_plus_day_and_inert_safe(tmp_path):
    paths = _paths(tmp_path)          # code = this checkout
    out = Path("/pr")
    argv, _ = fb.archive_command("borrow_fees", paths, out, DAY)
    assert argv == ["/py", "-m", "alpha_bot.data.borrow_fees", "archive", "--out", "/pr/data/forward/borrow_fees"]
    argv, _ = fb.archive_command("events", paths, out, DAY)
    assert argv == ["/py", "-m", "alpha_bot.research.event_log", "run", "--out", "/pr/data/forward/events"]
    # forward / options: named by the ET session date (a run after 00:00 UTC must not take tomorrow's name)
    argv, _ = fb.archive_command("options", paths, out, DAY)
    assert argv == ["/py", "-m", "alpha_bot.data.forward_archive", "run", "--out", "/pr/data/forward", "--sources",
                    "options", "--day", "2026-12-21"]
    assert fb.archive_command("forward", paths, out, DAY)[0][-2:] == ["--day", "2026-12-21"]
    # a release without the module (or without the options function / --day) runs nothing / the plain command
    old = tmp_path / "old"
    write(old / "src/alpha_bot/data/forward_archive.py", "def archive_finra(): ...\n")
    po = fb.Paths(home=tmp_path, python=Path("/py"), log_file=tmp_path / "l", env_file=tmp_path / "e", code_dir=old)
    assert fb.archive_command("borrow_fees", po, out, DAY) == (
        None, "src/alpha_bot/data/borrow_fees.py not in this release: skipped")
    assert fb.archive_command("options", po, out, DAY)[0] is None
    assert fb.archive_command("backfill", po, out, DAY, SESSIONS)[0] is None
    assert fb.archive_command("forward", po, out, DAY)[0] == [
        "/py", "-m", "alpha_bot.data.forward_archive", "run", "--out", "/pr/data/forward"]


# ====================================================================== detection
def test_plan_evening_archives_present_vs_missing(tmp_path):
    root = tmp_path
    jobs = by_name(fb.plan("evening", at(DAY, 18, 1), sess(DAY), None, CFG, root, KEYS, archive_sessions=SESSIONS))
    names = [n for n in jobs if n.startswith("archive:")]
    assert names == [f"archive:{a.name}" for a in fb.ARCHIVE_STEPS]
    assert list(jobs)[-len(names):] == names                                 # after every monitor job
    assert all(jobs[n].action == "run" and jobs[n].kind == "archive" for n in names)
    assert all(jobs[n].window == jobs["combined"].window for n in names)
    # GitHub's combined job archived the day: nothing is done twice
    for rel in ("borrow_fees/2026-12-21.csv.gz", "etf_shares/2026-12-21.csv.gz", "options/2026-12-21.csv.gz",
                "events/bars/2026-12-21T2148Z.csv.gz"):
        write(root / "data/forward" / rel, "x")
    write(root / "data/forward/rule605/checked.json", '{"checked_utc": "2026-12-18T23:10:00Z"}')   # 3 days ago
    for d in SESSIONS:
        if d >= fb.BACKFILL_FLOOR and d < DAY:
            write(root / f"data/forward/finra_shvol/{d}.csv.gz", "x")
            write(root / f"data/forward/form144/{d}.csv.gz", "x")
    jobs = by_name(fb.plan("evening", at(DAY, 18, 1), sess(DAY), None, CFG, root, KEYS, archive_sessions=SESSIONS))
    assert {jobs[n].action for n in names} == {"present"}, {n: jobs[n].reason for n in names}
    # before the deadline / without slot4's data key / without a calendar for the catch-up
    early = by_name(fb.plan("evening", at(DAY, 17, 0), sess(DAY), None, CFG, tmp_path / "e", KEYS))
    assert early["archive:options"].action == "skip" and "before the deadline" in early["archive:options"].reason
    nokey = {k: v for k, v in KEYS.items() if "PAPER4" not in k}
    j = by_name(fb.plan("evening", at(DAY, 18, 1), sess(DAY), None, CFG, tmp_path / "n", nokey))
    assert j["archive:options"].action == "skip" and "keys not set" in j["archive:options"].reason
    assert j["archive:events"].action == "skip" and "keys not set" in j["archive:events"].reason
    assert j["archive:borrow_fees"].action == "run" and j["archive:forward"].action == "run"     # keyless
    assert j["archive:backfill"].action == "skip" and "no calendar" in j["archive:backfill"].reason


def test_rule605_evidence_is_an_index_check_within_the_week(tmp_path):
    assert fb.archive_present(tmp_path, "rule605", DAY) is None
    stamp = tmp_path / "data/forward/rule605/checked.json"
    write(stamp, '{"checked_utc": "2026-12-14T23:00:00Z"}')            # 7 days before: due again
    assert fb.archive_present(tmp_path, "rule605", DAY) is None
    write(stamp, '{"checked_utc": "2026-12-15T23:30:00Z"}')
    assert "within 7 days" in fb.archive_present(tmp_path, "rule605", DAY)
    write(stamp, "garbage")
    assert fb.archive_present(tmp_path, "rule605", DAY) is None
    argv, _ = fb.archive_command("rule605", _paths(tmp_path), Path("/pr"), DAY)
    assert argv == ["/py", "-m", "alpha_bot.data.rule605", "archive", "--out", "/pr/data/forward/rule605"]


def test_event_log_evidence_is_a_fetch_after_that_sessions_close_in_et(tmp_path):
    bars = tmp_path / "data/forward/events/bars"
    write(bars / "2026-12-21T1542Z.csv.gz", "x")       # 10:42 ET: a morning run, not the after-close one
    assert fb.archive_present(tmp_path, "events", DAY) is None
    write(bars / "2026-12-22T0010Z.csv.gz", "x")       # 19:10 ET on the 21st: the Mac's run past 00:00 UTC
    assert "2026-12-22T0010Z" in fb.archive_present(tmp_path, "events", DAY)
    assert fb.archive_present(tmp_path, "events", DAY + timedelta(days=1)) is None   # not the next session's


# ====================================================================== keys
def test_each_archive_job_gets_exactly_the_workflows_keys(tmp_path):
    env = {**KEYS, "FRED_API_KEY": "f", "ALPHA_BOT_KILL_SWITCH": "halt"}
    seen: dict[str, dict] = {}
    f = fb.Fallback(_paths(tmp_path), "evening", now=at(DAY, 18, 5), env=env, cfg=CFG,
                    runner=lambda argv, e, cwd, timeout, out: seen.update({argv[2]: e, "cwd": cwd}) or 0)
    f.session_day, f.archive_sessions = DAY, SESSIONS
    jobs = by_name(fb.plan("evening", at(DAY, 18, 1), sess(DAY), None, CFG, tmp_path / "pr", env,
                           archive_sessions=SESSIONS))
    for a in fb.ARCHIVE_STEPS:
        seen.clear()
        j = jobs[f"archive:{a.name}"]
        f._archive(j, tmp_path / "pr", env)
        assert j.rc == 0, (a.name, j.reason)
        e = next(v for k, v in seen.items() if k != "cwd")
        secrets = {k for k in e if k.startswith("ALPACA") or k in ("FRED_API_KEY", "ALPHA_BOT_KILL_SWITCH")}
        if a.data_key:
            assert secrets == set(fb.ARCHIVE_DATA_AS) and e["ALPACA_DATA_API_KEY"] == "k4" \
                and e["ALPACA_DATA_SECRET_KEY"] == "s4", a.name
        else:
            assert secrets == set(), a.name
        assert e["HOME"] == str(tmp_path / "home/envhome") and seen["cwd"] == REPO   # cwd: the release checkout


# ====================================================================== the catch-up
def test_backfill_finds_gaps_oldest_first_and_caps_the_days(tmp_path):
    root = tmp_path
    # GitHub archived through 12-14 (the FINRA file of a day lands one run later); then Actions stopped
    for d in SESSIONS:
        if d <= date(2026, 12, 14):
            write(root / f"data/forward/form144/{d}.csv.gz", "x")
            if d != date(2026, 12, 7):
                write(root / f"data/forward/finra_shvol/{d}.csv.gz", "x")
    gaps = fb.archive_gaps(root, SESSIONS, DAY)
    assert gaps == [date(2026, 12, 7), *(d for d in SESSIONS if date(2026, 12, 15) <= d < DAY)]
    assert all(d >= fb.BACKFILL_FLOOR and d.weekday() < 5 for d in gaps)         # sessions only, in the window
    argv, _ = fb.archive_command("backfill", _paths(tmp_path), root, DAY, SESSIONS)
    assert argv[3:9] == ["run", "--out", f"{root}/data/forward", "--sources", "finra,form144", "--dates"]
    dates = argv[-1].split(",")
    assert dates == [str(d) for d in gaps[:fb.BACKFILL_MAX_DAYS]] and len(dates) <= fb.BACKFILL_MAX_DAYS
    # a gap older than the window or the floor is not chased; nothing left → nothing runs
    assert fb.archive_gaps(root, SESSIONS, DAY, window=5) == [d for d in gaps if d >= DAY - timedelta(days=5)]
    for d in gaps:
        write(root / f"data/forward/finra_shvol/{d}.csv.gz", "x")
        write(root / f"data/forward/form144/{d}.csv.gz", "x")
    assert fb.archive_command("backfill", _paths(tmp_path), root, DAY, SESSIONS) == (None, "nothing left to catch up")
    assert "no FINRA / Form 144 gaps" in fb.archive_present(root, "backfill", DAY, SESSIONS)


def test_run_rc_ignores_archives_but_not_monitors():
    ok = {"jobs": [{"name": "monitor:slot1", "kind": "monitor", "action": "run", "rc": 0},
                   {"name": "archive:options", "kind": "archive", "action": "run", "rc": 1}]}
    assert fb.run_rc(ok) == 0
    ok["jobs"][0]["rc"] = 2
    assert fb.run_rc(ok) == 1


# ====================================================================== end to end: after the monitors, fail-soft
@MAC_ONLY
def test_evening_runs_archives_after_the_pushed_monitors_and_a_failing_archive_changes_nothing(remote, tmp_path):  # noqa: F811
    paths = _paths(tmp_path)
    repo = fb.Repo(_clone(remote, paths.home / "paper-reports"), sleep=lambda s: None)
    calls: list[list[str]] = []
    pushed_at_first_archive: list[str] = []

    def runner(argv, env, cwd, timeout, out):
        calls.append(argv)
        if "alpha_bot.monitor.combined" in argv:
            write(Path(argv[argv.index("--root") + 1]) / "health.json", '{"day": "2026-12-21"}')
        if not ARCHIVE_MODULES & set(argv):
            return 0
        if not pushed_at_first_archive:
            pushed_at_first_archive.append(_git(remote, "log", "--format=%s", "paper-reports"))
        o = Path(argv[argv.index("--out") + 1])
        if "alpha_bot.data.borrow_fees" in argv:
            write(o / f"{DAY}.csv.gz", "fees")
            return 0
        if "options" in argv:
            raise RuntimeError("options fetch exploded")
        if "alpha_bot.research.event_log" in argv:
            write(o / "bars/2026-12-22T0012Z.csv.gz", "bars")
            return 0
        return 1                                  # forward / backfill: a failing step (exit 1)
    f = fb.Fallback(paths, "evening", now=at(DAY, 18, 5), env=KEYS, cfg=CFG, calendar=_fake_calendar(
        [sess(d) for d in SESSIONS]), runner=runner, repo=repo, update_code=False)
    res = f.run()
    jobs = by_name(f.jobs)
    assert fb.run_rc(res) == 0                                      # archive failures never set the phase's rc
    assert jobs["combined"].rc == 0 and jobs["monitor:slot1"].rc == 0
    assert jobs["archive:options"].rc == 1 and "options fetch exploded" in jobs["archive:options"].reason
    assert jobs["archive:forward"].rc == 1 and jobs["archive:backfill"].rc == 1
    # every archive ran after every monitor, and the monitors' commits were already on GitHub by then
    first = next(i for i, c in enumerate(calls) if "--out" in c and "data/forward" in c[c.index("--out") + 1])
    assert not any("alpha_bot.monitor" in " ".join(c) for c in calls[first:])
    assert "fallback: monitor combined" in pushed_at_first_archive[0]
    # each archive's own paths, committed and pushed like monitor.yml's combined commit
    log = _git(remote, "log", "--format=%s", "paper-reports")
    assert "fallback: archive borrow_fees" in log and "fallback: archive events" in log
    files = _git(remote, "ls-tree", "-r", "--name-only", "paper-reports")
    assert f"data/forward/borrow_fees/{DAY}.csv.gz" in files
    assert "data/forward/events/bars/2026-12-22T0012Z.csv.gz" in files
    # the next start the same evening: what was archived is present, what failed is not retried by this process only
    calls.clear()
    f2 = fb.Fallback(paths, "evening", now=at(DAY, 19, 35), env=KEYS, cfg=CFG, calendar=_fake_calendar(
        [sess(d) for d in SESSIONS]), runner=runner, repo=repo, update_code=False)
    f2.run()
    j2 = by_name(f2.jobs)
    assert j2["archive:borrow_fees"].action == "present" and j2["archive:events"].action == "present"
    assert j2["combined"].action == "present"
    assert j2["archive:options"].action == "run"                   # still missing: tried again (fail-soft, once a run)


@MAC_ONLY
def test_sync_recovers_archive_files_an_interrupted_run_left(remote, tmp_path):  # noqa: F811
    local = fb.Repo(_clone(remote, tmp_path / "local"), sleep=lambda s: None)
    write(local.path / "data/forward/options/2026-12-21.csv.gz", "x")      # the run died before its commit
    assert "pushed" in local.sync()
    assert "data/forward/options/2026-12-21.csv.gz" in _git(remote, "ls-tree", "-r", "--name-only", "paper-reports")
