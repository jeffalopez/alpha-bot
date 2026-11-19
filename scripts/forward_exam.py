"""Forward exam FX-2026-11 evaluator (`research/prereg/forward_exam_2026-11.md`); logic in
`src/alpha_bot/research/forward_exam.py`.

    PYTHONPATH=src .venv/bin/python scripts/forward_exam.py status [--offline] [--candidate b1|core|growth]
                                                                   [--as-of YYYY-MM-DD] [--paper-root DIR]
    PYTHONPATH=src .venv/bin/python scripts/forward_exam.py verdict --candidate b1 --single-shot
    PYTHONPATH=src .venv/bin/python scripts/forward_exam.py review --candidate b1 --which review12 --single-shot

Paper records come from the `paper-reports` branch, read-only: by default the slot folders of
`origin/paper-reports` are extracted with `git archive` into a temporary directory (`--ref` to change the ref),
or `--root` points at an existing checkout. Market data (split-adjusted and total-return daily bars) comes from
Alpaca with slot1's data keys. The process sets `ALPHA_BOT_RESEARCH_ONLY=1`, so no order can be sent from it.

- `status`: the dry run. Progress (day 0, sessions elapsed, rebalances, verdict session) and, unless `--offline`,
  provisional per-rule readings, all labelled PROGRESS ONLY / NOT A VERDICT, plus the prereg ambiguities and the
  reading implemented for each. Writes nothing. Market data ends at the last completed day (`--as-of` or
  yesterday, whichever is earlier: the data plan refuses same-day SIP bars).
- `verdict`: needs `--single-shot`. Refuses (exit 3, nothing logged) before 2027-05-06 (prereg §8.2's earliest
  pass, a calendar floor on top of the session count), before the verdict session has closed, when a verdict is
  already logged for the clock, without a fresh committed audit, or from uncommitted evaluator/prereg files.
  Otherwise appends one line to `reports/forward_exam/verdicts.jsonl` and writes `<cand>_verdict_<day0>.{json,md}`.
- `review`: the §10 12/24-month reviews (`--live` if the candidate trades real money), `--single-shot`, the same
  refusals, after a logged PASS.

Audit file convention (CLAUDE.md §6, checked by `research/forward_exam.find_audit`): a committed
`research/audit/<YYYY-MM>_forward_exam_<anything>.md` (glob `*forward_exam*.md`) with the lines
`Audit date: YYYY-MM-DD` (on/after the verdict session), `Evaluator commit: <sha prefix of the last commit touching
the evaluator files>`, `Candidates: b1, core, growth` (or `all`) and `Audit verdict: CLEARED`.

`golive_verdict(slot, *, repo_dir, today)` is the G1 interface `ops/golive.py` reads: the logged verdict/review
records only (no market data, no broker).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pandas as pd

from alpha_bot.research import forward_exam as FX

RESEARCH_ONLY_ENV = "ALPHA_BOT_RESEARCH_ONLY"
EARLIEST_VERDICT = date(2027, 5, 6)           # prereg §8.2 "Earliest possible pass: 2027-05-06" (checked below)
PROGRESS_BANNER = "PROGRESS REPORT ONLY (dry run): NOT A VERDICT. Nothing here passes or fails a candidate (§8.2)."


def earliest_verdict() -> date:
    """§8.2's calendar floor, read from the committed prereg so the script can't drift from it."""
    FX._require(FX._norm(FX.PREREG_PATH.read_text()), f"Earliest possible pass: {EARLIEST_VERDICT.isoformat()}")
    return EARLIEST_VERDICT


def data_end(as_of: date, now: date | None = None) -> date:
    """Market data ends at the last completed day: same-day SIP bars are refused by the data plan (HTTP 403)."""
    return min(as_of, (now or date.today()) - timedelta(days=1))


def golive_verdict(slot: str, *, repo_dir: Path, today: date) -> dict:
    """GO_LIVE G1 interface for `ops/golive.py`: the logged single-shot record of the candidate on `slot`.
    PASS / FAIL from `reports/forward_exam/verdicts.jsonl` (a later failed §10 review on the same clock demotes:
    FAIL); SUSPENDED or nothing logged = PENDING. Reads the log only."""
    cand = next((c for c, v in FX.CANDIDATES.items() if v["slot"] == slot), None)
    if cand is None:
        return {"verdict": "PENDING", "evidence": f"{slot} is not a forward-exam candidate", "earliest": None}
    log = [r for r in FX.read_log(Path(repo_dir) / "reports" / "forward_exam") if r.get("candidate") == cand]
    verdicts = [r for r in log if r.get("kind") == "verdict" and r.get("result") in (FX.PASS, FX.FAIL)]
    if not verdicts:
        return {"verdict": "PENDING", "evidence": "no verdict logged in reports/forward_exam/verdicts.jsonl",
                "earliest": None}           # golive computes it from the slot's own day 0 (restarts shift it)
    v = verdicts[-1]
    ev = f"reports/forward_exam/verdicts.jsonl: {cand} verdict {v['result']} (session date {v.get('session_date')})"
    if v["result"] == FX.FAIL:
        return {"verdict": "FAIL", "evidence": ev, "earliest": None}
    bad = [r for r in log if str(r.get("kind", "")).startswith("review") and r.get("day0") == v.get("day0")
           and r.get("result") == FX.FAIL]
    if bad:
        return {"verdict": "FAIL", "evidence": f"{ev}; {bad[-1]['kind']} FAIL (session date "
                                               f"{bad[-1].get('session_date')}): demoted (§10)", "earliest": None}
    return {"verdict": "PASS", "evidence": ev, "earliest": None}


def extract_paper_reports(ref: str, slots: list[str], dest: Path) -> Path:
    """`git archive <ref> state/<slot> reports/<slot>` into `dest` (read-only: the branch is never checked out)."""
    paths = [p for s in slots for p in (f"state/{s}", f"reports/{s}")]
    have = subprocess.run(["git", "-C", str(FX.ROOT), "ls-tree", "--name-only", ref, "state/", "reports/"],
                          capture_output=True, text=True, timeout=60).stdout.split()
    paths = [p for p in paths if p in have]
    if not paths:
        return dest
    r = subprocess.run(["git", "-C", str(FX.ROOT), "archive", "--format=tar", ref, *paths], capture_output=True,
                       timeout=300)
    if r.returncode != 0:
        raise SystemExit(f"git archive {ref} failed: {r.stderr.decode(errors='replace')[:300]}")
    with tarfile.open(fileobj=BytesIO(r.stdout)) as tf:
        tf.extractall(dest, filter="data")
    return dest


def slot_records(root: Path, slot) -> tuple[dict | None, dict]:
    from alpha_bot.monitor.records import load_records

    rec = load_records(root, slot.strategy, slot.name)
    return rec.state, rec.reports


def restart_after(restarts: dict, cand: str) -> tuple[date | None, int]:
    rs = restarts.get(cand) or []
    return (date.fromisoformat(rs[-1]["after"]) if rs else None), FX.count_restarts(rs)


class MarketData:
    """Split-adjusted and total-return daily bars (SPY total return patched for distributions Alpaca missed)."""

    def __init__(self, source=None, log=print) -> None:
        if source is None:
            from alpha_bot.data.live import AlpacaLiveData

            source = AlpacaLiveData(log=None)
        self.src = source
        self.log = log
        self.notes: list[str] = []

    def bars(self, symbols: list[str], start: date, end: date) -> tuple[dict, dict]:
        split = self.src.daily_bars(symbols, start, end, "split")
        tr = self.src.daily_bars(symbols, start, end, "all")
        if "SPY" in tr and "SPY" in split:
            try:
                from alpha_bot.data.benchmark import distribution_yields, patch_missing_distributions

                tr["SPY"], ev = patch_missing_distributions(tr["SPY"], split["SPY"], distribution_yields("SPY"),
                                                            symbol="SPY")
                self.notes.append(f"SPY distributions checked: {len(ev)} event(s) not cleanly applied: {ev}")
            except Exception as e:  # noqa: BLE001 - recorded in provenance; the audit must look at it
                self.notes.append(f"SPY total-return patch unavailable ({type(e).__name__}: {e}); Alpaca adjusted used")
        return split, tr


def build(cand: str, slot, state: dict | None, reports: dict, md: MarketData | None, today: date,
          restarts: dict, explained: set[str], with_rerun: bool = True) -> FX.ForwardData | None:
    from alpha_bot.execution.live import LiveConfig, load_live_strategy

    after, _ = restart_after(restarts, cand)
    fills = (state or {}).get("shadow_fills") or []
    d0 = FX.first_fill_session(fills, after)
    if d0 is None or md is None:
        return None
    syms = sorted(set(slot.symbols or []) | {"SPY"} | {f["symbol"] for f in fills})
    start0 = pd.Timestamp((state or {}).get("start", {}).get("session") or d0).date()
    lb = int(slot.lookback or 320)
    first = min(start0, d0.date()) - timedelta(days=int(lb * 1.5) + 30) if with_rerun else start0 - timedelta(days=10)
    split, tr = md.bars(syms, first, data_end(today))
    rerun = None
    if with_rerun and cand in FX.CANDIDATES:
        cfg = LiveConfig(strategy=slot.strategy, params=slot.params, symbols=list(slot.symbols or []),
                         lookback_sessions=lb)
        adapter = load_live_strategy(slot.strategy, slot.params, cfg)
        end = tr["SPY"].index.max()
        rerun = FX.research_rerun(adapter, tr, list(slot.symbols or []), d0, end, FX.day0_weights(state, split, d0),
                                  lb)
    d = FX.assemble_slot(slot.name, state or {}, reports, split, tr, cand=cand if cand in FX.CANDIDATES else None,
                         rerun=rerun, explained=explained, restart_after=after, shadow_policy=slot.policy())
    if d is not None:
        d.provenance["market_data"] = md.notes[-3:]
    return d


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["status", "verdict", "review"])
    ap.add_argument("--candidate", choices=sorted(FX.CANDIDATES), default=None)
    ap.add_argument("--which", choices=sorted(FX.REVIEWS), default=None, help="review: review12 | review24")
    ap.add_argument("--live", action="store_true", help="review: the candidate trades real money (§10 actions)")
    ap.add_argument("--offline", action="store_true", help="status from the engine state only (no market data)")
    ap.add_argument("--root", "--paper-root", dest="root", default=None,
                    help="a paper-reports checkout (default: extract --ref read-only)")
    ap.add_argument("--ref", default="origin/paper-reports")
    ap.add_argument("--today", "--as-of", dest="today", default=None, help="the evaluation date (default: today)")
    ap.add_argument("--single-shot", action="store_true",
                    help="verdict/review: confirm this is the one-time look (prereg §8.2); required")
    a = ap.parse_args(argv)
    os.environ[RESEARCH_ONLY_ENV] = "1"          # no broker order can be sent from this process
    from alpha_bot.execution.slots import load_slots

    today = date.fromisoformat(a.today) if a.today else date.today()
    th = FX.load_thresholds()
    cfg = load_slots()
    cands = [a.candidate] if a.candidate else list(FX.CANDIDATES)
    if a.mode != "status" and not a.candidate:
        print("REFUSED: verdict/review need --candidate (one candidate per single-shot look)", file=sys.stderr)
        return 3
    if a.mode == "review" and not a.which:
        print("REFUSED: review needs --which review12|review24", file=sys.stderr)
        return 3
    if a.mode != "status" and not a.single_shot:
        print("REFUSED: verdict/review are one-time looks (prereg §8.2): pass --single-shot to confirm, after the "
              "independent audit (CLAUDE.md §6). For a dry run use `status`.", file=sys.stderr)
        return 3
    if a.mode == "verdict" and today < earliest_verdict():
        print(f"REFUSED: no verdict before {EARLIEST_VERDICT} (prereg §8.2 earliest possible pass); as-of {today}. "
              "Use `status` for a progress report.", file=sys.stderr)
        return 3
    slots = {c: cfg.slots.get(FX.CANDIDATES[c]["slot"]) for c in cands}
    ctrl = cfg.slots.get(FX.CONTROL["slot"])
    restarts = FX.load_restarts()
    with tempfile.TemporaryDirectory(prefix="fx_paper_") as tmp:
        root = Path(a.root) if a.root else extract_paper_reports(
            a.ref, [s.name for s in [*slots.values(), ctrl] if s is not None], Path(tmp))
        if a.mode == "status":
            out = []
            for c in cands:
                ended = FX.spec_check(c, slots[c])
                state, reports = slot_records(root, slots[c]) if slots[c] else (None, {})
                after, n_restarts = restart_after(restarts, c)
                row = FX.offline_progress(c, state, today, after)
                row["restarts"] = n_restarts
                if ended:
                    row["exam"] = f"{FX.ENDED}: spec changed ({ended}) → this candidate's exam is over (§9)"
                if not a.offline and not ended and row.get("day0"):
                    d = build(c, slots[c], state, reports, MarketData(), today, restarts,
                              FX.explained_tokens(FX.default_explanation_files()))
                    row["provisional"] = FX.status(c, d, th)
                out.append(row)
            if ctrl is not None:
                cstate, _ = slot_records(root, ctrl)
                out.append({"control": FX.offline_progress("control", cstate, today),
                            "spec_change": FX.spec_check("control", ctrl)})
            print(PROGRESS_BANNER, file=sys.stderr)
            print(json.dumps(FX._clean({"report": PROGRESS_BANNER, "as_of": str(today),
                                        "market_data_end": None if a.offline else str(data_end(today)),
                                        "candidates": out, "ambiguities": FX.AMBIGUITIES}), indent=1, default=str))
            return 0
        c = a.candidate
        kind = "verdict" if a.mode == "verdict" else a.which
        ended = FX.spec_check(c, slots[c])
        if ended:
            print(f"REFUSED: {c} exam ended by a spec change ({ended}); a changed strategy is a new candidate (§9)",
                  file=sys.stderr)
            return 3
        after, n_restarts = restart_after(restarts, c)
        if n_restarts > th["common"]["max_restarts"]:
            print(f"{c}: {n_restarts} implementation-fault restarts > {th['common']['max_restarts']}: FAIL (§8.3). "
                  "Log it in RESEARCH.md / ISSUES.md.", file=sys.stderr)
            return 4
        state, reports = slot_records(root, slots[c])
        md = MarketData()
        expl = FX.explained_tokens(FX.default_explanation_files())
        try:
            d = build(c, slots[c], state, reports, md, today, restarts, expl)
            if d is None:
                raise FX.ExamRefused(f"{c}: no fills yet")
            cstate, creports = slot_records(root, ctrl)
            cd = build("control", ctrl, cstate, creports, md, today, restarts, expl, with_rerun=False)
            res = FX.take_verdict(c, d, th, cd, today=today, kind=kind, live=a.live)
        except FX.ExamRefused as e:
            print(f"REFUSED: {e}", file=sys.stderr)
            return 3
    print(FX.render(res))
    print(f"logged to {FX.log_path()}; log it in RESEARCH.md and ISSUES.md → Decisions (§8.5)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
