"""Go-live gate status (ops/golive.py, scripts/go_live_status.py) on synthetic repo + paper-reports trees."""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

from alpha_bot.ops import golive
from alpha_bot.ops.golive import CANDIDATES, DirSource, GitSource, evaluate, find_approvals, nth_session_after

REPO = Path(__file__).resolve().parents[1]
DAY0 = date(2026, 11, 2)
STRATS = {c.slot: c.strategy for c in CANDIDATES}
APPROVAL = ('- 2027-05-10: **Go-live approval (Jeff):** B1 (slot1), $5,000, taxable, cash-only, co-owner consent: '
            'none needed. Jeff: "go".')


def _sessions(n: int) -> list[date]:
    """Day 0 plus the next n sessions."""
    return [DAY0] + [nth_session_after(DAY0, i) for i in range(1, n + 1)]


def _w(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(obj if isinstance(obj, str) else json.dumps(obj))


def make_repo(root: Path, *, ready: bool = False, approval: str | None = None, reverify: str = "2027-08-01") -> Path:
    """A minimal repo: the real slot config and holdout log, plus synthetic evidence files."""
    for rel in ("config/paper_slots.yml", "research/holdout_log.csv"):
        _w(root / rel, (REPO / rel).read_text())
    _w(root / "tests/test_execution.py", "# drills\n")
    _w(root / "tests/test_orders_policy.py", "# small_account + collar tests\n")
    _w(root / "src/alpha_bot/execution/orders_policy.py", "")
    if ready:
        _w(root / "tests/test_live_path.py", "# FakeBroker(paper=False) drills; LIVE_ENABLED unset\n")
        _w(root / "config/live.json", {"capital_cap": 5000})
        _w(root / "reports/live/2027-05-01.json", {"read_only_check": {"ok": True}, "plan_matches_paper": True})
    rows = [{"strategy": s, "variant": v, "capital": 5000.0, "drag_vs_research_bps": 3.0, "te_vs_research_bps": 20.0}
            for s in STRATS.values() for v in ("fractional", "whole")]
    _w(root / "reports/live_readiness/scaling_results.json", {"small_account": rows})
    _w(root / "research/topics/broker-alpaca-live.md",
       f"# Broker\n\n> **Last reviewed:** 2026-11-01 · **Re-verify by:** {reverify} (fees); 2027-09-30 (order types)\n")
    _w(root / "RESEARCH.md", f"| [broker-alpaca-live](x) | Broker facts | 2026-11-01 | {reverify} |\n")
    dec = ["# Issues", "", "## 📌 Decisions made", "",
           "- 2026-10-31: **Paper trading only to start** (live off until Jeff approves it here).",
           *([approval] if approval else []), "", "## 🙋 Needs Jeff", ""]
    _w(root / "ISSUES.md", "\n".join(dec) + "\n")
    return root


def make_paper(root: Path, n_sessions: int, *, weeks_green: int = 0, fills_bps: float = 1.0,
               extra_fill: dict | None = None) -> Path:
    days = _sessions(n_sessions)
    for c in CANDIDATES:
        decs, fills = [], []
        for i, d in enumerate(days):
            ds = str(d)
            rep = {"mode": "execute", "strategy": c.strategy, "fill_date": ds,
                   "order_policy_used": {"mode": "collar", "collar_pct": 0.02, "max_retries": 3},
                   "performance": {"tracking": {"days": i, "cumulative_gap": 0.0005 * (i % 3), "te_annualized":
                                                0.004 if i > 1 else None}},
                   "orders": [{"leg": "f", "broker_status": "accepted", "symbol": "SPY"}] if i == 0 else []}
            _w(root / f"reports/{c.slot}/{ds}.json", rep)
            if i in (0, 30, 60):
                decs.append({"fill_date": ds, "trade": True, "weights": {"SPY": 1.0}})
                fills.append({"fill_date": ds, "symbol": "SPY", "side": "buy", "notional": 1000.0,
                              "slippage_bps": fills_bps, "client_order_id": f"ab-{ds}-{c.slot}-SPY"})
        if extra_fill:
            fills.append(extra_fill | {"client_order_id": extra_fill["client_order_id"].replace("SLOT", c.slot)})
        _w(root / f"state/{c.slot}/{c.strategy}.json", {"decisions": decs, "shadow_fills": fills})
        _w(root / f"state/{c.slot}/{c.strategy}.dry-run.json", {"decisions": []})
        _w(root / f"reports/{c.slot}/2099-01-01.dry-run.json", {"mode": "dry-run"})
        fri = date(2026, 11, 6)
        for k in range(weeks_green):
            _w(root / f"reports/weekly/{c.slot}/{fri + timedelta(weeks=k)}.md",
               "# Weekly bot report\n\n**Health:** 🟢 **GREEN**: everything ran normally.\n")
        _w(root / f"health/{c.slot}.json", {"day": str(days[-1]), "selftest": {"tests_rc": 0, "dryrun_rc": 0}})
    return root


def _gates(status: dict, slot: str = "slot1") -> dict[str, dict]:
    c = next(c for c in status["candidates"] if c["slot"] == slot)
    return {g["id"]: g for g in c["gates"]}


def _pass_exam(slot, *, repo_dir, today):
    return {"verdict": "PASS", "evidence": "synthetic verdict"}


# ---------------------------------------------------------------------- calendar
def test_exam_and_shadow_dates_match_the_preregistration():
    assert nth_session_after(DAY0, 63) == date(2027, 2, 3)          # prereg §4: session 63
    assert nth_session_after(DAY0, 126) == date(2027, 5, 5)         # verdict session
    assert nth_session_after(DAY0, 0) == DAY0


# ---------------------------------------------------------------------- day 1
def test_day_one_everything_pending_with_dates(tmp_path):
    repo = make_repo(tmp_path / "repo")
    paper = make_paper(tmp_path / "paper", 0)
    st = evaluate(repo, DirSource(paper), DAY0)
    assert st["read_only"] is True and st["live_trading_enabled"] is False
    assert [c["slot"] for c in st["candidates"]] == ["slot1", "slot8", "slot5"]
    for c in st["candidates"]:
        g = _gates(st, c["slot"])
        assert {k: v["status"] for k, v in g.items()} == {
            "G1": "pending", "G2": "pending", "G3": "pending", "G4": "pending", "G5": "pending",
            "G6": "pending", "G7": "pending", "G8": "pass", "G9": "pending"}
        assert g["G1"]["earliest"] == "2027-05-06"                  # day after session 126
        assert g["G3"]["earliest"] == "2027-02-03"
        assert "rebalance" in g["G3"]["note"]
        assert g["G4"]["earliest"] == "2026-11-27"                  # 4th Friday digest
        assert g["G6"]["earliest"] == "2026-12-01"                  # 21st collared session
        assert g["G2"]["earliest"] is None and "hook 8" in g["G2"]["evidence"]
        assert g["G9"]["earliest"] is None and not c["ready"]
        assert c["earliest_calendar_date"] == "2027-05-06"
    assert "1 of 9 gates pass" in golive.render(st)


def test_holdout_failure_is_reported_and_forward_exam_is_the_path(tmp_path):
    st = evaluate(make_repo(tmp_path / "r"), DirSource(make_paper(tmp_path / "p", 0)), DAY0)
    assert "holdout look #1 failed" in _gates(st, "slot1")["G1"]["evidence"]
    assert "holdout look #2 failed" in _gates(st, "slot8")["G1"]["evidence"]
    assert "no holdout look" in _gates(st, "slot5")["G1"]["evidence"]


# ---------------------------------------------------------------------- mid-way
def test_mid_way_counts_and_earliest_dates_move(tmp_path):
    repo = make_repo(tmp_path / "repo")
    paper = make_paper(tmp_path / "paper", 40, weeks_green=2)
    today = nth_session_after(DAY0, 40)
    g = _gates(evaluate(repo, DirSource(paper), today))
    assert g["G3"]["status"] == "pending" and "40/63 sessions, 2/3 rebalances" in g["G3"]["evidence"]
    assert g["G3"]["earliest"] == str(nth_session_after(today, 23))
    assert g["G4"]["status"] == "pending" and "2/4 green" in g["G4"]["evidence"]
    assert g["G4"]["earliest"] == str(date(2026, 11, 13) + timedelta(weeks=2))
    assert g["G6"]["status"] == "pass"                               # 41 collared sessions
    assert g["G5"]["status"] == "pending"                            # no amount yet
    assert "$5,000" in g["G5"]["evidence"]


def test_bad_fill_fails_g3_until_explained(tmp_path):
    bad = {"fill_date": "2026-11-03", "symbol": "SPY", "side": "buy", "notional": 10.0, "slippage_bps": 40.0,
           "client_order_id": "ab-20261103-SLOT-SPY-bw"}
    repo = make_repo(tmp_path / "repo")
    paper = make_paper(tmp_path / "paper", 10, extra_fill=bad)
    g = _gates(evaluate(repo, DirSource(paper), date(2026, 11, 16)))
    assert g["G3"]["status"] == "fail" and "worse than 25 bps not explained" in g["G3"]["evidence"]
    (repo / "reports/golive").mkdir(parents=True)
    why = "ab-20261103-slot1-SPY-bw: opening auction gap, not the strategy\n"
    (repo / "reports/golive/explanations.md").write_text(why)
    g = _gates(evaluate(repo, DirSource(paper), date(2026, 11, 16)))
    assert g["G3"]["status"] == "pending"


def test_tracking_break_and_open_halt_fail_now(tmp_path):
    repo = make_repo(tmp_path / "repo")
    paper = make_paper(tmp_path / "paper", 10, weeks_green=1)
    last = paper / "reports/slot1" / f"{nth_session_after(DAY0, 10)}.json"
    r = json.loads(last.read_text())
    r["performance"]["tracking"]["cumulative_gap"] = 0.03
    last.write_text(json.dumps(r))
    _w(paper / "alerts/slot1/open/reconciliation.json", {"id": "reconciliation", "tier": "HALT_SAFE"})
    g = _gates(evaluate(repo, DirSource(paper), date(2026, 11, 16)))
    assert g["G3"]["status"] == "fail" and "5-session gap break" in g["G3"]["evidence"]
    assert "outside ±0.50%" in g["G3"]["evidence"]
    assert g["G4"]["status"] == "fail" and "HALT_SAFE" in g["G4"]["evidence"]


def test_stale_facts_fail_g8(tmp_path):
    repo = make_repo(tmp_path / "repo", reverify="2026-10-01")
    g = _gates(evaluate(repo, DirSource(make_paper(tmp_path / "p", 0)), DAY0))
    assert g["G8"]["status"] == "fail" and "stale" in g["G8"]["evidence"]


def test_broken_or_failing_forward_exam_never_passes(tmp_path):
    repo, paper = make_repo(tmp_path / "repo"), DirSource(make_paper(tmp_path / "p", 0))

    def boom(slot, **_):
        raise RuntimeError("bug")

    assert _gates(evaluate(repo, paper, DAY0, exam=boom))["G1"]["status"] == "pending"
    fail = _gates(evaluate(repo, paper, DAY0, exam=lambda s, **_: {"verdict": "FAIL"}))["G1"]
    assert fail["status"] == "fail"


def test_default_exam_reads_a_committed_verdict(tmp_path):
    repo = make_repo(tmp_path / "repo")
    _w(repo / "reports/forward_exam/slot8_2027-05-06.json", {"slot": "slot8", "verdict": "PASS"})
    st = evaluate(repo, DirSource(make_paper(tmp_path / "p", 0)), DAY0)
    assert _gates(st, "slot8")["G1"]["status"] == "pass"
    assert _gates(st, "slot1")["G1"]["status"] == "pending"


# ---------------------------------------------------------------------- all green but G9
def test_all_green_but_g9(tmp_path):
    repo = make_repo(tmp_path / "repo", ready=True)
    paper = make_paper(tmp_path / "paper", 130, weeks_green=26)
    today = nth_session_after(DAY0, 130)
    st = evaluate(repo, DirSource(paper), today, exam=_pass_exam)
    for c in st["candidates"]:
        g = _gates(st, c["slot"])
        assert [k for k, v in g.items() if v["status"] != "pass"] == ["G9"], {k: v["evidence"] for k, v in g.items()}
        assert "proposed in config/live.json" in g["G5"]["evidence"]
        assert g["G9"]["status"] == "pending" and not c["ready"]
    assert "Your dated" in golive.render(st)


def test_jeffs_line_completes_only_the_named_candidate(tmp_path):
    repo = make_repo(tmp_path / "repo", ready=True, approval=APPROVAL)
    paper = make_paper(tmp_path / "paper", 130, weeks_green=26)
    st = evaluate(repo, DirSource(paper), nth_session_after(DAY0, 130), exam=_pass_exam)
    b1 = next(c for c in st["candidates"] if c["slot"] == "slot1")
    assert b1["ready"] and b1["passed"] == 9
    assert "$5,000, taxable" in _gates(st)["G9"]["evidence"]
    assert _gates(st, "slot8")["G9"]["status"] == "pending"
    assert st["live_trading_enabled"] is False                       # it never turns anything on


def test_cap_mismatch_fails_g7(tmp_path):
    repo = make_repo(tmp_path / "repo", ready=True, approval=APPROVAL.replace("$5,000", "$10,000"))
    paper = make_paper(tmp_path / "paper", 130, weeks_green=26)
    g = _gates(evaluate(repo, DirSource(paper), nth_session_after(DAY0, 130), exam=_pass_exam))
    assert g["G7"]["status"] == "fail" and "cap ≠ approved $10,000" in g["G7"]["evidence"]
    assert g["G5"]["status"] == "pending" and "not simulated" in g["G5"]["evidence"]


@pytest.mark.parametrize("line,missing", [
    (APPROVAL, []),
    (APPROVAL.replace(' Jeff: "go".', ""), ["Jeff's explicit \"go\""]),
    (APPROVAL.replace("cash-only, ", "").replace("taxable, ", ""), ["account type", "cash-only"]),
])
def test_approval_parser(line, missing):
    found = find_approvals(f"## 📌 Decisions made\n\n{line}\n\n## Other\n")
    assert len(found) == 1 and found[0]["missing"] == missing and found[0]["date"] == "2027-05-10"
    assert find_approvals(f"## 🙋 Needs Jeff\n\n{line}\n") == []    # only the Decisions section counts


# ---------------------------------------------------------------------- read-only plumbing
def test_git_source_reads_a_ref_without_touching_the_worktree(tmp_path):
    git = shutil.which("git") or "/usr/bin/git"
    paper = make_paper(tmp_path / "g", 2)

    def run(*a):
        subprocess.run([git, "-C", str(paper), *a], check=True, capture_output=True)

    run("init", "-q", "-b", "paper-reports")
    run("add", "-A")
    run("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "fixture")
    head = subprocess.run([git, "-C", str(paper), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    repo = make_repo(tmp_path / "repo")
    src = GitSource(paper, "paper-reports", git)
    assert len(src.list("reports/slot1")) == 4 and src.read("missing.json") is None
    st = evaluate(repo, src, DAY0)
    assert "2/63 sessions" in _gates(st)["G3"]["evidence"]
    after = subprocess.run([git, "-C", str(paper), "status", "--porcelain"], capture_output=True, text=True).stdout
    assert after == "" and head == subprocess.run([git, "-C", str(paper), "rev-parse", "HEAD"],
                                                  capture_output=True, text=True).stdout
    bad = GitSource(paper, "no-such-ref", git)
    assert bad.list("reports") == [] and bad.error


def test_cli_writes_only_the_status_file(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("go_live_status", REPO / "scripts" / "go_live_status.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    repo = make_repo(tmp_path / "repo")
    paper = make_paper(tmp_path / "paper", 3)
    before = {p for p in tmp_path.rglob("*") if p.is_file()}
    assert mod.main(["--repo-dir", str(repo), "--paper-root", str(paper), "--today", "2026-11-05"]) == 0
    after = {p for p in tmp_path.rglob("*") if p.is_file()}
    assert after - before == {repo / "reports/golive/status.json"}
    st = json.loads((repo / "reports/golive/status.json").read_text())
    assert st["generated_for"] == "2026-11-05" and len(st["candidates"]) == 3


def test_module_has_no_order_or_broker_path():
    text = (REPO / "src/alpha_bot/ops/golive.py").read_text()
    for word in ("submit_order", "AlpacaBroker", "TradingClient", "LIVE_TRADING_APPROVED=", "os.environ["):
        assert word not in text
