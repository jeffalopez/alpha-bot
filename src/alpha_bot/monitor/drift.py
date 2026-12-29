"""Drift monitoring: implementation metrics (is the bot doing what the simulator says?) and model
metrics (does the strategy behave like its backtest?).

research/topics/practitioner-lessons.md: detecting a +0.3 Sharpe edge live takes ~44 years, so nothing here judges
returns.
Implementation drift is a *bug* signal; only a sudden tracking break halts. Model drift is LOG
only (reviewed at the quarterly review; the bot never changes its own strategy or params).

Thresholds (`DriftThresholds`, conservative; B1 trades SPY/BIL at the open with 5 bps assumed):

| Metric | Bound | Tier |
|---|---|---|
| per-fill shortfall vs fill-time reference (latest fill day) | \\|bps\\| > 50 | LOG |
| notional-weighted shortfall vs fill-time reference, all judged fills (n ≥ 5) | > 15 bps (backtest assumes 5) | LOG |
| paper − simulator cumulative gap | \\|gap\\| > 1.0% | LOG |
| annualized daily tracking error (≥ 20 days) | > 2.0% | LOG |
| change of the cumulative gap within 5 sessions | > 2.0% | **HALT_SAFE** (tracking break) |
| realized / planned turnover on a fill day (planned ≥ 5%) | outside [0.80, 1.25] | LOG |
| cash drag: cash weight − (1 − target gross + cash buffer) | > 3 pts | LOG |
| weight drift: max \\|w − target\\| | > strategy band + 5 pts (min 10 pts) | LOG |
| B1 realized vol (20 sessions) vs σ target | > 1.5 × target | LOG |
| SPY exposure distribution vs DEV backtest (KS, ≥ 40 daily samples) | p < 0.001 | LOG |
| score-input PSI (stock strategies, when inputs are logged) | > 0.25 | LOG |

Fill-time reference (2026-12-27): an opening order is judged vs the official open (``slippage_bps``); a post-open
fill (~09:45 ET) vs the pass's quote mid at its submission (``ref_slippage_bps``), because paper has no opening auction
and fills 14+ minutes late, so its "vs the open" is mostly timing, not execution. A post-open fill with no recorded
reference (before 2026-12-27) is reported vs the open but not judged. ``metrics["fills"]`` keeps both benchmarks.

Daily samples are autocorrelated, so KS p-values overstate significance; hence the strict p.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from importlib import resources
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.monitor.records import PaperRecords
from alpha_bot.monitor.tiers import HALT_SAFE, LOG, Finding

VOL_TARGET_STRATEGIES = {"spy_voltarget": 0.16, "spy_trend_vol": 0.16, "best_A_voltarget": 0.16}


@dataclass(frozen=True)
class DriftThresholds:
    fill_bps: float = 50.0
    fill_weighted_bps: float = 15.0
    fill_min_n: int = 5
    gap_log: float = 0.01
    te_log: float = 0.02
    te_min_days: int = 20
    gap_break: float = 0.02
    gap_break_window: int = 5
    turnover_lo: float = 0.80
    turnover_hi: float = 1.25
    turnover_min: float = 0.05
    cash_drag: float = 0.03
    weight_drift_extra: float = 0.05
    weight_drift_min: float = 0.10
    vol_ratio: float = 1.5
    vol_window: int = 20
    ks_p: float = 0.001
    ks_min_n: int = 40
    psi: float = 0.25


DRIFT_CHECKS = {"fill_slippage", "tracking_gap", "tracking_break", "turnover_mismatch", "cash_drag",
                "weight_drift", "model_vol", "exposure_drift", "score_input_drift"}


def fill_judge_bps(f: dict) -> float | None:
    """The bps a paper fill is judged on: its fill-time reference (``ref_slippage_bps``, a post-open fill) if
    recorded, else the official open for an opening order; None for a post-open fill without a reference (vs the
    open it is mostly paper's timing: reported, not judged)."""
    if f.get("ref_slippage_bps") is not None:
        return float(f["ref_slippage_bps"])
    if f.get("pass") == "postopen" or f.get("slippage_bps") is None:
        return None
    return float(f["slippage_bps"])


# ---------------------------------------------------------------------- statistics
def ks_2samp(a, b) -> tuple[float, float]:
    """Two-sample Kolmogorov-Smirnov statistic and asymptotic p-value (no scipy dependency)."""
    a, b = np.sort(np.asarray(a, float)), np.sort(np.asarray(b, float))
    n, m = len(a), len(b)
    if n == 0 or m == 0:
        return float("nan"), float("nan")
    allv = np.concatenate([a, b])
    d = float(np.max(np.abs(np.searchsorted(a, allv, "right") / n - np.searchsorted(b, allv, "right") / m)))
    en = math.sqrt(n * m / (n + m))
    lam = (en + 0.12 + 0.11 / en) * d
    if lam < 1e-3:
        return d, 1.0
    p = 2 * sum((-1) ** (j - 1) * math.exp(-2 * j * j * lam * lam) for j in range(1, 101))
    return d, float(min(max(p, 0.0), 1.0))


def window_share(reference, n: int, d: float, step: int = 5) -> float | None:
    """Share of the reference's own contiguous n-day windows whose KS distance from the whole reference is ≥ `d`.
    The weight changes a few times a month, so n daily values are only a handful of independent ones: 88% of B1's own
    40-day backtest windows have p < 0.001. None when the reference holds fewer than 5 such windows.
    Context only (metrics + the alert's text): the alert still fires on p alone. Gating it on this share would make
    the LOG alert rarer and so loosen go-live gate G4 (weekly green), and go-live gates may only get stricter."""
    ref = np.asarray(reference, float)
    if n < 1 or len(ref) < 5 * n:
        return None
    xs = [ks_2samp(ref[i:i + n], ref)[0] for i in range(0, len(ref) - n + 1, step)]
    return float(np.mean(np.asarray(xs) >= d - 1e-12))


def psi(reference, live, bins: int = 10, eps: float = 1e-4) -> float:
    """Population stability index of `live` vs `reference`, on reference-quantile bins."""
    ref, liv = np.asarray(reference, float), np.asarray(live, float)
    ref, liv = ref[np.isfinite(ref)], liv[np.isfinite(liv)]
    if len(ref) < bins or len(liv) == 0:
        return float("nan")
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 2:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    e = np.histogram(ref, edges)[0] / len(ref) + eps
    a = np.histogram(liv, edges)[0] / len(liv) + eps
    return float(np.sum((a - e) * np.log(a / e)))


def score_input_drift(reference: dict[str, list[float]], live: dict[str, list[float]],
                      th: DriftThresholds | None = None) -> tuple[list[Finding], dict[str, float]]:
    """PSI per score input (for stock-selection strategies once their inputs are logged)."""
    th = th or DriftThresholds()
    vals = {k: psi(reference[k], live[k]) for k in sorted(set(reference) & set(live))}
    bad = {k: v for k, v in vals.items() if math.isfinite(v) and v > th.psi}
    out = [Finding("score_input_drift", LOG, f"PSI > {th.psi}: " + ", ".join(f"{k} {v:.2f}" for k, v in bad.items()),
                   {"psi": vals})] if bad else []
    return out, vals


def load_reference(strategy: str) -> dict[str, Any] | None:
    try:
        txt = resources.files("alpha_bot.monitor").joinpath("reference", f"{strategy}.json").read_text()
    except (FileNotFoundError, OSError):
        return None
    return json.loads(txt)


# ---------------------------------------------------------------------- metrics
def _f(x) -> float | None:
    return None if x is None or (isinstance(x, float) and not math.isfinite(x)) else float(x)


def equity_series(rec: PaperRecords, today: str | None = None, equity_today: float | None = None) -> pd.Series:
    log = (rec.state or {}).get("equity_log", {})
    s = pd.Series({pd.Timestamp(k): float(v) for k, v in log.items() if v is not None}, dtype=float)
    if today and equity_today is not None:
        s.loc[pd.Timestamp(today)] = float(equity_today)
    return s.sort_index()


def current_weights(rec: PaperRecords, acct=None, positions: dict | None = None
                    ) -> tuple[dict[str, float] | None, float | None, str]:
    """Holdings weights and cash weight, from the broker (post-close) or the latest report."""
    if acct is not None and positions is not None and acct.equity:
        # a position the broker can't mark (delisted / halted) has no weight to compare (LOG-only findings)
        return ({s: p.market_value / acct.equity for s, p in positions.items() if p.market_value is not None},
                acct.cash / acct.equity, "broker")
    r = rec.latest_report()
    if not r or not r.get("account") or r.get("positions") is None:
        return None, None, "none"
    if any(str(o.get("status", "")).startswith(("submitted", "already")) for o in r.get("orders", [])):
        return None, None, "stale"       # report positions are pre-trade; today's orders changed them
    eq = r["account"]["equity"]
    return ({s: (p.get("weight") or 0.0) for s, p in r["positions"].items()}, r["account"]["cash"] / eq if eq else None,
            "report")


def compute(rec: PaperRecords, *, acct=None, positions: dict | None = None, today: str | None = None,
            th: DriftThresholds | None = None) -> tuple[list[Finding], set[str], dict[str, Any]]:
    th = th or DriftThresholds()
    st = rec.state or {}
    out: list[Finding] = []
    evaluated: set[str] = set()
    m: dict[str, Any] = {"thresholds": asdict(th)}

    # fills vs open (reported) and vs the fill-time reference (judged) -------------------------------------------
    fills = [f for f in st.get("shadow_fills", []) if f.get("slippage_bps") is not None]
    if any(f.get("pass") == "postopen" for f in fills):
        try:        # the post-open fills' fill-time reference: the pass's own quote at submission (execution.json)
            from alpha_bot.execution import telemetry
            from alpha_bot.execution.shadow import with_fill_refs

            fills = with_fill_refs(fills, telemetry.fill_refs(rec.report_dir))
        except Exception:  # noqa: BLE001 - observation only: those fills are then reported, not judged
            pass
    if fills:
        evaluated.add("fill_slippage")
        last_day = fills[-1]["fill_date"]
        last = [f for f in fills if f["fill_date"] == last_day]

        def _w(rows: list[dict], key) -> float | None:
            n = np.array([float(f["notional"]) for f in rows])
            b = np.array([float(key(f)) for f in rows])
            return float((n * b).sum() / n.sum()) if len(rows) and n.sum() > 0 else None

        judged = [f for f in fills if fill_judge_bps(f) is not None]
        wavg = _w(fills, lambda f: f["slippage_bps"])
        wref = _w(judged, fill_judge_bps)
        m["fills"] = {"n": len(fills), "weighted_bps": wavg, "n_judged": len(judged), "weighted_ref_bps": wref,
                      "last_day": last_day,
                      "last": [{k: f.get(k) for k in ("symbol", "side", "qty", "slippage_bps", "ref_slippage_bps",
                                                      "pass")} for f in last]}
        worst = [f for f in last if fill_judge_bps(f) is not None and abs(fill_judge_bps(f)) > th.fill_bps]
        msgs = [f"{f['symbol']} {f['side']} {fill_judge_bps(f):+.1f} bps vs "
                f"{'its fill-time reference' if f.get('ref_slippage_bps') is not None else 'the open'} "
                f"(vs open {f['slippage_bps']:+.1f}) on {last_day}" for f in worst]
        if len(judged) >= th.fill_min_n and wref is not None and wref > th.fill_weighted_bps:
            msgs.append(f"all-fill weighted shortfall vs fill-time reference {wref:+.1f} bps > "
                        f"{th.fill_weighted_bps:g} (n={len(judged)}; vs the open {wavg:+.1f})")
        if msgs:
            out.append(Finding("fill_slippage", LOG, "; ".join(msgs), {"fills": m["fills"]}))

    # tracking vs simulator ---------------------------------------------------------
    gaps = []
    for k in sorted(rec.reports):
        tr = ((rec.reports[k].get("performance") or {}).get("tracking") or {})
        if tr.get("cumulative_gap") is not None:
            gaps.append((k, float(tr["cumulative_gap"]), tr.get("te_annualized"), tr.get("days", 0)))
    if gaps:
        evaluated |= {"tracking_gap", "tracking_break"}
        k, gap, te, days = gaps[-1]
        m["tracking"] = {"as_of_report": k, "cumulative_gap": gap, "te_annualized": te, "days": days}
        series = [0.0] + [g[1] for g in gaps]          # the gap is 0 at the start session
        jump = gap - series[max(0, len(series) - 1 - th.gap_break_window)]
        m["tracking"]["gap_change_window"] = jump
        if abs(jump) > th.gap_break:
            out.append(Finding("tracking_break", HALT_SAFE,
                               f"paper−simulator gap moved {jump:+.2%} within {min(len(gaps), th.gap_break_window)}"
                               f" reports (limit ±{th.gap_break:.0%}); now {gap:+.2%}",
                               {"gaps": gaps[-(th.gap_break_window + 1):]}))
        msgs = []
        if abs(gap) > th.gap_log:
            msgs.append(f"cumulative gap {gap:+.2%} > ±{th.gap_log:.0%}")
        if te is not None and days >= th.te_min_days and te > th.te_log:
            msgs.append(f"tracking error {te:.2%}/yr > {th.te_log:.0%} over {days} days")
        if msgs:
            out.append(Finding("tracking_gap", LOG, "; ".join(msgs), {"tracking": m["tracking"]}))

    # realized vs planned turnover --------------------------------------------------
    by_day: dict[str, float] = {}
    for f in st.get("shadow_fills", []):
        by_day[f["fill_date"]] = by_day.get(f["fill_date"], 0.0) + float(f.get("notional") or 0.0)
    for fd in sorted(by_day, reverse=True):
        plan = (rec.reports.get(fd) or {}).get("plan")
        if not plan or not plan.get("equity_used"):
            continue
        evaluated.add("turnover_mismatch")
        exp, real = float(plan["turnover"]), by_day[fd] / float(plan["equity_used"])
        ratio = real / exp if exp > 0 else None
        m["turnover"] = {"fill_date": fd, "planned": exp, "realized": real, "ratio": ratio}
        if exp >= th.turnover_min and ratio is not None and not th.turnover_lo <= ratio <= th.turnover_hi:
            out.append(Finding("turnover_mismatch", LOG, f"{fd}: traded {real:.1%} of equity vs planned {exp:.1%} "
                                                         f"(ratio {ratio:.2f})", {"turnover": m["turnover"]}))
        break

    # cash drag, weight drift --------------------------------------------------------
    w, cash_w, src = current_weights(rec, acct, positions)
    lt = (st.get("last_target") or {}).get("weights")
    if w is not None and lt is not None:
        evaluated |= {"cash_drag", "weight_drift"}
        rcfg = (rec.latest_report() or {}).get("rebalance_config") or {}
        buf = float(rcfg.get("cash_buffer", 0.01))
        exp_cash = max(0.0, 1.0 - sum(lt.values())) + buf
        drag = (cash_w or 0.0) - exp_cash
        drift = {s: w.get(s, 0.0) - lt.get(s, 0.0) for s in set(w) | set(lt)}
        mx = max(drift.items(), key=lambda kv: abs(kv[1])) if drift else ("", 0.0)
        band = float((st.get("params") or {}).get("band", 0.10 if rec.strategy in VOL_TARGET_STRATEGIES else 0.0))
        lim = max(th.weight_drift_min, band + th.weight_drift_extra)
        m["holdings"] = {"source": src, "weights": w, "cash_weight": cash_w, "target": lt, "cash_drag": drag,
                         "max_drift": {"symbol": mx[0], "drift": mx[1]}, "drift_limit": lim}
        if drag > th.cash_drag:
            out.append(Finding("cash_drag", LOG, f"cash {cash_w:.1%} vs intended {exp_cash:.1%} "
                                                 f"(+{drag:.1%} > {th.cash_drag:.0%})", {"holdings": m["holdings"]}))
        if abs(mx[1]) > lim:
            out.append(Finding("weight_drift", LOG, f"{mx[0]} weight off target by {mx[1]:+.1%} (limit ±{lim:.0%})",
                               {"holdings": m["holdings"]}))

    # model: realized vol vs target ---------------------------------------------------
    eq = equity_series(rec, today, acct.equity if acct is not None else None)
    rets = eq.pct_change().dropna().iloc[-th.vol_window:]
    target = (st.get("params") or {}).get("sigma_target", VOL_TARGET_STRATEGIES.get(rec.strategy))
    if target and len(rets) >= th.vol_window:
        evaluated.add("model_vol")
        vol = float(rets.std(ddof=1) * math.sqrt(252))
        m["model_vol"] = {"realized": vol, "target": target, "window": len(rets)}
        if vol > th.vol_ratio * target:
            out.append(Finding("model_vol", LOG, f"realized vol {vol:.1%} > {th.vol_ratio}× target {target:.0%}",
                               {"model_vol": m["model_vol"]}))

    # model: exposure distribution vs DEV backtest ---------------------------------------
    ref = load_reference(rec.strategy)
    live_exp = [float(r["positions"]["SPY"]["weight"]) for _, r in sorted(rec.reports.items())
                if (r.get("positions") or {}).get("SPY", {}).get("weight") is not None]
    if ref and ref.get("spy_exposure_daily"):
        m["exposure"] = {"live_n": len(live_exp), "live_mean": float(np.mean(live_exp)) if live_exp else None,
                         "ref_mean": float(np.mean(ref["spy_exposure_daily"])), "ref_period": ref.get("period")}
        if len(live_exp) >= th.ks_min_n:
            evaluated.add("exposure_drift")
            d, p = ks_2samp(live_exp, ref["spy_exposure_daily"])
            try:            # context only: it must never cost the check itself
                share = window_share(ref["spy_exposure_daily"], len(live_exp), d)
            except Exception:  # noqa: BLE001
                share = None
            m["exposure"].update(ks_d=d, ks_p=p, window_share=share)
            if p < th.ks_p:
                seen = "n/a" if share is None else f"{share:.0%}"
                out.append(Finding("exposure_drift", LOG, f"SPY exposure distribution differs from DEV backtest "
                                                          f"(KS D={d:.2f}, p={p:.1e}; live mean "
                                                          f"{m['exposure']['live_mean']:.2f} vs "
                                                          f"{m['exposure']['ref_mean']:.2f}; {seen} of the "
                                                          f"backtest's own {len(live_exp)}-day windows are as far)",
                                   {"exposure": m["exposure"]}))
    # score inputs (stock strategies): only when both reference and the latest report carry them
    latest = rec.latest_report() or {}
    if ref and ref.get("score_inputs") and latest.get("score_inputs"):
        evaluated.add("score_input_drift")
        f2, vals = score_input_drift(ref["score_inputs"], latest["score_inputs"], th)
        m["score_input_psi"] = vals
        out += f2
    else:
        m["score_input_psi"] = "not applicable (no logged score inputs for this strategy)"
    return out, evaluated, m
