# Pre-registration: intraday round 2 (EXPLORATION track) — R2I-1 … R2I-5

Registered 2026-10-31, **before any code for these trials existed and before any result was
seen**. The only DEV data looked at beforehand was the price-source plumbing check below.
Exploration track (ISSUES.md → Decisions): a "pass" here never deploys anything. It only lets
an idea graduate to a separate confirmation-track pre-registration, which would also need
pre-2016 data, the holdout, and paper incubation.

## Why these trials (Phase A summary; details in RESEARCH.md)

Round 1 showed that **edge-vs-cost** is the binding constraint: Zarattini noise-area long-only
grossed +5.4 bp/trade on SPY (+8 bp QQQ), and a 5 bp round trip ate it. So round 2 favours
(a) fills in the **opening/closing auctions** (Alpaca `time_in_force` = `opg` / `cls`), which
pay no spread, and (b) **≤ 1 round trip a day** or much less.

Ideas rejected in Phase A (no trial spent):
- **Cross-sectional end-of-day reversal** (Baltussen-Da-Soebhag 2025): 3.4–3.8 bp/day L-S
  gross in large caps, needs two legs re-traded daily. Below any realistic cost. ❌
- **Pre-FOMC drift**: disappeared after 2015 (Kurov-Wolfe-Gilbert 2021). ❌
- **Opening-gap fade**: only blog base rates; small-gap "fill rates" are arithmetic. ❌
- **LETF/gamma end-of-day flows → last-30-min SPY**: this is the market-level momentum that
  round 1 (Gao) already found ≈ 0 gross post-2016; the gamma data (OptionMetrics) is paid. ❌
- **ORB on QQQ/TQQQ**: the published tests assume no spread and 4× leverage; an independent
  replication nets ≈ 0. ❌

## Common setup (all trials)

- **Data:** Alpaca SIP, `adjustment=all` (splits and dividends). Auction prices = the daily
  bar's `open` and `close` (`~/alpha-bot/data/cache/bulk_all/`), clipped to ≤ 2022-12-31 on
  load. Minute bars (`data/minute.py`) only where a trial needs an intraday signal.
- **Plumbing check done before registration (price sources only, no returns looked at):**
  the daily `open` matches the first 1-minute bar's open within 0.16 bp on average (SPY;
  0.26 bp QQQ), so it is the opening print. The daily `close` is the official closing-auction
  price; it differs from the 15:59 bar close by 1.8 bp (abs) with no bias.
- **Window:** first session ≥ 2016-04-01 → 2022-12-30 (DEV). Identical for every trial, so
  the 60-session warm-up of R2I-2 is covered. Benchmark: SPY buy-and-hold on daily official
  closes over the same window.
- **Execution model:** the exposure is set at each auction. A position held overnight earns
  close(d) → open(d+1); a position held in the day earns open(d) → close(d). Changing exposure
  by |Δw| at an auction costs |Δw| × cost per side, as a fraction of equity. Weight ∈ [0, 1]
  (long-only: these are the deployable versions; no long/short variant is run). Flat at the
  window's last close.
- **Costs.**
  - **Auction fills, base 1 bp per side.** Justification: an auction order crosses no spread
    (it gets the single auction price). What remains is the SEC fee on sells (≈ 0.28 bp in
    FY2025), FINRA TAF (negligible), the cent rounding of adjusted daily bars (≈ 0.6 bp on
    SPY), and an allowance for auction price impact at $100k, which is essentially zero for
    SPY/QQQ, whose closing auctions trade billions.
  - **The §6 floor still decides.** CLAUDE.md §6 requires ≥ 5 bps per round trip, so every
    trial is stress-tested at **2.5 bp per side (5 bp round trip, the floor)** and at
    **5 bp per side**. **Pass bars are judged at the floor, never at the 1 bp base.**
  - Market orders (R2I-5 entries): ≥ 2 bp per side, as in round 1.
- **Logging:** every run, base and stress, is a row in `research/trials.csv`
  (base: `kind="exploration"`; stress: `kind="stress"`). DSR uses N = all registry rows
  (the 35 on main when this worktree branched, plus this round's).
- **Fixed:** no parameter in this file may change after the first run. No variants are added.

## Trials

### R2I-1 `overnight_hold` — "night trading" (Cliff-Cooper-Gulen 2008; Lou-Polk-Skouras 2019; Knuteson)
- **Hypothesis:** most of the US equity premium is earned close → open. Holding only overnight
  keeps most of the return at much lower volatility.
- **Rule:** every session, buy in the closing auction (CLS), sell in the next opening auction
  (OPG). Exposure 1.0 overnight, 0 in the day.
- **Instruments:** SPY (primary), QQQ (second row).

### R2I-2 `overnight_after_selloff` — conditional overnight drift (Boyarchenko-Larsen-Whelan 2023, RFS)
- **Hypothesis:** dealers absorb end-of-day selling and are paid overnight. The drift is
  concentrated after late-day sell-offs and absent after rallies.
- **Signal (known before the 15:50 MOC/CLS cutoff):** r_late = price at 15:50 ÷ price at 15:00
  − 1 (on half-days 12:50 ÷ 12:00), i.e. `price_before(n − 10) / price_before(n − 60) − 1`
  from 1-minute bars.
- **Threshold:** the 1/3 quantile of r_late over the **previous** 252 sessions
  (min 60 sessions), today excluded.
- **Rule:** if r_late ≤ threshold, buy in today's closing auction and sell in tomorrow's
  opening auction. Otherwise stay flat.
- **Instruments:** SPY (primary), QQQ (second row).

### R2I-3 `month_end_rebalance` — predictable pension/target-date rebalancing (Harvey-Mazzoleni-Melone 2025)
- **Hypothesis:** calendar rebalancers trade back to fixed stock/bond weights in the last days
  of the month. When stocks have lagged bonds month-to-date, they must buy stocks.
- **Signal:** at the close of session T−4, where T is the month's last session:
  MTD = close(T−4) ÷ close(last session of the previous month) − 1, for SPY and IEF (7–10y
  Treasuries, close to the 10-year T-note futures in the paper). Signal on if
  MTD(SPY) − MTD(IEF) < 0.
- **Rule:** if on, buy SPY in the opening auction of T−3, hold through the closing auction of
  T (about 3½ sessions). Otherwise flat that month. Months with < 5 sessions, or without a
  prior month-end in the data, are skipped.
- **Instrument:** SPY only (the flow is into the broad index).

### R2I-4 `turn_of_month` — turn-of-the-month flows (Ariel 1987; Lakonishok-Smidt; Potomac 1980–2024 rule)
- **Hypothesis:** month-start cash flows (salaries, contributions, rebalancing) lift prices
  from the last session of a month through the third session of the next.
- **Rule:** buy SPY in the closing auction of T−1 (the second-to-last session), sell in the
  closing auction of the 3rd session of the next month. Every month, unconditionally.
- **Instrument:** SPY only.

### R2I-5 `noise_area_momentum` long-only — **cost-only re-test** of round 1's best (I3b)
- **Question:** is round 1's failure a cost-model artifact? The signal is unchanged
  (Zarattini-Aziz-Barbon: 14-session noise bands, VWAP, checks every 30 min from 10:00,
  long-only, exposure 1.0).
- **Changed execution only:** positions still open at the last check exit in the **closing
  auction** at the official close (daily bar), costing `moc_cost_bps` instead of the 15:59
  bar close + (2 + 1) bp. Entries and VWAP-cross exits stay market orders at 2 bp per side.
- **Costs:** base = 2 bp entry + 1 bp CLS exit (3 bp round trip). Stress = 2 bp + 3 bp (5 bp,
  the floor, the same total as round 1 but at the official close) and 4 bp + 4 bp.
- **Defensibility caveat (stated in advance):** limit/midpoint entries are **not** modelled.
  With 1-minute bars there is no defensible passive-fill model: a resting limit fills when
  the price moves against it (adverse selection), and bars can't show queue position.
- **Instruments:** SPY and QQQ (both are counted as trials).

## Pass bars (exploration → "graduate to a confirmation pre-registration")

All judged **at the §6 floor cost** (2.5 bp per side for auction legs; 2 + 3 bp for R2I-5):
1. Sharpe ≥ SPY buy-and-hold's Sharpe over the same window;
2. PSR (vs Sharpe 0) ≥ 0.90;
3. net return > 0 in at least 4 of the 7 DEV years (2016 is partial).

Reported but not a bar here (it's the confirmation-track bar): DSR with N = full registry.
Results with Sharpe > 1.5 are treated as a probable bug and investigated before reporting.

## Rows this registration will add

R2I-1 ×2, R2I-2 ×2, R2I-3, R2I-4, R2I-5 ×2 = **8 base rows**, plus 2 stress rows each =
**16 stress rows**: **24 rows**, giving N = 35 + 24 = 59.
