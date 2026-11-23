# Pre-registration: INTL-R `intl_robustness_2026-11` (ROBUSTNESS family of the three forward-exam candidates)

**For Jeff, in plain English (4 lines):**
1. This is not a new strategy and not a pass/fail on the May 2027 paper exam. It asks: if a book passes the exam,
   how much should we trust it? One honest check is whether the same frozen rule also worked in other countries.
2. We run the three exam books, unchanged, on 12 stock markets they have never been run on, all before 2023.
3. A book "holds up" abroad if, in most of those markets, it beat simply buying and holding that market on
   risk-adjusted return *and* fell less in its worst crash. We also report plain return vs holding the market.
4. The answer only changes how fast real money is scaled up after a pass (GO_LIVE Part D ladder), never the exam.

Registered: **2026-11-22**, before any result of this family. Runner: `scripts/intl_robustness.py` (written
with this file; it runs only what §4 says).

**Results already seen for these books (disclosed, so they do not count twice):**
- All three books on 7 country ETFs (EWJ, EWG, EWU, EWC, EWA, EWL, EWQ), 2000-01-03 → 2022-12-30, 10 bps, same
  mapping as below (`robustness_intl` rows; core G-international ✅ 7/7 on Sharpe, median max DD −15% vs −61%;
  B1 alone 3/7 on Sharpe; growth CAGR 6/7, DD 7/7). **Those 7 markets are excluded here.**
- R8-BEAR: per-bear-episode drawdown ratios of all three books on EWN and EWD (and the 7 above), 2000-01-03 →
  2015-12-31 only (`robustness` rows). EWN/EWD whole-window Sharpe, CAGR, max DD and anything 2016–2022 are unseen.
- SCV-INTL used the French international regions (monthly 2×3, 1990–2015) for a different rule (small-value
  tilt). These books have never been run on the French regional daily series.
- US PRE_DEV, DEV and (B1, core) the holdout: all seen. Nothing US is re-run here.

## 1. Hypothesis
Run exactly as frozen for the forward exam (`research/prereg/forward_exam_2026-11.md` §4), with the local market
in place of SPY, each book's excess-of-US-T-bill Sharpe exceeds the local buy-and-hold's **and** its max drawdown
is shallower than the local buy-and-hold's in a majority (≥ 7) of 12 previously untested markets.
Prior (from the 7 seen markets): likely true for the core, doubtful for B1 (vol dial alone 3/7), unclear for
growth (its Sharpe edge abroad was small).

## 2. Mechanism (of the books, not new)
Volatility clustering (Moreira & Muir 2017) and time-series momentum (Moskowitz, Ooi & Pedersen 2012) are
documented across countries, so a vol-target dial and a multi-asset trend sleeve should behave similarly outside
the US. What would break it: markets whose crashes come without a prior vol rise, or long low-vol grinds
(Japan 1990s), and a US-listed trend sleeve that may not diversify a foreign crash.

## 3. Berkin-Swedroe
Not a new signal; this file *is* the "pervasive" check for the three exam books.

## 4. Exact spec (frozen; 0 free parameters)
**Books** (exam specs, research cash = `CASH`, the DTB3 T-bill index, in place of BIL as in every backtest):
- **B1** `library.SpyVolTarget(cash_symbol=CASH)` (σ* 16%, 20-day vol, band 0.10) on the local market
  (`robustness.SymbolSwap`).
- **R4-1 core** `robustness.country_core(R3_1_FDM, X)` (FDM 1.131574531594665): local market X in place of SPY
  in the B1 and R3-1 sleeves.
- **R7-1 growth** `round7.CoreGrowth(core=country_core(R3_1_FDM, X), funds=fund_map({**FUNDS, X: country_fund(X)}))`
  (σ* 20%, gross cap 2.5, 63-day vol): X's leg through a **synthetic daily-reset 2× fund** (fee 0.95%, swap
  spread 0.50% over T-bills; `data/levered.py`), US legs through the R7-1 funds (actual bars where they pass the
  0.95 correlation rule, synthetic before). Not investable abroad: an economic test, as in the earlier gate.

**Mapping where a leg has no foreign analogue (fixed now, identical to the earlier G-international mapping so the
two sets are comparable):** local equity replaces SPY in the equity-timing sleeves (B1, R3-1) and in growth's
levered country leg. The trend sleeve keeps its US-listed SPY/EFA/IEF/TLT/GLD/DBC (no free daily local-bond or
local-commodity total-return series exist for these markets back to 1993). Cash = US T-bills. Everything in USD
(a US investor's view; local returns include the currency move). Weights computed causally on data ≤ 2022-12-30.

**Markets (12) and windows (all end 2022-12-30; nothing ≥ 2023-01-01 is loaded):**
| Group | Market (symbol) | Source | Window | Seen before? |
|---|---|---|---|---|
| ETF | Hong Kong (EWH), Singapore (EWS), Italy (EWI), Spain (EWP), Belgium (EWK), Austria (EWO) | Yahoo, total return (longhist), from 1996-03-18 | 2000-01-03 → 2022-12-30 | no |
| ETF | Netherlands (EWN), Sweden (EWD) | same | same | R8-BEAR episodes 2000–15 only |
| Region | Europe, Japan, Asia Pacific ex Japan, Developed ex US | Ken French daily regional market (Mkt−RF + RF, USD, value-weighted, from 1990-07-02) | 1993-01-29 → 2022-12-30 | no (these books) |

- ETF windows start 2000-01-03, as the earlier gate (≥ 3.5 years of warm-up after inception for R3-1 and the
  allocator). Region windows start at the US core's own PRE_DEV start (1993-01-29: the trend sleeve's assets).
- Region series: a total-return level built from the daily returns, placed on the US-session calendar of the
  trend panel by carrying the last regional level forward (regional closes precede the US close; causal). OHLC =
  close, so the engine's next-open fill is the next close: a one-day delay, applied to the book and to its
  buy-and-hold alike.
- **Costs: 10 bps per side** on every trade, book and buy-and-hold (country ETFs trade wider than SPY). Thin
  legs (EWK, EWO: many zero-volume days early) may cost more: the report gives turnover so the extra cost at
  25 bps (turnover × 15 bps) can be read off; no extra run.
- **Comparator:** the local market bought and held, same window, same costs, same source.

## 5. Plateau
Not applicable: frozen specs, no parameter is chosen.

## 6. Primary metrics (per book × market)
Excess-of-US-T-bill Sharpe (daily, √252), max drawdown, CAGR, all vs the local buy-and-hold.

## 7. What counts as "holds up" (decided now; each book judged separately over the 12 markets)
- **S:** excess Sharpe > local buy-and-hold's excess Sharpe in **≥ 7 of 12** markets.
- **D:** |max DD| < local buy-and-hold's |max DD| in **≥ 7 of 12**.
- **HOLDS UP = S and D. MIXED = exactly one. DOES NOT HOLD = neither.**
- Report-only (never a bar): CAGR > local B&H count (Jeff's "more money" goal); goal composite count (CAGR ≥ B&H
  and shallower DD); the region runs' 1993-01-29 → 1999-12-31 slice (the only pre-2000 data any of these books
  has seen abroad); the counts pooled with the 7 already-seen markets (19 total); turnover.
- **Too good = probable bug:** any book × market with excess Sharpe > 1.5, or CAGR more than 8 pp/yr above its
  local buy-and-hold, is investigated (data, alignment, look-ahead) before any result is used.

## 8. What the result may change (and what it may not)
- It informs **only the post-verdict scaling pace** of that book (GO_LIVE Part D ladder). It never enters the
  forward exam (`forward_exam_2026-11.md` §5–§8 are unchanged), any gate, slot, config or prereg.
- **HOLDS UP:** ladder as written. **MIXED:** that book's minimum time at every rung from R2 upward is doubled
  (3 → 6 months; 6 → 12). **DOES NOT HOLD:** that book stops at R2 ($25k) until its 504-session forward review
  (≈ 2028-11), then the normal ladder. Losses or P&L are still not triggers.

## 9. Track
Robustness of existing candidates (nothing is promoted, demoted or deployed by it).

## 10. Trial accounting
36 rows (12 markets × 3 books), `kind="robustness_intl"`, each with its daily returns and local benchmark, tagged
`[prereg-file:intl_robustness_2026-11]`. Run **once** with `--log`; rows are logged only after every run has
finished. No stress, plateau or rerun rows. Raw French/Yahoo downloads not needed afterwards are deleted
(CLAUDE.md §7).
