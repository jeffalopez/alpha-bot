"""Jeff's phone dashboard (monitor/dashboard.py) on synthetic paper-reports trees."""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
import yaml

from alpha_bot.execution.slots import load_slots
from alpha_bot.monitor.combined import run_combined
from alpha_bot.monitor.dashboard import (
    DASHBOARD,
    review_bullets,
    run_dashboard,
    sparkline_svg,
    upcoming,
)

NY = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[1]
DAY = date(2026, 11, 6)
NOW = datetime(2026, 11, 6, 16, 40, tzinfo=NY)          # a Friday, after the daily check
DAYS = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06"]


def _health(root: Path, d: date = DAY, **override: dict) -> None:
    (root / "health").mkdir(parents=True, exist_ok=True)
    for s in load_slots().slots:
        h = {"day": str(d), "health": "green", "tier": "OK", "open_alerts": []} | override.get(s, {})
        (root / "health" / f"{s}.json").write_text(json.dumps(h))


def _paper(root: Path, slot: str, strategy: str, equity: list[float], perf: dict, days=DAYS) -> None:
    eq = dict(zip(days[:len(equity)], equity, strict=True))
    (root / "state" / slot).mkdir(parents=True, exist_ok=True)
    (root / "state" / slot / f"{strategy}.json").write_text(json.dumps({"equity_log": eq}))
    (root / "reports" / slot).mkdir(parents=True, exist_ok=True)
    last = sorted(eq)[-1]
    (root / "reports" / slot / f"{last}.json").write_text(json.dumps(
        {"mode": "execute", "strategy": strategy, "fill_date": last, "performance": perf}))


def _normal(root: Path) -> None:
    _health(root)
    _paper(root, "slot9", "buy_and_hold", [100, 101, 100.5, 102, 102.5],
           {"start_session": DAYS[0], "paper_return": 0.025, "spy_return": 0.026})
    _paper(root, "slot1", "spy_voltarget", [100, 100.8, 100.6, 101.5, 103.0],
           {"start_session": DAYS[0], "paper_return": 0.03, "spy_return": 0.026})
    _paper(root, "slot8", "core_portfolio", [100, 99, 98, 99.5, 100.0],
           {"start_session": DAYS[0], "paper_return": 0.0, "spy_return": 0.026})
    lab = root / "state" / "slot4"
    lab.mkdir(parents=True)
    (lab / "daylab.json").write_text(json.dumps({"equity_log": {
        DAYS[0]: {"pm": 100000}, DAYS[1]: {"am": 100100, "pm": 100050}, DAYS[2]: {"am": 100200}}}))


def _run(root: Path, repo_dir: Path | None = None) -> str:
    cfg = load_slots()
    run_combined(root, cfg, DAY, weekly="off")
    out = run_dashboard(root, cfg, NOW, repo_dir=repo_dir, repo="o/r")
    assert (root / DASHBOARD).read_text() == out["text"]
    return out["text"]


def _tables(text: str) -> list[list[str]]:
    blocks, cur = [], []
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            cur.append(line)
        elif cur:
            blocks.append(cur)
            cur = []
    return blocks


def _mobile_ok(text: str) -> None:
    """GitHub-mobile constraints: no raw HTML, narrow tables, short cells, only relative/https links."""
    assert not re.search(r"</?[a-zA-Z][^>]*>", text), "raw HTML is stripped or mangled by GitHub"
    for t in _tables(text):
        widths = {line.count("|") - 1 for line in t}
        assert widths <= {2, 4}, t[0]                                    # 2- or 4-column tables only
        assert re.fullmatch(r"\|(:?-+:?\|)+", t[1]), t[1]
        for line in t[2:]:
            cells = [c.strip() for c in line.strip("|").split("|")]
            assert sum(len(c) for c in cells) <= 60, line                # fits a ~360px-wide phone screen
    for m in re.finditer(r"\]\(([^)]+)\)", text):
        assert m.group(1).startswith(("https://", "reports/", "dashboard/", "health.json")), m.group(1)


def test_empty_tree_still_renders_a_waiting_page(tmp_path):
    out = run_dashboard(tmp_path, load_slots(), NOW, repo_dir=None, repo="o/r")
    text = out["text"]
    assert "9 of 9 need attention" in text and "(the bot is fixing it)" in text   # no monitor reported today
    assert "today's check didn't report in" in text.lower()
    assert "No weekly review yet" in text and "No minute count yet" in text
    assert out["svgs"] == {} and not list((tmp_path / "dashboard").glob("*.svg"))
    _mobile_ok(text)


def test_before_the_start_every_account_is_waiting_and_healthy(tmp_path):
    cfg = load_slots()
    early = datetime(2026, 10, 30, 17, 0, tzinfo=NY)
    run_combined(tmp_path, cfg, early.date(), weekly="off")
    text = run_dashboard(tmp_path, cfg, early, repo_dir=None)["text"]
    assert "## All 9 accounts healthy ✅" in text and "9 accounts haven't started trading yet" in text
    assert text.count("Starts trading Mon 2 Nov.") == 9
    _mobile_ok(text)


def test_first_day_has_no_trend_and_says_so(tmp_path):
    _health(tmp_path)
    _paper(tmp_path, "slot1", "spy_voltarget", [100.0], {"start_session": DAYS[0], "paper_return": None})
    text = _run(tmp_path)
    assert "## All 9 accounts healthy ✅" in text
    assert "dashboard/slot1.svg" not in text and not (tmp_path / "dashboard" / "slot1.svg").exists()
    sec = text.split("Main: S&P 500 + risk dial (paper account 1)")[1].split("###")[0]
    assert "No trading results yet." in sec and "| Since start (Mon 2 Nov) | — |" in sec
    _mobile_ok(text)


def test_normal_week_numbers_sparklines_and_sections(tmp_path):
    _normal(tmp_path)
    text = _run(tmp_path)
    assert text.startswith("# alpha-bot dashboard") and "## All 9 accounts healthy ✅" in text
    assert "| ✅ | Main: S&P 500 + risk dial | +3.0% | +0.4% |" in text
    s1 = text.split("(paper account 1)")[1].split("###")[0]
    assert "| vs control account | +0.5% |" in s1 and "| Worst drop | -0.2% |" in s1
    assert "0.4% ahead of the S&P 500 after 4 trading days. Too early to mean anything." in s1
    s8 = text.split("(paper account 8)")[1].split("###")[0]
    assert "2.6% behind the S&P 500" in s8 and "| Worst drop | -2.0% |" in s8
    s9 = text.split("(paper account 9)")[1].split("###")[0]
    assert "(is the control)" in s9 and "yardstick" in s9
    s4 = text.split("(paper account 4)")[1].split("###")[0]
    assert "Buys QQQ, SPY at the close" in s4 and "| Since start (Mon 2 Nov) | +0.2% |" in s4
    for slot in ("slot1", "slot8", "slot9", "slot4"):
        svg = (tmp_path / "dashboard" / f"{slot}.svg").read_text()
        assert "![Trend for" in text and f"](dashboard/{slot}.svg)" in text
        assert svg.startswith("<svg xmlns=") and "<script" not in svg and "polyline" in svg
    assert (tmp_path / "dashboard" / "slot1.svg").read_text().count("polyline") == 2     # account + control
    assert (tmp_path / "dashboard" / "slot9.svg").read_text().count("polyline") == 1     # control alone
    assert "## Coming up" in text and "## GitHub Actions minutes" in text
    _mobile_ok(text)


def test_alerts_are_counted_and_explained_in_plain_english(tmp_path):
    _normal(tmp_path)
    _health(tmp_path, slot2={"health": "red", "tier": "HALT_SAFE", "open_alerts": ["reconciliation_halt"],
                             "open_alerts_detail": [{"id": "reconciliation_halt", "tier": "HALT_SAFE",
                                                     "title": "Broker positions do not match what the bot expected"}]},
            slot6={"health": "yellow", "tier": "DEGRADE", "open_alerts": ["a", "b"],
                   "open_alerts_detail": [{"id": "a", "tier": "DEGRADE", "title": "Data looks stale"},
                                          {"id": "b", "tier": "LOG", "title": "x"}]})
    (tmp_path / "health" / "slot3.json").unlink()                          # slot3's monitor didn't report
    text = _run(tmp_path)
    assert "## 3 of 9 need attention ⚠️ (the bot is fixing it)" in text
    assert "| 🛑 | Recent-winner big stocks |" in text and "| ⚠️ | Small and mid-size firms |" in text
    assert "Broker positions do not match what the bot expected: new orders are frozen" in text
    assert "Data looks stale (+1 more): today's trades are skipped until it clears" in text
    assert "| ✅ | Main: S&P 500 + risk dial |" in text
    _mobile_ok(text)


def test_budget_and_weekly_review_sections(tmp_path):
    _normal(tmp_path)
    ops = tmp_path / "ops"
    ops.mkdir()
    (ops / "budget.json").write_text(json.dumps({"month": "2026-11", "runs": {}, "summary": {
        "month": "2026-11", "as_of": "2026-11-06T21:40:00Z", "tier": "amber", "used": 912, "cap": 2000,
        "projected": {"full": 1880.4, "essential": 1300}, "skipped_jobs": [{"job": "selftest"}]}}))
    repo = tmp_path / "repo"
    rev = repo / "research" / "reviews"
    rev.mkdir(parents=True)
    (rev / "weekly_2026-10-31.md").write_text("# old\n- old point\n")
    (rev / "weekly_2026-11-07.md").write_text(
        "# Weekly review\n\nIntro.\n\n## What we learned\n\n- Fills were within 2 bp of the open.\n"
        "- Lab 4 missed one exit <b>late</b>.\n\n## Details\n- not this\n")
    text = _run(tmp_path, repo_dir=repo)
    assert "**912 of 2,000** free minutes used this month (46%)." in text
    assert "about **1,880** by month-end. Budget: 🟡 tight" in text and "1 non-essential job run(s)" in text
    sec = text.split("## What the bot learned this week")[1].split("## ")[0]
    assert "From the weekly review of Sat 7 Nov" in sec and "- Fills were within 2 bp of the open." in sec
    assert "missed one exit late." in sec and "not this" not in sec and "old point" not in sec
    assert "(https://github.com/o/r/blob/main/research/reviews/weekly_2026-11-07.md)" in sec
    _mobile_ok(text)


def test_review_bullets_fall_back_to_the_first_bullets():
    assert review_bullets("# R\n- a\n- b\n") == ["a", "b"]
    assert review_bullets("## Summary\nOne paragraph only.\n## Next\n- x\n") == ["One paragraph only."]
    long = "- " + "w" * 400
    assert len(review_bullets(long)[0]) == 220


def test_band_text_is_shown_when_another_monitor_provides_it(tmp_path):
    _normal(tmp_path)
    h = json.loads((tmp_path / "health" / "slot1.json").read_text())
    cfg = load_slots()
    run_combined(tmp_path, cfg, DAY, weekly="off")
    hj = json.loads((tmp_path / "health.json").read_text())
    hj["slots"]["slot1"]["bands"] = {"words": "Inside its expected range."}
    (tmp_path / "health.json").write_text(json.dumps(hj))
    text = run_dashboard(tmp_path, cfg, NOW, repo_dir=None)["text"]
    assert "Too early to mean anything. Inside its expected range." in text
    assert h["tier"] == "OK"


def test_upcoming_times_follow_new_york_clock_changes():
    sat = upcoming(datetime(2026, 10, 31, 12, 0, tzinfo=NY))      # EDT; the daily check moves an hour after DST
    assert sat[0] == "- **Mon 2 Nov, 8:50 am ET**: trading accounts send their orders for the market open."
    assert sat[2] == "- **Mon 2 Nov, 4:30 pm ET**: daily health check (refreshes this page)."
    assert "**Sun 1 Nov**: weekly research check." in sat[4] and "**Mon 2 Nov**: monthly rebalance" in sat[5]
    fri = upcoming(NOW)
    assert "**Mon 9 Nov, 8:50 am ET**" in fri[0] and "**Fri 13 Nov**: weekly report." in fri[3]
    assert "**Tue 1 Dec**: monthly rebalance" in fri[5]


def test_sparkline_needs_two_points_and_stays_in_the_box():
    assert sparkline_svg(pd.Series([1.0], index=[pd.Timestamp("2026-11-02")])) is None
    idx = pd.to_datetime(DAYS)
    svg = sparkline_svg(pd.Series([100, 90, 120, 110, 130.0], index=idx), pd.Series([1, 1, 1, 1, 1.0], index=idx))
    xs = [float(v) for v in re.findall(r"(-?[\d.]+),", svg)]
    ys = [float(v) for v in re.findall(r",(-?[\d.]+)", svg)]
    assert min(xs) >= 0 and max(xs) <= 160 and min(ys) >= 0 and max(ys) <= 32


def test_monitor_workflow_runs_the_dashboard_in_the_combined_job():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "monitor.yml").read_text())
    lab = wf["jobs"]["daylab"]
    runs = [s.get("run", "") for s in lab["steps"]]
    i_comb = next(i for i, r in enumerate(runs) if "alpha_bot.monitor.combined" in r)
    i_dash = next(i for i, r in enumerate(runs) if "alpha_bot.monitor.dashboard" in r)
    i_commit = next(i for i, r in enumerate(runs) if "push_paper_reports.sh" in r or "git commit" in r)
    assert i_comb < i_dash < i_commit
    step = lab["steps"][i_dash]
    assert step.get("continue-on-error") is True and "always()" in step["if"]
    assert "DASHBOARD.md dashboard" in runs[i_commit]


@pytest.mark.parametrize("fixture", ["empty", "normal"])
def test_cli_dry_run_writes_nothing(tmp_path, fixture, capsys):
    from alpha_bot.monitor.dashboard import main
    if fixture == "normal":
        _normal(tmp_path)
    assert main(["--root", str(tmp_path), "--now", NOW.isoformat(), "--dry-run", "--repo-dir", str(tmp_path)]) == 0
    assert "# alpha-bot dashboard" in capsys.readouterr().out and not (tmp_path / DASHBOARD).exists()


def test_road_to_real_money_from_the_go_live_status_file(tmp_path):
    from test_golive import DAY0, make_paper, make_repo

    from alpha_bot.ops.golive import DirSource, evaluate

    root, repo = tmp_path / "paper", tmp_path / "repo"
    _normal(root)
    assert "Road to real money" not in _run(root, repo_dir=tmp_path / "nothing")        # no status file: skipped
    make_repo(repo)
    st = evaluate(repo, DirSource(make_paper(tmp_path / "fx", 0)), DAY0)
    (repo / "reports/golive").mkdir(parents=True)
    (repo / "reports/golive/status.json").write_text(json.dumps(st))
    text = _run(root, repo_dir=repo)
    sec = text.split("## Road to real money")[1].split("\n## ")[0]
    assert "| Check | B1 | Core | Growth |" in sec and "| Your dated \"go\" | ⏳ | ⏳ | ⏳ |" in sec
    assert "| Broker facts are up to date | ✅ | ✅ | ✅ |" in sec
    assert "1 of 9 done; earliest possible Thu 6 May 2027." in sec
    _mobile_ok(text)
