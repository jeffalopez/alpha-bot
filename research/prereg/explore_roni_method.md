# Pre-registration: RONI-1 `roni_method` (EXPLORATION track)

Registered: 2026-11-01, **before any result of this rule**. Nothing below may change after a result is seen.
Amendments are allowed only before any result, must be dated, and may only make the bars stricter.
Run by a dedicated script (`scripts/explore_roni_method.py`), not by `research/runner.py`: the runner can't inject
the EDGAR screen inputs, the −30% delisting haircut or the BIL cash leg that the A1 setup uses. Every number the
runner would compute (PSR, DSR with the registry N, SPA over the family, Carver at 10 bps) is computed here with
the same `backtest/validation.py` functions.

**Results seen so far for this idea:** none of this rule. **Related results already seen on DEV (so DEV is not
clean evidence, and the prior is low):** A1 `quality_core` (GP + accruals + net issuance, 50 names, fully
invested): Sharpe 0.59 vs SPY 0.68, PSR(excess) 0.53; gross profitability alone has a lag-1 IC of +0.009 (t 0.71);
A2/A3 added an insider-buyer count as a composite rank (no help; insider IC −0.002); X3 opportunistic insider
buys: IC ≈ 0; B2 (SPY 200-day-style trend + vol): drawdown cut, Sharpe ≈ SPY; round-1 takeaway "a plain trend
filter cuts losses in crashes but gives up a lot of return in a strong bull decade"
(research/topics/results-round1.md, results-exploration-stocks.md).

**How this differs from every tested spec (no duplicate in research/trials.csv):**
| | A1 `quality_core` | A2/A3 | X3 `opp_insider_*` | **RONI-1** |
|---|---|---|---|---|
| Selection | rank composite (GP, accruals, issuance) | + insider buyer **count** as a rank, SUE, 52w high (+mom) | opportunistic insider buys only | **hard screens** (debt/assets, revenue and net income positive and growing), then **GP rank** only |
| Insider | none | distinct buyers (P only) as one of 6–7 ranks | Cohen-Malloy-Pomorski opportunistic buys | **net** distinct buyers − sellers > 0 → fixed **rank boost** |
| Timing | fully invested | fully invested | rest in SPY | **per-stock 200-day SMA gate**, unused weight in T-bills (BIL) |
| Sizing | 50 names, buffer 50/100 | same | cluster portfolio | **25 names**, buffer 25/50, **scale-in 1/3 per month** |

## 1. Hypothesis
On the point-in-time top-500 universe, a rules-based version of the "Investing 101" method (steps 3–7) has an
**excess-over-SPY PSR ≥ 0.80 on DEV after costs**. Honest prior: **< 10% chance**; the expected outcome is a
Sharpe within ±0.15 of SPY's with a smaller drawdown (trend gate) and lower CAGR in 2017–2021 (cash drag from
the trend gate and the scale-in).

## 2. Causal mechanism: who pays us, and why
- **Profitability premium** (Novy-Marx 2013): investors under-price boring, highly profitable firms. Counterparty:
  investors chasing growth stories / lottery stocks. Weak in large caps after 2010 (our A1, OSAP check).
- **Insider purchases** (Lakonishok-Lee 2001; Cohen-Malloy-Pomorski 2012): insiders buy on private information;
  sellers to them are uninformed. Mostly a small-cap effect; ≈ 0 in our top-500 tests.
- **Time-series momentum / trend** (Moskowitz-Ooi-Pedersen 2012; Faber 2007 for indexes): under-reaction, then
  over-extension; the gate mainly avoids long crashes. Counterparty: investors who hold through drawdowns.
- **Scale-in:** no return mechanism; it is a behavioral risk rule (it lowers average exposure).
- What would make it disappear: crowding of quality factors, the bull market rewarding the most expensive and most
  levered growth names, whipsaws in a V-shaped crash (2020).
- No conditioning on post-outcome variables: every input is known at the decision close.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | GP: 1963–2010 (Novy-Marx 2013) [B]; post-publication decay in large caps (our OSAP check: COMP-A1 −0.3%/yr 2009–15) |
| Pervasive | GP international (Novy-Marx 2013) [B]; insider buying mostly small caps [B]; trend across assets [B] |
| Robust | plateau below (±25% on all three free params) |
| Investable | 25 large caps, monthly, low turnover expected (< 3×/yr); speed limit below |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Universe:** the same panel A1 used: `load_universe(500)` (Alpaca top-500 by 60-day median dollar volume,
  price ≥ $5, point-in-time membership, `dq1` data fixes), DEV-clipped, −30% delisting haircut
  (`backtest/delisting.py`), BIL as the cash asset (as C1). Inputs: `stock_inputs_dev.pkl` (GP, CIK map, SIC) and
  `fundamentals_panel_dev.pkl` (EDGAR XBRL snapshots by **filing date + 1 day**), Form 4 data sets by **filing
  date + 1 day** (`edgar.load_insider_trades`, 2015–2022 only).
- **Window (common to every run, SPY over the same dates):** first decision at the close of **2016-12-30** →
  2022-12-30 (a 200-session SMA needs history from 2016-01-04, the start of Alpaca data; every variant starts
  its selection state, and so its scale-in, at that decision: param `begin`).
- **Decision:** last session of each month (close t), fill at the next open (engine), band 0.002.
- **Step 3, balance sheet:** total debt (long-term + short-term debt tags) / total assets < `max_debt_to_assets`;
  no debt tag but assets known → debt 0; assets must be > 0.
- **Step 4, income statement:** TTM revenue > 0 and TTM revenue growth (vs the TTM a year earlier, latest
  10-K/10-Q) > 0; TTM net income > 0 and its growth > 0; R&D allowed (no screen). Rank survivors by gross
  profitability (TTM GP / assets); financials (SIC 6000–6999, today's SIC) have no GP → never held (as A1).
- **Step 5, insiders:** + `insider_boost` to the GP percentile rank when distinct open-market buyers > distinct
  open-market sellers (codes P vs S, 10b5-1 plan trades excluded) in Form 4s filed in the trailing 90 days. Counts,
  not dollars (the SEC data sets hold unit errors in `value`, single trades > $10^15; a data check, not a result).
- **Step 6, timing:** eligible only while close > its 200-session simple moving average (needs 200 closes).
- **Step 7, sizing:** slots of 1/`n_names`; a new name gets 1/3 of a slot, then 2/3, then the full slot in its
  2nd and 3rd months; a held name stays while it passes every screen (and the trend rule) and ranks ≤ 2 ×
  `n_names`; empty slots are filled by the best-ranked unheld names ranked ≤ `n_names`; re-entry restarts at 1/3.
  Stock weights capped at 10% (RiskManager); the rest in BIL. Long-only, no leverage.
- **Steps 1–2 (read the 10-K, earnings calls): omitted.** They need an LLM read of filings/transcripts (a paid API,
  not allowed without Jeff, CLAUDE.md §3). The results must say so.
- **Free parameters (3), fixed now, not estimated on DEV:**

| Parameter | Value | Source |
|---|---|---|
| `max_debt_to_assets` | 0.50 | conventional "debt at most half of assets" balance-sheet rule; the deck's literal "more debt than assets" (1.0) would almost never bind for total debt |
| `n_names` | 25 | the brief's "~20–30 names"; midpoint |
| `insider_boost` | 0.10 | a tilt, not a filter: 10 percentile points of the GP rank |

- **Fixed by the method / the brief, not free:** 200-day SMA, 90-day insider window, 3 monthly tranches, exit
  buffer 2× (A1's 50/100 convention), monthly decisions.
- **Costs:** 5 bps per side flat (exactly A1's cost model); stress at 10 and 20 bps flat and with the per-name
  spread model `backtest/costs.range_cost_bps` (k 0.10, 21 sessions) with a 5 bps floor (A1 itself used the flat 5 bps).
- Code: `strategies/explore_roni.py::RoniMethod` (`roni_method`); runner `scripts/explore_roni_method.py`
  (`--dry` = eligibility counts only).

## 5. Ablations and plateau (all logged; family for SPA = every 5 bps row below)
- **Main** (all steps).
- **Ablation A, `no_insider`:** `use_insider=False` (step 5 off).
- **Ablation B, `no_trend`:** `use_trend=False` (step 6 off; always eligible on price).
- **Plateau (±25%, one at a time):** `max_debt_to_assets` 0.375 / 0.625; `n_names` 19 / 31 (rounded);
  `insider_boost` 0.075 / 0.125.
- Family: 9 configs at 5 bps. Stress rows (main at 10, 20 bps, spread model): 3 more. IC row: 1. **13 rows.**

## 6. Primary metric
PSR of daily excess-over-SPY returns (strategy − SPY, same dates). Secondary: Sharpe in excess of T-bills vs
SPY's, CAGR, max drawdown, per-year table, sub-periods 2017–19 / 2020–22, turnover, the ablation deltas, and a
**tech-leadership attribution** (decided now): (a) the portfolio's average weight and return contribution from
tech names (today's SIC 3570–3579, 3600–3699, 7370–7379) and from the mega-cap leaders (AAPL, MSFT, AMZN, GOOGL,
GOOG, FB/META, NVDA, TSLA, NFLX); (b) XLK vs SPY CAGR on the same dates (Alpaca, read-only) as context.

## 7. Pass bars (all must hold)
- PSR(excess vs SPY) ≥ 0.80 (main, 5 bps).
- DSR > 0.95 with N = the full registry after logging (`trial_stats()`).
- Hansen SPA (excess vs SPY, stationary bootstrap, 5,000 draws, seed 0) over the 9-config family: p(SPA_c) ≤ 0.10.
- Carver speed limit at 10 bps, excess basis.
- Harvey-Liu BHY-haircut excess Sharpe > 0.
- Sharpe (excess of T-bills) > SPY's at 20 bps.
- CSCV PBO < 0.5 over the 9 configs.
- Plateau: every neighbour's PSR(excess) ≥ 0.70.
- IC: the main score's monthly lag-1 Spearman IC (eligible names, ≥ 20 per month, next-open entry) mean > 0, t ≥ 2.

## 8. Data windows
- **DEV only** (2016-12-30 → 2022-12-30). **No PRE_DEV** (no point-in-time XBRL before ~2010 and no Alpaca bars
  before 2016). **No holdout look:** this is an exploration; a pass would only justify writing a confirmation
  pre-registration.

## 9. Track
Exploration: never deployable directly. No paper slot, strategy in use, `config/paper_slots.yml` or live code
changes, whatever the result.

## 10. Trial accounting
13 registry rows (9 exploration at 5 bps, 3 stress, 1 IC), notes tagged `[prereg:explore_roni_method]
[family:roni_method]`. Registry N before this run: 486 trials. The script computes everything first and logs
once at the end; it is run once.
