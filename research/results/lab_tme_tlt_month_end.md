# Results: LAB-TME `tlt_month_end` (exploration), run once 2026-11-01

Prereg: `research/prereg/lab_tme_tlt_month_end.md` (committed before the run, commit 4e285e6; code 3bfe2e7).
Runner: `PYTHONPATH=src python scripts/explore_tlt_month_end.py --log`, one run, exit 0. Raw output:
`research/results/lab_tme_tlt_month_end.json`. Registry: 9 rows appended (N 297 → 306), daily returns saved
(hashes bc64287ffc93 … 4f69aa9df8df). No 2023+ data loaded. No order submitted.

Rule: buy TLT in the closing auction 3 sessions before the month's last session (T−3), sell in the closing
auction of T. 12 trades a year, 14% of the time in the market, idle cash at 0% (lab) unless stated.

## Verdict: **PASS (exploration)**, all seven pre-registered bars. But see "Caveats". It is not deployable.

| # | Bar (DEV 2016-01-04 → 2022-12-30, 2.5 bp/side unless noted) | Result | |
|---|---|---|---|
| 1 | mean net/trade > 0, NW t ≥ 2.0 | **+33.2 bp**, t = 2.69 (84 trades, 62% positive) | ✅ |
| 2 | ≥ 4 of 7 years positive | 7 of 7 | ✅ |
| 3 | k = 2 and k = 4 mean net > 0 | k = 2 **+3.0 bp** (t 0.32); k = 4 +24.2 bp (t 1.64) | ✅ (k = 2 barely) |
| 4 | mean net > 0 at 5 bp/side | +28.2 bp (t 2.28); at 10 bp/side +18.2 bp (t 1.47) | ✅ |
| 5 | post-publication 2019–2022 mean net > 0 | +29.9 bp (48 trades, t 1.61) | ✅ |
| 6 | window per-session mean > outside-window | +12.8 vs −1.9 bp/session (diff t 2.60) | ✅ |
| 7 | PRE_DEV TLT 2002-08 → 2015-12: mean net > 0, t ≥ 2 | **+35.2 bp**, t = 3.51, 161 trades, 13 of 14 years positive | ✅ |

Report-only: PRE_DEV proxy VUSTX 1993-02 → 2002-07 (income-timing fix applied) +25.6 bp, t 2.77, 6 of 10 years
positive. DSR (N = 306) **0.012** (fails the confirmation bar, as expected for one low-vol sleeve).
Carver speed limit at 10 bp (absolute): cost 0.49 SR/yr vs limit 0.24 → **FAIL** (24 sides a year on a 4.9%-vol
sleeve; the edge doesn't survive 10 bp/side with significance). Sharpe < 1.5, so no "too good" flag.

## Versus SPY (same dates, total return; excess-of-T-bill Sharpe uses FRED DTB3)

| Window | Series | xT-bill Sharpe | CAGR | Max DD | β to SPY | corr |
|---|---|---|---|---|---|---|
| DEV 2016–22 | TME k = 3, lab (cash 0%) | 0.59 | 3.98% | −8.1% | −0.01 | −0.03 |
| | TME k = 3, T-bill when flat | **0.79** | 4.99% | −8.1% | −0.01 | −0.03 |
| | SPY B&H | 0.62 | 11.48% | −33.8% | 1 | 1 |
| | `o_tlt` reference (every night TLT, CLS→OPG) | −1.36 | −13.5% | −66.2% | −0.14 | −0.24 |
| PRE_DEV 2002-08 → 2015 | TME k = 3, TLT (cash 0%) | 0.57 | 4.19% | −12.6% | −0.04 | −0.14 |
| | SPY B&H | 0.45 | 8.54% | −55.2% | | |
| PRE_DEV 1993-02 → 2002-07 | TME k = 3, VUSTX (cash 0%) | −0.44 | 3.05% | −5.8% | 0.01 | 0.03 |
| | SPY B&H | 0.35 | 9.60% | −46.5% | | |

(VUSTX's negative xT-bill Sharpe is the 0% idle cash against 4–6% T-bills; rf-0 Sharpe 0.90.)

**Per year, DEV** (strategy, lab cash / SPY): 2016 +5.3% / +13.0% · 2017 +2.4% / +21.8% · 2018 +6.1% / −5.0% ·
2019 +7.3% / +31.1% · 2020 +2.0% / +18.5% · 2021 +3.2% / +28.6% · 2022 +1.7% / −18.2%.
Plateau per year: k = 2 positive in 3 of 7 (2018, 2019, 2021), k = 4 in 4 of 7.

**Per year, PRE_DEV TLT:** 2002 (Aug–Dec) +5.1 · 2003 +0.6 · 2004 −0.4 · 2005 +4.8 · 2006 +0.4 · 2007 +7.3 · 2008 +7.1 ·
2009 +0.1 · 2010 +12.0 · 2011 +5.9 · 2012 +5.4 · 2013 +1.0 · 2014 +5.9 · 2015 +1.8 (%).

## As a slot7 sleeve (day-lab capital constraint)

slot7 = $100k, sleeves at 30% each, whole shares, idle cash at 0%. A 30% TME sleeve adds **≈ +120 bp a year of
slot7 equity** (CAGR contribution +1.2%, vol 1.5%, max DD −2.5%; ≈ $100 per trade at $100k). The current
`o_tlt` sleeve (every night, same 30%, same 2.5 bp/side) would have **lost ≈ −417 bp a year** of slot7 equity
over DEV (−5.5 bp per night net, t −3.2): the TLT overnight return is ≈ 0 gross and costs eat 5 bp a night.
Constraint: today's engine only does one-night CLS→OPG lots and refuses entries while any lot is open. A
3-night TME lot would block the other sleeves for ~36 nights a year (14%) unless the new sleeve type tracks
lots per sleeve. A T−3 or T half-day also needs `trade_early_close`.

## Caveats (read before acting)

1. **Day-shape mismatch with the paper.** From the k = 2/3/4 means (gross): the last two sessions (T−1, T) give
   ≈ +8 bp, the session T−2 (close T−3 → close T−2) ≈ +30 bp, and the session T−3 ≈ −9 bp. The paper finds the
   *last* day largest (Table 5). In DEV the effect sits mostly on one day, which looks more like a
   Treasury-auction cycle (2/5/7-year auctions fall in the last week of the month; prices sag into auctions and
   recover after, Lou-Yan-Zhang 2013) than index extension at T. The paper says its effect survives auction
   controls, but our TLT result may be partly a different effect. The k = 2 neighbour (t 0.3) is weak, and the
   plateau "pass" is close to a spike.
2. **PRE_DEV is not independent.** It falls inside the paper's 1990–2018 sample, so it checks our implementation,
   not the hypothesis. The only out-of-sample-to-the-paper data is 2019–2022 (t 1.6).
3. **Costs.** At 10 bp/side, t falls to 1.5 and the speed limit fails. Live auction cost for TLT is unmeasured.
   slot7's `o_tlt` fill log (`fill_realism.csv`) should measure it now.
4. **Sample.** 84 DEV trades, σ ≈ 1.2% a trade. The 95% CI on the mean is ≈ +9 to +58 bp.
5. **Data fix.** Yahoo dates every VUSTX income distribution on the month's last session (120/120, 1993–2002).
   The standard `longhist` total-return series then books a month of income (≈ 0.5%) on day T. Uncorrected, that
   would have added a fake ≈ +40–60 bp to every proxy trade. Fixed in `longhist.accrued_income_close`. It does not
   affect monthly-rebalanced books (whole-month returns are unchanged), but **any within-month timing study on
   VUSTX/VFITX/VBMFX/VFISX proxies must use the fix.**
6. DSR 0.012: the result does not survive the whole-registry multiple-testing deflation. That is expected for a
   0.8-Sharpe sleeve over 7 years, and it's why the track is exploration.

## What this means

- Per the prereg (§9): graduate to a **confirmation prereg**, and build the multi-night CLS-exit sleeve type.
  Under the lab rule (≤ 1 sleeve change per lab per quarter, via a committed prereg), TME is the evidence-backed
  replacement for `o_tlt` next quarter. `o_tlt` has no literature and a strongly negative DEV backtest after costs.
- The confirmation prereg should pre-state the auction-cycle alternative (caveat 1). For example, it could compare
  returns on T−2 when that day follows a 2/5/7-year auction against T−2 when it doesn't, or require that the
  last-two-session return be > 0. Its evidence must be new data (paper incubation plus the 2019+ record), not
  another DEV pass.
