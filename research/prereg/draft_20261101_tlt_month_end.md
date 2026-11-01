# DRAFT pre-registration: LAB-TME `tlt_month_end` (EXPLORATION track, then lab sleeve) — NOT REGISTERED

**Superseded 2026-11-01 by the registered `research/prereg/lab_tme_tlt_month_end.md` (amendments A1–A11 there).**

**Status: DRAFT, 2026-11-01** (research audit, `research/audit/2026-11_literature_intraday_altdata_audit.md`).
Not committed as a registration: nothing has been run, no DEV return of this rule has been looked at,
0 trials. Before the first run, copy to `research/prereg/<id>.md`, confirm §4's window against the
paper's tables (see the open item), and commit. Results seen so far for this idea: none.

## 1. Hypothesis
Long TLT over the last few trading days of each month (entry and exit in the closing auction) earns a
positive mean return per trade large enough to clear auction costs: expected gross ≈ +20 to +40 bp per
trade, 12 trades a year, over DEV 2016-04 → 2022-12.

## 2. Causal mechanism: who pays us, and why
- **Story:** bond index providers (Bloomberg US Treasury / Aggregate) extend index duration at each
  month-end as new issues enter. Index-tracking funds and duration-matched insurers/pensions must buy
  long Treasuries into the last trading day; dealers pre-position and are paid to warehouse the demand
  (Hartley & Schwarz 2019, "Predictable End-of-Month Treasury Returns", Wharton RWC WP 17-19; 1990–2018:
  coupon Treasuries earn their excess return mostly in the last few days of the month, ≈ 20–25 bp/month at
  the 10-year point, Sharpe ≈ 1 after costs, also visible in futures and swaps).
- **Other side:** index trackers who must trade at the month-end close regardless of price.
- **Why it might survive:** it's an institutional constraint (benchmark rules), not a behavioral bias;
  it isn't easy to arbitrage away without balance-sheet cost. **Why it might not:** it is published
  (2019), passive bond funds have grown but may now pre-trade or spread their rebalancing (the same kind of
  decay BLW report for the equity overnight drift, NY Fed 2026-07-01). Post-2018 evidence is blog-level
  and mixed.
- No conditioning on outcome variables: the calendar is known in advance.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | 1990–2018 in the paper [B: working paper, not peer-reviewed]; post-2018 unknown |
| Pervasive | cash Treasuries, futures and swaps (paper); not tested on corporates/TIPS by us |
| Robust | effect described across maturities; window length is the one free choice (§4) |
| Investable | 24 auction sides/yr in a $15B+ ETF; cost-insensitive (R2I-3/R2I-4 analogues lost ≤ 10 bp/trade at 5 bp/side) |
| Intuitive | §2 |

## 4. Exact spec (to freeze before the run)
- Instrument: TLT (Nasdaq-listed; closing cross). Cash otherwise (no position, no T-bill leg in the lab).
- **Entry:** CLS buy on trading day T−k (k sessions before T, the last NYSE trading day of the month), decided after 15:00,
  order in before Alpaca's 15:50 cutoff. **Exit:** CLS sell at the close of the last trading day T.
  Held k nights. No signal, no filter.
- Free parameter: **k = 3** (≈ "last few days"). **OPEN ITEM before freezing:** read the paper's table of
  day-by-day month-end returns and set k to the window the paper itself highlights; if it reports a
  different window, use the paper's, and record it here with the table number. Plateau: k ∈ {2, 4}.
- Costs: 2.5 bp per side (the §6 floor for auction fills, as R2I); stress 5 bp per side.
- Research code: `backtest/intraday.run_auction` on daily SIP TLT bars (close → close), as R2I-3/R2I-4.
- **Lab constraint:** today's `execution/daylab.py` can only hold one night (CLS buy → OPG sell). This
  sleeve needs a **multi-night hold with a CLS exit** (a new sleeve type + state for open lots across
  nights). That is a code change for a later session, not part of this draft.

## 5–7. Metrics and bars (exploration)
- Primary: mean net return per trade at 2.5 bp/side, Newey-West t ≥ 2.0, and ≥ 4 of 7 DEV years positive.
- Secondary: per-year table, share of positive months, correlation with TLT buy-and-hold.
- It is a *sleeve*, not a SPY-beater: no Sharpe-vs-SPY bar for the exploration step. A future confirmation
  pre-registration would add PRE_DEV (TLT 2002–2015) and the holdout, per §6.
- **Falsified if:** DEV mean net per trade ≤ 0, or t < 2.0, or the k = 2/4 neighbours have opposite sign.

## 8. Data windows
DEV 2016-04-01 → 2022-12-30 only. PRE_DEV and holdout only in a later confirmation pre-registration.

## 9. Track
Exploration → (if pass) lab sleeve on slot7 replacing `o_tlt` (which has no supporting literature) after
the engine change. Never deployable directly.

## 10. Trial accounting
3 rows (k = 3 base + k = 2, 4 plateau) + 1 stress = 4 registry rows.
