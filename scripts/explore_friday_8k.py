"""E-FRI8K: bad-news 8-Ks dumped Friday night / holiday eve vs Mon–Thu market hours (DEV 2016–2022 only).

  PYTHONPATH=src .venv/bin/python scripts/explore_friday_8k.py --phase build   # EDGAR only, no prices
  PYTHONPATH=src .venv/bin/python scripts/explore_friday_8k.py --phase study [--no-log]

Spec (frozen before the run): research/prereg/explore_friday_8k.md. "build" reads the cached
submissions JSON of every top-500 issuer (CIK map in `stock_inputs_dev.pkl` + predecessors), keeps
8-Ks with ≥ 1 bad-news item and no 2.02 (5.02 only with a departure in its text), and fetches each
one's SEC header for ACCEPTANCE-DATETIME. "study" maps events to universe instruments, classifies
them on the first session after acceptance (open→close vs SPY < −1%), computes CAR(+1..+15) after
that session vs the size ETF, the dump-vs-weekday difference, and the descriptive A1 overlay.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest import events as BE
from alpha_bot.backtest import research as R
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.data import edgar
from alpha_bot.data import events as E
from alpha_bot.strategies.library import QualityCore

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore_events as X  # noqa: E402  (shared price/benchmark helpers of the event harness)

EV = E.EVENTS_CACHE
OUT_EVENTS = EV / "friday_8k_events.pkl"
OUT_RESULTS = EV / "friday_8k_results.pkl"
HORIZONS = (5, 10, 15)
PRIMARY_H = 15
NEG = -0.01
pd.set_option("display.width", 200)


# ------------------------------------------------------------------ build (EDGAR only)
def build() -> pd.DataFrame:
    inputs = pd.read_pickle(X.INPUTS)
    cmap = inputs["meta"]["cik_map"].dropna(subset=["cik"])
    ciks = sorted({x for k in cmap["cik"].astype(int) for x in edgar.cik_history(int(k))})
    c = E.events_client()
    hol = E.nyse_holidays()
    rows: list[dict] = []
    for i, k in enumerate(ciks):
        subs = E.load_submissions(k, c)
        rows += E.bad_8k_events_for_cik(
            k, subs, hol,
            text_fn=lambda kk, a, d: E.fetch_primary_text(c, kk, a, d),
            accept_fn=lambda kk, a: E.fetch_acceptance(c, kk, a))
        if i % 100 == 0:
            print(f"[build] {i}/{len(ciks)} issuers, {len(rows)} bad-news 8-Ks", flush=True)
    ev = E.clip_events(pd.DataFrame(rows, columns=E.EVENT_COLUMNS))
    pd.to_pickle(ev, OUT_EVENTS)
    print(f"[build] {len(ev)} events → {OUT_EVENTS}")
    return ev


# ------------------------------------------------------------------ study
def check_calendar(sessions: pd.DatetimeIndex) -> None:
    """The rule calendar must reproduce the SPY session index exactly over DEV."""
    hol = E.nyse_holidays()
    days = pd.bdate_range(sessions[0], sessions[-1])
    rule = days[~days.isin(hol)]
    missing, extra = rule.difference(sessions), sessions.difference(rule)
    print(f"[calendar] rule sessions {len(rule)} vs SPY {len(sessions)}; not in SPY: {list(missing.date)}; "
          f"not in rule: {list(extra.date)}")
    assert len(missing) == 0 and len(extra) == 0, "NYSE rule calendar disagrees with SPY sessions"


def to_instruments(ev: pd.DataFrame, um: pd.DataFrame) -> pd.DataFrame:
    by_cik: dict[int, list] = {}
    for inst, r in um.iterrows():
        for k in edgar.cik_history(int(r["cik"])):
            by_cik.setdefault(k, []).append((inst, r["first"], r["last"]))
    rows = []
    for f in ev.itertuples(index=False):
        d = pd.Timestamp(f.accepted_ts).normalize()
        for inst, a, b in by_cik.get(int(f.cik), []):
            if a - pd.Timedelta(days=5) <= d <= b:
                rows.append({**f._asdict(), "instrument": inst})
    return pd.DataFrame(rows)


def tables_for(d: pd.DataFrame, col: str) -> pd.DataFrame:
    return BE.car_table(d.rename(columns={f"{col}_{h}": f"car_{h}" for h in HORIZONS}), HORIZONS)


def fmt(t: pd.DataFrame) -> str:
    return t.to_string(float_format=lambda x: f"{x:+.4f}")


def study(do_log: bool) -> dict:
    ev = pd.read_pickle(OUT_EVENTS)
    ud, panels = X.load_universe_dev()
    cal = panels.index
    check_calendar(cal)
    meta = X.alpaca_meta(cal)
    um, inputs = X.universe_sources(ud, panels)
    ev = ev.assign(group=ev["fields"].map(lambda f: f["group"]), ts_source=ev["fields"].map(lambda f: f["ts_source"]),
                   bad_items=ev["fields"].map(lambda f: tuple(f["bad_items"])))
    n_built = len(ev)
    ts_mismatch = int(sum(abs((f["json_ts"] - t).total_seconds()) > 1 for f, t in
                          zip(ev["fields"], ev["accepted_ts"], strict=True) if f["ts_source"] == "header"))
    print(f"[study] {n_built} bad-news 8-Ks; ts source {ev['ts_source'].value_counts().to_dict()}; "
          f"header vs JSON differ > 1s: {ts_mismatch}; groups {ev['group'].value_counts(dropna=False).to_dict()}")
    fi = to_instruments(ev[ev["group"].notna()], um)
    fi["entry"] = BE.entry_sessions(fi["accepted_ts"], cal).to_numpy()
    fi = fi.dropna(subset=["entry"])
    uni = panels.universe
    fi["in_universe"] = [bool(uni.at[d, i]) if i in uni.columns and d in uni.index else False
                         for i, d in zip(fi["instrument"], fi["entry"], strict=True)]
    fi = fi[fi["in_universe"]]
    # one event per (issuer, classification session): earliest acceptance, bad items pooled
    fi = fi.sort_values("accepted_ts")
    pooled = fi.groupby(["cik", "entry"])["bad_items"].agg(lambda s: tuple(sorted(set().union(*s))))
    fi = fi.drop_duplicates(["cik", "entry"]).drop_duplicates(["instrument", "entry"]).copy()
    fi["bad_items"] = [pooled[(k, d)] for k, d in zip(fi["cik"], fi["entry"], strict=True)]
    fi = fi.reset_index(drop=True)
    etf = X.etf_bars(["IJH", "IWM"], cal)
    bench_o = pd.DataFrame({"SPY": panels.benchmark["open"], "IJH": etf["IJH"]["open"], "IWM": etf["IWM"]["open"]})
    bench_c = pd.DataFrame({"SPY": panels.benchmark["close"], "IJH": etf["IJH"]["close"],
                            "IWM": etf["IWM"]["close"]})
    ranks = meta["ranks"]
    fi["rank"] = [BE.rank_at(ranks, i.split("~")[0] if i not in ranks.columns else i, d)
                  for i, d in zip(fi["instrument"], fi["entry"], strict=True)]
    fi["bench"] = fi["rank"].map(BE.size_benchmark)
    raw_close = ud.raw_close.loc[: X.DEV_END]
    max_h = 1 + max(HORIZONS)
    p_spy, st = BE.abnormal_paths(fi.assign(bench="SPY"), panels.open, panels.close, bench_o, bench_c, max_h,
                                  raw_close=raw_close)
    p_size, _ = BE.abnormal_paths(fi, panels.open, panels.close, bench_o, bench_c, max_h, raw_close=raw_close)
    fi["ok"] = st["ok"].to_numpy()
    fi["reaction"] = p_spy[:, 0]
    for lab, p in (("spy", p_spy), ("size", p_size)):
        w = BE.window_cars(p, 1, HORIZONS)
        for h in HORIZONS:
            fi[f"{lab}_{h}"] = w[f"car_{h}"].to_numpy()
    fi["month"] = pd.to_datetime(fi["entry"]).dt.to_period("M").astype(str)
    fi["year"] = pd.to_datetime(fi["entry"]).dt.year
    print(f"[study] universe events {len(fi)}; with returns {int(fi['ok'].sum())}; "
          f"dropped: {st.loc[~st['ok'], 'reason'].value_counts().to_dict()}")
    d = fi[fi["ok"]].copy()
    d["neg"] = d["reaction"] < NEG
    out: dict = {"events": d, "n_built": n_built, "ts_mismatch": ts_mismatch,
                 "ts_source": ev["ts_source"].value_counts().to_dict(), "tables": {}}

    # counts
    counts_year = pd.crosstab(d["year"], [d["group"], d["neg"]])
    items = d.explode("bad_items")
    counts_item = pd.crosstab(items["bad_items"], [items["group"], items["neg"]])
    share_neg = d.groupby("group")["neg"].mean()
    print("\ncounts by year (group, negative):\n" + counts_year.to_string())
    print("\ncounts by item (group, negative):\n" + counts_item.to_string())
    print("\nshare negative by group:\n" + share_neg.to_string())
    react = d.groupby(["group", "neg"])["reaction"].agg(["mean", "count"])
    print("\nmean reaction by group/neg:\n" + react.to_string())
    out.update(counts_year=counts_year, counts_item=counts_item, share_neg=share_neg)

    for g in ("dump", "weekday"):
        for neg in (True, False):
            sub = d[(d["group"] == g) & (d["neg"] == neg)]
            key = f"{g}_{'neg' if neg else 'nonneg'}"
            out["tables"][key] = {"size": tables_for(sub, "size"), "spy": tables_for(sub, "spy"), "n": len(sub)}
            print(f"\n=== {key}: {len(sub)} events; bench mix {sub['bench'].value_counts().to_dict()}")
            print("vs size ETF (net):\n" + fmt(out["tables"][key]["size"]))
            print("vs SPY (net):\n" + fmt(out["tables"][key]["spy"]))

    negs = d[d["neg"]]
    diffs = {}
    for lab in ("size", "spy"):
        for h in HORIZONS:
            diffs[(lab, h)] = BE.clustered_diff_t(negs[f"{lab}_{h}"], negs["group"].eq("dump"), negs["month"])
    out["diffs"] = diffs
    print("\nDifference dump-neg − weekday-neg (mean, clustered t, clusters):")
    for k, v in diffs.items():
        print(f"  {k}: {v[0]:+.4f}  t={v[1]:.2f}  G={v[2]}")
    # per-year CAR15 (size) by group, negatives
    py = negs.assign(c=negs[f"size_{PRIMARY_H}"] - BE.ROUND_TRIP_COST).groupby(["year", "group"])["c"].agg(
        ["mean", "count"]).unstack("group")
    out["per_year_neg"] = py
    print("\nnegatives, net CAR15 vs size ETF by year:\n" + fmt(py))

    diff, t, G = diffs[("size", PRIMARY_H)]
    dn = out["tables"]["dump_neg"]["size"].loc[PRIMARY_H]
    n_dn = int(dn["n"])
    if n_dn < 30:
        verdict = "inconclusive (< 30 dump-negative events)"
    elif diff < 0 and t <= -2.0 and dn["mean"] < 0:
        verdict = "PASS (promising: earns a confirmation pre-registration only)"
    else:
        verdict = "FAIL (not promising)"
    out["verdict"] = verdict
    print(f"\nPRIMARY: diff {diff:+.4f} t={t:.2f} G={G}; dump-neg CAR15 {dn['mean']:+.4f} (n={n_dn}) → {verdict}")

    out["a1"] = a1_overlay(negs[negs["group"] == "dump"], panels, ud, inputs)

    if do_log:
        wk = out["tables"]["weekday_neg"]["size"].loc[PRIMARY_H]
        a1 = out["a1"]
        R.log_trial({
            "strategy": "EFRI8K_dump_vs_weekday", "kind": "exploration",
            "params": {"neg_threshold": NEG, "car_window": f"+1..+{PRIMARY_H} after classification session",
                       "after_hours": "16:00 ET", "bench": "size ETF", "items": list(E.BAD_NEWS_ITEMS),
                       "exclude": E.EARNINGS_ITEM, "cost_rt_bps": 10},
            "period_start": "2016-01-01", "period_end": "2022-12-31", "n_obs": int(len(negs)),
            "slippage_bps": 5.0, "universe": "alpaca_top500",
            "notes": (f"prereg research/prereg/explore_friday_8k.md; verdict {verdict}; diff CAR15 {diff:+.4f} "
                      f"(t={t:.2f}, G={G}); dump-neg CAR15 {dn['mean']:+.4f} (t={dn['t_cluster']:.2f}, n={n_dn}); "
                      f"weekday-neg CAR15 {wk['mean']:+.4f} (t={wk['t_cluster']:.2f}, n={int(wk['n'])}); "
                      f"A1 overlay (descriptive) {a1['events_touched']} held events, total gain "
                      f"{a1['total_gain']:+.4%} of sleeve")})
    pd.to_pickle(out, OUT_RESULTS)
    print(f"saved {OUT_RESULTS}")
    return out


def a1_overlay(dn: pd.DataFrame, panels, ud, inputs) -> dict:
    """Descriptive: sell an A1-held dump-negative name at the classification close, hold SPY for 15 sessions."""
    p = panels
    p.meta = {**p.meta, "calendar": p.index}
    p, _ = apply_delisting_haircut(p, ud.raw_close.loc[: p.index[-1]])
    w = QualityCore().decision_weights(p, {"signals": inputs["signals"]})
    rows = []
    for r in dn.itertuples(index=False):
        prior = w.index[w.index < pd.Timestamp(r.entry)]
        if not len(prior) or r.instrument not in w.columns:
            continue
        wt = float(w.at[prior[-1], r.instrument])
        car = getattr(r, f"spy_{PRIMARY_H}")
        if wt > 0 and np.isfinite(car):
            rows.append({"entry": r.entry, "instrument": r.instrument, "w": wt, "car15_spy": car,
                         "gain": -wt * car - wt * BE.ROUND_TRIP_COST})
    df = pd.DataFrame(rows, columns=["entry", "instrument", "w", "car15_spy", "gain"])
    by_year = df.groupby(pd.to_datetime(df["entry"]).dt.year)["gain"].agg(["sum", "count"]) if len(df) else df
    res = {"events_touched": len(df), "total_gain": float(df["gain"].sum()) if len(df) else 0.0,
           "by_year": by_year, "rows": df, "mean_car15_spy_held": float(df["car15_spy"].mean()) if len(df) else np.nan}
    print(f"\n[A1 overlay] dump-negative events on held A1 names: {len(df)}; total gain "
          f"{res['total_gain']:+.4%} of sleeve over DEV; mean CAR15 vs SPY of those names "
          f"{res['mean_car15_spy_held']:+.4f}\n" + (by_year.to_string() if len(df) else ""))
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["build", "study"], required=True)
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args()
    build() if a.phase == "build" else study(not a.no_log)


if __name__ == "__main__":
    main()
