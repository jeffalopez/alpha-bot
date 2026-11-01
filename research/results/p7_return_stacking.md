# P7 return stacking (STK-T / STK-G / STK-B / STK-MIX + LEV-0): ❌ every member FAILS

**Date:** 2026-11-01 · **Pre-registration:** [`research/prereg/p7_return_stacking.md`](../prereg/p7_return_stacking.md)
(committed `f7c63f4` before any run; sha256 locked in `research/prereg_runs.csv`) · **Code:**
`src/alpha_bot/strategies/stacking.py`, `scripts/p7_return_stacking.py` (run once with `--log`, code `dbf4081`) ·
**Generated tables:** [`p7_return_stacking_tables.md`](p7_return_stacking_tables.md), raw
[`p7_return_stacking.json`](p7_return_stacking.json) · **Windows:** PRE_DEV 1993-01-29 → 2015-12-31 (gate),
DEV 2016–2022 and deep history 1970–1992 (report only). **The holdout (2023+) was never loaded.** · **Trials:**
40 registry rows (34 daily with saved returns + 6 monthly deep-history), registry N 426 → 466 · **Grade: B**
(a clear, pre-registered negative; one family, measured costs, robust to cost level and plateau).

Source for the idea: lead R1/R4/R5 of [`evidence_map_2026-11.md`](evidence_map_2026-11.md) (§3); no web search was
needed (the map and `research/topics/leverage-costs-taxes.md` are fresh).

## Plain English for Jeff

- **The idea:** keep 100% of the money working in the S&P 500, and use a 2× S&P fund (SSO) so that half the money
  is free to also hold something that tends to do well when stocks crash (a trend-following mix, gold, or
  Treasury bonds). No borrowing in the account.
- **Result:** it doesn't beat plain SPY by enough to matter. Over 1993–2015 the best version (the mix of all
  three) made 9.5% a year vs SPY's 8.9%, but the bar was +1 point, and the difference is not statistically
  distinguishable from luck (family test p = 0.30). In 1970–1992 every version did *worse* than the market.
- **Why:** the 2× fund costs about 1.4% a year in fees and financing, plus about 0.5% a year from its daily
  reset, on the half of the money it uses. That eats most of what the extra asset earns. The versions do beat
  plain "1.25× / 1.5× SPY" leverage at equal risk (by 0.7–1.4 points a year), so the extra assets help, just
  not enough. **No paper slot; nothing changes in the bot.**

## Verdicts (PRE_DEV, 10 bps; PASS needs every bar)

| Bar | STK-T | STK-G | STK-B | STK-MIX |
|---|---|---|---|---|
| B1 CAGR ≥ SPY + 1.0 pp (SPY 8.94%) | ❌ 9.33% | ❌ 9.08% | ❌ 9.19% | ❌ 9.46% |
| B2 max DD no deeper than SPY (−55.2%) | ✅ −55.1% | ✅ −53.9% | ✅ −54.1% | ✅ −54.3% |
| B3 Sharpe(T-bill) > SPY (0.407) | ✅ 0.429 | ❌ 0.405 | ✅ 0.438 | ✅ 0.442 |
| B4 Sharpe(T-bill) > best LEV-0 (0.386) | ✅ | ✅ | ✅ | ✅ |
| B5 PSR(excess vs SPY) ≥ 0.80 | ❌ 0.65 | ❌ 0.57 | ❌ 0.49 | ❌ 0.66 |
| B6 speed limit @10 bps (excess basis) | ❌ 0.055 > 0.034 | ✅ | ❌ 0.011 > 0.001 | ❌ 0.035 > 0.030 |
| B7 Sharpe(T-bill) > SPY @20 bps | ✅ | ❌ | ✅ | ✅ |
| B8 family SPA (vol_matched_rf, 12 series) p ≤ 0.10 | ❌ 0.300 | ❌ | ❌ | ❌ |
| B9 vol-window plateau (MIX only) | | | | ✅ 0.440 / 0.444 |
| **Verdict** | **FAIL** | **FAIL** | **FAIL** | **FAIL** |

- Plain `excess` SPA over the same 12 series: p = 0.172, and its best series is **LEV-0 1.5×** (raw return is
  mostly leverage). DSR ≈ 0 for every run (reported, not a bar; prereg §7).
- The speed-limit failures are not about turnover (0.5–2.2×/yr): the pre-cost *excess* Sharpe vs SPY is so small
  (0.005–0.14) that even 10 bps is more than a third of it.
- **Robust to the cost assumptions:** at 5 bps no member reaches B1 either (best 9.54%); the k = 0.26 SSO crash-cost
  stress removes another 0.1–0.2 pp/yr; the 37.5% overlay is lower on every member. The FAIL doesn't depend on a
  close call.

## The control: LEV-0 (constant 1.25× / 1.5× SPY via SSO)

| PRE_DEV, 10 bps | CAGR | Sharpe(T-bill) | Vol | Max DD |
|---|---|---|---|---|
| SPY | 8.94% | 0.407 | 18.9% | −55.2% |
| LEV-0 1.25× | 9.34% | 0.386 | 23.4% | −65.3% |
| LEV-0 1.5× | 9.58% | 0.373 | 27.9% | −75.3% |

Leverage through SSO *lowers* the Sharpe ratio (financing + daily-reset drag), as the evidence map's live SSO number
predicted (vol-matched −0.81 pp/yr). Levered (at T-bills) to each stack's volatility, LEV-0 1.5× would have
returned 7.9–8.4%: **the stacks beat it at equal risk by +1.14 (T), +0.70 (G), +1.25 (B), +1.38 (MIX) pp/yr**.
So the overlays carry real diversification value, but the wrapper cost leaves only ≈ +0.2–0.5 pp/yr over SPY.

## Where the money went (1993–2001, the unseen span)

With no overlay (STK-G before GLD existed is exactly 50% SSO + 50% cash), the stack made 11.5% vs SPY 13.3%: a
**−1.7 pp/yr** cost of the wrapper alone. Decomposition (data check on the same series): the measured-cost SSO
drags 2.16%/yr vs the cost-free 2× model (fee 0.89% + TED 0.3–0.6% + 0.10 × T-bill ≈ 0.5% + crash term), i.e.
≈ 1.1 pp/yr at 0.5 units; the daily-reset path effect of holding 0.5 × a 2× fund rebalanced monthly costs another
≈ 0.5 pp/yr *frictionless* (13.15% → 12.67%). Any overlay has to clear ≈ 1.5 pp/yr before it adds anything; at 0.5
units that needs an overlay excess return over T-bills of ≈ 3%/yr.

## Sub-periods and DEV (report only, 10 bps)

| Member | 1993–2001 (unseen) CAGR vs SPY 13.25% | 2004-12 → 2015 vs SPY 7.25% | DEV 2016–22 vs SPY 11.59% | DEV Sharpe(T-bill) vs 0.613 |
|---|---|---|---|---|
| STK-T | 13.30% | 7.59% | 11.65% | 0.619 |
| STK-G | 11.53% (no gold yet: cash) | **9.30%** | **13.99%** | 0.702 |
| STK-B | 12.39% | 7.91% | 10.16% (2022) | 0.568 |
| STK-MIX | 12.86% | 8.15% | 11.49% | 0.622 |
| LEV-0 1.25× / 1.5× | 14.19% / 14.98% | 7.57% / 7.71% | 13.26% / 14.71% | 0.598 / 0.587 |

STK-G looks good only in the gold bull years 2004–2011 and 2019–2022, which were *already seen* through the evidence
map's GLD replica; it is not evidence. In the unseen span every overlay is at or below SPY.

## Deep history 1970–1992 (monthly proxies, 10 bps, report only)

| | Market (French) | STK-T | STK-G | STK-B | STK-MIX | LEV-0 1.25× | LEV-0 1.5× |
|---|---|---|---|---|---|---|---|
| CAGR | 11.32% | 11.08% | 8.56% | 10.62% | 10.34% | 11.05% | 10.59% |
| Sharpe(T-bill) | 0.274 | 0.253 | 0.129 | 0.229 | 0.217 | 0.246 | 0.227 |
| Max DD | −46.4% | −48.4% | −47.3% | −50.5% | −48.9% | −56.5% | −64.9% |

- In the high-rate 1970s–80s, financing a 2× fund at T-bill + TED (assumed 1.5% before 1986) is expensive, and
  every stack loses to the market. **Pre-stated gold flag triggered:** STK-G −3.37 pp/yr vs the market over
  1975–1992 (gold's 1980–2001 bear; 1980–82 drawdown −46.7% vs the market's −16.6%).
- Caveats (disclosed in the prereg): gold uses monthly *average* prices and is ownable only from 1975 (cash
  before); bonds = DGS10 par-bond proxy; the trend sleeve is the monthly approximation on equity/bonds/gold only.

## Per-crash table (cumulative return, S&P peak → trough)

| Episode | SPY | STK-T | STK-G | STK-B | STK-MIX | LEV-0 1.25× | LEV-0 1.5× |
|---|---|---|---|---|---|---|---|
| 1973-74 (monthly) | −46.4% | −48.4% | −47.3% | −50.5% | −48.9% | −56.5% | −64.9% |
| 1980-82 (monthly) | −16.6% | −22.2% | −46.7% | −22.1% | −25.8% | −26.4% | −35.2% |
| 1987 crash (monthly) | −29.8% | −32.4% | −29.7% | −29.0% | −30.5% | −36.8% | −43.5% |
| 1990 Gulf (monthly) | −15.5% | −17.9% | −14.0% | −16.5% | −16.8% | −19.7% | −23.7% |
| 1998 LTCM | −18.2% | −18.0% | −18.5% | −16.3% | −17.2% | −22.9% | −27.4% |
| 2000-02 dot-com | −47.5% | −47.5% | −50.4% | −43.8% | −45.8% | −58.1% | −66.7% |
| 2007-09 GFC | −55.2% | −54.9% | −52.8% | −54.1% | −54.2% | −65.3% | −73.3% |
| 2011 euro | −18.6% | −18.4% | −17.0% | −14.0% | −16.4% | −23.3% | −27.8% |
| 2015 China | −11.9% | −13.9% | −13.9% | −11.1% | −13.0% | −14.7% | −17.5% |
| 2018-Q4 (DEV) | −19.3% | −20.3% | −16.5% | −17.3% | −18.5% | −23.8% | −28.1% |
| 2020 COVID (DEV) | −33.7% | −32.9% | −34.2% | −30.3% | −32.2% | −40.6% | −47.2% |
| 2022 rates (DEV) | −24.5% | −25.8% | −28.5% | −31.7% | −27.8% | −30.5% | −36.2% |

A 50% overlay barely moves crash losses: the stack keeps the full equity loss and the overlay offsets at most a
few points (best: bonds in 2000–02 and 2011, +3.7 / +4.6 pp). A monthly trend overlay is too slow for the fast
crashes, and bonds and gold *added* to the 2022 and 1980–82 losses. LEV-0 is worse in every episode, as expected.

## Tax note (FIFO lot ledger, `backtest/tax.py`, PRE_DEV 10 bps fills)

| | STK-T | STK-G | STK-B | STK-MIX | LEV-0 1.25× / 1.5× | SPY |
|---|---|---|---|---|---|---|
| Short-term share of gross realized gains | 15.8% | 0.1% | 0.1% | 9.1% | 0.1% | none realized |
| Net realized gains per year, % of average equity | 5.9 | 7.1 | 5.8 | 6.2 | 3.6 / 3.7 | 0 |

Monthly rebalancing between SSO and the overlay realizes ≈ 6–7% of the portfolio a year as (mostly long-term,
under FIFO) capital gains, against none for buy-and-hold SPY. At 15–20% long-term rates that is roughly another
1 pp/yr of drag in a taxable account, before SSO's swap income (taxed as ordinary income; not modeled here). The
trend member is the only one with a material short-term share. **In a taxable account the stacks are worse still.**

## What this means

1. **Building the stack from SSO is not worth it.** The overlays are fine diversifiers (they beat plain leverage
   at equal risk by ≈ 1 pp/yr), but the 2× daily-reset wrapper costs ≈ 1.5 pp/yr at 0.5 units and the
   remaining edge over SPY (+0.1 to +0.5 pp/yr, IR ≤ 0.1) is noise. This confirms the evidence map's own warning
   that SSO-built stacks cost ≈ 0.9 pp/yr more than stacking ETFs.
2. **The cheaper route (buy GDE / RSST / NTSX / RSSB directly) remains untested** and can only be measured going
   forward: their histories start 2018–2023 and are already seen. The evidence map's FWD-0 (virtual forward
   benchmarks, zero trials) is the right next step for that, not a backtest.
3. **The LEV-0 rule stands:** plain leverage through SSO lowers Sharpe (0.37–0.39 vs SPY 0.41). Any future growth
   candidate (R7-1 included) still has to beat it at equal vol.
4. No paper slot, config or execution change follows. `config/paper_slots.yml` untouched.

## Limitations

- Gold has no daily price before GLD (2004-11): STK-G and the MIX's gold leg are cash before then (disclosed in the
  prereg). DBC (2006) and EFA (1996, via VGTSX) are missing early from the trend sleeve, as in R3-2.
- SSO before 2006-06 is synthetic (measured `worst` costs: c floored at the 0.89% ER, so the model's 2010–22 average
  drag is 1.43% vs the measured 1.30%: slightly conservative).
- 2002–2015 of PRE_DEV was already seen for the bond and gold overlays (replicas) and 2003+ for the trend sleeve;
  the unseen 1993–2001 span is reported separately and is no better.
