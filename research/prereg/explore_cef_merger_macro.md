# Pre-registration: X-CEF `cef_discount_z`, X-MA `merger_arb_cash`, X-MM `b1_macro_modifier` (EXPLORATION track)

Registered 2026-10-31, **before any backtest or signal result was seen**. Results seen so far for
these ideas: none. Only data-availability probes were run (does a source exist, which columns it
has, which tickers it covers); no returns, spreads, discounts or signal values were inspected.
Spec source: RESEARCH.md → "Unconventional and alternative-data edges" (exploration #6 cash merger
arbitrage, #8 CEF discount-z rotation, honourable mention: surviving Goyal-Welch predictors + VRP)
and "Macro, cross-asset, and options edges".

> **EXPLORATION track.** Whatever the outcome, none of this is deployable. A pass only earns a
> later, separately pre-registered CONFIRMATION trial. The holdout (2023+) is never touched: every
> loader clips at 2022-12-31 and every downloaded series is truncated before use.

Common rules: decision at the close of session t from data available by then, fill at the open of
t+1 (`backtest/vector.py`), slippage 5 bps base, stress 10 and 20 bps. Every run (base, plateau,
stress, benchmarks that need a return series) is logged with `research.log_trial(kind="exploration")`
(stress runs `kind="stress"`, PRE_DEV runs `kind="robustness_predev"`) and saves its daily returns.
Runner: `scripts/explore_cef_merger_macro.py` (one logged run). Strategy code:
`strategies/explore_special.py`.

---

## A) X-CEF: closed-end-fund discount-z rotation (`cef_discount_z`)

### Hypothesis
Among liquid US equity and taxable-bond closed-end funds, buying the 10 funds whose discount is
most unusually wide relative to their own past year (most negative z) and holding a month beats an
equal-weight portfolio of the same eligible CEFs (excess Sharpe ≈ +0.2–0.5) over DEV 2016–2022,
because discounts mean-revert (half-life ≈ 7–8 months, RESEARCH.md).

### Mechanism
Retail-dominated, tax-loss and flow-driven selling pushes CEF prices away from NAV; arbitrage is
limited because NAV cannot be redeemed (Lee-Shleifer-Thaler; Pontiff). We are paid by
liquidity-demanding retail sellers. The edge should be small relative to costs in illiquid funds,
hence the ADV floor.

### Data (point-in-time)
- **CEF list:** CIKs that filed `N-CSR`/`N-CSRS` in SEC's quarterly full-index (2015Q1–2022Q4),
  joined to `data/delisted.py`'s ticker-by-date table (Section 30(h) makes CEF insiders file
  Forms 3/4/5, so CEFs appear with their ticker on each filing date). A fund-ticker pair is a
  candidate between its first and last insider-filing dates (+ 90 days), and only while it has
  Alpaca bars. BDCs (10-K filers) and unlisted interval funds (no bars) drop out by construction.
- **Class (as-of-date safe):** municipal funds are excluded by name regex
  (`MUNI|TAX[- ]?FREE|TAX[- ]?EXEMPT|AMT[- ]?FREE|INSURED`); everything else is "equity or
  taxable bond". Names come from the insider filings at the time.
- **Price:** Alpaca raw daily close (for the discount) and `adjustment=all` bars (for returns, so
  distributions are included).
- **NAV:** daily NAV per share from the Nasdaq Fund Network NAV symbol `X{TICKER}X` via the Yahoo
  chart API (the same gray-zone, personal-research source `data/longhist.py` uses). SEC sources
  were checked first and rejected as primary: N-PORT has net assets but no NAV per share, is public
  only for each quarter's third month, with a 60-day lag, and only from late 2019; N-CSR gives NAV
  per share twice a year in HTML. CEFConnect blocks automated access. The NAV dated t is published
  after the close of t, so **the discount used at decision t is that of session t−1**.
- **Discount** d = raw close / NAV − 1 on sessions where both exist; NAV forward-filled at most 5
  sessions (weekly-NAV funds); |d| > 0.6 → NaN (bad match).
- **Coverage gate (decided now):** among eligible fund-months (candidate, non-muni, ADV rule met)
  in DEV, NAV must be available for ≥ 90%. **If coverage is below 90%, A stops: no backtest is
  run, and the finding is "free NAV history is not point-in-time complete (survivorship)".**
  Coverage among funds that died during DEV is reported separately either way.

### Exact spec (frozen)
- Eligible at month-end t: candidate fund, non-muni, 60-session median raw close × volume >
  $1M, valid z.
- z_t = (d_{t−1} − mean₂₅₂(d)) / std₂₅₂(d) over the 252 sessions ending t−1 (≥ 200 valid).
- Portfolio: at each month-end, hold the 10 eligible funds with the lowest z, equal weight
  (10% each; fewer than 10 eligible → equal weight across those, rest in cash). Monthly
  rebalance, band 0.002.
- Benchmarks: (1) **EW universe**: all eligible funds at each month-end, equal weight, monthly
  (logged, it has a return series); (2) SPY buy-and-hold (always reported).

| Parameter | Value | Source |
|---|---|---|
| z lookback | 252 sessions | task spec / common practice (Pontiff 1995 uses 1 year) |
| holdings | 10 | task spec |
| ADV floor | $1M | task spec |

### Plateau, pass bars
- Plateau: lookback 189/315, holdings 8/12 (rounded ×0.75/×1.25), ADV $0.75M/$1.25M (6 runs).
- **Pass (exploration):** PSR of daily excess returns vs the EW universe ≥ 0.80 on DEV; every
  plateau neighbor ≥ 0.70; Sharpe > EW universe at 20 bps. Excess vs SPY reported, not a bar.
- Trials: base + 6 plateau + 2 stress + EW benchmark = 10 rows (0 if the coverage gate fails).

---

## B) X-MA: cash merger arbitrage as a T-bill substitute (`merger_arb_cash`)

### Hypothesis
Holding liquid, announced all-cash US takeover targets whose annualized spread sits between T-bill
+ 2% and 15% earns more than BIL (≈ +2–4%/yr excess, Mitchell-Pulvino 2001; ETF MNA ≈ 2.7%/yr)
with small drawdowns outside crashes, over DEV 2016–2022.

### Mechanism
Merger arbitrageurs are paid for bearing deal-break risk and for providing liquidity to target
holders who sell after the announcement (Mitchell-Pulvino: the payoff is a short put on the market).
The bound at 15% avoids deals the market already prices as likely to break.

### Data (point-in-time)
- **Deal announcements:** EDGAR full-text search (efts.sec.gov, SEC fair-access rules, ≤ 5 req/s)
  for 8-K filings containing "Agreement and Plan of Merger" and "in cash, without interest", kept
  only if the 8-K lists **item 1.01**; plus the same phrase in `SC TO-T` and `DEFM14A`/`PREM14A`
  as fallbacks (they always come after the target's 8-K, so they only matter if the 8-K text does
  not parse). Filing dates 2015-06-01 → 2022-12-31.
- **Target and price:** for each hit, every filer CIK is mapped to its ticker *on the filing date*
  (`data/delisted.py` table). The deal price is parsed by regex from the document text: the
  per-share cash amount in the sentence "converted into the right to receive $X … in cash, without
  interest" (also "$X per share in cash", "net to the seller in cash"). The filing is **rejected
  as not all-cash** if that sentence (±300 characters) mentions an exchange ratio, shares of the
  acquirer/parent stock, or "stock consideration"/"election". Contingent value rights are ignored
  (only the cash part counts, conservative).
- A filer is the target only if the raw spread on the first close after filing, deal/price − 1,
  is within [−2%, +50%] (otherwise it is the acquirer or a mis-parse). If several filers pass,
  the one with the smallest |spread| is the target. One deal per target: the first filing that
  parses; a later filing with a different price within the deal window updates the price (bump)
  from its filing date + 1 session.
- **Size:** target market value = raw close × latest `dei:EntityCommonStockSharesOutstanding`
  filed before the announcement (XBRL companyfacts) > $500M; deals with no share count are dropped.
- A sample of ≥ 20 parsed deals is checked by hand against the filing text and recorded in
  RESEARCH.md (parse accuracy).

### Exact spec (frozen)
- Deal window: from filing date + 1 session to the earlier of the last Alpaca bar of the target
  (deal closed or delisted) and filing date + 365 days.
- At each weekly decision (last session of each week): annualized spread
  s = (deal/close − 1) × 365 / max(expected_close − t, 30 days), expected_close = filing date +
  120 days. Hold the deal if T-bill(t−1) + 2% ≤ s ≤ 15% and deal/close − 1 > 0.
- Weights: equal weight across held deals, capped at 10% each; the remainder in BIL. Exit when the
  deal leaves the band (break, bump above price) or its bars end (the backtester sells at the
  last close the next session).
- T-bill = FRED DTB3 (`data/longhist.py` CASH series), previous day.
- Benchmark: **BIL** buy-and-hold (primary), SPY (reported).

| Parameter | Value | Source |
|---|---|---|
| premium over T-bill | 2% | task spec |
| spread cap | 15% | task spec |
| expected horizon | 120 days | task spec (≈ median cash-deal duration, Mitchell-Pulvino) |

### Plateau, pass bars
- Plateau: premium 1.5%/2.5%, cap 11.25%/18.75%, horizon 90/150 days (6 runs).
- **Pass (exploration):** PSR of daily returns in excess of BIL ≥ 0.80 on DEV; every plateau
  neighbor ≥ 0.70; max drawdown ≥ −10%; total return in each crash window ≥ −5%
  (2018-10-01 → 2018-12-31 and 2020-02-19 → 2020-03-31). Reported next to SPY and BIL.
- Trials: base + 6 plateau + 2 stress = 9 rows.

---

## C) X-MM: B1 exposure modifier from surviving Goyal-Welch predictors + VRP (`b1_macro_modifier`)

### Hypothesis
Halving B1's SPY exposure when a majority of K = 5 pre-specified predictors are bearish raises
B1's Sharpe and lowers its drawdown in **both** PRE_DEV 1993–2015 and DEV 2016–2022.

### Signals (the GWZ 2024 survivors that can be made point-in-time, + VRP)
The 2024 paper's "favorites" (Welch's 2023 presentation of it): Cochrane's I/K, the 14 technical
indicators, short interest, Q4 consumption growth, accruals. Data: Goyal's "all data up to 2025"
workbook (Google Drive link on his site; no stated terms, academic data posted for reuse, cite the
paper), **truncated at 2022-12** before use. Short interest is dropped: the workbook has only a
full-sample-detrended version (the readme says "needs recomputation every period"), which is
look-ahead, and no raw series. The workbook's `tchi` is also full-sample, so it is recomputed.

| # | Signal | Bearish when | Available from (lag) |
|---|---|---|---|
| 1 | `tchi` (recomputed): 6 MA rules MA_s ≥ MA_l, s∈{1,2,3}, l∈{9,12} months + MOM(9), MOM(12) on the month-end S&P 500 level (`price` column, Neely-Rapach-Tu-Zhou 2014) | fewer than 4 of 8 rules say "buy" | same month-end |
| 2 | `i/k` (quarterly, Cochrane 1991) | above the median of all values released so far | last session of the 3rd month after quarter end |
| 3 | `gpce` (annual Q4 consumption growth, Møller-Rangvid 2015) | above the median so far (high Q4 growth → low returns) | last session of March, year+1 |
| 4 | `accrul` (annual aggregate accruals, Hirshleifer-Hou-Teoh 2009; positive predictor) | below the median so far | last session of June, year+1 |
| 5 | VRP = VIX² − 252/22 · Σ₂₂(100·ln r_SPY)² at month-end (Bollerslev-Tauchen-Zhou 2009; positive predictor) | below the median of month-end values so far (≥ 36) | same month-end |

Medians use only values already released at the decision date (≥ 10 annual, 20 quarterly, 36
monthly values; otherwise the signal is missing and not counted). Macro values are final vintage
(no ALFRED vintages for these): revision bias is a stated limitation.

### Rule (frozen)
At each month-end session, bearish count c = number of available signals that are bearish.
Multiplier m = 0.5 if c ≥ 3 else 1, held until the next month-end. B1 (`SpyVolTarget`, σ* 16%,
20-day vol, band 0.10, unchanged) raw exposure is multiplied by m **before** B1's band; the rest
goes to cash (BIL on DEV, DTB3 `CASH` on PRE_DEV).

| Parameter | Value | Source |
|---|---|---|
| threshold | 3 of 5 (majority) | task spec ("≥ k of K bearish") |
| scale when bearish | 0.5 | task spec ("halve") |

### Plateau, pass bars, windows
- Plateau: threshold 2 and 4; scale 0.375 and 0.625 (4 runs per window).
- Windows: PRE_DEV 1993-03-01 → 2015-12-31 (same as B1's logged gate rows, longhist SPY + CASH +
  VIX) and DEV 2016–2022 (Alpaca SPY + BIL, FRED VIX). B1 itself is re-run unlogged on the same
  panels as the comparison (identical spec to logged rows).
- **Pass (exploration):** Sharpe(modified) > Sharpe(B1) **and** max drawdown no worse than B1's,
  in **both** windows, for the base rule; at least 3 of 4 plateau neighbors also have Sharpe ≥ B1's
  in both windows.
- Trials: (base + 4 plateau) × 2 windows = 10 rows (DEV `exploration`, PRE_DEV
  `robustness_predev`).

---

### Amendment 2026-10-31 (data cleaning only, **before any X-MA backtest was run**)
The pre-registered hand check of parsed deals (2 random samples of 22 + the 90 largest) found
errors in the deal *list*; these fixes change no strategy parameter and no rule above:
1. Still-listed tickers had no Alpaca bar symbol in `delisted.py`'s table (it attaches bars only to
   dead names), which silently dropped targets of **broken** deals: active rows now use their ticker.
2. A price must sit in a deal-consideration context ("right to receive", "net to the seller",
   "tender offer", "merger consideration", …): proxy "Background" proposals were being read
   (Monotype $23 vs $19.85, Arena $98 vs $100).
3. Acquirers passing the spread check (Pfizer for Array, Oracle for Cerner): a filer is rejected
   when the document defines another company as "the Company"; a deal can only *start* at a filing
   where the stock moved ≥ 5% toward the deal price over the prior 60 sessions; in SC TO-T filings
   only the subject company (listed first) is a candidate. All three use data ≤ the filing date.
4. Mixed consideration naming the acquirer's stock ("one share of BMS common stock") is rejected.
5. Share counts: latest *period* first (a late 10-K/A reported 9.9 billion ASV shares).
6. Five residual hand-found errors are excluded by name (`merger_deals.HAND_EXCLUDE`, reasons there).
Measured parse accuracy on the second random sample after fixes: 22/22 correct prices.

## Trial accounting
Expected registry rows: A 10 (or 0 if its data gate fails), B 9, C 10 → ≤ 29. Every run is
logged; nothing is re-run with a changed spec.
