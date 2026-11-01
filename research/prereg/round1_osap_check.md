# Pre-registration: round 1, pre-2016 out-of-sample check of our signal definitions (OSAP / Ken French)

**Written:** 2026-10-31, before any portfolio return was downloaded. At the time of writing only
OSAP's `SignalDoc.csv` (signal metadata: publication year, original sample, weighting, sign) and
its release notes had been read. No OSAP or Ken French return series had been fetched.

**What this is:** a robustness check of *fixed* signal definitions (the ones in
`strategies/library.py`) on 25 years of academic CRSP-based portfolio returns we can't build
ourselves. It is **not** a new strategy and selects nothing. Every check is logged in
`research/trials.csv` with `kind="robustness_osap"`. Nothing here touches the holdout: every
series is hard-clipped at 2022-12-31 when it is loaded, and the main test stops at 2015-12.

## Data

| Source | Release / file | Terms |
|---|---|---|
| Open Source Asset Pricing (Chen & Zimmermann, "Open Source Cross-Sectional Asset Pricing", *Critical Finance Review* 2022) | Release **2026.10** (Hugging Face `OpenSourceAP/CrossSection`, branch `Data-Release-2026.10`), `Portfolios/Full Sets Alt/PredictorAltPorts_QuintilesVW.parquet` (primary) and `PredictorAltPorts_DecilesVW.parquet` (robustness) | CC-BY-4.0. Free; cite the paper |
| Ken French Data Library | `F-F_Research_Data_Factors` (Mkt-RF, RF), `Portfolios_Formed_on_AC`, `Portfolios_Formed_on_NI`, `Portfolios_Formed_on_OP`, `10_Portfolios_Prior_12_2` (monthly, value-weighted section) | Free; cite the library |

Read directly over HTTPS with `requests` + `pyarrow` (the `openassetpricing` package pulls in the
`wrds` client, which we don't need). Cached in `~/alpha-bot/data/cache/osap/` (gitignored).

**OSAP portfolio construction (from their code, `Portfolios/Code/01_PortfolioFunction.R` and
`30_PredictorAltPorts.R`):** the signal is multiplied by its documented `Sign`, so the highest
quintile (`port` = `05`, deciles `10`) is always the long leg. `QuintilesVW` forces value
weights (lagged market cap) and keeps the original paper's breakpoint universe, stock filter
(e.g. price ≥ $5 for Accruals and EarningsSurprise) and rebalancing period. For all signals
below the original paper used **all-stock (not NYSE) breakpoints**. With value weights the top
quintile is dominated by large caps, which is the closest free match to our top-500 universe.

## Signal → academic match

| Our signal (`library.py` / `stock_inputs.py`) | OSAP predictor (primary) | Original paper (pub. year) | Post-pub window start | OSAP original sample end | Ken French secondary | Definition gap |
|---|---|---|---|---|---|---|
| `gross_profitability`: (Rev − COGS) TTM / assets, no financials | **GP** | Novy-Marx 2013 | 2014-01 | 2010 | Operating profitability (`Portfolios_Formed_on_OP`), top quintile `Hi 20` — related, not identical | OSAP is annual Compustat with the usual 6-month lag; ours is TTM from 10-Q filing date |
| `accruals`: −(NI − CFO) TTM / avg assets | **Accruals** | Sloan 1996 | 1997-01 | 1991 | `Portfolios_Formed_on_AC`, low quintile `Lo 20` | OSAP/French use Sloan's balance-sheet accruals; ours is the cash-flow-statement version (Hribar-Collins). Same concept, different measure |
| `net_issuance`: −ln(shares_t / shares_t−12m), split-adjusted | **ShareIss1Y** | Pontiff & Woodgate 2008 | 2009-01 | 2003 | `Portfolios_Formed_on_NI`, net-repurchaser portfolio (issuance < 0; column labelled `<= 0`/`Neg`) | OSAP measures t−18 → t−6; ours t−12 → t with filing lag |
| `sue`: seasonal random walk on quarterly NI, 8-quarter std, keyed to 10-Q filing date | **EarningsSurprise** | Foster, Olsen & Shevlin 1984 | 1990-01 (whole window) | 1981 | none | OSAP uses EPS with drift and the Compustat report date; ours uses NI and the later filing date |
| `high_52w`: close / 252-day max high | **High52** | George & Hwang 2004 | 2005-01 | 2001 | none | OSAP is monthly (price / 12-month max price) |
| `momentum` (A3): 12-1 return / 12-month vol | **Mom12m** (raw 12-1) and **ResidualMomentum** (FF3-residual momentum scaled by residual std, the closest vol-scaled analogue) | Jegadeesh & Titman 1993; Blitz, Huij & Martens 2011 | 1994-01; 2012-01 | 1989; 2009 | `10_Portfolios_Prior_12_2`, top decile `Hi PRIOR` (no quintile file) | Our momentum is total-return / total-vol, neither raw nor residual |
| `insider`: count of open-market insider buyers, 90 days | **not available** in OSAP (no insider predictor in the 2026.10 SignalDoc) | — | — | — | none | Not tested here |

**Post-publication rule:** months from January of the year *after* the publication year (OSAP
`Year`) through 2015-12, intersected with the 1990-01 → 2015-12 window.

## Metric (identical for every series)

Monthly long-leg return `r`, market `m = Mkt-RF + RF`, risk-free `RF` (Ken French).

- **Annualized excess** = 12 × mean(r − m). **t-stat** = mean(r − m) / (sd(r − m)/√n), plain OLS.
- **Sharpe** (annualized) = √12 × mean(r − RF) / sd(r − RF), for the long leg and for the market over the same months.
- **Max drawdown** of the compounded long-leg return (and the market's, same months).
- **Breakdown:** per decade (1990–1999, 2000–2009, 2010–2015) and **post-2005** (2006-01 → 2015-12), each intersected with the post-publication window.
- All returns are gross of costs (academic portfolios). This is a test of the signal, not of a tradable strategy.

## Pass bar (decided now)

A signal **PASSES** if, over its **post-publication** months in 1990-01 → 2015-12:
1. annualized excess ≥ 0 **and** t ≥ 1.0, **and**
2. long-leg Sharpe ≥ market Sharpe over the same months.

If the post-publication window has **fewer than 36 months** the primary verdict is
**INCONCLUSIVE** (GP: 24 months; ResidualMomentum: 48 months, so it is tested). A *secondary*
verdict, explicitly weaker, applies the same bar to the **post-original-sample** window
(OSAP `SampleEndYear` + 1 → 2015-12): out of the original paper's sample, but possibly before
publication. The full 1990–2015 window is reported as description only (partly in-sample for the
original papers). Robustness rows (OSAP VW deciles, Ken French portfolios) are reported but don't
change the verdict.

## Composites (approximating A1 / A2 / A3)

Equal-weight average of the long-leg monthly returns (rebalanced monthly across legs). This
approximates, but is not, our rank-composite portfolio.

- **COMP-A1** = GP, Accruals, ShareIss1Y.
- **COMP-A2** = COMP-A1 + EarningsSurprise + High52 (insider unavailable).
- **COMP-A3** (secondary) = COMP-A2 + ResidualMomentum.

**Primary composite:** in each month, average only the components that are post-publication that
month; the month counts only if ≥ 2 components are present (COMP-A1: 2009-01 → 2015-12;
COMP-A2: 1997-01 → 2015-12, membership grows over time). Same pass bar as above.
**Descriptive:** fixed-membership composite over the full 1990–2015 window.

## DEV sanity check (2016-01 → 2022-12)

Does our pipeline's version of each signal behave like the academic one?

- **Ours:** from the cached DEV inputs (`stock_inputs_dev.pkl`, the same PIT panels A1–A3 used)
  and the survivorship-aware top-500 universe with the 30% delisting haircut: at each month-end,
  the top quintile (by our signal, among universe members with a value) held **equal-weight**
  for the next month, close to close, gross of costs. Our momentum = `vol_scaled_momentum`,
  52-week high = `high_52w_proximity` (both from `library.py`, unchanged). Benchmark = SPY.
- **Academic:** the same OSAP quintile-VW long legs and Ken French portfolios, clipped to
  2016-01 → 2022-12 (OSAP data runs to 2025; everything after 2022-12 is dropped at load).
- **Report:** correlation of monthly long-leg returns and, more informative, of long-leg
  **excess** returns (ours − SPY vs academic − Mkt), plus annualized excess for both.
  Sanity "agrees" if the excess-return correlation is ≥ 0.3 (stated now; descriptive, not a pass/fail on the signal).
- These DEV legs are also logged (`kind="robustness_osap"`), since they read DEV data.

## What would change round 2

Decided now so the result can't steer the interpretation: signals that pass are kept with their
current definitions; signals that fail post-publication **and** in the secondary window are
candidates to drop or down-weight in round 2; a signal whose DEV excess correlation with the
academic version is < 0.3 is flagged as a possible implementation problem to investigate before
drawing any conclusion from its DEV results.
