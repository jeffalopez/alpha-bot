"""Go-live gate status (docs/GO_LIVE.md Part B, G1-G9) per candidate slot. Read-only.

    PYTHONPATH=src .venv/bin/python scripts/go_live_status.py [--today YYYY-MM-DD] [--ref origin/paper-reports]
        [--paper-root DIR] [--out reports/golive/status.json] [--no-write] [--json]

Prints a plain-English table (✅ pass / ⏳ pending / ❌ failing now, the evidence, and the earliest date each
pending gate can pass) and writes ``reports/golive/status.json``. Paper data is read with ``git show
<ref>:<path>`` (no checkout, no fetch: run ``git fetch origin paper-reports`` yourself for fresh data) or from
``--paper-root``. It never changes anything else, never contacts a broker and never enables live trading;
G9 only looks for Jeff's dated approval line in ISSUES.md. Logic: ``src/alpha_bot/ops/golive.py``.

``--plan`` prints instead the docs/GO_LIVE_PLAN.md decision-table action (``src/alpha_bot/ops/golive_plan.py``) from
the forward exam's logged single-shot records (``reports/forward_exam/``) and the paper equity of each candidate vs
the slot9 SPY control (drawdowns, and the tracking error the "lead larger than luck" bar scales with).
``--plan --propose BOOK --amount N`` exits 2 (REFUSED) unless the table allows exactly that.
``--plan --write-evidence`` also writes that evidence to ``reports/golive/plan_evidence.json``, which the live lock L5
(execution/live_locks.py) re-runs the table on; otherwise ``--plan`` writes nothing.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import statistics
import sys
from datetime import date
from pathlib import Path

from alpha_bot.ops import golive
from alpha_bot.ops import golive_plan as GP

REPO = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo-dir", default=str(REPO))
    p.add_argument("--ref", default=golive.PAPER_REF, help="git ref holding the paper-reports data")
    p.add_argument("--paper-root", default=None, help="read paper data from this directory instead of git")
    p.add_argument("--today", default=None)
    p.add_argument("--out", default=None, help=f"default: <repo>/{golive.STATUS_PATH}")
    p.add_argument("--no-write", action="store_true")
    p.add_argument("--json", action="store_true", help="print the JSON instead of the table")
    p.add_argument("--plan", action="store_true", help="the GO_LIVE_PLAN decision-table action (read-only)")
    p.add_argument("--propose", choices=[*GP.BOOKS, "spy"], default=None, help="--plan: check this book ...")
    p.add_argument("--amount", type=float, default=None, help="... at this first amount (exit 2 if not allowed)")
    p.add_argument("--write-evidence", action="store_true",
                   help=f"--plan: also write the table's evidence to {GP.EVIDENCE_PATH} (live lock L5 reads it)")
    a = p.parse_args(argv)
    repo = Path(a.repo_dir)
    today = date.fromisoformat(a.today) if a.today else date.today()
    git = shutil.which("git") or "/usr/bin/git"
    src = golive.DirSource(a.paper_root) if a.paper_root else golive.GitSource(repo, a.ref, git)
    if a.plan:
        ev, g5 = gather_evidence(repo, src), g5_at_start(repo, src)
        plan = GP.decide(ev, today, g5)
        if a.write_evidence:
            out = repo / GP.EVIDENCE_PATH
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(GP.evidence_record(ev, g5, str(today)), indent=1) + "\n")
            print(f"[go-live plan] wrote {out} (live lock L5 re-runs the table on it)")
        print(json.dumps(plan.as_dict(), indent=1, ensure_ascii=False) if a.json else GP.render(plan))
        if a.propose is not None:
            bad = GP.check_proposal(plan, a.propose, a.amount if a.amount is not None else -1.0)
            if bad:
                print("REFUSED: " + "; ".join(bad), file=sys.stderr)
                return 2
            print(f"allowed by the table: {a.propose} at ${a.amount:,.0f} (still Jeff's call, G9)")
        return 0
    status = golive.evaluate(repo, src, today)
    print(json.dumps(status, indent=1, ensure_ascii=False) if a.json else golive.render(status))
    if not a.no_write:
        out = Path(a.out) if a.out else repo / golive.STATUS_PATH
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(status, indent=1, ensure_ascii=False) + "\n")
        if not a.json:
            print(f"[go-live status] wrote {out}")
    return 0


def _equity(src: golive.Source, slot: str, strategy: str, lo: str, hi: str, cfg: dict) -> dict[str, float]:
    """Morning account equity of a slot's execute reports with lo ≤ day ≤ hi (read-only)."""
    sd = golive.load_slot(src, golive.Candidate(slot, slot, strategy, slot), cfg)
    out = {}
    for d, r in sd.reports.items():
        eq = (r.get("account") or {}).get("equity")
        if lo <= d <= hi and isinstance(eq, int | float) and eq > 0:
            out[d] = float(eq)
    return out


def _vs_spy(rec: dict | None, out_dir: Path) -> float | None:
    """Strategy return after live fees − SPY total return, from the evaluator's own record (prereg §7 'reported')."""
    if not rec:
        return None
    p = out_dir / f"{rec['candidate']}_{rec['kind']}_{rec['day0']}.json"
    try:
        r = json.loads(p.read_text()).get("reported_vs_spy") or {}
        s = r.get("strategy_return_after_live_fees", r.get("strategy_return"))
        return float(s) - float(r["spy_total_return"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _window(src: golive.Source, cfg: dict, cand: str, rec: dict | None
            ) -> tuple[float | None, float | None, float | None, int | None]:
    """Over the record's window, on the days both have equity: max drawdown of the candidate and of slot9, and the
    annualized tracking error of the candidate's daily returns vs slot9's with the number of returns behind it."""
    if not rec:
        return None, None, None, None
    b = GP.BOOKS[cand]
    lo, hi = str(rec["day0"]), str(rec["session_date"])
    me = _equity(src, b["slot"], b["strategy"], lo, hi, cfg)
    sp = _equity(src, GP.SPY["slot"], GP.SPY["strategy"], lo, hi, cfg)
    days = sorted(set(me) & set(sp))
    act = [me[d1] / me[d0] - sp[d1] / sp[d0] for d0, d1 in zip(days, days[1:], strict=False)]
    te = statistics.stdev(act) * math.sqrt(252) if len(act) >= 2 else None
    return (GP.max_drawdown([me[d] for d in days]), GP.max_drawdown([sp[d] for d in days]), te,
            len(act) if act else None)


def g5_at_start(repo: Path, src: golive.Source) -> dict[str, bool | None]:
    """Row T4g's check per unlevered book at the first amount ($1,000): GO_LIVE G5 AND the small-account fidelity
    check (reports/live_readiness/small_account_fidelity.json, scripts/small_account_fidelity.py) for the order style
    paper showed (fractional / whole; unknown = fails only if both fail). True pass, False fail, None not known yet."""
    import yaml

    from alpha_bot.backtest import small_account_fidelity as FID

    fid_rows = FID.load_rows(repo)

    cfg = yaml.safe_load((repo / "config" / "paper_slots.yml").read_text()) or {}
    out: dict[str, bool | None] = {}
    for cand in GP.ORDER:
        b = GP.BOOKS[cand]
        c = next((x for x in golive.CANDIDATES if x.slot == b["slot"]), None)
        if c is None:
            out[cand] = None
            continue
        sd = golive.load_slot(src, c, cfg)
        g = golive.g5(sd, repo, GP.START_CAPITAL)
        g5 = {golive.PASS: True, golive.FAIL: False}.get(g.status)
        variant = {"accepted": "fractional", "rejected": "whole"}.get(golive._fractional_status(sd) or "")
        both = [FID.verdict_at(fid_rows, b["strategy"], GP.START_CAPITAL, v) for v in ("fractional", "whole")]
        if variant is not None:
            fid = FID.verdict_at(fid_rows, b["strategy"], GP.START_CAPITAL, variant)
        else:
            fid = False if both == [False, False] else (True if both == [True, True] else None)
        out[cand] = GP.start_check(g5, fid)
    return out


def gather_evidence(repo: Path, src: golive.Source) -> dict[str, GP.Evidence]:
    """Per candidate: the logged single-shot verdict / 12-month review, the vs-SPY figures, and a spec change (§9)."""
    import yaml

    from alpha_bot.research import forward_exam as FX

    out_dir = repo / "reports" / "forward_exam"
    log = FX.read_log(out_dir)
    cfg = yaml.safe_load((repo / "config" / "paper_slots.yml").read_text()) or {}
    try:
        from alpha_bot.execution.slots import load_slots
        slots = load_slots(repo / "config" / "paper_slots.yml").slots
    except Exception:  # noqa: BLE001 - unreadable config: no spec check (the verdict log still decides)
        slots = None
    ev = {}
    for cand in GP.BOOKS:
        mine = [r for r in log if r.get("candidate") == cand]
        v = next((r for r in reversed(mine) if r.get("kind") == "verdict" and r.get("result") in (GP.PASS, GP.FAIL)),
                 None)
        r12 = next((r for r in reversed(mine) if v and r.get("kind") == "review12" and r.get("day0") == v.get("day0")
                    and r.get("result") in (GP.PASS, GP.FAIL)), None)
        verdict = v["result"] if v else GP.PENDING
        if slots is not None and verdict == GP.PENDING and FX.spec_check(cand, slots.get(GP.BOOKS[cand]["slot"])):
            verdict = GP.ENDED
        dd, cdd, te, n = _window(src, cfg, cand, v)
        r12dd, r12cdd, r12te, r12n = _window(src, cfg, cand, r12)
        ev[cand] = GP.Evidence(cand, verdict, _vs_spy(v, out_dir), dd, cdd, r12["result"] if r12 else None,
                               _vs_spy(r12, out_dir), None if None in (r12dd, r12cdd) else r12dd >= r12cdd,
                               te=te, sessions=n, review12_te=r12te, review12_sessions=r12n)
    return ev


if __name__ == "__main__":
    sys.exit(main())
