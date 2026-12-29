# Results: intraday (S3 pre-registered, R2I-1 … R2I-5 exploration)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** FAIL / C (R2I-2 near miss)
> **Related slots:** slot4, slot7 day-trade labs
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → Intraday (S3), Intraday round 2.

### Intraday (S3) — pre-registered trials, 2026-10-31

**Setup:** Alpaca SIP 1-minute bars (`adjustment=all`), regular session from the exchange
calendar (390 bars, or 210 on the 13 half-days), DEV window 2016-02-03 → 2022-12-30 (after
a 21-session warm-up), 1,741 sessions. `backtest/intraday.py`: a decision at clock time T
uses only bars that closed by T and **fills at the open of the bar starting at T**. MOC exits
fill at the 15:59 bar's close (12:59 on half-days). Costs: 2 bps per side, plus 1 bp extra on
MOC fills (so 5 bps per round trip), no leverage (|exposure| ≤ 1), flat every night,
fractional shares. SPY buy-and-hold over the same window: **12.5% CAGR, Sharpe 0.71,
max DD −33.8%**. The specs were fixed before any run (`strategies/intraday.py`,
`scripts/intraday_trials.py`), and nothing was tuned afterwards.

- **I1** `intraday_momentum_gao` (Gao-Han-Li-Zhou 2018): r1 = prior close → 10:00; at
  15:30 (12:30 on half-days) go sign(r1), exit MOC. **I1b** = long-only (r1 > 0 days).
- **I2** `intraday_momentum_gao_filtered`: as I1, but only when |r1| > the median |r1| of
  the prior 20 sessions. **I2b** = long-only.
- **I3** `noise_area_momentum` (Zarattini-Aziz-Barbon 2024): σ(m) = mean |close/open − 1|
  at minute m over the prior 14 sessions; UB/LB = max/min(open, prev close)·(1 ± σ). Checks
  every 30 min from 10:00: long if price > max(UB, VWAP), short if price < min(LB, VWAP);
  exit when price crosses back over VWAP at a check, else MOC. Exposure fixed at 1.0 (the
  paper uses up to 4×). **I3b** = long-only.

| Trial | CAGR | Sharpe | Vol | Max DD | % days | Avg trade net (gross) | Corr SPY | PSR | DSR | Sharpe @4 bps | Sharpe @6 bps |
|---|---|---|---|---|---|---|---|---|---|---|---|
| I1 Gao L/S | −13.5% | −2.60 | 5.5% | −63.3% | 99.7% | −5.7 bp (−0.7) | 0.02 | 0.00 | 0.00 | −4.41 | −6.23 |
| I1b Gao long-only | −8.5% | −2.50 | 3.5% | −46.1% | 54.8% | −6.4 bp (−1.4) | 0.25 | 0.00 | 0.00 | −3.99 | −5.40 |
| I2 Gao filtered L/S | −8.0% | −1.81 | 4.5% | −43.6% | 49.9% | −6.5 bp (−1.5) | 0.03 | 0.00 | 0.00 | −2.88 | −3.92 |
| I2b Gao filtered long-only | −4.5% | −1.59 | 2.9% | −28.2% | 29.4% | −6.2 bp (−1.2) | 0.18 | 0.00 | 0.00 | −2.56 | −3.46 |
| I3 Noise area L/S | −0.6% | −0.05 | 7.4% | −21.0% | 59.6% | −0.2 bp (+4.3) | −0.04 | 0.45 | 0.00 | −1.07 | −2.06 |
| **I3b Noise area long-only** (best) | **+0.8%** | **0.20** | 4.4% | −11.4% | 32.7% | +0.9 bp (+5.4) | 0.31 | 0.70 | 0.00 | −0.69 | −1.54 |
| I3b on **QQQ** (robustness) | +3.1% | 0.57 | 5.8% | −7.9% | 32.2% | +3.5 bp (+8.0) | 0.31 | 0.94 | 0.00 | — | — |

Cost-stress CAGRs (4 / 6 bps per side): I1 −21.8% / −29.3%, I1b −13.4% / −18.1%,
I2 −12.5% / −16.8%, I2b −7.3% / −10.0%, I3 −7.9% / −14.7%, I3b −3.1% / −6.8%.

Per-year returns (%, 2016 → 2022). SPY: +19.5, +21.7, −4.9, +31.1, +18.3, +28.7, −18.2.

| Trial | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|
| I1 | −13.1 | −14.2 | −13.0 | −12.0 | −5.5 | −19.0 | −16.2 |
| I1b | −5.7 | −9.0 | −11.2 | −6.5 | −1.2 | −15.1 | −9.4 |
| I2 | −7.2 | −6.7 | −10.1 | −4.9 | −2.9 | −11.4 | −11.6 |
| I2b | −3.5 | −4.5 | −7.7 | −2.6 | +0.1 | −9.5 | −3.4 |
| I3 | −11.6 | −10.5 | +12.8 | −7.1 | +1.3 | +3.9 | +9.8 |
| I3b | −2.6 | −4.7 | −0.2 | −2.6 | +0.3 | +7.1 | +8.9 |
| I3b QQQ | −2.4 | +0.2 | +0.3 | +3.7 | +4.5 | +2.9 | +13.2 |

**Trial count and DSR:** 19 registry rows from this campaign (6 DEV + 12 stress + 1
robustness), plus 3 earlier rows, give **N = 22**. *(The agent was told "9 rows on main"
and used N = 31. That was a briefing error: main had only the 3 smoke rows. The correction
doesn't change any verdict.)* The
variance of per-period Sharpe across the registry is 0.0163; it's inflated by the very
negative Gao rows, which makes the deflation harsh. DSR rounds to 0.00 for every row. The
verdict doesn't depend on that choice, though: no SPY trial even reaches **PSR ≥ 0.95**
against a zero Sharpe.

**Sanity checks (no Sharpe > 1.5 to investigate):**
- Gao's gross edge is ≈ 0. The correlation of r1 with the last-half-hour return is 0.05
  over DEV, and it's positive only in 2020 (+0.16) and negative in 2017, 2018, 2021 and
  2022. That's consistent with the documented post-2013 decay of the effect.
- The 15:59 close, our MOC proxy, differs from Alpaca's official daily close by 1.8 bp on
  average (absolute), with no bias (mean −0.01 bp).
- Look-ahead tests use perturbation, and mutation-testing them confirms they catch one-bar
  leaks in price, VWAP, and the bands.

**Honest takeaway:**
- **No intraday strategy passes.** None clears DSR > 0.95, none survives 4 bps per side,
  and none beats SPY risk-adjusted (best: I3b Sharpe 0.20 vs SPY's 0.71, with a 0.8% CAGR).
- Gao last-half-hour momentum loses money in every year: about 5 bps of round-trip cost
  against a gross edge of about 0.
- The noise-area breakout has a real but small gross edge: +4 to +5 bp per trade on SPY and
  +8 bp on QQQ. Our ≥ 5 bp round-trip cost eats it, and so does the lack of the paper's 4×
  leverage, which only multiplies the edge, not the cost ratio.
- The edge is concentrated in 2018 and 2020–2022, the high-volatility years.
- QQQ looks better (Sharpe 0.57, PSR 0.94), but it was a single robustness look chosen
  *after* SPY. It's still below SPY B&H risk-adjusted, and it doesn't qualify as a
  candidate. Testing it as one would be a new trial.
- **Decision: S3 stays research-only.** No paper deployment, and no reason to buy the
  $99/month SIP plan.
- Any future deployment would be **long-only** (the "b" variants) unless Jeff changes the
  no-shorts policy.
- Revisit only with a new pre-registered hypothesis, for example noise-area on a
  higher-volatility instrument, or with cheaper execution evidence.

**Limitations:**
- **IEX vs SIP:** the backtest uses consolidated SIP bars, but the free live feed is
  IEX-only (about 2.5% of volume). Signals such as VWAP, 10:00 prices, and bands would differ
  live unless we pay for SIP. That's moot while nothing passes.
- **MOC realism:** we fill at the 15:59 bar close plus 1 bp, not at the actual closing-auction
  price. A real MOC order must be in by about 15:50 (NYSE cutoff) and gets the auction price.
  The average gap is about 1.8 bp, so it's noise, not bias.
- **Fills:** entries and intraday exits take the next bar's open with fixed bps. There's no
  queue, market-impact, or latency model. That's fine for SPY/QQQ at $100k but optimistic
  for larger size.
- **Shorts:** there's no borrow cost or locate on short legs, which flatters I1, I2 and I3.
- **Exit rule:** I3's exit follows the pre-registration (VWAP cross). The paper's trailing
  stop is max(UB, VWAP), and that variant wasn't tested.
- **Trial budget:** about 6.9 years of daily observations. The deflation is harsh by design.
- **Cost floor:** CLAUDE.md §6 asks for ≥ 5 bps. Our base case is 2 bps per side plus 1 bp
  MOC, which is 5 bps per round trip, and the stress runs go to 12–13 bps per round trip.

### Intraday round 2 (R2I-1 … R2I-5) — exploration trials, 2026-10-31

**Pre-registration:** `research/prereg/round2_intraday.md`, committed (c31761b) before any
code or result. Exploration track: a pass would only allow a confirmation-track
pre-registration. Ideas came from the Phase A review
([Intraday round 2: auction fills and flow effects](intraday-literature.md#intraday-round-2-auction-fills-overnight-drift-and-flow-effects)).
**Theme:** round 1 failed on edge-vs-cost, so these trials trade only in the
**opening/closing auctions** (no spread) or about once a month.

**Setup:**
- **Window:** 2016-04-01 → 2022-12-30 (DEV), identical for every trial.
- **Auction prices:** the daily SIP bar (`adjustment=all`). Its `open` is the opening print:
  it matches the first minute bar's open within 0.16 bp on SPY and 0.26 bp on QQQ. Its
  `close` is the official closing-auction price, 1.8 bp (abs) from the 15:59 bar, unbiased.
- **Simulator:** `backtest/intraday.run_auction`. Exposure is set at each auction; a change
  of |Δw| costs |Δw| × cost.
- **Costs:** the base is 1 bp per side for auction fills (justified in the prereg), but
  **pass bars are judged at the §6 floor: 2.5 bp per side, a 5 bp round trip**. A second
  stress run uses 5 bp per side. R2I-5 enters with market orders at ≥ 2 bp.
- **Benchmark:** SPY buy-and-hold over the same window: **11.5% CAGR, Sharpe 0.68,
  max DD −33.8%**.

| Trial | Sym | Cost (per side) | CAGR | Sharpe | Vol | Max DD | Time in mkt | Trades | Avg trade net (gross) | Corr SPY | PSR | DSR | Yrs > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R2I-1 overnight hold | SPY | 1 auction | +3.2% | 0.32 | 12.3% | −33.0% | 50% | 1700 | +1.5 bp (+3.5) | 0.68 | 0.79 | 0.00 | 5 |
| | SPY | **2.5 (floor)** | −4.3% | −0.30 | | −36.2% | | | −1.5 bp | | 0.21 | 0.00 | 4 |
| | SPY | 5 | −15.7% | −1.32 | | −68.7% | | | −6.5 bp | | 0.00 | 0.00 | 0 |
| R2I-1 overnight hold | QQQ | 1 auction | +4.5% | 0.39 | 14.0% | −29.0% | 50% | 1700 | +2.2 bp (+4.2) | 0.65 | 0.84 | 0.00 | 5 |
| | QQQ | **2.5 (floor)** | −3.1% | −0.15 | | −34.0% | | | −0.8 bp | | 0.35 | 0.00 | 5 |
| | QQQ | 5 | −14.5% | −1.05 | | −65.4% | | | −5.8 bp | | 0.00 | 0.00 | 0 |
| R2I-2 overnight after late sell-off | SPY | 1 auction | +4.2% | 0.66 | 6.6% | −8.3% | 17% | 584 | +5.0 bp (+7.0) | 0.37 | 0.96 | 0.00 | 7 |
| | SPY | **2.5 (floor)** | +1.6% | 0.27 | | −11.5% | | | +2.0 bp | | 0.76 | 0.00 | 3 |
| | SPY | 5 | −2.8% | −0.39 | | −21.0% | | | −3.0 bp | | 0.16 | 0.00 | 1 |
| R2I-2 overnight after late sell-off | QQQ | 1 auction | +6.4% | 0.77 | 8.4% | −14.7% | 17% | 588 | +7.5 bp (+9.5) | 0.35 | 0.98 | 0.00 | 5 |
| | QQQ | **2.5 (floor)** | +3.6% | 0.46 | | −18.8% | | | +4.5 bp | | 0.89 | 0.00 | 5 |
| | QQQ | 5 | −0.8% | −0.05 | | −25.2% | | | −0.5 bp | | 0.45 | 0.00 | 2 |
| R2I-3 month-end rebalancing | SPY | 1 auction | +1.2% | 0.24 | 5.9% | −11.2% | 5% | 25 | +37.9 bp (+39.9) | 0.32 | 0.73 | 0.00 | 3 |
| | SPY | **2.5 (floor)** | +1.1% | 0.22 | | −11.5% | | | +34.9 bp | | 0.71 | 0.00 | 3 |
| | SPY | 5 | +0.9% | 0.19 | | −12.1% | | | +29.9 bp | | 0.69 | 0.00 | 3 |
| R2I-4 turn of month | SPY | 1 auction | +2.7% | 0.38 | 7.8% | −8.7% | 19% | 82 | +23.6 bp (+25.6) | 0.42 | 0.83 | 0.00 | 4 |
| | SPY | **2.5 (floor)** | +2.3% | 0.33 | | −8.8% | | | +20.6 bp | | 0.80 | 0.00 | 4 |
| | SPY | 5 | +1.7% | 0.25 | | −9.1% | | | +15.6 bp | | 0.74 | 0.00 | 4 |
| R2I-5 noise area L/O, CLS exit | SPY | 2 mkt + 1 CLS | +1.6% | 0.39 | 4.4% | −8.9% | 33% of days | 662 | +1.8 bp (+5.2) | 0.30 | 0.85 | 0.00 | 4 |
| | SPY | **2 + 3 (floor)** | +0.6% | 0.15 | | −12.2% | | | +0.7 bp | | 0.66 | 0.00 | 2 |
| | SPY | 4 + 4 | −2.8% | −0.62 | | −25.5% | | | −2.8 bp | | 0.06 | 0.00 | 2 |
| R2I-5 noise area L/O, CLS exit | QQQ | 2 mkt + 1 CLS | +4.3% | 0.76 | 5.8% | −5.1% | 32% of days | 639 | +4.6 bp (+8.1) | 0.31 | 0.98 | 0.00 | 6 |
| | QQQ | **2 + 3 (floor)** | +3.2% | 0.58 | | −6.9% | | | +3.5 bp | | 0.94 | 0.00 | 6 |
| | QQQ | 4 + 4 | −0.1% | 0.01 | | −15.1% | | | +0.1 bp | | 0.51 | 0.00 | 3 |

Per-year returns at base cost (%, 2016 from April). SPY over the same window: +10.5, +21.8,
−5.0, +31.1, +18.5, +28.6, −18.2.

| Trial | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 |
|---|---|---|---|---|---|---|---|
| R2I-1 SPY | −0.9 | +8.0 | +9.1 | +9.0 | +5.2 | +11.8 | −17.5 |
| R2I-1 QQQ | −0.3 | +13.9 | +10.0 | +9.3 | +18.6 | +10.6 | −24.6 |
| R2I-2 SPY | +4.9 | +4.3 | +1.0 | +0.2 | +18.2 | +0.5 | +0.5 |
| R2I-2 QQQ | +3.8 | +6.0 | −1.4 | −4.7 | +25.0 | +12.2 | +4.7 |
| R2I-3 SPY | +5.0 | +1.9 | +12.0 | −1.3 | −3.3 | −3.1 | −2.0 |
| R2I-4 SPY | −1.4 | +4.4 | −1.6 | +3.0 | +15.9 | +1.6 | −2.7 |
| R2I-5 SPY | −1.9 | −3.7 | +0.4 | −2.0 | +0.1 | +8.7 | +10.4 |
| R2I-5 QQQ | −2.5 | +1.8 | +2.1 | +4.6 | +6.0 | +4.0 | +13.7 |

**Trial count and DSR:** 24 registry rows this round (8 `exploration` + 16 `stress`). With the
35 rows already on main when this branch was cut, **N = 59**. The per-period Sharpe variance
across the registry is 0.0115. DSR rounds to 0.00 for every row. No result has Sharpe > 1.5.

**Sanity checks:**
- **R2I-1 matches a direct decomposition.** SPY close → open averages +3.5 bp a night
  (8.4%/yr compounded, 12.3% vol) vs +1.5 bp open → close (2.9%/yr). QQQ: +4.1 vs +2.5 bp.
- **R2I-5's gross edge agrees with round 1:** +5.2 bp vs I3b's +5.4 (SPY), +8.1 vs +8.0 (QQQ).
- **Tests:** offline look-ahead (perturbation) tests cover the sell-off signal (nothing after
  15:50, and today excluded from the threshold), month-end MTD signals (nothing after T−4),
  and the simulator's hand-computed returns and costs (`tests/test_intraday_round2.py`).

**Verdict: nothing graduates.** No trial clears all three pre-registered bars at the §6
floor (Sharpe ≥ SPY's 0.68, PSR ≥ 0.90, ≥ 4 positive years). What we learned:
- **The night effect is real but too thin to trade daily.** About +3.5 bp of gross edge per
  night pays 2–5 bp of costs. At the 5 bp floor it loses money, and it took the full 2022
  drawdown (−17.5%).
- **Conditioning on late-day selling doubles the overnight edge**, as Boyarchenko-Larsen-
  Whelan predict: +7.0 bp (SPY) and +9.5 bp (QQQ) gross per night vs +3.5 / +4.2
  unconditionally, at 17% time in market.
  - At the floor it falls short: Sharpe 0.27 (SPY) and 0.46 (QQQ, PSR 0.89).
  - About half the return is 2020.
- **The calendar-flow trials (R2I-3, R2I-4) have large per-trade edges (+20 to +40 bp)
  and almost no cost sensitivity**, because they trade 12–24 sides a year. But they're
  in the market only 5–19% of the time, so Sharpe stays at 0.2–0.4 and returns are lumpy:
  - R2I-3 is positive in only 3 of 7 years (just 25 trades);
  - R2I-4's edge is mostly 2020.
- **The cost re-test (R2I-5) confirms round 1's diagnosis.** On QQQ, pricing the MOC exit
  at the real auction gives 0.58 at the floor, PSR 0.94, and 6 of 7 positive years. That
  fails only the Sharpe-vs-SPY bar, but QQQ was already the round-1 robustness look, so
  it's not independent evidence. SPY is 0.15.
- **Near misses** (exploration notes, not candidates):
  - R2I-2 QQQ and R2I-5 QQQ beat SPY's Sharpe at the 1 bp base cost (0.77, 0.76).
  - Both need costs below the §6 floor to win, and both have DSR ≈ 0.
  - They'd be worth revisiting only with **measured** auction-fill costs from real fills.
    Alpaca paper doesn't simulate auctions (it fills OPG/CLS like market orders), so that
    evidence needs live fills.
  - ✎ 2026-11-18 (intraday/alt-data audit follow-up 4, decided): **R2I-2 QQQ is not re-proposed on measured auction
    costs alone.** ~~The overnight drift behind it is ≈ 0 since 2021 (BLW 2026), so cheaper fills can't rescue it~~; a
    re-proposal needs a new hypothesis with its own prereg. ✎ 2026-12-29: **decision stands, reason corrected.** BLW 2026
    report only the 2–3 a.m. ET hour, not close→open, and this trial's own 2021 and 2022 were positive (+12.2%, +4.7% at
    1 bp/side). What decides it is above: it needs costs below the §6 floor, and its DSR ≈ 0.
- **Deployable form:** long-only, as tested; no long/short variant was run.

**Limitations:**
- **Auction prices:** the daily SIP open/close, rounded to the cent after adjustment
  (≈ 0.6 bp on SPY, 1 bp on QQQ). Noise, not bias.
- **Order timing:** the R2I-2 signal uses prices to 15:50, which matches the CLS order cutoff
  per Alpaca's docs. In practice the order must be in before 15:50, so a live version would
  have to use 15:49 or earlier.
- **Paper fills:** Alpaca paper fills OPG/CLS as market orders, not at auction prices
  (forum reports), so a paper shadow test can't validate auction costs.
- **Trials share history:** R2I-1 and R2I-2 overlap (R2I-2's nights are a subset of
  R2I-1's), as do R2I-5 and round-1's I3b. The trial count treats them as independent, which
  is conservative for the DSR.
- **Short window:** 6¾ years of DEV dominated by 2020. Every conditional effect leans on that
  year.
- **Shared cache side effect (fixed):** the first `load_daily_auction_bars` call asked for
  2016-01-01, which missed the cache manifest's 2016-01-04 start. That re-downloaded SPY and
  QQQ daily bars for DEV only, replacing the shared `bulk_all` files that ran to 2026.
  - The loader now asks from 2016-01-04.
  - BulkBars re-downloads automatically when a later range is requested, so nothing is lost.
    No 2023+ data was evaluated.
  - IEF's file had already been rewritten DEV-only, earlier, by another process.
