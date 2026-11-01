"""Long-horizon outcome distributions for Jeff: $10k / $100k / $250k in SPY vs B1 vs core_portfolio vs
core_growth over 5 / 10 / 20 years, lump sum and monthly contributions (`backtest/outcomes.py`).

  PYTHONPATH=src:scripts .venv/bin/python scripts/outcomes_report.py \
      [--paths 5000] [--daily-paths 2000] [--out research/results/outcomes_2026-11.md]

Pools (all ≤ 2022-12-31; nothing here touches the holdout):
- **monthly 1970–2022 (base).** 1993-02 → 2022-12: the saved daily returns of the logged runs at 10 bps
  (registry hashes in `DAILY_RUNS`, PRE_DEV 1993–2015 spliced to DEV 2016–22), compounded by calendar month.
  1970-01 → 1992-12: the deep-history monthly proxies at 10 bps (`robustness_gates.deep_history`,
  `round7_growth.lever_monthly`; SPY = Ken French market). Stationary bootstrap, mean block 12 months.
- **daily 1993–2022 (sensitivity).** The saved daily series themselves, mean block 63 sessions. Captures
  intra-month drawdowns the monthly pool smooths over, but has only one secular bear regime set (2000–02, 2008).

Each pool runs with the 50% post-publication alpha haircut (base) and with none. Report only: logs nothing.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest import outcomes as oc
from alpha_bot.backtest.research import DEV
from alpha_bot.backtest.validation import load_returns
from alpha_bot.data.riskfree import tbill_returns

BOOKS = ["SPY", "B1", "core_portfolio", "core_growth"]
LABEL = {"SPY": "SPY (buy and hold)", "B1": "B1 spy_voltarget", "core_portfolio": "core_portfolio (R4-1)",
         "core_growth": "core_growth (R7-1)"}
# trials.csv returns_hash of the 10 bps runs: (PRE_DEV 1993-01-29 → 2015-12-31, DEV 2016-01-04 → 2022-12-30)
DAILY_RUNS = {"B1": ("c0327483cb668eb6", "9b66510a6d36d36e"),
              "core_portfolio": ("a9cc885ac7a52dd0", "51025d89a7ed0a0b"),
              "core_growth": ("d98f597526f9f493", "1ead0112dd211c7d")}
DEEP_KEYS = {"B1": "B1 daily (actual rule, French daily)",
             "core_portfolio": "Core proxy (B1 + R3-1 daily, trend monthly, allocator)"}
HAIRCUTS = (0.5, 0.0)
AMOUNTS = (10_000, 100_000, 250_000)
LIMIT = pd.Timestamp(DEV[1])


# ===================================================================== data
def daily_pool() -> tuple[pd.DataFrame, pd.Series]:
    cols, bench = {}, []
    for book, hashes in DAILY_RUNS.items():
        parts = [load_returns(h) for h in hashes]
        df = pd.concat(parts).sort_index()
        cols[book] = df["ret"]
        bench.append(df["bench"])
    for b in bench[1:]:
        if not np.allclose(b.to_numpy(), bench[0].to_numpy()):
            raise RuntimeError("benchmark columns differ between runs")
    pool = pd.DataFrame({"SPY": bench[0], **cols})
    if pool.index.max() > LIMIT:
        raise RuntimeError("daily pool reaches into the holdout")
    rf = tbill_returns(pool.index)
    if rf is None:
        raise RuntimeError("DTB3 cache missing")
    return pool[BOOKS], rf.reindex(pool.index)


def to_monthly(r: pd.DataFrame | pd.Series):
    g = (1 + r).groupby(r.index.to_period("M")).prod() - 1
    g.index = g.index.to_timestamp("M")
    return g


def deep_pool() -> tuple[pd.DataFrame, pd.Series]:
    import round7_growth as r7
    from robustness_gates import deep_history

    from alpha_bot.data import deephist
    s = deep_history(r7.R3_1_FDM)["_series"]
    M = deephist.load_deep_history("1992-12-31")["monthly"]
    core = s[DEEP_KEYS["core_portfolio"]]
    growth, _ = r7.lever_monthly(core.dropna(), M["CASH"])
    pool = pd.DataFrame({"SPY": M["EQUITY"], "B1": s[DEEP_KEYS["B1"]], "core_portfolio": core,
                         "core_growth": growth})
    a, b = r7.DEEP_WINDOW
    pool, rf = pool.loc[a:b], M["CASH"].loc[a:b]
    pool.index = pool.index.to_period("M").to_timestamp("M")
    rf.index = rf.index.to_period("M").to_timestamp("M")
    return pool[BOOKS], rf


def monthly_pool() -> tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series]:
    d, rf_d = daily_pool()
    dm, rfm = to_monthly(d), to_monthly(rf_d)
    dm = dm.loc["1993-02-28":]                                 # first full month of the daily runs
    deep, rf_deep = deep_pool()
    pool = pd.concat([deep, dm]).dropna()
    rf = pd.concat([rf_deep, rfm.loc[dm.index]]).reindex(pool.index)
    if pool.index.has_duplicates or rf.isna().any():
        raise RuntimeError("monthly pool misaligned")
    return pool, rf, d, rf_d


# ===================================================================== formatting
def money(x: float) -> str:
    if abs(x) >= 1e6:
        return f"${x / 1e6:.2f}M"
    if abs(x) >= 1e4:
        return f"${x / 1e3:.0f}k"
    return f"${x:,.0f}"


def pct(x: float, d: int = 0) -> str:
    return "n/a" if pd.isna(x) else f"{100 * x:.{d}f}%"


def hist_stats(pool: pd.DataFrame, rf: pd.Series, ppy: int) -> pd.DataFrame:
    out = {}
    for c in pool.columns:
        r = pool[c]
        eq = (1 + r).cumprod()
        cagr = eq.iloc[-1] ** (ppy / len(r)) - 1
        out[c] = {"CAGR": cagr, "vol": r.std() * np.sqrt(ppy), "max_dd": float((eq / eq.cummax() - 1).min())}
    al = oc.annual_alpha_table(pool, rf, ppy)
    t = pd.DataFrame(out).T.join(al)
    return t


def wealth_table(res: pd.DataFrame, years: int, mode: str, amount: float) -> list[str]:
    r = res[(res.years == years) & (res["mode"] == mode)].set_index("book").loc[BOOKS]
    lines = ["| Book | Worst case (1 in 100) | Bad case (1 in 10) | Most likely (median) | Good case (1 in 10) | "
             "Beats SPY | Ever ≥30% down vs money in | Max drawdown: median / 1-in-10 / 1-in-100 |",
             "|---|---|---|---|---|---|---|---|"]
    for b, x in r.iterrows():
        lines.append(f"| {LABEL[b]} | {money(amount * x.p01)} | {money(amount * x.p10)} | {money(amount * x.p50)} "
                     f"| {money(amount * x.p90)} "
                     f"| {pct(x.p_beat_spy)} | {pct(x.p_ever_loss30)} | {pct(x.maxdd_median)} / {pct(x.maxdd_p10)} / "
                     f"{pct(x.maxdd_p01)} |")
    return lines


def risk_table(res: pd.DataFrame, mode: str = "lump") -> list[str]:
    lines = ["| Years | Book | P(drawdown ≥30%) | Time ≥5% below a high (median) "
             "| Longest wait for a new high: median / 90th "
             "| Years lagging SPY (median) | Years behind SPY in total wealth: median / 90th |",
             "|---|---|---|---|---|---|---|"]
    for y in sorted(res.years.unique()):
        r = res[(res.years == y) & (res["mode"] == mode)].set_index("book").loc[BOOKS]
        for b, x in r.iterrows():
            lag = "n/a" if b == "SPY" else f"{x.years_lagging_median:.0f} of {y}"
            beh = "n/a" if b == "SPY" else f"{x.years_behind_median:.1f} / {x.years_behind_p90:.1f}"
            lines.append(f"| {y} | {LABEL[b]} | {pct(x.p_dd30)} | {pct(x.underwater_share_median)} | "
                         f"{x.longest_underwater_median_years:.1f} / {x.longest_underwater_p90_years:.1f} yrs "
                         f"| {lag} | {beh} |")
    return lines


def compact(res: pd.DataFrame, mode: str) -> list[str]:
    """Per $1 put in: median and 10th/90th for every horizon, plus P(beat SPY)."""
    lines = ["| Years | " + " | ".join(LABEL[b] for b in BOOKS) + " |", "|---|" + "---|" * len(BOOKS)]
    for y in sorted(res.years.unique()):
        r = res[(res.years == y) & (res["mode"] == mode)].set_index("book")
        cells = []
        for b in BOOKS:
            x = r.loc[b]
            beat = "" if b == "SPY" else f"; beats SPY {pct(x.p_beat_spy)}"
            cells.append(f"{x.p50:.2f}× ({x.p10:.2f}–{x.p90:.2f}){beat}")
        lines.append(f"| {y} | " + " | ".join(cells) + " |")
    return lines


def plain_english(base: pd.DataFrame, daily: pd.DataFrame) -> list[str]:
    def g(res, book, y=10, mode="lump"):
        return res[(res.years == y) & (res["mode"] == mode) & (res.book == book)].iloc[0]
    s, b1, c, gr = (g(base, k) for k in BOOKS)
    s20, c20, gr20 = g(base, "SPY", 20), g(base, "core_portfolio", 20), g(base, "core_growth", 20)
    grd = g(daily, "core_growth")
    a = 100_000
    flip = ": roughly a coin flip" if 0.4 <= grd.p_beat_spy <= 0.6 else ""
    c_loss = ("almost never (under 1 in 200 decades)" if c.p_ever_loss30 < 0.005
              else f"in {pct(c.p_ever_loss30, 1)} of decades")
    return [
        f"1. **SPY:** put $100k in for 10 years and the most likely result is about **{money(a * s.p50)}**. "
        f"In a bad decade (1 in 10) you'd have about {money(a * s.p10)}, in the worst 1 in 100 about "
        f"{money(a * s.p01)}; in a good one {money(a * s.p90)}.",
        f"2. Along the way SPY usually has a drop of about {pct(-s.maxdd_median)} from a high, and in about "
        f"{pct(s.p_ever_loss30)} of decades your $100k is worth $70k or less at some point.",
        f"3. **core_portfolio** (the defensive mix): most likely **{money(a * c.p50)}**, bad case "
        f"{money(a * c.p10)}, worst 1 in 100 {money(a * c.p01)}, good case {money(a * c.p90)}. Its usual worst "
        f"drop is only about {pct(-c.maxdd_median)}, and $100k falls to $70k or less {c_loss}.",
        f"4. The price of that calm: it ends ahead of SPY in only **{pct(c.p_beat_spy)}** of 10-year runs, and "
        f"over 20 years the typical gap is {money(a * s20.p50)} (SPY) vs {money(a * c20.p50)} (core).",
        f"5. **B1** (SPY with an automatic risk dial): most likely {money(a * b1.p50)}, bad case {money(a * b1.p10)}. "
        f"Smaller drops than SPY (usual worst {pct(-b1.maxdd_median)}), but it beats SPY in only "
        f"{pct(b1.p_beat_spy)} of decades.",
        f"6. **core_growth** (the levered core, aiming at SPY-like risk): most likely {money(a * gr.p50)}, bad "
        f"case {money(a * gr.p10)}, worst 1 in 100 {money(a * gr.p01)}, good case {money(a * gr.p90)}; it beats "
        f"SPY in {pct(gr.p_beat_spy)} of decades. Over 20 years: {money(a * gr20.p50)} vs SPY's {money(a * s20.p50)}.",
        f"7. core_growth can still fall hard: usual worst drop {pct(-gr.maxdd_median)}, and in 1 decade in 10 "
        f"worse than {pct(-gr.maxdd_p10)}. Using only 1993–2022 daily data it beats SPY in just "
        f"{pct(grd.p_beat_spy)} of decades{flip}.",
        "8. These numbers already assume the strategies' historical edge is **cut in half** in the future "
        "(research says published edges shrink by about half). Without that cut (table below) they look better; "
        "don't plan on it.",
        "9. 'Beats SPY' and 'calmer than SPY' are different promises. The defensive books are very likely to be "
        "calmer and more likely than not to end with less money; their edge shows up mostly in long bear markets.",
        "10. These are re-shuffled history, not forecasts, "
        "in dollars not adjusted for inflation (at 3% a year, $1 ten years from now buys what 74 cents buys "
        "today), before taxes, with no fees beyond trading costs; the future "
        "may contain things history didn't. Use them to compare the books, not to predict a number.",
    ]


def build_report(spec_m: oc.OutcomeSpec, spec_d: oc.OutcomeSpec, res_m: pd.DataFrame, res_d: pd.DataFrame,
                 hist_m: pd.DataFrame, hist_d: pd.DataFrame, pool_m: pd.DataFrame, pool_d: pd.DataFrame) -> str:
    base, nohc = res_m[res_m.haircut == 0.5], res_m[res_m.haircut == 0.0]
    L: list[str] = []
    L += ["# Long-horizon outcomes: SPY vs B1 vs core_portfolio vs core_growth (2026-11)", "",
          "Generated by `scripts/outcomes_report.py` (`backtest/outcomes.py`). Report only: no trial logged, no "
          "selection, **no 2023+ data** (every series ends 2022-12-30).", "",
          "## For Jeff: what this means in plain English", "",
          "*(Base case: 1970–2022 history re-shuffled into thousands of possible futures, strategy edges cut in "
          "half. \"Most likely\" = the middle outcome; \"bad case\" = 1 in 10 futures were worse.)*", ""]
    L += plain_english(base, res_d[res_d.haircut == 0.5])
    L += ["", "## Base case: $ amounts, lump sum, strategy edge haircut 50%", ""]
    for y in spec_m.years:
        for amt in AMOUNTS:
            L += [f"**{money(amt)} invested once, {y} years**", ""] + wealth_table(base, y, "lump", amt) + [""]
    L += ["## Base case: monthly contributions (same total, paid in equally every month over the horizon)", ""]
    for y in spec_m.years:
        amt = 100_000
        L += [f"**{money(amt)} in total, {y} years ({money(amt / (12 * y))}/month)**", ""]
        L += wealth_table(base, y, "monthly", amt) + [""]
    L += ["Other amounts scale exactly (×0.1 for $10k, ×2.5 for $250k): returns don't depend on account size "
          "in this model.", "",
          "## Base case: risk and regret (lump sum)", "",
          "Drawdown and underwater figures use the investment's value per share (deposits don't hide losses). "
          "\"Years lagging SPY\" counts simulated 12-month years with a lower return than SPY; \"years behind SPY "
          "in total wealth\" is how long the account sat below what the same money in SPY would be worth.", ""]
    L += risk_table(base) + [""]
    L += ["## No-haircut case (historical edge kept in full; optimistic)", "",
          "Ending wealth per $1 invested once: median (10th–90th percentile); P(beat SPY).", ""]
    L += compact(nohc, "lump") + ["", "Monthly contributions, per $1 in total:", ""] + compact(nohc, "monthly")
    L += ["", "Base case (50% haircut) in the same format, for comparison:", ""] + compact(base, "lump")
    L += ["", "No-haircut risk and regret (lump sum):", ""] + risk_table(nohc) + [""]
    bd, nd = res_d[res_d.haircut == 0.5], res_d[res_d.haircut == 0.0]
    L += ["## Sensitivity: daily pool 1993–2022 only (mean block 63 sessions)", "",
          "Daily data see intra-month crashes (1987 is not in this pool; 2008 and 2020 are). Lump sum, per $1.", "",
          "Haircut 50%:", ""] + compact(bd, "lump") + ["", "No haircut:", ""] + compact(nd, "lump")
    L += ["", "Daily pool risk and regret (haircut 50%, lump sum):", ""] + risk_table(bd) + [""]
    L += ["## Inputs and method", "",
          f"- **Monthly pool (base):** {pool_m.index[0]:%Y-%m} → {pool_m.index[-1]:%Y-%m}, {len(pool_m)} months. "
          "1970-01 → 1992-12 = deep-history proxies at 10 bps (B1: the actual daily rule on French daily market "
          "returns; core: B1 + R3-1 daily + monthly trend sleeve through the live allocator; core_growth: the core "
          "proxy levered monthly per prereg §7; SPY = Ken French market incl. dividends, no fund fee). 1993-02 → "
          "2022-12 = the logged 10 bps runs' saved daily returns (PRE_DEV 1993–2015 spliced to DEV 2016–22; "
          "2016-01-04 is missing from both sides) compounded by month. "
          f"Stationary bootstrap, mean block {spec_m.mean_block:.0f} months, {spec_m.n_paths:,} paths per horizon, "
          f"seed {spec_m.seed}.",
          f"- **Daily pool (sensitivity):** {pool_d.index[0]:%Y-%m-%d} → {pool_d.index[-1]:%Y-%m-%d}, "
          f"{len(pool_d):,} sessions, mean block {spec_d.mean_block:.0f} sessions, {spec_d.n_paths:,} paths. "
          "Registry hashes: " + ", ".join(f"{k} {a}+{b}" for k, (a, b) in DAILY_RUNS.items()) + ".",
          "- **Haircut:** CAPM alpha vs SPY (excess of T-bills; β by OLS) estimated on each pool; the base case "
          "subtracts 50% of a positive alpha from every period of the book (McLean-Pontiff 2016 −58% "
          "post-publication [A]; Chen-Lopez-Lira-Zimmermann ≈ 50% [B]; RESEARCH.md: \"plan on half the backtest "
          "return\"). Volatility and drawdown shape are unchanged. SPY is not haircut. "
          "A book whose alpha is ≤ 0 on a pool is left unchanged (B1 on the monthly pool: "
          "its two cases are identical there).",
          "- **Costs:** the strategies' returns are after 10 bps per side. No taxes, no advisory fee, no cash drag "
          "from contributions waiting to be invested. Monthly contributions start at month 1.",
          "- **Bootstrap caveat:** blocks average 12 months, so multi-year bears (1973–74, 2000–02) are partly cut "
          "up; long-run *path* risk (and the defensive books' bear-market edge) may be understated. Different "
          "horizons are independent draws.", "",
          "**Pool history (annualized):**", "",
          "| Pool | Book | CAGR | Vol | Max DD | CAPM alpha/yr | Beta |", "|---|---|---|---|---|---|---|"]
    for name, h in (("monthly 1970–2022", hist_m), ("daily 1993–2022", hist_d)):
        for b in BOOKS:
            x = h.loc[b]
            al = "—" if b == "SPY" else pct(x.alpha_per_year, 2)
            be = "1.00" if b == "SPY" else f"{x.beta:.2f}"
            L.append(f"| {name} | {LABEL[b]} | {pct(x.CAGR, 1)} | {pct(x.vol, 1)} | {pct(x.max_dd, 1)} | {al} | {be} |")
    L += ["", "Evidence grades (research/audit/2026-11_own_research_audit.md): drawdown control of B1 and the core "
          "**A**; B1 Sharpe ≥ SPY **C**; core risk-adjusted edge **B−** (comes from the 2000–02 and 2008 bears, "
          "failed its one out-of-sample look); core_growth beats SPY **C** (no independent test). These outcome "
          "tables inherit those grades: they re-shuffle the same history.", ""]
    return "\n".join(L)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=5000)
    ap.add_argument("--daily-paths", type=int, default=2000)
    ap.add_argument("--out", default="research/results/outcomes_2026-11.md")
    a = ap.parse_args(argv)
    pool_m, rf_m, pool_d, rf_d = monthly_pool()
    spec_m = oc.OutcomeSpec(n_paths=a.paths, mean_block=12.0, periods_per_year=12)
    spec_d = oc.OutcomeSpec(n_paths=a.daily_paths, mean_block=63.0, periods_per_year=252)
    res_m = oc.run_cases(pool_m, rf_m, spec_m, HAIRCUTS, "monthly_1970_2022")
    res_d = oc.run_cases(pool_d, rf_d, spec_d, HAIRCUTS, "daily_1993_2022")
    hist_m, hist_d = hist_stats(pool_m, rf_m, 12), hist_stats(pool_d, rf_d, 252)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_report(spec_m, spec_d, res_m, res_d, hist_m, hist_d, pool_m, pool_d))
    pd.concat([res_m, res_d]).round(5).to_csv(out.with_suffix(".csv"), index=False)
    print(json.dumps({"out": str(out), "rows": len(res_m) + len(res_d)}))
    print(hist_m.round(4).to_string())
    print(hist_d.round(4).to_string())


if __name__ == "__main__":
    main()
