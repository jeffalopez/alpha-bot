"""Slot checkpoints SC-2026-11 (`research/prereg/slot_checkpoints_2026-11.md`): read-only KEEP / REPLACE reading.

    PYTHONPATH=src .venv/bin/python scripts/slot_checkpoints.py [--json] [--root DIR | --ref origin/paper-reports]

Prints, for every paper slot: its kind, day 0, sessions elapsed, the next checkpoint (session and date), the current
statistic (provisional, between checkpoints) and the verdict if today ("too early" until the first checkpoint that
can decide). Then the redundancy pairs and the ranked bench. It **writes nothing and changes no config**: a REPLACE
is acted on by hand at the next month-end rebalance (prereg §7), logged as a dated ISSUES.md decision.

Data, read-only, as `scripts/forward_exam.py`: `git archive` of `origin/paper-reports` (state/<slot>, reports/<slot>,
reports/paper_adjust, reports/virtual) into a temporary directory, or `--root` an existing checkout. No network, no
market data: every number comes from the paper records, `config/expected_bands.json` and the exam's verdict log.
The process sets `ALPHA_BOT_RESEARCH_ONLY=1`.

Implementation readings (stricter where the prereg is silent): an ungraded bench entry ranks as grade C; a bench
entry whose forward correlation can't be computed ranks after the ones that can; a missing equity value at a
checkpoint date gives "DATA MISSING", never a verdict; for the bench's E4 only exemption (b) (new instruments:
AVUV, IJS) applies, since every bench entry passed its bar and (a) would empty E4; the redundancy looks use the
youngest in-scope clock's checkpoints.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import dataclass, field
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PREREG = "research/prereg/slot_checkpoints_2026-11.md"
RESEARCH_ONLY_ENV = "ALPHA_BOT_RESEARCH_ONLY"

# ---------------------------------------------------------------- pre-registered numbers (prereg §2, §4–§8)
CHECKPOINTS = (63, 126, 252)        # then every 252
LAB_EVERY = 63                      # labs: quarterly
PERF_FROM = 126                     # no performance REPLACE at 63 (alpha spent 0)
BAND_P = 1.0                        # REPLACE if the excess percentile is below the band's p1
WINDOW_MAX = 252                    # after 252: trailing non-overlapping 252-session windows
CORR = 0.90                         # redundancy, at two consecutive checkpoints
CORR_TIE = 0.005
LAB_MIN_FILLS = 40
LAB_CI_BP = 1.0
LAB_MIN_FILL_RATE = 0.80
BENCH_MIN_SESSIONS = 63

# slot → {strategy: spec}. A strategy not listed here is UNREGISTERED: the prereg needs an amendment first.
REGISTRY: dict[str, dict[str, dict[str, Any]]] = {
    "slot1": {"spy_voltarget": {"kind": "exam", "cand": "b1"}},
    "slot5": {"core_growth": {"kind": "exam", "cand": "growth", "exempt_instruments": True}},
    "slot8": {"core_portfolio": {"kind": "exam", "cand": "core"}},
    "slot9": {"buy_and_hold": {"kind": "control"}},
    "slot2": {"stmom_top500_long": {"kind": "learning"}, "superbot_growth": {"kind": "flagship"}},
    "slot3": {"quality_core": {"kind": "learning"}},
    "slot6": {"smallmid_composite": {"kind": "learning", "exempt_instruments": True}},
    "slot4": {"daylab": {"kind": "lab"}},
    "slot7": {"daylab": {"kind": "lab"}},
}
REDUNDANCY_SCOPE = ("slot1", "slot2", "slot3", "slot5", "slot6", "slot8")
GRADE_ORDER = {"A": 0, "B": 1, "B-": 2, "C": 3}
# prereg §7: eligible-by-design entries (passed their own bar). Others in virtual.strategies are never eligible (E2/E5).
BENCH: dict[str, dict[str, Any]] = {
    "sb3_superbot": {"new_instruments": True, "grade": "B-", "registered": "2026-11-02", "standing_for": "slot2",
                     "question": "golive"},
    "fwd0_scv_avuv": {"new_instruments": True, "grade": "B", "registered": "2026-11-01", "question": "golive"},
    "fwd0_scv_ijs": {"new_instruments": True, "grade": "B", "registered": "2026-11-01", "question": "golive"},
    "sb2_core_gold": {"grade": "B", "registered": "2026-11-02", "question": "golive"},
    "core_tranche": {"grade": "B", "registered": "2026-11-02", "question": "golive"},
    "b1_shy": {"grade": "B-", "registered": "2026-11-02", "question": "golive"},
    "b1_gold": {"grade": None, "registered": "2026-11-02", "question": "golive"},
}
QUESTION_ORDER = {"golive": 0, "instruments": 1}


# ---------------------------------------------------------------- calendar and checkpoints
def checkpoints_upto(n: int, kind: str) -> list[int]:
    """Every checkpoint session ≤ n (n ≥ 0) for this kind."""
    if kind == "lab":
        return list(range(LAB_EVERY, n + 1, LAB_EVERY))
    out = [k for k in CHECKPOINTS if k <= n]
    k = CHECKPOINTS[-1] + 252
    while k <= n:
        out.append(k)
        k += 252
    return out


def next_checkpoint(n: int, kind: str) -> int:
    later = checkpoints_upto(n + 600, kind)
    return next(k for k in later if k > n)


def session_dates(day0: date, n: int) -> list[date]:
    """The first n NYSE sessions after day 0 (broker-free fallback calendar, as forward_exam.offline_progress)."""
    from alpha_bot.monitor.records import sessions

    end = date(day0.year + 1 + n // 200, 12, 31)
    cal, _ = sessions(day0, end)
    return [d for d in cal if d > day0][:n]


# ---------------------------------------------------------------- statistics
def window(eq: pd.Series, day0: pd.Timestamp, h: int, dates: list[date]) -> pd.Series | None:
    """Closes from the window start to session h: day 0 → h for h ≤ 252, else the trailing 252 sessions."""
    if len(dates) < h:
        return None
    end = pd.Timestamp(dates[h - 1])
    start = day0 if h <= WINDOW_MAX else pd.Timestamp(dates[h - WINDOW_MAX - 1])
    if end not in eq.index or start not in eq.index:
        return None
    return eq[(eq.index >= start) & (eq.index <= end)]


def band_reading(entry: dict | None, strategy: str, w: pd.Series | None, ctrl: pd.Series | None, h: int) -> dict:
    """Excess vs the control over the window, placed in the slot's own `excess` band (monitor/bands.place)."""
    from alpha_bot.monitor.bands import live_metrics, place

    if entry is None or entry.get("strategy") != strategy:
        return {"status": "NO BAND", "note": f"no band for `{strategy}`: rebuild config/expected_bands.json"}
    if w is None or ctrl is None:
        return {"status": "DATA MISSING"}
    c = ctrl.reindex(w.index)
    if c.isna().any():
        return {"status": "DATA MISSING", "note": "control equity missing on a window date"}
    hb = str(min(h, WINDOW_MAX)) if h >= 63 else None
    cell = (entry.get("horizons") or {}).get(hb) if hb else None
    live = live_metrics(w, c)
    out = {"status": "OK", "horizon": hb, "excess": live.get("excess"), "return": live["return"],
           "control": live.get("spy"), "sharpe_diff_info": sharpe_diff(w, c)}
    if cell is None:
        out.update(status="NO HORIZON", note="window shorter than 63 sessions: no band horizon")
        return out
    pl = place(live, cell, ("excess",))
    m = pl["metrics"].get("excess")
    if m:
        out.update(pct=m["pct"], p50=m["p50"], regime=pl["regime"], p1=_p1(cell, pl["regime"]))
    return out


def _p1(cell: dict, regime: str | None) -> float | None:
    g = (cell["excess"].get(regime) if regime else None) or cell["excess"]["all"]
    return g[0] if g else None


def sharpe_diff(w: pd.Series, c: pd.Series) -> float | None:
    """Informational only (prereg §3): annualized Sharpe (rf 0) of the slot minus the control's, same days."""
    def sr(s: pd.Series) -> float | None:
        r = s.pct_change().dropna()
        return float(r.mean() / r.std(ddof=1) * math.sqrt(252)) if len(r) > 2 and r.std(ddof=1) > 0 else None
    a, b = sr(w), sr(c)
    return a - b if a is not None and b is not None else None


def perf_verdict(reading: dict, h: int) -> str:
    if h < PERF_FROM:
        return "KEEP (no performance look before 126)"
    if reading.get("status") != "OK" or reading.get("pct") is None:
        return reading.get("status", "DATA MISSING")
    return "REPLACE (excess below own band p1)" if reading["pct"] < BAND_P else "KEEP"


def corr_matrix(rets: dict[str, pd.Series], start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    df = pd.DataFrame({k: v[(v.index > start) & (v.index <= end)] for k, v in rets.items()}).dropna()
    return df.corr() if len(df) > 2 else pd.DataFrame()


def redundant(now: pd.DataFrame, prev: pd.DataFrame, exempt: set[str], older: list[str]) -> dict[str, Any]:
    """Prereg §6: pairs > CORR at both looks; within a pair the non-exempt slot with the higher mean correlation to
    the other in-scope slots is replaced; ties keep the older slot (earlier in `older`)."""
    pairs, out = [], {}
    names = [n for n in now.columns if n in prev.columns]
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if now.loc[a, b] > CORR and prev.loc[a, b] > CORR:
                pairs.append((a, b, float(now.loc[a, b]), float(prev.loc[a, b])))
    mean = {n: float(now.loc[n, [m for m in names if m != n]].mean()) for n in names} if len(names) > 1 else {}
    for a, b, c1, c0 in pairs:
        cands = [x for x in (a, b) if x not in exempt]
        if not cands:
            continue
        if len(cands) == 2:
            if abs(mean[a] - mean[b]) < CORR_TIE:
                go = max(cands, key=lambda x: older.index(x) if x in older else 99)
            else:
                go = max(cands, key=lambda x: mean[x])
        else:
            go = cands[0]
        out[go] = f"redundant with {b if go == a else a}: corr {c1:.3f} now, {c0:.3f} at the previous checkpoint"
    return {"pairs": pairs, "replace": out}


def lab_stats(rows: list[dict], start: date, end: date) -> dict[str, dict]:
    """Per sleeve from fill_realism.csv rows in (start, end]: fills, mean cost bp, 95% CI half-width, fill rate."""
    by: dict[str, dict[str, list]] = {}
    for r in rows:
        try:
            d = date.fromisoformat(str(r.get("session", ""))[:10])
        except ValueError:
            continue
        if not (start < d <= end):
            continue
        s = by.setdefault(r.get("sleeve") or "?", {"placed": [], "costs": []})
        qty, filled = _f(r.get("qty")), _f(r.get("filled_qty"))
        s["placed"].append((qty or 0.0, filled or 0.0))
        cost = _f(r.get("cost_bps"))
        if filled and filled > 0 and cost is not None:
            s["costs"].append(cost)
    out = {}
    for name, s in sorted(by.items()):
        c = np.asarray(s["costs"], dtype=float)
        n = len(c)
        half = float(1.96 * c.std(ddof=1) / math.sqrt(n)) if n > 1 else None
        placed = sum(q for q, _ in s["placed"])
        rate = sum(min(f, q) for q, f in s["placed"]) / placed if placed > 0 else None
        out[name] = {"fills": n, "mean_cost_bp": float(c.mean()) if n else None, "ci_half_bp": half,
                     "fill_rate": rate}
    return out


def lab_verdict(stats: dict[str, dict]) -> dict[str, Any]:
    """Prereg §5: answered (≥ 40 fills, CI ≤ 1 bp) or unmeasurable (fill rate < 80%) → REPLACE-eligible; at most one
    sleeve per lab per quarter: the one with the most fills."""
    elig = {}
    for k, s in stats.items():
        if s["fill_rate"] is not None and s["fill_rate"] < LAB_MIN_FILL_RATE:
            elig[k] = f"unmeasurable: fill rate {s['fill_rate']:.0%} < {LAB_MIN_FILL_RATE:.0%}"
        elif s["fills"] >= LAB_MIN_FILLS and s["ci_half_bp"] is not None and s["ci_half_bp"] <= LAB_CI_BP:
            elig[k] = f"answered: {s['fills']} fills, mean {s['mean_cost_bp']:.2f} ± {s['ci_half_bp']:.2f} bp"
    pick = max(elig, key=lambda k: (stats[k]["fills"], k)) if elig else None
    return {"eligible": elig, "replace_sleeve": pick}


def _f(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def rank_bench(ledgers: dict[str, pd.Series], virtual_names: list[str], real_rets: dict[str, pd.Series],
               target: str | None = None) -> list[dict]:
    """Prereg §7: eligible entries (E1–E5), ranked by standing decision, grade, question, max forward corr,
    registration date, name. Forward return is never a key."""
    rows = []
    for name in virtual_names:
        meta = BENCH.get(name)
        if meta is None:
            continue
        eq = ledgers.get(name)
        n = max(len(eq) - 1, 0) if eq is not None else 0
        r = eq.pct_change().dropna() if eq is not None else pd.Series(dtype=float)
        corrs = {}
        for s, rr in real_rets.items():
            if s == target:
                continue
            j = pd.concat([r, rr], axis=1, join="inner").dropna()
            if len(j) > 2:
                corrs[s] = float(j.iloc[:, 0].corr(j.iloc[:, 1]))
        mx = max(corrs.values()) if corrs else None
        standing = target is not None and meta.get("standing_for") == target
        why = []
        if n < BENCH_MIN_SESSIONS and not standing:
            why.append(f"E1: {n} < {BENCH_MIN_SESSIONS} forward sessions")
        if mx is not None and mx > CORR and not meta.get("new_instruments"):
            why.append(f"E4: corr {mx:.3f} > {CORR} with {max(corrs, key=corrs.get)}")
        rows.append({"name": name, "grade": meta["grade"] or "ungraded (as C)", "sessions": n, "max_corr": mx,
                     "standing": standing, "eligible": not why, "why_not": why,
                     "_key": (0 if standing else 1, GRADE_ORDER.get(meta["grade"] or "C", 3),
                              QUESTION_ORDER.get(meta["question"], 9), 9 if mx is None else mx,
                              meta["registered"], name)})
    rows.sort(key=lambda x: (not x["eligible"], x["_key"]))
    for x in rows:
        x.pop("_key")
    return rows


# ---------------------------------------------------------------- per-slot evaluation
@dataclass
class SlotData:
    name: str
    strategy: str
    state: dict | None = None
    equity: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))
    lab_rows: list[dict] = field(default_factory=list)
    since: date | None = None


def day0_of(sd: SlotData) -> date | None:
    from alpha_bot.research.forward_exam import first_fill_session

    if sd.lab_rows:
        ds = sorted(str(r.get("session"))[:10] for r in sd.lab_rows if (_f(r.get("filled_qty")) or 0) > 0)
        return date.fromisoformat(ds[0]) if ds else None
    d0 = first_fill_session((sd.state or {}).get("shadow_fills") or [])
    return d0.date() if d0 is not None else None


def elapsed(sd: SlotData, d0: date, today: date) -> int:
    if sd.lab_rows:
        last = max(date.fromisoformat(str(r.get("session"))[:10]) for r in sd.lab_rows)
    else:
        last = sd.equity.index.max().date() if len(sd.equity) else d0
    last = min(last, today)
    return sum(1 for d in session_dates(d0, 1300) if d <= last)


def evaluate(data: dict[str, SlotData], bands: dict | None, exam_log: list[dict], today: date,
             ledgers: dict[str, pd.Series] | None = None, virtual_names: list[str] | None = None) -> dict:
    """The whole reading: per-slot rows, redundancy and the bench. Pure (inputs → dict)."""
    bands = bands or {}
    ctrl = data.get("slot9")
    ctrl_eq = ctrl.equity if ctrl is not None else None
    rows: dict[str, dict] = {}
    rets: dict[str, pd.Series] = {}
    cps_by: dict[str, tuple[date, list[int], list[date]]] = {}
    for name, sd in sorted(data.items()):
        spec = REGISTRY.get(name, {}).get(sd.strategy)
        row: dict[str, Any] = {"slot": name, "strategy": sd.strategy}
        rows[name] = row
        if spec is None:
            row.update(kind="unregistered", verdict="UNREGISTERED: amend the prereg before this slot can be judged")
            continue
        kind = spec["kind"]
        row["kind"] = kind
        d0 = day0_of(sd)
        if d0 is None:
            row.update(verdict="too early (no fills yet: the clock starts at the first fill session's close)")
            continue
        n = elapsed(sd, d0, today)
        dates = session_dates(d0, max(n, next_checkpoint(n, kind)) + 1)
        nxt = next_checkpoint(n, kind)
        cps = checkpoints_upto(n, kind)
        row.update(day0=str(d0), sessions=n, next_checkpoint=nxt, next_checkpoint_date=str(dates[nxt - 1]),
                   last_checkpoint=cps[-1] if cps else None)
        if kind not in ("lab", "control") and len(sd.equity):
            rets[name] = sd.equity[sd.equity.index >= pd.Timestamp(d0)].pct_change().dropna()
            cps_by[name] = (d0, cps, dates)
        if kind == "exam":
            row.update(statistic="governed by FX-2026-11 (scripts/forward_exam.py status)",
                       verdict=_exam_verdict(spec["cand"], str(d0), exam_log))
        elif kind == "control":
            w = sd.equity[sd.equity.index >= pd.Timestamp(d0)]
            row.update(statistic={"return_since_day0": float(w.iloc[-1] / w.iloc[0] - 1) if len(w) > 1 else None},
                       verdict="KEEP (control: never replaced)")
        elif kind == "lab":
            q0 = d0 if not cps else dates[cps[-1] - 1]
            row["statistic"] = {"this_quarter": lab_stats(sd.lab_rows, q0, dates[n - 1] if n else d0)}
            if not cps:
                row["verdict"] = f"too early (first quarterly checkpoint at session {LAB_EVERY})"
            else:
                p0 = d0 if cps[-1] == LAB_EVERY else dates[cps[-1] - LAB_EVERY - 1]
                lv = lab_verdict(lab_stats(sd.lab_rows, p0, dates[cps[-1] - 1]))
                pick = lv["replace_sleeve"]
                row["verdict"] = (f"at checkpoint {cps[-1]}: KEEP lab; sleeve `{pick}` REPLACE-eligible via a "
                                  f"committed lab prereg ({lv['eligible'][pick]})" if pick else
                                  f"at checkpoint {cps[-1]}: KEEP (no sleeve answered or unmeasurable)")
        else:
            entry = (bands.get("slots") or {}).get(name)
            cur = sd.equity[sd.equity.index >= pd.Timestamp(d0)]
            row["statistic"] = band_reading(entry, sd.strategy, cur, ctrl_eq, len(cur) - 1) if len(cur) > 1 else {}
            row["statistic"]["label"] = "provisional (day 0 → latest), NOT a verdict"
            if not cps:
                row["verdict"] = f"too early (next checkpoint {nxt} on {dates[nxt - 1]})"
            else:
                h = cps[-1]
                rd = band_reading(entry, sd.strategy, window(sd.equity, pd.Timestamp(d0), h, dates), ctrl_eq, h)
                row["checkpoint_reading"] = rd
                v = perf_verdict(rd, h)
                if kind == "flagship" and v.startswith("KEEP"):
                    v += " (version upgrades: flagship rule)"
                row["verdict"] = f"at checkpoint {h}: {v}"
    exempt = {s for s, r in rows.items() if _exempt(r)}
    red = _redundancy(rets, cps_by, exempt)
    for s, why in red["replace"].items():
        rows[s]["verdict"] = f"{rows[s].get('verdict')}; REPLACE ({why})"
    target = next((s for s, r in rows.items() if r.get("kind") not in ("lab", "control")
                   and "REPLACE (" in str(r.get("verdict"))), None)
    real = {s: r for s, r in rets.items() if s in REDUNDANCY_SCOPE}
    bench = rank_bench(ledgers or {}, virtual_names or [], real, target) if virtual_names else []
    return {"prereg": PREREG, "today": str(today), "slots": list(rows.values()), "redundancy": red,
            "exempt_from_redundancy": sorted(exempt), "bench_target": target, "bench": bench}


def _exempt(row: dict) -> bool:
    """Prereg §6 exemptions: (a) go-live path (exam slots unless their exam failed; the flagship); (b) instruments."""
    spec = REGISTRY.get(row["slot"], {}).get(row.get("strategy"), {})
    if spec.get("exempt_instruments"):
        return True
    if spec.get("kind") == "exam":
        return not str(row.get("verdict", "")).startswith("REPLACE")
    return spec.get("kind") == "flagship"


def _redundancy(rets: dict[str, pd.Series], cps_by: dict, exempt: set[str]) -> dict:
    scope = [s for s in REDUNDANCY_SCOPE if s in rets and s in cps_by]
    if len(scope) < 2:
        return {"pairs": [], "replace": {}, "note": "fewer than two in-scope slots with returns"}
    d0, cps, dates = max((cps_by[s] for s in scope), key=lambda x: x[0])   # the youngest clock decides the looks
    if len(cps) < 2:
        return {"pairs": [], "replace": {}, "note": "needs two checkpoints (first redundancy verdict at 126)"}
    now = corr_matrix({s: rets[s] for s in scope}, pd.Timestamp(d0), pd.Timestamp(dates[cps[-1] - 1]))
    prev = corr_matrix({s: rets[s] for s in scope}, pd.Timestamp(d0), pd.Timestamp(dates[cps[-2] - 1]))
    if now.empty or prev.empty:
        return {"pairs": [], "replace": {}, "note": "not enough common sessions"}
    return redundant(now, prev, exempt, list(REDUNDANCY_SCOPE))


def _exam_verdict(cand: str, day0: str, log: list[dict]) -> str:
    recs = [r for r in log if r.get("candidate") == cand and r.get("day0") == day0]
    bad = [r for r in recs if r.get("result") == "FAIL"]
    if bad:
        return f"REPLACE (FX-2026-11 {bad[-1].get('kind')} FAIL on {bad[-1].get('session_date')}: demote, §9)"
    ok = [r for r in recs if r.get("result") == "PASS"]
    return f"KEEP (FX-2026-11 {ok[-1]['kind']} PASS)" if ok else "KEEP (FX-2026-11 in progress)"


# ---------------------------------------------------------------- loading (read-only)
def extract(ref: str, paths: list[str], dest: Path) -> Path:
    """`git archive <ref> <paths>` into `dest`; the branch is never checked out."""
    have = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "--name-only", ref, "state/", "reports/"],
                          capture_output=True, text=True, timeout=60).stdout.split()
    paths = [p for p in paths if p in have]
    if not paths:
        return dest
    r = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=tar", ref, *paths], capture_output=True,
                       timeout=300)
    if r.returncode != 0:
        raise SystemExit(f"git archive {ref} failed: {r.stderr.decode(errors='replace')[:300]}")
    with tarfile.open(fileobj=BytesIO(r.stdout)) as tf:
        tf.extractall(dest, filter="data")
    return dest


def _csv(p: Path) -> list[dict]:
    if not p.exists():
        return []
    with p.open(newline="") as fh:
        return list(csv.DictReader(fh))


def load(root: Path, cfg) -> tuple[dict[str, SlotData], dict[str, pd.Series], list[str]]:
    from alpha_bot.monitor.bands import _adjusted, _equity
    from alpha_bot.monitor.records import load_records

    ctrl_adj = _adjusted(root, "slot9")
    data = {}
    for name, s in cfg.slots.items():
        rec = load_records(root, s.strategy, name)
        lab = s.strategy == "daylab"                     # labs: execution quality only (no equity statistic)
        eq = pd.Series(dtype=float) if lab else _equity(rec)
        adj = None if lab else _adjusted(root, name)
        if adj is not None and ctrl_adj is not None:     # as bands.assess: adjusted only when both have a ledger
            eq = adj
        rows = _csv(root / "reports" / name / "fill_realism.csv") if lab else []
        data[name] = SlotData(name, s.strategy, rec.state, eq, rows, s.since)
    ledgers = {}
    names = list((cfg.virtual.strategies if cfg.virtual else {}) or {})
    for v in names:
        rows = _csv(root / "reports" / "virtual" / v / "equity.csv")
        if rows:
            ledgers[v] = pd.Series({pd.Timestamp(r["session"]): float(r["equity"]) for r in rows}).sort_index()
    return data, ledgers, names


def render(res: dict) -> str:
    out = [f"Slot checkpoints ({res['prereg']}), as of {res['today']}. Read-only; a REPLACE is acted on at the next "
           "month-end rebalance (prereg §7).", ""]
    for r in res["slots"]:
        nxt = f"next checkpoint {r['next_checkpoint']} on {r['next_checkpoint_date']}" if "next_checkpoint" in r else ""
        out.append(f"- {r['slot']} `{r['strategy']}` [{r.get('kind')}] day0 {r.get('day0', '-')}, "
                   f"{r.get('sessions', 0)} sessions; {nxt}")
        st = r.get("statistic")
        if isinstance(st, dict) and "excess" in st:
            pct = st.get("pct")
            out.append(f"    statistic (provisional): excess vs slot9 {st['excess']:+.2%}"
                       + (f", band pct {pct:.1f}" if pct is not None else f" ({st.get('status')})"))
        elif st:
            out.append(f"    statistic: {json.dumps(st, default=str, ensure_ascii=False)[:300]}")
        out.append(f"    verdict if today: {r['verdict']}")
    red = res["redundancy"]
    out.append("")
    out.append(f"Redundancy: {red.get('note') or (red['pairs'] or 'no pair > 0.90 at two checkpoints')}")
    if res["bench"]:
        out.append(f"Bench (target {res['bench_target'] or 'none needed'}):")
        for b in res["bench"]:
            mc = f"{b['max_corr']:.3f}" if b["max_corr"] is not None else "n/a"
            out.append(f"  - {b['name']} grade {b['grade']}, {b['sessions']} sessions, max corr {mc}: "
                       f"{'eligible' if b['eligible'] else 'not eligible (' + '; '.join(b['why_not']) + ')'}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=None, help="a paper-reports checkout (default: extract --ref read-only)")
    ap.add_argument("--ref", default="origin/paper-reports")
    ap.add_argument("--today", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    os.environ[RESEARCH_ONLY_ENV] = "1"
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.monitor.bands import load_bands
    from alpha_bot.research.forward_exam import read_log

    cfg = load_slots()
    today = date.fromisoformat(a.today) if a.today else date.today()
    with tempfile.TemporaryDirectory(prefix="sc_paper_") as tmp:
        paths = [p for s in cfg.slots for p in (f"state/{s}", f"reports/{s}")]
        paths += ["reports/paper_adjust", "reports/virtual"]
        root = Path(a.root) if a.root else extract(a.ref, paths, Path(tmp))
        data, ledgers, names = load(root, cfg)
    res = evaluate(data, load_bands(), read_log(), today, ledgers, names)
    print(json.dumps(res, indent=1, default=str) if a.json else render(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
