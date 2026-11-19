# LH: long-history re-tests of three near misses (C3, TM-B, GP), run once 2026-11-19 UTC

- **Prereg:** [`research/prereg/long-history-near-misses.md`](../prereg/long-history-near-misses.md) (commit `dac4020c`,
  before any primary-window return was computed; the selection reasoning is its §0). Family `lh_near_miss`.
- **Code:** `scripts/long_history_near_misses.py` (commit `1ae9d5ad`), tests `tests/test_long_history_near_misses.py`.
  One `--log` run on the Mac; full output [long-history-near-misses.json](long-history-near-misses.json).
- **Registry:** 21 trial rows + 2 B1 comparator rows (`rerun`); N 708 → **729** (`trial_stats()`). Holdout untouched
  (every series clipped at 2022-12-31; primary windows end 1989/1992).
- **Why:** G3 gate power ([gate_power_2026-11](gate_power_2026-11.md)): 7-year DEV tests see a +1 pp/yr edge ≈ 27% of
  the time, so near misses were re-judged on unseen long history instead of more DEV trials.

## Plain-English verdict (for Jeff)

We took the three ideas that "almost worked" and had decades of old market data we had never looked at, and tested
them once on that old data with rules fixed in advance.

- **Growth-trend timing (C3): fails.** On 1961–1992 it lost to simply holding the market (10.4% vs 10.7% a year),
  though with a much smaller worst drop (−27% vs −46%). It's a crash-protection tool, not a way to make more money.
- **Profitable-companies tilt (GP): fails narrowly.** It made more money (12.6% vs 10.7% a year, 1963–1989), but the
  statistics can't rule out luck (p 0.11 vs the 0.033 needed) and its worst drop was deeper than the market's.
- **Momentum winners with a volatility brake (TM-B): passes every pre-set bar** on 1927–1989: 14.8% vs 9.8% a year,
  worst drop −74% vs −84%, robust to the settings and to double costs. **But it is not money-ready:** the edge is
  the most famous anomaly in finance and was strongest in the very years its discoverers studied (1965–89); at the
  trading costs of its own era it *lost* to the market; it has faded since 2008; and on 2016–2022 the same rule
  trailed the market by 4.5 pp a year. We can't buy this portfolio directly (it's "all US stocks' top 10% by past
  return"), and our large-cap version failed on 2016–22. Next step is a new, separate test of an investable version,
  not a trading change.

## Results vs the market (buy-and-hold, same months; 10 bps unless stated; monthly)

Benchmark = Ken French market (Mkt-RF + RF), the SPY stand-in before 1993, no fee or cost charged to it.

| Member, window | CAGR | Market | Excess/yr (t) | Sharpe xT-bill (mkt) | Max DD (mkt) | Turnover | PSR(excess) | SPA_c (set) |
|---|---|---|---|---|---|---|---|---|
| **C3** growth-trend, 1961-01 → 1992-12 | 10.43% | 10.66% | −0.53 pp (−0.40) | 0.317 (0.304) | **−26.9%** (−46.4%) | 1.9 | 0.34 | 1.00 |
| C3 @ 20 bps | 10.22% | 10.65% | −0.72 pp | 0.302 (0.304) | −27.1% | | 0.29 | |
| B1 comparator (rerun), same | 10.44% | 10.66% | −0.33 pp (−0.81) | 0.300 | −41.0% | 1.0 | 0.21 | |
| **TM-B** vol-scaled winners, 1927-07 → 1989-12 | **14.77%** | 9.84% | **+4.64 pp (2.91)** | **0.591** (0.379) | **−74.4%** (−83.7%) | 6.9 | **0.996** | **0.000** |
| TM-B @ 20 bps | 13.93% | 9.84% | +3.89 pp (2.44) | 0.556 (0.379) | −75.0% | | 0.988 | |
| TM-B at period costs (100 bps to 1969, 75 after) | 8.04% | 9.84% | **−1.47 pp (−0.93)** | 0.298 | −78.7% | | 0.17 | |
| TM-B 2016-01 → 2022-12 (French, report; DEV seen) | 6.71% | 11.33% | −4.48 pp (−1.06) | 0.425 (0.655) | −22.9% (−24.8%) | 6.3 | 0.14 | |
| **GP** top quintile VW, 1963-07 → 1989-12 | **12.59%** | 10.68% | +1.89 pp (1.50) | 0.369 (0.273) | −51.4% (−46.5%) | 2.0 | 0.93 | 0.111 |
| GP @ 20 bps | 12.36% | 10.68% | +1.69 pp | 0.357 (0.273) | −51.6% | | 0.91 | |
| GP at period costs | 11.01% | 10.68% | +0.46 pp (0.37) | 0.284 | −52.5% | | 0.64 | |
| GP 2016-01 → 2022-12 (OSAP, report; DEV seen) | 11.37% | 11.33% | +0.17 pp (0.08) | 0.632 (0.655) | −31.0% (−24.8%) | 2.0 | 0.53 | |

Neighbours (all trials, all in each member's SPA set): C3 ue 9 / 15, sma 8 / 12: excess −0.34 / −0.59 / −1.73 /
−0.77 pp, PSR 0.40 / 0.33 / 0.10 / 0.28. TM-B target vol 0.15 / 0.25, vol window 95 / 158: +3.38 / +5.21 / +4.41 /
+4.72 pp, PSR 0.97 / 0.999 / 0.99 / 0.995, max DD −65% / −79% / −76% / −72%. GP decile 10 VW / liquidity-screened
quintile: +1.55 / +1.63 pp, PSR 0.85 / 0.90, max DD −56% / −51%.

Seen numbers (quoted, not re-run): C3 PRE_DEV 1993–2015 11.1% vs 8.9%, DD −16% vs −55%; DEV 7.3% vs 11.6% (FAIL).
TM-B 1990–2015 +5.4 pp (t 2.55; reproduced exactly by this script's code, a check that it implements the frozen
spec), DEV top-500 version FAIL. GP 1990–2015 +2.5% (t 2.10, gross).

## Bars (prereg §7)

| Bar | C3 | TM-B | GP |
|---|---|---|---|
| SPA_c ≤ 0.0333 (Bonferroni over 3 members) | 1.000 ❌ | 0.000 ✅ | 0.111 ❌ |
| CAGR > market | ❌ | ✅ | ✅ |
| \|max DD\| ≤ market's | ✅ | ✅ | ❌ (−51.4 vs −46.5%) |
| Speed limit 10 bps, excess basis | ❌ (pre-cost excess < 0) | ✅ cost 0.055 ≤ 0.106 | ✅ 0.031 ≤ 0.080 |
| Sharpe xT-bill > market at 20 bps | ❌ 0.302 vs 0.304 | ✅ | ✅ |
| PSR(excess) ≥ 0.80; neighbours ≥ 0.70 | ❌ / ❌ | ✅ / ✅ | ✅ / ✅ |
| Excess > 0 in ≥ 2 of 3 thirds | ✅ (+0.3, +0.8, −2.7) | ✅ (+2.1, +7.0, +4.9) | ✅ (+5.8, −3.7, +3.5) |
| **Verdict** | **FAIL** | **PASS** | **FAIL** |

Report only: joint SPA over all 13 family members on common months 1963-07 → 1989-12: p 0.002 (best TM-B target
vol 0.25). Vol-matched SPA: C3 0.18, TM-B 0.001, GP 0.26. DSR (N = 729, registry variance × 21): ≈ 0 for all three
(the registry's variance is dominated by intraday rows; G9 debt).

## Too good to be true? (checked before writing this)

TM-B's pass (t 2.9 over 62 years) was treated as a probable bug first. Checks (verification only, nothing logged):

- **Code = frozen spec:** the same functions with the original cost model reproduce TM-1's seen 1990–2015 result to
  the digit (+5.41 pp, t 2.55). Exposure is set from volatility up to month-end d and applied from session d+1 (unit
  test `test_tmb_exposure_and_costs`). Mean exposure 0.91 (0.72 in 1929-09 → 1932-06); beta vs market 0.83.
- **Data:** French daily market compounded to months matches the monthly file within 0.4 pp in the worst month;
  `Hi PRIOR` is formed on t−12 … t−2 returns by French (no look-ahead), CRSP includes delisted stocks.
- **It's the known momentum premium, not a discovery:** the unscaled winner decile beat the market by +6.0 pp/yr
  (gross) here; by decade +0.7 (1927–39) / +3.0 / +4.6 / **+11.9 (1960s)** / +7.8 / +0.9 (1980s) pp. Inside
  Jegadeesh-Titman's own sample (1965–89) +6.9 pp (t 3.2); **before it (1927–64) only +3.2 pp (t 1.41)**, so the part
  of this history that is out-of-sample for the original paper is not significant on its own. Worst years: 1933
  −31 pp (the classic momentum crash), 1939 −20. Excess > 0 in 44 of 63 years.

No bug found; the pass stands as recorded. What it does and doesn't show is below.

## What this means (decisions, Claude)

1. **C3 growth-trend: closed as a return claim** (FAIL; grade C). Its value is drawdown (−27% vs −46% in 1961–92,
   −16% vs −55% in 1993–2015), which B1/core already deliver. No re-test.
2. **GP profitability long leg: FAIL, underpowered.** +1.9 pp/yr over 26.5 years with t 1.5 is exactly the zone where
   G3 says power is ≈ 30–50%; but it also failed Jeff's drawdown bar, so even a real edge doesn't fit the goal as a
   standalone book. Grade B− (positive in 1990–2015 and 1963–89, never significant post-publication, DEV flat).
3. **TM-B vol-scaled momentum winners: PASS on unseen 1927–89 data, grade B (as pre-registered: at most B).** Caveats
   that keep it far from money: (a) the significant part sits inside the publication sample; (b) at period costs it
   lost (−1.5 pp), so it was not harvestable at the time; (c) decay: 2008–15 +1.2 pp, 2016–22 French analogue
   −4.5 pp; (d) the tested portfolio (VW top decile of all CRSP stocks) isn't something we hold; our top-500 version
   failed on DEV with IC ≈ 0; (e) a −74% drawdown "beats" the market's −84% only in the narrow sense of Jeff's bar.
   It goes to the ISSUES.md backlog as a **candidate for an investable-implementation test** (new prereg: a VW
   momentum decile of the top 1000, or MTUM-like, checked first for tracking to `Hi PRIOR` on DEV, then the normal
   paper path). No slot, config or live change here.
4. **Method lesson:** the long-history route works as G3 predicted: with 60+ years the test separated a large old
   edge (TM-B) from noise (C3) and an underpowered one (GP). But a long-history pass on a published anomaly is
   evidence that the anomaly existed, not that it survives today's competition; the decay check (post-2008, DEV)
   must sit next to it in every future verdict.
