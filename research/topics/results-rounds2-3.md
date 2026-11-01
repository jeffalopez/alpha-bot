# Results: rounds 2-3 (R2-1 STMOM, R2-2 VIX target, R3-1/R3-2 ETF sleeves)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** STMOM C; R3-1 C; R3-2 B− (as the core)
> **Related slots:** slot2 STMOM; virtual R2-2, R3-2
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → Round 2 confirmation, Round 3.

### Round 2 confirmation: R2-1 STMOM and R2-2 VIX target (2026-10-31): ❌ both FAIL

*✎ 2026-11-01 P9 data-fix rerun of R2-1 (identical spec, `dq1` panels, v1 and v2): Sharpe 0.520 → 0.518 / 0.521 →
0.519, PSR(excess) 0.40 → 0.40. Every bar still fails. Grade unchanged (C) → [data_fixes_2026-11](../results/data_fixes_2026-11.md).*

Both trials were pre-registered before any result (`research/prereg/round2_stmom.md` and
`round2_vixtarget.md`), implemented in `strategies/round2.py`, run **once** with
`scripts/run_round2.py`, and logged: 5 new registry rows, for **N = 45** rows in total. DSR uses
N = 45 and the variance of per-period Sharpe across all rows (0.0148). Nothing was tuned, and
the holdout wasn't touched. No Sharpe was above 1.5.

**R2-1 `stmom_top500_long`** (Medhat-Schmeling 2022). The rules:
- Universe: point-in-time top 500 excluding SIC 6000–6999.
- Signals: formation-month return r over sessions 1…n−3, and turnover TO = Σ volume over the
  same window ÷ split-adjusted shares.
- Portfolio: long the names above the median on both r and TO, value-weighted with a 5% cap,
  rebalanced monthly. The 30% delisting haircut applies as in A1–C1.
- On average it held 87 names (53–110), with turnover of 14.9×/yr (about 62% of the book
  traded per month, each way).

| Run | Window | CAGR | Sharpe | Vol | Max DD | Beta | Alpha | Turnover/yr | Costs ($100k) | SPY (CAGR / Sharpe / DD) | PSR | PSR excess vs SPY | DSR (N=45) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DEV @ 5 bps | 2016-03-31 → 2022-12 | 9.7% | 0.52 | 22.8% | −34.2% | 1.08 | −2.0% | 14.9 | 8,113 | 11.6% / 0.68 / −33.8% | 0.91 | **0.41** | **0.00** |
| stress @ 10 bps | same | 8.9% | 0.49 | 22.8% | −34.7% | 1.08 | −2.7% | 14.9 | 15,774 | 11.6% / 0.68 | 0.89 | 0.34 | 0.00 |
| stress @ 20 bps | same | 7.2% | **0.42** | 22.8% | −35.6% | 1.08 | −4.2% | 14.9 | 29,824 | 11.6% / **0.68** | 0.86 | 0.22 | 0.00 |
| *2019–2022 (from the DEV run; after the paper's sample)* | 2019-01 → 2022-12 | 11.8% | 0.55 | | −34.2% | | | | | 13.1% / 0.67 / −33.8% | | 0.50 | |
| *2016–2018 (from the DEV run)* | 2016-03 → 2018-12 | 6.8% | 0.50 | | −24.1% | | | | | 9.6% / 0.80 / −19.3% | | 0.30 | |

Per year, strategy vs SPY (%): 2016 (partial) +13.8 / +11.1 · 2017 +18.6 / +21.7 · 2018 −11.3 /
−5.0 · 2019 +21.0 / +31.1 · 2020 +52.3 / +18.5 · 2021 +12.5 / +28.6 · 2022 −24.9 / −18.2.

**Pre-registered bar** (all three must hold):

| Test | Result | Verdict |
|---|---|---|
| PSR(excess) ≥ 0.80 | 0.41 | ❌ |
| DSR > 0.95 | 0.00 | ❌ |
| Sharpe > SPY's at 20 bps | 0.42 vs 0.68 | ❌ |

**R2-1 FAILS.** It beat SPY in only 2 of 7 years. 2020 accounts for nearly all of its
relative return: TSLA, NVDA, AMZN, NFLX and MELI were high-turnover winners. We checked for a
bug: the largest daily moves fall on market-wide days in March 2020, and the top contributors
are real names. It's a high-beta (1.08), high-volatility, momentum-growth tilt. Costs of
~0.75%/yr at 5 bps also hurt. That is consistent with the paper's sample ending in 2018.

**R2-2 `spy_vixtarget`** (Božović 2024). The rules:
- Volatility estimate: σ̂ = κ · mean₂₁(VIX)/100, with **κ = 0.7464**. κ is frozen in code: the
  median over 1990-01-02 → 2015-12-01 of 21-day forward realized vol ÷ VIX, using S&P 500 total
  returns (VFINX before 1993-01-29) and FRED VIXCLS, over 6,529 dates. The mean ratio was 0.793
  and the quartiles 0.616 / 0.902.
- Weight: w = min(1, 0.16/σ̂), traded only when |Δw| > 0.10.
- Cash: the rest goes to BIL on DEV, or to the `CASH` T-bill index on PRE_DEV.
- VIX comes from FRED VIXCLS via `longhist` (VIX), with the same holdout refusal.
- B1 comparison: B1's existing registry rows were **reused**. An unlogged reproduction
  matched them exactly (DEV Sharpe 0.7952, PRE_DEV 0.6279 / 0.6190 at 5 / 10 bps). The R2-2
  PRE_DEV run used B1's window (start 1993-03-01) so the comparison is like-for-like.

| Run | Window | CAGR | Sharpe | Vol | Max DD | Beta | Turnover/yr | SPY (CAGR / Sharpe / DD) | PSR excess | DSR (N=45) | B1 same window (CAGR / Sharpe / DD / turnover) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DEV @ 5 bps | 2016-02-02 → 2022-12 | 9.3% | **0.66** | 15.3% | −27.7% | 0.80 | **0.89** | 12.4% / 0.72 / −33.8% | 0.03 | 0.00 | 10.2% / **0.80** / −19.9% / **2.70** |
| PRE_DEV @ 5 bps (`robustness_predev`) | 1993-03-01 → 2015-12 | 8.2% | **0.60** | 15.2% | −44.6% | 0.78 | **0.61** | 8.9% / 0.55 / −55.2% | 0.14 | 0.00 | 8.0% / **0.63** / −44.9% / **2.49** |

Per year on DEV, R2-2 vs B1 vs SPY (%): 2016 +17.0 / +16.5 / +18.6 · 2017 +20.2 / +21.7 / +21.7 ·
2018 −4.5 / −6.5 / −5.0 · 2019 +29.2 / +25.7 / +31.1 · **2020 +4.0 / +10.1 / +18.5** · 2021 +26.8 /
+26.3 / +28.6 · **2022 −19.3 / −15.7 / −18.2**. On PRE_DEV, 2008 was −31.3% vs SPY's −36.8%.

**Pre-registered bar:**

| Test | Result | Verdict |
|---|---|---|
| Sharpe ≥ B1's on DEV | 0.66 vs 0.80 | ❌ |
| Sharpe ≥ B1's on PRE_DEV | 0.60 vs 0.63 | ❌ |
| Turnover ≤ B1's | 0.89 vs 2.70 (DEV); 0.61 vs 2.49 (PRE_DEV) | ✅ |

**R2-2 FAILS**, so the conditional R2-3 (term-structure halving) is **not** registered.

It does trade about 3–4× less than B1, and it beats SPY's Sharpe on PRE_DEV (0.60 vs 0.55). It
loses to B1 because a 21-day mean of VIX reacts slower than 20-day realized volatility to a
crash that starts from calm (Feb–Mar 2020): VIX averaged over the prior month was still low
when SPY fell. With κ < 1, it is also fully invested more often. Its 2022 drawdown was worse
than B1's. This doesn't contradict Božović's 1990–2023 result, which is a monthly
mean-variance comparison, not a banded daily implementation against our specific B1.

**Bugs and data fixes made before any R2-1 result** (inputs only; the engine is unchanged):
1. **Multi-class filers had no share count.** Firms such as META, MA, CMCSA, UPS, F and LEN tag
   their cover-page counts by class, and companyfacts drops dimensional facts, so the
   fundamentals panel had no `shares_out` for them. R2-1 now builds its own per-filing count
   (`round2.share_events`): the largest fresh value (dated ≤ 120 days before the filing) among
   dei EntityCommonStockSharesOutstanding, us-gaap CommonStockSharesOutstanding and us-gaap
   WeightedAverageNumberOfSharesOutstandingBasic. Coverage of non-financial universe members
   rose from 87% to **91%**. Still missing: V, and most 20-F foreign filers such as TSM, AZN
   and BP.
2. **Split timing.** GOOGL's July 2022 10-Q reported the post-20:1 count dated before the
   ex-date, which put its market cap at $30T. The same bug class appeared in A1–A3's issuance
   signal. The builder now tries both the period-end and the filing-date split basis and keeps
   the one closer to the last accepted count; 1,080 of 70,707 counts used the filing basis.
3. **XBRL unit errors** (EIX, YUM, FOXA, CNX… 10³–10⁶×). A count more than 10× away from the
   last accepted one is dropped until a second filing confirms the new level (129
   name-months). A market cap outside $0.1B–$5T is dropped (847 name-months, mostly small
   names with bad or pre-IPO counts).

**Limitations:**
- Share classes (GOOG/GOOGL, FOX/FOXA) each get the company-wide count. That double-weights
  the company (each class is still capped at 5%) and understates each class's TO.
- Weighted-average counts lag by up to a quarter.
- SIC codes are today's, not point-in-time.
- Turnover uses Alpaca SIP volume, including off-exchange prints. The paper used CRSP volume,
  and Nasdaq double-counting before 2004 doesn't apply here.
- About 9% of eligible names have no usable count and are excluded each month.
- VIXCLS is the 4:15 pm VIX close. It's known before the next open, so a decision at the
  4:00 close is a small timing liberty, and fills are at the next open anyway.
- The PRE_DEV SPY uses Yahoo total return; the cash leg is DTB3 T-bills.
> **Benchmark note (2026-10-31):** SPY benchmark figures in rows and sections below that
> predate 2026-10-31 use Alpaca's adjusted SPY, which misses two DEV dividends: they are
> understated by ~15 bp/yr (see Long price history → cross-validation). New runs patch it.

### Round 3 (ETF sleeves): pre-registered R3-1 and R3-2, run once 2026-10-31

Pre-registrations: `research/prereg/round3_spy_carver.md` and `round3_etf_trend_sleeve.md`
(committed 37dd948 before any run). Code: `strategies/round3.py`; runner
`scripts/round3_trials.py` (one run, `--log`). Data: longhist (Yahoo + FRED DTB3, `extend=True`)
for **both** PRE_DEV and DEV, cash = `CASH` T-bills. Weights are computed causally on all
history ≤ the window end (proxy history serves as warm-up), and evaluation starts at the
window's first session. B1 is re-run on identical data, windows, and costs as the comparator.
Sharpe uses rf = 0. **30 registry rows** were added (trials + stress + B1 comparators), bringing
the registry to 94.

**R3-1 `spy_carver`:** w = min(1, 16%/σ̂₂₀ × max(F, 0)/10), where F = FDM × (0.5·10 +
0.5·mean of EWMAC 16/64, 32/128, 64/256), with Carver's published scalars (3.75/2.65/1.87),
caps of ±20, and a 0.10 band. **FDM = 1.13**, estimated once on VFINX 1981–1992 (uncentered
forecast correlations: constant vs EWMAC 0.50/0.61/0.73, EWMACs with each other 0.72–0.92).
The mean |forecast| came out at 8.5/9.4/10.6 before 1993 and 8.5/9.5/11.2 in PRE_DEV, so the
published scalars are about right for SPY.

| Window, bps | CAGR | Sharpe | Vol | Max DD | Turnover/yr | 2000–02 | 2008 | 2020 | 2022 | COVID crash (2/19–3/23) |
|---|---|---|---|---|---|---|---|---|---|---|
| PRE_DEV 1993-01-29 → 2015, 5 | 8.3% | **0.77** | 11.2% | **−20.0%** | 3.4 | −17.3% | −10.6% | | | |
| B1, same window, 5 | 8.0% | 0.63 | 13.8% | −44.9% | 2.5 | −38.2% | −22.2% | | | |
| PRE_DEV, 10 | 8.2% | 0.76 | | −20.6% | | | | | | |
| B1, 10 | 7.8% | 0.62 | | −45.3% | | | | | | |
| PRE_DEV, 20 | 7.8% | 0.73 | | −21.8% | | | | | | |
| B1, 20 | 7.6% | 0.60 | | −46.0% | | | | | | |
| DEV 2016-01-04 → 2022, 5 | 8.0% | 0.755 | 11.1% | −16.6% | 3.9 | | | +5.5% | −15.6% | −15.7% |
| B1, DEV, 5 | 9.6% | 0.755 | 13.3% | −19.5% | 2.7 | | | +9.5% | −15.5% | −19.1% |
| DEV, 10 / 20 | 7.8% / 7.4% | 0.74 / 0.70 | | −16.8% / −17.2% | | | | | | |
| B1, DEV, 10 / 20 | 9.5% / 9.2% | 0.745 / 0.725 | | | | | | | | |

SPY B&H: PRE_DEV Sharpe 0.55, max DD −55%; DEV Sharpe 0.67, max DD −34%. Daily correlation
with B1 is 0.90 (PRE_DEV) and 0.94 (DEV); with SPY, 0.76 and 0.80.
**Speed limit:** cost in Sharpe units at 10 bps is 0.031, against a limit of ⅓ × 0.75 × 0.79
= 0.197 ✅.
**Verdict: ✅ PASS.** PRE_DEV Sharpe 0.77 ≥ 0.63 and max DD −20% vs −45%, at both 5 and 10 bps.
The speed limit is met. DEV is non-inferior (0.755 vs 0.755, bar ≥ 0.655).

**R3-2 `b1_trend_blend`** (B1 + `etf_trend_sleeve` at 70/30 *risk*; B1's capital share
averaged 0.49, range 0.39–0.58). The primary window starts **2007-02-28**, the first month-end
on which DBC has 12 months of history.

| Window, bps | Blend CAGR / Sharpe / DD | Sleeve CAGR / Sharpe / DD | B1 CAGR / Sharpe / DD | Blend / sleeve / B1 2008 | 2020 | 2022 | COVID crash |
|---|---|---|---|---|---|---|---|
| PRE_DEV 2007-02-28 → 2015, 5 | 6.2% / **0.79** / −13.6% | 4.9% / 0.82 / −9.2% | 7.6% / 0.59 / −35.1% | **−4.9%** / +13.8% / −22.2% | | | |
| PRE_DEV primary, 10 | 6.1% / 0.77 / −13.7% | 4.6% / 0.78 / −9.2% | 7.4% / 0.58 / −35.3% | −5.1% / +13.7% / −22.4% | | | |
| PRE_DEV primary, 20 | 5.7% / 0.72 / −14.0% | 4.1% / 0.70 / −9.3% | 7.1% / 0.56 / −35.9% | | | | |
| PRE_DEV 2003-01-31 → 2015 (secondary), 5 | 7.5% / 0.96 / −13.6% | 5.6% / 0.96 / −9.2% | 9.3% / 0.74 / −35.1% | | | | |
| DEV 2016 → 2022, 5 | 6.6% / 0.90 / −11.2% | 3.5% / 0.75 / −6.3% | 9.6% / 0.755 / −19.5% | | +8.7% / +6.6% / +9.5% | −7.6% / −0.5% / −15.5% | −9.6% / −0.5% / −19.1% |
| DEV, 10 / 20 | 0.88 / 0.83 Sharpe | 0.70 / 0.61 | 0.745 / 0.725 | | | | |

Correlation of daily sleeve returns with B1: **0.17** (primary), 0.26 (2003+), 0.30 (DEV;
monthly 0.40). With SPY: 0.03, 0.12, and 0.18. Turnover: sleeve 4.6×/yr, blend 3.7×/yr.
**Speed limit** (sleeve): 0.076 against a limit of ⅓ × 0.75 × 0.86 = 0.214 ✅.
**Verdict: ✅ PASS.** Every bar holds at 5 and 10 bps: Sharpe 0.79 > 0.59, correlation
0.17 < 0.5, and 2008 −4.9% > −22.2%. DEV is non-inferior (0.90 vs 0.755) and the DEV
correlation is 0.30 < 0.5.

**Multiple testing:** PSR is ≥ 0.97 for every 5-bps row. Under the registry convention
(N = 94, Sharpe variance from daily rows), DSR comes out at about 0 for **every** strategy,
B1 included. The cross-trial Sharpe dispersion is dominated by the intraday rows (Sharpe as
low as −2.6, so the annualized SD across trials is 0.93). Leaving those out (N kept at 94,
SD 0.12), DSR is: R3-1 PRE_DEV 0.987, DEV 0.878 (B1 0.879); blend PRE_DEV 0.923, DEV 0.938;
sleeve PRE_DEV 0.937. Only R3-1 on PRE_DEV clears 0.95. `trial_stats()` should apply the
ISSUES.md variance rule (see Backlog).

**Honest reading:**
- Both pass their pre-registered bars, but both are **risk reducers, not return enhancers**.
  R3-1 trades 1.6 points of DEV CAGR (8.0% vs 9.6%) for a smaller drawdown. Its PRE_DEV edge
  comes almost entirely from leaving 2000–02 and 2008 early, which is exactly what Faber's
  SMA showed on the same data. The blend cuts CAGR by 1.4 pp (PRE_DEV) and 3.0 pp (DEV) relative
  to B1, because half the capital sits in a 5–6% vol sleeve. Neither beats SPY's CAGR.
- R3-1 is a B1 variant (ρ = 0.90), not a new return source. On DEV its Sharpe merely ties B1's.
  It gave up 4 points in 2020 (re-entered late after the V-shaped recovery), and in 2022 it
  roughly equalled B1.
- The R3-2 primary window (2007–2015) was a secular Treasury bull market, so IEF and TLT carried
  the sleeve. The 2022 stock-bond regime (both falling) is only in DEV, where the sleeve was
  flat (−0.5%) because the trend rule exited bonds. That is the right behavior, but it's a
  single episode.
- The idea itself isn't independent of the windows: trend's 2000–02 and 2008 performance is
  famous, and that fame is why trend was proposed. PRE_DEV is out-of-sample for *our*
  parameters, not for the literature.
- **Next (not done; each needs its own registration):** holdout look(s) via
  `backtest/holdout.py` (counted as separate looks after B1's), and paper incubation. A
  combined R3-1 + sleeve portfolio has **not** been tested and would be a new trial. *(Done in Round 4:
  R4-1 `core_portfolio`, ✅ PASS.)*
