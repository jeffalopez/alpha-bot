---
schema: 1
id: tom-oos
kind: exploration
family: tom
strategy: alpha_bot.strategies.rq_tom_oos:TurnOfMonth
params: {cash_symbol: CASH}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5, 20], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: DEEPHIST, start: 1928-01-31, end: 1992-12-31, bps: [10]}
  - {name: INTL, start: 2000-01-01, end: 2022-12-31, bps: [10]}
  - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [10, 5, 20]}
  - {name: DEV, bps: [10]}
comparators: []
bars:
  # (a) US 1928-1992 (Ken French daily market, monthly evaluation) at 10 bps
  - {window: DEEPHIST, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: DEEPHIST, metric: abs_max_drawdown, op: "<=", ref: bench.abs_max_drawdown}
  # (b) seven country ETFs 2000-2022 at 10 bps, >= 5/7 (bench = each country's buy-and-hold)
  - {window: INTL, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill, min_count: 5}
  # (c) US 1993-2015 at 10 bps (SPY; ~25% of days invested, so SPA is vol-matched)
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: bench.sharpe_tbill}
  - {window: PRE_DEV, metric: spa_p_volmatched, op: "<=", value: 0.10}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
notes: >
  DRAFT 2026-11-02 (queue refill, research agent, Mac). Turn-of-the-month (Lakonishok-Smidt 1988; McConnell-Xu FAJ
  2008): hold SPY (or the country ETF) from the last trading day of each month through the 3rd trading day of the
  next, T-bills otherwise; 0 free parameters (the literature's window). DEV 2016-2022 was seen for the SPY version
  (R2I-4, intraday round 2), so DEV is a report and the gates are pre-2016 and other markets. Risk-adjusted claim
  only: ~25% of days invested, CAGR far below buy-and-hold by construction.
---
# Pre-registration DRAFT: TOM-OOS, the turn-of-the-month effect on unseen years and markets (EXPLORATION)

**Status: DRAFT, 2026-11-02. Not registered.** The research engineer copies this file to `research/prereg/tom-oos.md`
on branch `research/tom-oos`, re-checks every date and number, fills in §10's exact row count, schema-checks it
(`python -m alpha_bot.research.runner validate`) and commits it **alone** before anything else (routine step 5).
Bars may only be made stricter. This draft itself is not a registration: nothing is run from it.

Registered: <engineer: date of the prereg commit>, before any result. **Results seen so far for this idea:** R2I-4
(intraday round 2, `research/topics/results-intraday.md`): a SPY turn-of-month rule with auction fills on DEV
2016–2022 (+2.7%/yr, Sharpe 0.38, edge mostly 2020; registry rows `turn_of_month`). No TOM rule has been computed by us
on any year before 2016 or on any non-US market.

## 1. Hypothesis
Holding the market only over the 4-day turn of the month (last trading day of month m through the 3rd trading day of
m+1), T-bills otherwise, gives a higher excess-of-T-bill Sharpe than buy-and-hold after 10 bps per side: (a) in the US
1928–1992, (b) in ≥ 5 of 7 developed country ETFs 2000–2022, (c) in the US 1993–2015. Expected (McConnell-Xu): the
4 TOM days earn ≈ 0.15%/day (value-weighted US) vs ≈ 0 on other days, i.e. excess Sharpe ≈ 0.5–0.9 vs ≈ 0.3–0.4.

## 2. Causal mechanism: who pays us, and why
- Month-end/month-start cash flows (salaries, pension and fund contributions, dividend reinvestment) buy equities
  around the turn of the month (Ogden 1990 liquidity story); McConnell-Xu find no rise in volume or fund flows,
  so the cause is unresolved [C].
- Who pays: investors who must buy on fixed dates regardless of price, and holders who stay invested on the other
  16 days that earn ≈ no premium.
- Why it might not survive: known since 1988; cheap to arbitrage with futures; costs (24 sides a year) eat a
  ≈ 7%/yr gross edge quickly. What kills it: the effect vanishing after ETFs (R2I-4 saw it concentrated in 2020).

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | DJIA 1897–1986 (Lakonishok-Smidt 1988) and CRSP 1987–2005 out of sample (McConnell-Xu 2008): all of the US excess return earned at TOM [C, abstract] |
| Pervasive | 31 of 35 countries; all size groups (McConnell-Xu 2008) [C, abstract] |
| Robust | 0 free parameters (the literature's −1..+3 window) |
| Investable | 12 round trips a year at 10 bps (2.4%/yr): speed limit is a bar |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Code** (new, `strategies/rq_tom_oos.py::TurnOfMonth`, `name = "tom_oos"`, `default_params = {cash_symbol: CASH}`,
  modelled on `rq_halloween_postpub.py`): from the trading calendar only (`data.meta["calendar"]` when present, else
  `data.index`), let L(m) be the last session of month m and F3(m+1) the 3rd session of month m+1. The row decided at
  the close of the session before L(m) is 100% SPY (fills at L(m)'s open); rows up to F3(m+1)'s previous session stay
  SPY; the row decided at the close of F3(m+1) is 100% `cash_symbol` (fills at the next open), so the 4 sessions
  L(m), F1, F2, F3 are held. Every row carries the held state; `rebalance` = the two decision dates per month. No price
  is used. On INTL the runner swaps the country ETF in for "SPY".
- Tests: a synthetic calendar (month ends on weekends/holidays) gives exactly 4 invested sessions per month, the
  right decision dates, and identical output when the data are truncated mid-month (causal).
- Free parameters: none. Costs: 10 bps per side gate; 5 and 20 bps stress on PRE_DEV.
- Command: `python -m alpha_bot.research.runner run research/prereg/tom-oos.md`.

## 5. Plateau test
None (0 free parameters).

## 6. Primary metric
Excess-of-T-bill Sharpe vs buy-and-hold, per window. Secondary: CAGR, max DD, share of days invested, mean return per
TOM day vs other days, per-decade table (DEEPHIST).

## 7. Pass bars (all decided now; front matter)
(a) DEEPHIST 1928–1992 at 10 bps: Sharpe(T-bill excess) > the market's; max DD ≤ the market's. (b) INTL 2000–2022:
Sharpe > buy-and-hold's in ≥ 5/7 countries. (c) PRE_DEV 1993–2015: Sharpe > SPY's; vol-matched SPA p ≤ 0.10; speed
limit at 10 bps (absolute basis) passes. DEV is a report (seen). PASS needs every bar.

## 8. Data windows
DEEPHIST 1928-01-31 → 1992-12-31; INTL 2000-01-01 → 2022-12-31; PRE_DEV 1993-01-29 → 2015-12-31; DEV report.
**Holdout (2023+) never touched.**

## 9. Track
Exploration. A PASS would only justify a TOM *modifier* study for B1 (strategy-evidence: "only as a modifier"), as a
new prereg; it changes no live config.

## 10. Trial accounting
Expected rows: DEEPHIST 1 + INTL 7 + PRE_DEV 3 (10, 5, 20 bps) + DEV 1 = 12 (engineer: confirm from the runner's
dry run). Family `tom` (new; the R2I-4 `turn_of_month` rows are untagged and on DEV).
