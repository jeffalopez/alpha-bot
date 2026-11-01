# Pre-registration: R8-BEAR `bear_market_oos` (CONFIRMATION-style robustness test of an existing claim)

Registered: 2026-11-01, before any result of this test. No strategy is designed, tuned or selected here: the
three books are run exactly as frozen. The question is whether the bot's only grade-A claim ("B1 / core /
growth cut crash losses", `research/audit/2026-11_own_research_audit.md` §3) holds across **every** distinct
bear market we can reach outside DEV (2016–2022) and the holdout (2023+), or only in 2000–02 and 2008.

Results already seen for these books (disclosed, so they cannot count as fresh evidence on their own):
- 2000–02 and 2007–09 US (PRE_DEV runs of B1, R4-1 core, R7-1 growth; audit regime table).
- The 1970–1992 monthly deep-history proxy of the core / growth (`scripts/robustness_gates.py`, `round7_growth.py`):
  1973-01→1974-09, 1987-08→1987-11 and 1990-06→1990-10 period returns were reported.
- International gate (2000–2022, 7 countries): whole-window Sharpe and max DD only, never per episode.
- `backtest/stress.py` episode tables (1987, 2000–02, 2008, 2011, 2015–16 … on VFINX longhist) for B1 / core.
- **Not seen:** B1 on any pre-1960 US data (1929–1959 bears); any per-episode international number; any
  per-episode de-risk lag, whipsaw cost or recovery participation.

## 1. Hypothesis
In every distinct ≥ 20% bear market of US stocks 1926–2015 and of 9 developed-country ETFs 2000–2015, each frozen
book's own peak-to-trough drawdown over the market's bear window is ≤ 70% of the market's drawdown in at least
75% of episodes, **including** when the 2000–02 and 2007–09 bears are removed.

## 2. Causal mechanism
- B1 scales equity by σ*/σ̂(20d): bears are usually high-volatility regimes, so exposure falls as losses grow.
  The R3-1 / trend sleeves add slow trend de-risking; the core adds bonds and gold. Growth levers the core to
  20% vol (so its claim is weaker: "SPY-like or smaller losses").
- Who pays: nobody: this is risk reduction, not alpha. Its cost is whipsaw: V-shaped crashes (1987, 1998,
  2010, 2020-like) where vol spikes at the bottom and the rule sells low and buys back higher.
- What would break it: fast gaps with no prior vol (1987-style), slow low-vol grinds (vol never spikes), and
  bears where bonds/gold fall with stocks (1970s inflation for the core).

## 3. Berkin-Swedroe criteria
| Criterion | Evidence |
|---|---|
| Persistent | This test: 1929–2015 US |
| Pervasive | This test: 9 countries |
| Robust | Frozen specs only; no plateau needed (no parameter is chosen) |
| Investable | Costs 10 bps on every trade |
| Intuitive | §2 (volatility clustering: Moreira & Muir 2017; Harvey et al. 2018 "The impact of volatility targeting") |

## 4. Exact spec (frozen)
No free parameters are chosen. The books, with their registered defaults:
- **B1** `library.SpyVolTarget` (σ* 16%, 20-day vol, band 0.10), cash = `CASH`.
- **Core** R4-1 `round4.CorePortfolio()` (US) / `robustness.country_core(R3_1_FDM, c)` (country in the B1 and
  R3-1 sleeves, trend sleeve unchanged).
- **Growth** R7-1 `round7.CoreGrowth()` (US) / `CoreGrowth(core=country_core(...), funds=fund_map({**FUNDS, c:
  country_fund(c)}))` (as `round7_growth.part_intl`).
- Costs **10 bps** per side everywhere. Decide at close t, fill next open (vector engine).

Data sources (each episode is measured on exactly one source per book):
| Book | US 1926–1992 | US 1993–2015 | International |
|---|---|---|---|
| B1 | French daily market (actual daily rule; OHLC = close, so fills land one day late), all US episodes 1926–2015 | same French series (one consistent source) | country ETF, 2000-01-03 → 2015-12-31 |
| Core | monthly deep-history proxy (`robustness_gates.deep_history`, panel from 1960, extended back to its first valid month) for episodes peaking before 1993-01-29; none before the proxy starts (no bond data before 1962) | daily longhist panel (`long_panels(TREND_ASSETS+CASH, extend=True)`), backtest from 1993-01-29 | daily country panel, same window |
| Growth | monthly proxy = `round7_growth.lever_monthly(core proxy)` | daily, `round7_growth.growth_data` (synthetic funds before inception) | daily, as `part_intl` |

Cash before DTB3 starts (1954-01-04): the French daily RF, chained onto the DTB3 `CASH` index (B1 only).
Countries: EWJ, EWG, EWU, EWC, EWA, EWL, EWQ, EWN, EWD (all with Yahoo data from 1996; the 7 gate countries plus
the 2 cached spares). USD returns, US T-bill cash.

**Episode dating (mechanical, decided now)** on the market's daily total-return level (French market for the
US; the country ETF's adjusted close for countries), from the window start to 2015-12-31:
- Alternating peak/trough rule with threshold θ: in a bull phase track the running peak; a fall of ≥ θ from it
  starts a bear; in a bear track the running trough; a rise of ≥ θ from it ends the bear (peak → trough recorded)
  and starts a bull. A bear still open on 2015-12-31 is dropped if its trough is the last day, else kept with
  its trough so far (flagged).
- **Bears:** θ = 20%. **Corrections (whipsaw test):** θ = 10% legs with depth in [10%, 20%) that do not
  overlap any bear's [peak, trough].
- Any episode whose trough or whose 12-month recovery window reaches 2016-01-01 or later is cut at 2015-12-31
  (DEV is never read: every panel is clipped at 2015-12-31 before weights are computed).
- Monthly-proxy episodes use the same daily-dated episodes mapped to month-ends: peak → last month-end ≤ peak
  date, trough → first month-end ≥ trough date; the market drawdown is re-measured on the same month-end
  series, so the ratio is apples to apples.
- An episode counts for a book only if the book is fully running (non-NaN equity) from the peak date.

**Per-episode metrics:**
1. `dd_ratio` = (book's max drawdown inside [peak, trough], measured from its own running max within the window)
   ÷ (market's drawdown peak → trough).
2. `lag` (daily only) = sessions from the peak until the book's equity exposure first falls to ≤ 50% of its
   value at the peak (equity exposure = Σ weights in equity assets, levered funds × their multiple); also the
   market's drawdown on that day as a share of its final depth. "never" if it never does before the trough.
3. `recovery` = book return over the 12 months (252 sessions / 12 months) after the trough ÷ market return over
   the same span (participation).
4. Corrections: `rel_return` = book − market return over [peak, trough + 12 months]; a **false alarm** is a
   correction in which the book de-risked (lag defined). Whipsaw cost = rel_return of false alarms.

## 5. Plateau test
Not applicable: no parameter is chosen; every book runs at its frozen registered spec.

## 6. Primary metric
Share of bear episodes with `dd_ratio` ≤ 0.70, per book.

## 7. Pass bars (decided now; each book judged separately)
- **P1** US, all bears available to the book: share(dd_ratio ≤ 0.70) ≥ 75%.
- **P2** US bears excluding those peaking in 2000-01 → 2002-12 or 2007-01 → 2009-12: share ≥ 75%.
- **P3** International country-episodes, all: share ≥ 75%.
- **P4** International excluding peaks in the same two windows: share ≥ 75% (needs ≥ 3 episodes; else "n/a").
- Growth only, secondary **G**: share(dd_ratio ≤ 1.0) ≥ 75% on P1 and P3 sets (its design claim is SPY-like risk).
- Report-only: number of episodes with dd_ratio > 1.0; median lag; false-alarm count and median whipsaw cost;
  median recovery participation.

**Verdict mapping (fixed now):** P1–P4 all pass (P4 n/a allowed) → the grade-A claim stands out of sample.
P1 and P3 pass but P2 or P4 fails → downgrade to **B** ("cuts losses mainly in slow bears like 2000–02/2008").
P1 or P3 fails → **C** for that book's crash claim.

**Forward-exam evidence (fixed now):** the "behaves as designed" rule will use, per book, the 90th percentile
of `dd_ratio` over all bear episodes (US + international) as its tolerance ("in a ≥ 20% market decline the
book's drawdown should be ≤ p90 × market drawdown"), and the 90th percentile of the de-risk lag. No other
number is fitted.

## 8. Data windows
US 1926-07 → 2015-12-31; international 2000-01-03 → 2015-12-31. DEV and holdout are never loaded (every panel
clipped at 2015-12-31; deep-history loaders refuse ≥ 2023).

## 9. Track
Robustness test of an existing claim (nothing is promoted or deployed by it).

## 10. Trial accounting
Full-window runs logged once each with returns: B1 French (1), core and growth US daily (2, `rerun` if the
spec and window match an existing row, else `robustness`), core and growth monthly proxies (2), 9 countries × 3
books (27). About 32 rows, `kind="robustness"` unless an identical earlier run exists (`rerun`).
