# Pre-registration: X-MA-H `merger_arb_hold`, cash merger arbitrage held to close (EXPLORATION track)

Registered 2026-11-18, **before any backtest of this rule was run**. Hand-run (the research runner has no
deal-data source): `scripts/merger_arb_hold.py run --log`, strategy code `strategies/merger_hold.py`, break
dates `data/merger_breaks.py`. Every logged row names this file (`research.use_prereg("merger_arb_hold")`).

**Results seen so far for this idea (DEV is not fresh).** X-MA (`merger_arb_cash`,
[prereg](explore_cef_merger_macro.md) part B, 9 registry rows, 2026-11-01) ran on the *same* deal list over the
same DEV window: base +0.41%/yr over BIL, PSR 0.73 (FAIL), turnover 16.3×/yr, crash windows +1.5% / −1.7%.
Its write-up named this variant as the next hypothesis because turnover ate the spread. So DEV has been looked
at for this deal list; a pass here is exploration evidence only and earns a separate confirmation step
(paper shadow or a later look), never deployment. Nothing about the deal list, the entry band or the window is
changed from X-MA. No 2023+ data is used (every loader stops at 2022-12-31).

Data probe done before registering (no returns computed): the item-1.02 break rule below flags 15 of 353
deals. Read against public deal outcomes: 8 are real breaks (LSCC, MGI, XCRA, FOR, RCII, SPWH, MX, ROG), 7 are
false alarms (RPTP, VVC, NAVG, RESI, MJCO a few days before closing; PNM a pending deal; SAVE the competing
Frontier agreement). False alarms only make us leave early, paying one spread and giving up the rest of it
(conservative). Missed breaks (e.g. AKRX, where Akorn disputed the termination and filed no 1.02) are held to
the 365-day time stop and take the full price fall. The rule was written before this check and is not changed.

## 1. Hypothesis
Holding each liquid all-cash US takeover target that enters X-MA's band **once, from entry to deal close,
break or the 365-day time stop**, without weekly re-weighting, at 10% of equity per deal with the rest in BIL,
earns more than BIL after realistic costs (excess ≈ +1–3%/yr, Mitchell-Pulvino 2001; MNA ETF ≈ T-bill + 2–3%)
at turnover well below X-MA's 16×/yr, with small drawdowns outside crashes, over DEV 2016–2022.

## 2. Causal mechanism: who pays us, and why
- Same as X-MA: arbitrageurs are paid for bearing deal-break risk (a short put on the market, Mitchell-Pulvino)
  and for buying from target holders (index funds, long-only managers) who sell after the announcement.
- Holding to close collects the whole spread once instead of paying a round trip each time the annualized
  spread wobbles across the band. Hold-to-close is how merger-arb funds actually trade.
- The edge disappears if spreads are too tight for our costs, or if break losses (≈ −30% to −50% of the
  position) are under-weighted by the band.

## 3. Sleeve choice: T-bills, not SPY (and how it serves the goal)
The sleeve sits **next to T-bills** (deals + BIL), the primary test is against **BIL**. Reason: merger arb is a
β ≈ 0 return of T-bill + a few percent (X-MA's β to SPY 0.03). Its expected return is *below* SPY's (equity
premium ≈ 5%/yr), so any SPY + arb mix is expected to make *less* money than SPY, not more. It serves Jeff's
goal ("more money than SPY, falls no deeper") only as a replacement for the T-bill leg of books that already
hold cash part of the time (B1's vol-target cash, the drawdown-control books): same low drawdown, more yield
on the cash. One **goal-composite variant** with SPY as the remainder (deals + SPY) is logged too, so the
"more money than SPY" question is answered directly, with the expectation stated now: CAGR below SPY.

## 4. Exact spec (frozen)
- **Deals:** X-MA's cached list (`~/alpha-bot/data/cache/explore/merger/deals.pkl`, 353 deals, built
  2026-10-31 by `scripts/explore_cef_merger_macro.py merger-data`; sha256 recorded in the results). Deal
  prices, bumps, the [−2%, +50%] target check, the $500M floor, the run-up rule and `HAND_EXCLUDE` are X-MA's.
  Bars: Alpaca adjusted (returns, incl. dividends) and raw (spreads), same panels as X-MA (`merger_inputs`).
- **Entry (X-MA's band, weekly):** at the last session of each week t, deal d is a candidate when
  T-bill(t−1) + premium ≤ (deal/close − 1) × 365 / max(announce + horizon − t, 30 days) ≤ cap, deal/close − 1 > 0,
  the deal is inside its window, d was never entered before, no break filing for d is dated ≤ t, and its bars
  continue after t. Candidates enter in announcement order while fewer than 10 deals are held (slots =
  1 / max_weight). Fill at the open of t+1: shares worth 10% of that open's equity, funded from BIL.
- **Hold:** shares fixed (no re-weighting, no band exit). Exits, whichever comes first:
  1. *Bars end* (deal closed / delisted, last bar L inside DEV): if raw close(L) is within 3% below the
     current deal price, the position is **cashed out at the deal price** (× adjusted/raw factor of L) at the
     next session, no trading cost; if raw close(L) > deal price, at the last close with cost; otherwise at the
     last close × (1 − haircut) with cost, haircut from `backtest/delisting.py` with the EDGAR end reason
     (`edgar_end_reason`, `EDGAR_HAIRCUTS`: 55% for an 8-K 1.03 bankruptcy, 30% for the price < $5 / Q-ticker /
     known-bankruptcy rules, 0 for a merger).
  2. *Break:* the target's first 8-K / 8-K/A after the announcement listing item **1.02** with no completion
     evidence (8-K 2.01 / 3.01 / 5.01, Form 25 / 15) in the 10 days up to it (`merger_breaks.break_date`).
     Decision at the close of the first session after the filing date, sold at the next open.
  3. *Time stop:* X-MA's window end (announce + 365 days) while the target still trades: sold at the next open.
- **Remainder:** BIL (adjusted). Only the net BIL trade of each session is made.
- **Costs per side:** deals `backtest/costs.range_cost_bps` with k = 0.10, **floor 10 bps**, 21-session median
  range, estimated at the decision close (the target's spread proxy; 2× the 5 bps large-cap floor because a
  pinned target can be thin); BIL 5 bps. SPY benchmark 5 bps.
- **Free parameters (X-MA's, unchanged):**

| Parameter | Value | Source |
|---|---|---|
| premium over T-bill | 2% | X-MA (task spec 2026-10-31) |
| spread cap | 15% | X-MA |
| expected horizon | 120 days | X-MA (≈ median cash-deal duration, Mitchell-Pulvino) |

  Fixed, not free: max_weight 10% (X-MA's cap), cash-out tolerance 3%, break lookback 10 days, time stop
  365 days (X-MA's window), cost k / floor / window.
- Window: DEV 2016-01-04 → 2022-12-30 (X-MA's start). Longer point-in-time history: **none in the repo**: the
  deal list starts with 2015-06 filings and Alpaca bars start 2016; longhist has index/ETF series only, no deal
  targets. DEV is the only window.

## 5. Plateau (±25%)
premium 1.5% / 2.5%, cap 11.25% / 18.75%, horizon 90 / 150 days (6 runs, others at default).

## 6. Primary metric
PSR of daily returns in excess of **BIL** (the asset it replaces), DEV. Secondary, every run: CAGR, Sharpe
(rf = 0 and vs T-bills), max drawdown, turnover (gross, cash-outs included), average deals held and deal
weight, exits by type, per-year vs BIL and SPY, β to SPY, crash windows; SPY buy-and-hold over the same dates.

## 7. Pass bars (decided now)
**A. Cash-substitute verdict** (the claim this sleeve makes), all must hold:
1. base PSR(excess vs BIL) ≥ 0.80;
2. every plateau neighbor PSR(excess vs BIL) ≥ 0.70;
3. Carver speed limit, `speed_limit_from_returns(basis="excess", bench=BIL)` at max(10 bps, realized average
   cost per unit traded), with **gross turnover including cash-outs** (conservative: a cash-out costs nothing);
4. base max drawdown ≥ −10%, and total return ≥ −5% in 2018-10-01 → 2018-12-31 and 2020-02-19 → 2020-03-31;
5. base at 2× costs (stress) still beats BIL (CAGR above BIL's).

**B. Standalone vs SPY (CLAUDE.md §6 gates), reported for every run, expected to FAIL by construction:**
Hansen SPA vs SPY (`spa_test(excess_matrix(...))`, B = 2,000, seed 0, excess mode) over the whole merger-arb
family: X-MA's 7 logged 5-bps exploration rows + this prereg's 8 exploration rows; p(SPA_c) ≤ 0.10. For the
goal composite (deals + SPY): CAGR > SPY, max DD no deeper than SPY's, speed limit (excess vs SPY) passes.
A pass of B would contradict the mechanism (β ≈ 0 asset beating SPY on 2016–2022) and is treated as a
**probable bug** (first suspect: look-ahead in deal outcomes) until an audit explains it.

**Power, stated now.** Against BIL the tracking error is ≈ 2%/yr (X-MA 1.8%). A true +1%/yr edge is IR ≈ 0.5,
which a PSR ≥ 0.80 bar on 7 years catches ≈ 70% of the time (z = IR·√7 ≈ 1.3 vs 0.84 needed); +2%/yr (IR ≈ 1)
almost always. Against SPY the true edge is negative, so B has no power to show a win and its failure says
nothing new; per the 2026-11-18 gate-power rule a FAIL on B is reported as "not a return claim vs SPY".

**Advance rule:** A passes → a backlog item "advance X-MA-H to paper as the T-bill leg of an existing book"
for a separate, reviewed step (forward shadow, data feed for live deal terms, its own prereg). A fails →
merger arb is closed as a cash substitute on our data.

## 8. Data windows
DEV only (see §4). PRE_DEV / INTL / holdout: not run. Holdout untouched.

## 9. Track
Exploration (DEV already seen through X-MA). Not deployable.

## 10. Trial accounting
Registry rows: 7 `exploration` (base + 6 plateau) + 1 `exploration` (goal composite, SPY remainder) + 2
`stress` (base at 2× and 4× costs) = **10 rows**. No other run is logged; an identical-spec re-run is `rerun`.
