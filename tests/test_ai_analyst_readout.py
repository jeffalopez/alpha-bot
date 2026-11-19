"""scripts/ai_analyst_readout.py on synthetic ledgers, scores and prices with known answers (offline)."""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("ai_readout", ROOT / "scripts" / "ai_analyst_readout.py")
R = importlib.util.module_from_spec(_spec)
sys.modules["ai_readout"] = R
_spec.loader.exec_module(R)

N = 10                                         # synthetic names, CIK 1001.. (rank = k)
FILING_BASES = [date(2026, 11, 2), date(2027, 1, 15), date(2027, 4, 10), date(2027, 6, 30), date(2027, 9, 15)]


# ---------------------------------------------------------------------------------------------------- fixtures
def ai_row(cik: int, accepted: datetime, kind: str = "earnings_release", **over) -> dict:
    form = {"earnings_release": "8-K", "10-Q": "10-Q", "10-K": "10-K"}[kind]
    row = {"schema": "ai_scores/1", "rubric_version": "1.0", "model_id": "claude-opus-5-5",
           "scored_at": (accepted + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"), "ticker": f"T{cik}",
           "cik": cik, "accession": f"{cik:010d}-{accepted:%y}-{accepted.timetuple().tm_yday:06d}", "form": form,
           "kind": kind, "filed": accepted.date().isoformat(), "accepted": accepted.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "text_sha256": "0" * 64, "sections_used": ["results"], "citations": ["results"], "confidence": 1.0,
           "rationale": "Results beat the prior guide.",
           "scores": {"guidance_change": 1, "risks_materializing": 0, "promises_kept": 0, "balance_sheet_stress": 0,
                      "surprise_vs_prior_tone": 0}}
    row.update(over)
    return row


def write_jsonl(directory: Path, rows: list[dict]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    by: dict[str, list[dict]] = {}
    for r in rows:
        by.setdefault(r["scored_at"][:10], []).append(r)
    for day, rs in by.items():
        (directory / f"{day}.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rs))


def write_snapshot(repo: Path, prefix: str, ciks: list[int]) -> None:
    d = repo / "research" / "universe"
    d.mkdir(parents=True, exist_ok=True)
    lines = ["# synthetic", ",".join(["rank", "ticker", "cik", "company", "shares_outstanding", "shares_source",
                                      "shares_asof", "close", "market_cap"])]
    lines += [f"{i + 1},T{c},{c},Co {c},1,x,2026-10-30,100,{1e9 * (N - i)}" for i, c in enumerate(ciks)]
    (d / f"{prefix}_2026-10-30.csv").write_text("\n".join(lines) + "\n")


def sessions(start: str, end: str) -> pd.DatetimeIndex:
    return pd.bdate_range(start, end)


def write_ledger(root: Path, name: str, idx: pd.DatetimeIndex, rets: np.ndarray | float = 0.0) -> None:
    r = np.broadcast_to(np.asarray(rets, dtype=float), (len(idx),)).copy()
    r[0] = 0.0
    eq = 100000 * np.cumprod(1 + r)
    d = root / "reports" / "virtual" / name
    d.mkdir(parents=True, exist_ok=True)
    rows = ["session,equity,spy_close"] + [f"{t.date()},{e:.6f},{500 + i * 0.1:.4f}" for i, (t, e) in
                                           enumerate(zip(idx, eq, strict=True))]
    (d / "equity.csv").write_text("\n".join(rows) + "\n")


def write_prices(pdir: Path, idx: pd.DatetimeIndex, month_rets: list[np.ndarray]) -> None:
    """Name k's close steps by month_rets[i][k] on month-end i+1 (month-end 0 = 2026-11-30)."""
    pdir.mkdir(parents=True, exist_ok=True)
    me = R.month_ends(idx)
    me = [m for m in me if m >= pd.Timestamp("2026-11-30")]
    for k in range(N):
        level, out = 100.0, []
        for t in idx:
            for i, m in enumerate(me[1:]):
                if t == m and i < len(month_rets):
                    level *= 1 + month_rets[i][k]
            out.append(f"{t.date()},{level:.8f},{level:.8f}")
        (pdir / f"T{1001 + k}.csv").write_text("session,open,close\n" + "\n".join(out) + "\n")


def ai_world(tmp_path: Path, end: str, month_rets: list[np.ndarray], tilt_rets: np.ndarray | None = None):
    repo, paper, pdir = tmp_path / "repo", tmp_path / "paper", tmp_path / "prices"
    ciks = [1001 + k for k in range(N)]
    write_snapshot(repo, "top100_us", ciks)
    rows = [ai_row(c, datetime(b.year, b.month, b.day, 12, tzinfo=UTC) + timedelta(days=k))
            for b in FILING_BASES for k, c in enumerate(ciks)]
    write_jsonl(repo / "research" / "ai_scores", rows)
    idx = sessions("2026-10-30", end)
    write_ledger(paper, "top100_capweight", idx)
    alt = np.where(np.arange(len(idx)) % 2 == 0, 0.002, 0.0) if tilt_rets is None else tilt_rets
    write_ledger(paper, "ai_tilt_top100", idx, alt)
    write_prices(pdir, idx, month_rets)
    return repo, paper, pdir, idx


@pytest.fixture
def small(monkeypatch):
    """The prereg's coverage floors scaled to a 10-name universe (every other number unchanged)."""
    monkeypatch.setattr(R, "V1", replace(R.V1, min_names=3, clock_names=5))
    monkeypatch.setattr(R, "V2", replace(R.V2, min_names=3, clock_names=5))


def run(repo, paper, pdir, today, *args):
    return R.main(["ai", "--repo-dir", str(repo), "--paper-root", str(paper), "--prices-dir", str(pdir),
                   "--no-git-history", "--today", today, "--json", *args])


# ---------------------------------------------------------------------------------------------------- constants
def test_bars_are_the_preregs_numbers():
    assert R.AI_T_BAR == 3.17 and R.FED_T_BAR == 2.24 and R.raised_bar(2.24, 3) == 3.88
    v1 = (ROOT / R.V1.prereg).read_text()
    v2 = (ROOT / R.V2.prereg).read_text()
    fed = (ROOT / R.FED_PREREG).read_text()
    assert "Months with < 20 scored names are skipped" in v1 and R.V1.min_names == 20
    assert "fewer than 50 universe names have s ≠ 0" in v1 and R.V1.clock_names == 50
    assert "months with < 80 such names skipped" in v2 and R.V2.min_names == 80
    assert "≥ 200 of the 400 names have s ≠ 0" in v2 and R.V2.clock_names == 200
    assert "mean > 0 and t ≥ **3.17**" in v2 and "2.24 × √2 = **3.17**" in v2
    assert "≥ 0.50" in v1 and R.V1.ir_bar == R.V2.ir_bar == 0.50
    assert "p ≤ 0.10" in v2
    assert "**2027-12-01**" in v1 and "**2028-12-01**" in v1 and R.V1.looks == (date(2027, 12, 1), date(2028, 12, 1))
    assert "N ≥ 24 events" in fed and R.FED_MIN_EVENTS == 24
    assert "IR (annualized mean daily active / annualized TE) ≥ 0.30" in fed and R.FED_IR_BAR == 0.30
    assert "**2028-12-01**" in fed and "**2029-12-01**" in fed and R.FED_LOOKS == (date(2028, 12, 1), date(2029, 12, 1))
    assert "from 16 events" in fed and R.FED_KILL_EVENTS == 16


def test_helpers():
    idx = sessions("2026-11-25", "2027-01-04")
    assert [str(x.date()) for x in R.month_ends(idx)] == ["2026-11-30", "2026-12-31"]
    assert R.weekdays_between(date(2026, 11, 20), date(2026, 11, 24)) == 2      # Fri → Tue: Mon, Tue
    assert R.add_months(date(2027, 12, 1), 2) == date(2028, 2, 1)
    assert R.corr_t(0.8, 4) == pytest.approx(0.8 * math.sqrt(2) / 0.6)
    m, sd, t = R.mean_t([1.0, 1.0, -1.0])
    assert m == pytest.approx(1 / 3) and t == pytest.approx(0.5)


# ---------------------------------------------------------------------------------------------------- AI
def test_ai_progress_known_ic_and_p2(tmp_path, small, capsys):
    k = np.arange(N)
    up, down = 0.01 * (k + 1), -0.01 * (k + 1)
    repo, paper, pdir, idx = ai_world(tmp_path, "2027-03-03", [up, up, down])
    assert run(repo, paper, pdir, "2027-03-03") == 0
    res = json.loads(capsys.readouterr().out)
    assert res["mode"] == "progress"
    v1 = res["v1"]
    assert v1["clock"] == {"start": "2026-11-30", "shift_months": 0, "names_at_start": N, "decided": True}
    assert [m["ic"] for m in v1["months"]] == pytest.approx([1.0, 1.0, -1.0])
    assert v1["P1"]["mean_ic"] == pytest.approx(1 / 3) and v1["P1"]["t"] == pytest.approx(0.5)
    assert v1["P1"]["pass_so_far"] is False
    # P2: tilt earns 0.2% every other day, control flat → active = tilt's own daily returns
    win = idx[(idx >= pd.Timestamp("2026-11-30")) & (idx <= pd.Timestamp("2027-02-26"))]
    a = np.where(np.isin(idx, win), np.where(np.arange(len(idx)) % 2 == 0, 0.002, 0.0), 0.0)
    a = pd.Series(a, index=idx).loc[win].iloc[1:]
    assert v1["P2"]["cum_active"] == pytest.approx(float(np.prod(1 + a) - 1))
    assert v1["P2"]["ir"] == pytest.approx(float(a.mean() / a.std(ddof=1) * math.sqrt(252)))
    assert v1["P2"]["pass_so_far"] is True
    assert v1["P3"]["pass_so_far"] is True and v1["P3"]["valid"] == len(FILING_BASES) * N
    assert v1["P3"]["coverage"] == []                    # decisions of the 3 months are all before 2027-02-01
    assert res["V2"]["clock"]["decided"] is False                                  # no next-400 snapshot here
    assert res["diagnostics"]["v1_ic_by_model"]["claude-opus-5-5"]["mean_ic"] == pytest.approx(1 / 3)
    assert res["diagnostics"]["D-S"]["ic_earnings_only_mean"] == pytest.approx(1 / 3)


def test_ai_month_with_too_few_names_is_skipped(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(R, "V1", replace(R.V1, min_names=11, clock_names=5))      # 10 names < 11
    k = np.arange(N)
    repo, paper, pdir, _ = ai_world(tmp_path, "2027-01-05", [0.01 * (k + 1)])
    monkeypatch.setattr(R, "V2", replace(R.V2, clock_names=5))
    assert run(repo, paper, pdir, "2027-01-05") == 0
    p1 = json.loads(capsys.readouterr().out)["v1"]["P1"]
    assert p1["months"] == 0 and p1["skipped"] == 1


def test_ai_clock_shifts_when_coverage_short(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(R, "V1", replace(R.V1, min_names=3, clock_names=N + 1))
    repo, paper, pdir, _ = ai_world(tmp_path, "2027-01-05", [0.01 * (np.arange(N) + 1)])
    assert run(repo, paper, pdir, "2027-01-05") == 0
    ck = json.loads(capsys.readouterr().out)["v1"]["clock"]
    assert ck["decided"] is False and ck["needed"] == N + 1


def test_ai_verdict_refused_before_look_and_pass_after(tmp_path, small, capsys):
    k = np.arange(N)
    up = 0.01 * (k + 1)
    swap = up.copy()
    swap[[3, 4]] = swap[[4, 3]]                                    # ρ = 1 − 6·2/(10·99) in that month
    rets = [up] * 4 + [swap] + [up] * 7
    repo, paper, pdir, _ = ai_world(tmp_path, "2027-12-03", rets)
    audit = tmp_path / "audit.md"
    audit.write_text("independent audit\n")
    assert run(repo, paper, pdir, "2027-11-30", "--verdict", "--look", "1", "--audit", str(audit)) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["v1"]["verdict"].startswith("REFUSED")
    run(repo, paper, pdir, "2027-12-01", "--verdict", "--look", "1", "--audit", str(audit))
    out = json.loads(capsys.readouterr().out)
    v1 = out["v1"]
    assert v1["P1"]["months"] == 12
    assert [c["decision"] for c in v1["P3"]["coverage"]][0] == "2027-02-26" and len(v1["P3"]["coverage"]) == 9
    assert sorted(m["ic"] for m in v1["months"])[0] == pytest.approx(1 - 12 / 990)
    assert v1["P3"]["pass_so_far"] and v1["P2"]["pass_so_far"] and v1["P1"]["pass_so_far"]
    assert v1["verdict"] == "PASS" and v1["P4"]["met"] is True
    assert out["V2"]["verdict"].startswith("REFUSED")             # V2's clock never started here
    run(repo, paper, pdir, "2027-12-01", "--verdict", "--look", "1")              # no audit file → not PASS
    assert json.loads(capsys.readouterr().out)["v1"]["verdict"] == "EXTEND"


def test_integrity_counts_raw_timestamp_bugs_and_off_kind_rows():
    good = ai_row(1001, datetime(2026, 11, 2, 12, tzinfo=UTC))
    bad_ts = ai_row(1002, datetime(2026, 11, 2, 12, tzinfo=UTC), scored_at="2026-11-02T11:00:00Z")
    tenq = ai_row(1003, datetime(2026, 11, 2, 12, tzinfo=UTC), kind="10-Q")
    no_model = ai_row(1004, datetime(2026, 11, 2, 12, tzinfo=UTC), model_id=" ")
    lines = [("a", good), ("a", bad_ts), ("a", tenq), ("a", no_model), ("a", None)]
    v1 = R.integrity(lines, R.ai_scores.validate_row, "accepted")
    assert (v1["rows"], v1["valid"], v1["scored_le_time"], v1["missing_model_or_rubric"]) == (5, 2, 1, 2)
    assert v1["pass_so_far"] is False
    v2 = R.integrity(lines, R.ai_scores.validate_row, "accepted", ("earnings_release",))
    assert v2["valid"] == 1 and v2["non_earnings_rows"] == 1
    clean = R.integrity([("a", good)] * 20, R.ai_scores.validate_row, "accepted", ("earnings_release",))
    assert clean["pass_so_far"] is True


# ---------------------------------------------------------------------------------------------------- Fed
def fed_row(meeting: date, published: datetime, scores: dict, **over) -> dict:
    row = {"schema": "fed_scores/1", "rubric_version": "1.0", "model_id": "claude-opus-5-5",
           "scored_at": (published + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "doc_id": f"minutes-{meeting:%Y%m%d}", "kind": "minutes", "meeting": meeting.isoformat(),
           "published": published.strftime("%Y-%m-%dT%H:%M:%SZ"), "text_sha256": "0" * 64,
           "sections_used": ["document"], "citations": ["document"], "stance_level": 0, "confidence": 1.0,
           "rationale": "Tone shifted.", "scores": {"policy_path": 0, "inflation_concern": 0, "growth_outlook": 0,
                                                    "risk_concern": 0, **scores}}
    row.update(over)
    return row


EVENTS = [  # (meeting, published, scores → E, SPY jump g in the event's window)
    (date(2026, 10, 28), datetime(2026, 11, 18, 19, tzinfo=UTC), {"policy_path": 2, "inflation_concern": 2}, 0.01),
    (date(2026, 12, 9), datetime(2026, 12, 30, 19, tzinfo=UTC), {"policy_path": 1, "inflation_concern": 1}, 0.03),
    (date(2027, 1, 27), datetime(2027, 2, 17, 19, tzinfo=UTC), {"growth_outlook": 2}, 0.02),
    (date(2027, 3, 17), datetime(2027, 4, 7, 19, tzinfo=UTC), {"growth_outlook": 2, "policy_path": -2}, 0.04),
]


def fed_world(tmp_path: Path, end: str):
    repo, paper, pdir = tmp_path / "repo", tmp_path / "paper", tmp_path / "prices"
    write_jsonl(repo / "research" / "fed_scores", [fed_row(m, p, s) for m, p, s, _ in EVENTS])
    idx = sessions("2026-11-03", end)
    write_ledger(paper, "fed_b1_control", idx)
    write_ledger(paper, "fed_dial_b1", idx, np.where(np.arange(len(idx)) % 2 == 0, 0.001, 0.0))
    jumps = {}
    for _, pub, _, g in EVENTS:
        after = idx[idx.date > (pub + timedelta(hours=2)).date()]
        if len(after) > 2:
            jumps[after[2]] = g                    # inside (entry open, exit close]: entry = after[1]
    pdir.mkdir(parents=True)
    lvl, spy = 100.0, []
    for t in idx:
        lvl *= 1 + jumps.get(t, 0.0)
        spy.append(f"{t.date()},{lvl:.8f},{lvl:.8f}")
    (pdir / "SPY.csv").write_text("session,open,close\n" + "\n".join(spy) + "\n")
    (pdir / "BIL.csv").write_text("session,open,close\n" + "\n".join(f"{t.date()},100,100" for t in idx) + "\n")
    return repo, paper, pdir


def run_fed(repo, paper, pdir, today, *args):
    return R.main(["fed", "--repo-dir", str(repo), "--paper-root", str(paper), "--prices-dir", str(pdir),
                   "--no-git-history", "--today", today, "--json", *args])


def test_fed_progress_known_rho(tmp_path, capsys):
    repo, paper, pdir = fed_world(tmp_path, "2027-05-28")
    assert run_fed(repo, paper, pdir, "2027-05-28") == 0
    res = json.loads(capsys.readouterr().out)
    assert [e["E"] for e in res["events"]] == pytest.approx([-1.0, -0.5, 0.5, 1.0])
    assert [e["R"] for e in res["events"]] == pytest.approx([0.01, 0.03, 0.02, 0.04])
    p1 = res["P1"]
    assert p1["n"] == 4 and p1["rho"] == pytest.approx(0.8) and p1["t"] == pytest.approx(0.8 * math.sqrt(2) / 0.6)
    assert p1["pass_so_far"] is False                         # N < 24
    assert res["P2"]["cum_active"] > 0 and res["P2"]["pass_so_far"] is True
    assert res["P3"]["share_within_3bd"] == 1.0 and res["P3"]["scored_le_time"] == 0
    e0 = res["events"][0]
    assert (e0["d_e"], e0["entry"]) == ("2026-11-19", "2026-11-20")
    assert e0["exit"] == str(pd.bdate_range("2026-11-20", periods=15)[-1].date())


def test_fed_window_not_complete_is_pending(tmp_path, capsys):
    repo, paper, pdir = fed_world(tmp_path, "2026-12-04")
    run_fed(repo, paper, pdir, "2026-12-04")
    res = json.loads(capsys.readouterr().out)
    assert res["events"][0]["R"] is None and res["P1"]["n"] == 0


def test_fed_verdict_refused_before_look(tmp_path, capsys):
    repo, paper, pdir = fed_world(tmp_path, "2027-05-28")
    assert run_fed(repo, paper, pdir, "2028-11-30", "--verdict") == 2
    assert json.loads(capsys.readouterr().out)["verdict"].startswith("REFUSED")


def test_fed_release_latency_from_history(tmp_path):
    repo, paper, pdir = fed_world(tmp_path, "2027-05-28")

    class FakeHistory:
        def times(self, rel):                     # every file reaches a release 3 weekdays after its name date
            d = date.fromisoformat(Path(rel).stem)
            rel_d = d
            n = 0
            while n < 3:
                rel_d += timedelta(days=1)
                n += rel_d.weekday() < 5
            return None, datetime(rel_d.year, rel_d.month, rel_d.day, 8, tzinfo=UTC)

    prices = R.Prices(R.csv_loader(str(pdir)), date(2026, 11, 1), date(2027, 5, 28))
    res, _ = R.run_fed(repo, R.PaperSource(repo, root=str(paper)), prices, FakeHistory(), date(2027, 5, 28),
                       False, 1, None)
    assert res["P3"]["latency_bdays_median"] == 3.0 and res["P3"]["p2_decidable"] is False


def test_ai_v2_diagnostics_and_p5(tmp_path, small, capsys):
    k = np.arange(N)
    up, down = 0.01 * (k + 1), -0.01 * (k + 1)
    repo, paper, pdir, idx = ai_world(tmp_path, "2027-03-03", [up, up, down])
    ciks = [1001 + j for j in range(N)]
    write_snapshot(repo, "next400_us", ciks)
    rows = [ai_row(c, datetime(2026, 11, 2, 12, tzinfo=UTC) + timedelta(days=j)) for j, c in enumerate(ciks)]
    write_jsonl(repo / "research" / "ai_scores_next400", rows)
    alt = np.where(np.arange(len(idx)) % 3 == 0, 0.003, -0.001)
    for name, r in (("next400_capweight", 0.0), ("ai_tilt_next400", alt), ("ai_tilt_top100_h3", alt),
                    ("ai_q5_top100", 0.001), ("ai_q1_top100", 0.0)):
        write_ledger(paper, name, idx, r)
    assert run(repo, paper, pdir, "2027-03-03") == 0
    res = json.loads(capsys.readouterr().out)
    v2 = res["V2"]
    assert v2["clock"]["decided"] and [m["ic"] for m in v2["months"]] == pytest.approx([1.0, 1.0, -1.0])
    d = res["diagnostics"]
    assert d["D-D"]["months"] == 3 and d["D-D"]["spread_mean"] > 0
    assert d["D-D"]["control_minus_q1_mean"] == pytest.approx(0.0)
    assert d["D-H"]["v1_ic_by_lag"]["1"]["mean_ic"] == pytest.approx(1 / 3)
    assert d["D-H"]["v1_ic_by_lag"]["2"]["months"] == 2          # lag 2: months 2 and 3 (+1, −1)
    assert d["D-H"]["v1_ic_by_lag"]["2"]["mean_ic"] == pytest.approx(0.0)
    assert d["P5"]["days"] >= 30 and 0.0 <= d["P5"]["p_spa_c"] <= 1.0
