# INTL-R results: do the three exam books work outside the US? (2026-11-22)

- **Prereg:** [intl_robustness_2026-11.md](../prereg/intl_robustness_2026-11.md) (commit 52ab76de, before any result).
  Runner `scripts/intl_robustness.py`, run **once** with `--log`; full output
  [intl_robustness_2026-11.json](intl_robustness_2026-11.json). Test: `tests/test_intl_robustness.py`.
- **Registry:** 36 rows, `kind="robustness_intl"`, tagged `[prereg-file:intl_robustness_2026-11]`; registry N
  after the run = 797 (`trial_stats()`). No stress, plateau or rerun rows.
- **Data:** 8 country ETFs (Yahoo total return, longhist) 2000-01-03 → 2022-12-30; 4 Ken French daily regional
  markets (Mkt−RF + RF, USD; RF checked equal to the US T-bill) 1993-01-29 → 2022-12-30. Nothing ≥ 2023 loaded.
  Data checks: no missing regional days; largest daily moves are real events (EWH −20% 1997-10-28, EWS 2008-10,
  EWP 2016-06-24 Brexit, Europe/Developed ex US 2020-03-12). EWK/EWO have 250+ zero-volume days (thin, early).
- **Mapping (fixed in the prereg):** local market in place of SPY in the B1 and R3-1 sleeves, and as growth's
  synthetic 2× leg; trend sleeve kept as the US-listed SPY/EFA/IEF/TLT/GLD/DBC; US T-bill cash; USD; 10 bps/side.
- **Grade: B.** Frozen specs, unseen markets, honest costs; but the 12 markets are correlated (2000–02 and 2008
  dominate), every core/growth run shares the same US-listed trend sleeve, and growth's local leg is a
  non-investable synthetic fund.

## Plain English (for Jeff)

1. **The core book (slot 8) works abroad.** In all 12 new markets it beat simply holding that market on
   risk-adjusted return, and its worst fall was about a quarter as deep (median −16% vs −64%). It made more
   money than holding the market in 9 of 12.
2. **The growth book (slot 5) also held up**: more money than holding the market in 12 of 12, better
   risk-adjusted return in 11 of 12, shallower worst fall in 12 of 12 (median −45% vs −64%). Its foreign version
   uses a made-up 2× fund, so this is an economic check, not something we could trade.
3. **B1 (slot 1) cushions crashes everywhere (12 of 12), but on its own it usually earns less than just holding
   the market** (better risk-adjusted return in only 4 of 12, more money in 2 of 12). That matches the US.
4. None of this changes the May exam. It only sets how fast real money would be scaled up after a pass:
   core and growth on the normal ladder; B1 at half speed (each step waits twice as long).

## Verdicts (pre-set: each bar needs ≥ 7 of 12 markets)

| Book | S: excess Sharpe > local B&H | D: shallower max DD | **Verdict** | More money than local B&H (report) | Goal: CAGR ≥ B&H and shallower DD (report) | Median excess-Sharpe gap | Median max DD (book / B&H) | Median CAGR gap |
|---|---|---|---|---|---|---|---|---|
| B1 `spy_voltarget` | 4/12 ✗ | 12/12 ✓ | **MIXED** | 2/12 | 2/12 | −0.03 | −47% / −64% | −0.9 pp |
| R4-1 `core_portfolio` | 12/12 ✓ | 12/12 ✓ | **HOLDS UP** | 9/12 | 9/12 | +0.19 | −16% / −64% | +0.7 pp |
| R7-1 `core_growth` | 11/12 ✓ | 12/12 ✓ | **HOLDS UP** | 12/12 | 12/12 | +0.10 | −45% / −64% | +2.2 pp |

**Pooled with the 7 markets already seen** (EWJ/EWG/EWU/EWC/EWA/EWL/EWQ, 2000–2022, same mapping; report only):
core Sharpe 19/19, DD 19/19; growth Sharpe 18/19, DD 19/19, CAGR 18/19; B1 Sharpe 7/19.

No "too good" flags (no excess Sharpe > 1.5, no CAGR > local + 8 pp).

## Table: book vs local buy-and-hold (excess-of-T-bill Sharpe · max drawdown · CAGR), 10 bps

| Market | Window | Local B&H | B1 | Core | Growth |
|---|---|---|---|---|---|
| Hong Kong EWH | 2000–2022 | 0.24 · −63.6% · 4.7% | 0.19 · −39.3% · 3.3% | 0.38 · −16.5% · 4.5% | 0.28 · −45.7% · 5.3% |
| Singapore EWS | 2000–2022 | 0.21 · −63.8% · 3.7% | 0.15 · −40.1% · 2.7% | 0.36 · −15.5% · 4.3% | 0.26 · −41.5% · 4.9% |
| Italy EWI | 2000–2022 | 0.13 · −70.4% · 1.3% | 0.00 · −53.5% · 0.2% | 0.22 · −18.4% · 3.1% | 0.15 · −42.5% · 2.5% |
| Spain EWP | 2000–2022 | 0.19 · −61.2% · 3.0% | 0.07 · −47.6% · 1.4% | 0.29 · −19.7% · 3.7% | 0.17 · −56.7% · 3.0% |
| Belgium EWK | 2000–2022 | 0.21 · −74.1% · 3.8% | 0.27 · −47.3% · 4.7% | 0.46 · −14.5% · 5.2% | 0.37 · −42.8% · 7.1% |
| Austria EWO | 2000–2022 | 0.28 · −75.7% · 5.7% | 0.40 · −44.4% · 7.0% | 0.60 · −19.7% · 6.7% | 0.53 · −44.8% · 10.8% |
| Netherlands EWN | 2000–2022 | 0.23 · −65.2% · 4.1% | 0.20 · −44.6% · 3.5% | 0.44 · −13.5% · 5.0% | 0.33 · −43.6% · 6.4% |
| Sweden EWD | 2000–2022 | 0.24 · −74.3% · 4.4% | 0.20 · −47.5% · 3.6% | 0.41 · −13.3% · 4.9% | 0.33 · −39.9% · 6.5% |
| Europe (French) | 1993–2022 | 0.37 · −62.1% · 7.8% | 0.39 · −46.1% · 7.1% | 0.61 · −15.6% · 7.0% | 0.53 · −44.7% · 11.0% |
| Japan (French) | 1993–2022 | 0.14 · −59.8% · 3.1% | 0.04 · −53.6% · 1.7% | 0.31 · −14.1% · 4.5% | 0.16 · −53.4% · 3.6% |
| Asia Pac ex Japan (French) | 1993–2022 | 0.42 · −62.5% · 8.3% | 0.40 · −50.5% · 7.1% | 0.68 · −18.0% · 7.3% | 0.55 · −45.0% · 11.3% |
| Developed ex US (French) | 1993–2022 | 0.33 · −59.2% · 6.5% | 0.35 · −47.8% · 6.1% | 0.59 · −16.5% · 6.6% | 0.48 · −46.2% · 9.8% |

**1993-01-29 → 1999-12-31 slice of the region runs** (the only pre-2000 foreign data these books have seen; report
only), Sharpe · max DD · CAGR, book / B&H:

| Region | B1 | Core | Growth | B&H |
|---|---|---|---|---|
| Europe | 1.13 · −19.0% · 19.4% | 1.24 · −8.8% · 14.5% | 1.16 · −19.7% · 27.4% | 1.08 · −25.1% · 19.8% |
| Japan | 0.09 · −45.6% · 4.9% | 0.44 · −10.8% · 8.2% | 0.21 · −48.4% · 7.1% | 0.27 · −55.4% · 8.5% |
| Asia Pac ex Japan | 0.45 · −50.5% · 10.7% | 0.93 · −18.0% · 12.0% | 0.84 · −45.0% · 20.4% | 0.53 · −50.4% · 13.3% |
| Developed ex US | 0.73 · −19.6% · 13.8% | 0.87 · −8.1% · 11.2% | 0.77 · −22.8% · 18.6% | 0.76 · −23.4% · 15.0% |

In the 1990s bull markets the core trailed on raw return in all four regions (it holds ≈ 40% non-equity risk), and B1
did not cut the 1997–98 Asian crash (−50.5% vs −50.4%): fast falls from calm markets beat a 20-day vol estimate,
as in the US (R8-BEAR). Japan 1993–99, a slow grind, is B1's worst case (Sharpe 0.09 vs 0.27).

**Turnover and thin-leg cost** (annual two-sided; extra cost at 25 bps instead of 10 = turnover × 15 bps):
B1 1.8–4.5× (≤ 0.7 pp/yr), core 3.2–4.6× (≤ 0.7 pp/yr), growth 6.2–11.2× (1.0–1.7 pp/yr). At 25 bps on every trade,
growth's median CAGR gap (+2.2 pp) would shrink to about +0.7 pp and the core's (+0.7 pp) to about zero; neither Sharpe count would
fall below the bar in EWK/EWO (core +0.25/+0.32 Sharpe margins, growth +0.16/+0.25).

## What it means

- **Core:** the crash-cushion claim (grade A, R8-BEAR) and the Sharpe edge both travel, now on 19 of 19 foreign
  markets and in the unseen 1993–99 decade. Caveat: abroad, part of the edge is simply owning the US-listed
  bond/gold/trend sleeve while a foreign equity market falls (that is the design, but it is not independent
  evidence of *timing* skill), and 2000–2022 favoured US assets over most foreign markets.
- **Growth:** holds up as an economic test, but its foreign leg is a synthetic 2× fund (fee and financing from the
  prereg, no tracking error). It remains capped at rung R2 ($25k) by EFO/TYD liquidity whatever this says.
- **B1:** a robust drawdown cushion, not a return engine, in every market. Abroad as in the US it gives up return in
  bull markets and does not stop fast crashes.
- **Scaling pace (prereg §8, applied):** core and growth: GO_LIVE Part D ladder unchanged. **B1: MIXED → minimum
  time at every rung from R2 upward doubled** (3 → 6 months, 6 → 12). The forward exam is unchanged.
