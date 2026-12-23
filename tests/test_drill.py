"""The monthly GitHub-off rehearsal's pure judges (ops/drill.py; scripts/resilience_drill.py)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from alpha_bot.ops import drill
from alpha_bot.ops.drill import FAIL, PASS, SKIP, Item

NY = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[1]


def test_plist_labels_are_the_repo_agents():
    labels = drill.plist_labels(REPO / "ops" / "launchd")
    assert "com.alphabot.fallback.morning" in labels and "com.alphabot.fallback.prewarm" in labels
    assert all(args and args[0].endswith("/python") for args in labels.values())


def test_parse_launchctl_and_agents():
    text = "PID\tStatus\tLabel\n-\t0\tcom.a\n123\t0\tcom.b\n-\t78\tcom.c\n"
    got = drill.parse_launchctl(text)
    assert got == {"com.a": ("-", "0"), "com.b": ("123", "0"), "com.c": ("-", "78")}
    assert drill.judge_agents(["com.a", "com.b"], got).status == PASS
    it = drill.judge_agents(["com.a", "com.c"], got)
    assert it.status == PASS and "com.c last exit 78" in it.detail
    assert drill.judge_agents(["com.a", "com.zz"], got).status == FAIL
    assert drill.judge_agents([], got).status == FAIL


def test_judge_python():
    ok = drill.judge_python((3, 12), "/h/code/src/alpha_bot/__init__.py", "/h/code/src", True, 0.4)
    assert ok.status == PASS
    assert drill.judge_python((3, 9), "/h/code/src/x", "/h/code/src", True, 0.1).status == FAIL     # L5
    assert drill.judge_python((3, 12), "/elsewhere/alpha_bot", "/h/code/src", True, 0.1).status == FAIL
    assert drill.judge_python((3, 12), "/h/code/src/x", "/h/code/src", False, 0.1).status == FAIL
    assert drill.judge_python(None, None, "/h/code/src", False, None).status == FAIL


def test_judge_selftest():
    assert drill.judge_selftest(0, 200).status == PASS
    assert drill.judge_selftest(0, 13 * 60).status == FAIL          # L5: 13 min in a 15-min limit is not enough
    assert drill.judge_selftest(124, 900).status == FAIL
    assert drill.judge_selftest(1, 100).status == FAIL
    assert drill.judge_selftest(None, None).status == FAIL
    assert drill.judge_selftest(0, 10, quick=True).status == PASS
    assert drill.judge_selftest(0, 200, quick=True).status == FAIL


def _cal(fetched: datetime, days: list[date]) -> dict:
    return {"fetched_at": fetched.isoformat(), "start": str(days[0]), "end": str(days[-1] + timedelta(days=3)),
            "sessions": [{"date": str(d), "open": datetime(d.year, d.month, d.day, 9, 30, tzinfo=NY).isoformat(),
                          "close": datetime(d.year, d.month, d.day, 16, 0, tzinfo=NY).isoformat()} for d in days]}


def test_judge_calendar_and_sessions():
    days = [date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 23)]
    now = datetime(2026, 12, 22, 18, 0, tzinfo=NY)
    assert drill.judge_calendar(_cal(now - timedelta(hours=2), days), now).status == PASS
    assert drill.judge_calendar(_cal(now - timedelta(days=8), days), now).status == FAIL
    assert drill.judge_calendar(_cal(now - timedelta(hours=2), days[:2]), now).status == FAIL     # no next session
    assert drill.judge_calendar(None, now).status == FAIL
    assert drill.judge_calendar({"fetched_at": "x"}, now).status == FAIL
    rows = drill.calendar_rows(_cal(now, days))
    recent, nxt = drill.recent_and_next(rows, now)
    assert recent[0] == date(2026, 12, 22) and nxt[0] == date(2026, 12, 23)
    recent, nxt = drill.recent_and_next(rows, datetime(2026, 12, 22, 12, 0, tzinfo=NY))    # mid-session
    assert recent[0] == date(2026, 12, 21) and nxt[0] == date(2026, 12, 23)


def test_judge_plan_recent_and_next():
    full = {"morning": [("paper:slot1", "paper", "present", "x")],
            "evening": [("monitor:slot1", "monitor", "present", "x"), ("archive:borrow", "archive", "run", "m")]}
    assert drill.judge_plan("recent", full, recent=True, keys_checked=True).status == PASS    # archives fail-soft
    missed = {"morning": [("paper:slot1", "paper", "run", "missing on paper-reports after the deadline")]}
    assert drill.judge_plan("recent", missed, recent=True, keys_checked=True).status == FAIL
    late = {"morning": [("paper:slot1", "paper", "skip", "missing, but past 09:24 ET (too late to act)")]}
    assert drill.judge_plan("recent", late, recent=True, keys_checked=True).status == FAIL
    nxt = {"morning": [("paper:slot1", "paper", "run", "missing")], "evening": []}
    assert drill.judge_plan("next", nxt, recent=False, keys_checked=True).status == PASS
    nokeys = {"morning": [("paper:slot1", "paper", "skip", "keys not set (A / B)")]}
    assert drill.judge_plan("next", nokeys, recent=False, keys_checked=True).status == FAIL
    assert drill.judge_plan("next", {"morning": []}, recent=False, keys_checked=False).status == FAIL
    assert drill.judge_plan("next", {"morning": None}, recent=False, keys_checked=False).status == FAIL


def test_judge_status_gh_push():
    assert drill.judge_status_cmd({"morning": 0, "evening": 0}).status == PASS
    assert drill.judge_status_cmd({"morning": 0, "evening": 1}).status == FAIL
    assert drill.judge_gh(0, "github.com\n  ✓ Logged in to github.com account x").status == PASS
    assert drill.judge_gh(1, "You are not logged into any GitHub hosts").status == FAIL
    assert drill.judge_push(0, "To https://github.com/x\n=\tHEAD:refs/heads/paper-reports\t[up to date]\nDone").status \
        == PASS
    assert drill.judge_push(1, "! [rejected] HEAD -> paper-reports (fetch first)").status == PASS
    assert drill.judge_push(128, "fatal: Authentication failed for 'https://github.com/x'").status == FAIL
    assert drill.judge_push(128, "remote: Permission to x denied. 403").status == FAIL
    assert drill.judge_push(128, "fatal: unable to access: Could not resolve host").status == FAIL


def test_overall_and_render():
    items = [Item("a", PASS), Item("b", SKIP)]
    assert drill.overall(items) == PASS and "OVERALL: PASS" in drill.render(items, "h")
    items.append(Item("c", FAIL, "x"))
    assert drill.overall(items) == FAIL and '"overall": "FAIL"' in drill.to_json(items)


def test_script_offline_never_needs_the_network(tmp_path, monkeypatch, capsys):
    """The CLI on a synthetic fallback home: offline items SKIP, and it writes nothing into the home."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("rd", REPO / "scripts" / "resilience_drill.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fb = tmp_path / "fb"
    (fb / "code" / "config").mkdir(parents=True)
    (fb / "code" / "config" / "paper_slots.yml").write_text((REPO / "config" / "paper_slots.yml").read_text())
    (fb / "paper-reports").mkdir()
    now = datetime(2026, 12, 22, 18, 0, tzinfo=NY)
    import json
    (fb / "calendar.json").write_text(json.dumps(_cal(now - timedelta(hours=1),
                                                      [date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 23)])))
    calls = []

    def fake_sh(argv, env=None, cwd=None, timeout=120):
        calls.append(argv)
        if argv[:2] == ["launchctl", "list"]:
            return 0, "PID\tStatus\tLabel\n", 0.1
        return 1, "", 0.1

    monkeypatch.setattr(mod, "sh", fake_sh)
    before = sorted(p.relative_to(fb) for p in fb.rglob("*"))
    rc = mod.main(["--home", str(fb), "--offline", "--quick", "--now", now.isoformat()])
    out = capsys.readouterr().out
    assert rc == 1                                                     # agents not loaded, python probe failed
    assert "SKIP  gh auth" in out and "SKIP  paper-reports push access" in out
    assert "next session 2026-12-23" in out
    assert not any(a and a[0] in ("gh", "git") for a in calls)        # offline: no network commands
    assert sorted(p.relative_to(fb) for p in fb.rglob("*")) == before
