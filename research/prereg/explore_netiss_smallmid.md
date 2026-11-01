# Pre-registration: NI-SM `netiss_smallmid_longonly` (EXPLORATION track)

Registered: 2026-11-01, before any return of the series below was read. Only file *structure* was
inspected (column labels, port names, first/last dates, the French file header text). Nothing below
may change after a result is seen; amendments only before any result, dated, and only stricter.

**Results seen so far for this idea (disclosed; none of them can count as evidence here):**
- SM-1 (DEV 2016–22, ranks 501–2000): net issuance was the only near-significant component, monthly
  IC t ≈ 2.07 (lag-1); t ≈ 2–2.5 at lags 3–6. DEV is seen and is not used here at all.
- Round 1 OSAP check (`round1_osap_check.md`, 1990–2015, gross): OSAP `ShareIss1Y` **VW top quintile**
  vs market: post-2008 −0.7%/yr (t −0.79), full 1990–2015 +1.6%/yr (t 1.84); VW deciles agree;
  Ken French `Portfolios_Formed_on_NI` net repurchasers (`< 0`, VW) 2009–15 −0.3%/yr. All large-cap
  value-weighted. Those exact series are reported again below for continuity but are **not** part of
  any pass bar.
- Literature priors (RESEARCH.md → Stock-selection signals): McLean-Pontiff (−58% post-publication),
  Chen-Velikov (net of costs most anomalies ≈ a few bp/month), Hou-Xue-Zhang (micro caps carry much
  of the anomaly evidence). Our prior is that the effect is real but largely decayed and expensive.

**What is new (never seen by us):** 1970–1989 at all; size buckets (Ken French 5×7 ME × NI sorts,
OSAP FF93-style small/big, OSAP micro-excluded screen); equal-weighted long legs; net-of-cost results.

## 1. Hypothesis
In US common stocks between the NYSE 20th and 60th size percentiles (small/mid, micro caps excluded),
a long-only, value-weighted portfolio of **net share repurchasers** (negative 1-year net issuance),
rebalanced annually, beat the value-weighted market by ≥ 0 after realistic small/mid trading costs
over 1970–2015 (t ≥ 2), **and still did after 1993** (1994–2015), with an excess-of-T-bill Sharpe at
least the market's. Expected effect if real: +1–3%/yr gross, roughly halved after 1993.

## 2. Causal mechanism: who pays us, and why
- **Market timing by managers + investor under-reaction** (Loughran-Ritter 1995 "New issues puzzle";
  Ikenberry-Lakonishok-Vermaelen 1995 buybacks; Daniel-Titman 2006; Pontiff-Woodgate 2008). Managers
  issue when their stock is overvalued and buy back when undervalued; the market discounts the signal
  too little. Also an investment-factor (q-theory) channel: issuers invest, investment predicts low returns.
- **Other side:** investors who buy seasoned offerings / sell into buybacks (retail, index and
  benchmark-constrained funds that must hold issuers' extra shares), and arbitrageurs limited by short
  costs on overpriced issuers (but our leg is the *long* repurchaser side, where limits are weakest; this
  is why we expect the long leg to be the weaker half).
- **Why it might survive:** slow-moving, low-turnover, annual signal; small/mid names have less coverage.
  **Why it might not:** it is a 30-year-old published anomaly, absorbed into the investment factor
  (Fama-French 2015 CMA) and quality/shareholder-yield ETFs; the 2009–15 large-cap evidence is already ≈ 0.
- Nothing is conditioned on post-outcome variables; sorts use accounting/share data known at formation.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Pontiff-Woodgate 2008 (1970–2003), Fama-French 2008 "Dissecting anomalies" (issuance strong in all size groups, 1963–2005). This test. |
| Pervasive | McLean-Pontiff-Watanabe 2009 (41 countries); Fama-French 2008 across micro/small/big. Tested here across ME buckets. |
| Robust | Several definitions here: French NI (FY t-2→t-1), OSAP ShareIss1Y (t−18→t−6), ShareIss5Y, CompEquIss, NetEquityFinance. |
| Investable | Annual rebalance, long-only; cost haircut below. Micro caps excluded. |
| Intuitive | §2. |

## 4. Exact spec (frozen)
**Data** (free; cached in `~/alpha-bot/data/cache/osap/`; every loader clips at 2022-12; the test
window ends **2015-12**, so no DEV (2016–22) or holdout (2023+) month is read into any statistic):
- Ken French `25_Portfolios_ME_NI_5x5` (CRSP 202609 vintage): 5 NYSE size quintiles (ME1 = "SMALL" … ME5
  = "BIG") × 7 NI groups (NegNI, ZeroNI, LoNI, NI2, NI3, NI4, HiNI); formed end of June on NI =
  Δln(split-adj. shares) FY t−2 → t−1; tables: VW monthly, EW monthly, number of firms, average market cap.
- Ken French `F-F_Research_Data_Factors`: market (Mkt-RF + RF) and RF (T-bill).
- OSAP release 2026.10, `ShareIss1Y` (pre-signed; highest port = lowest issuance = long leg):
  `QuintilesVW` (Q5), `QuintilesEW` (Q5), `LiqScreen_ME_gt_NYSE20pct` (Q5; original-paper weighting = EW;
  micro caps excluded), `FF93style` (`SH` = below NYSE median size × top 30% signal, VW).
  Robustness definitions in the micro-excluded screen (Q5 / top port): `ShareIss5Y`, `CompEquIss`,
  `NetEquityFinance`.

**Primary series P1 (`FR_SMID_NEG_VW`):** each month, 50/50 average of French **ME2 NegNI** and **ME3
NegNI** value-weighted returns (NYSE 20th–60th percentile, net repurchasers). Benchmark: French market.

**Size buckets reported:** ME2, ME3, ME4, ME5 NegNI (VW and EW) separately; ME1 (micro) reported as
*descriptive only, excluded from every bar and from "tradable"*. Size-matched benchmark for bucket k =
value-weighted average of all 7 NI groups in bucket k, weights = n_firms × avg market cap of the same
month (French tables), the SMID version = 50/50 of ME2 and ME3 size-matched.

**Costs (literature defaults, not estimated; one-way turnover assumption × cost per side):**
- Turnover: annual re-formation; assume **100%/yr one-way** for VW legs (full replacement each June: a
  conservative upper bound), **150%/yr** for EW legs (+50% for monthly re-equalization drift).
- Cost per side, small/mid (ME2–ME3, OSAP micro-excluded screen, OSAP `SH`): **75 bps 1970–1996**
  (eighths tick era), **50 bps 1997–2000** (sixteenths), **37 bps 2001–2015** (decimal era; = SM-1's
  realized per-name range cost for ranks 501–2000, `backtest/costs.py`). Large (ME4–ME5, OSAP VW
  all-stock Q5): 30 / 20 / 10 bps. Micro (ME1, descriptive): 150 / 100 / 75 bps.
- Annual drag = 2 × turnover × cost, charged evenly each month (drag / 12). **Stress: 2× costs.**
- Reported also: **break-even cost per side** = gross ann. excess / (2 × turnover).

| Parameter | Value | Source |
|---|---|---|
| Size band | NYSE 20th–60th pct (French ME2+ME3) | French breakpoints; micro = below NYSE 20th (Fama-French 2008) |
| Long leg | NegNI (net repurchasers) | French NI groups; Pontiff-Woodgate long side |
| Cost per side small/mid | 75 / 50 / 37 bps by tick era | Tick regime history; SM-1 realized cost (37 bps) |

No plateau grid: there is nothing fitted. The other buckets/definitions are the robustness family.

**Code path:** `scripts/explore_netiss_smallmid.py` (loaders in `backtest/academic.py`); `--log` writes
registry rows.

## 5. Plateau test
Not applicable (no tuned parameter). Robustness = size buckets × weighting × definitions (§4).

## 6. Primary metric
Net-of-cost P1 minus market, monthly: annualized excess (12 × mean) and plain OLS t; excess-of-T-bill
Sharpe of P1 vs the market over the same months. Secondary: CAGR, max drawdown, per-year table,
per-decade (1970s, 1980s, 1990s, 2000s, 2010–15), pre-1994 vs post-1993, post-2008. The market (all CRSP,
VW) stands in for SPY, which doesn't exist before 1993.

## 7. Pass bars (all must hold; decided now)
- **B1** P1 net, 1970-01 → 2015-12: ann. excess vs market > 0 with t ≥ 2.0, and Sharpe ≥ market's.
- **B2 (decay)** P1 net, 1994-01 → 2015-12: ann. excess > 0 with t ≥ 1.0, and Sharpe ≥ market's.
- **B3 (2× cost)** P1 at 2× costs, 1994-01 → 2015-12: ann. excess ≥ 0.
- **B4 (not just size)** P1 *gross* minus its size-matched benchmark, 1970–2015: mean > 0 with t ≥ 2.0.
- **B5 (corroboration)** Over 1994–2015, net of costs: French SMID NegNI **EW** ann. excess > 0, **and**
  OSAP `ShareIss1Y` micro-excluded (`LiqScreen_ME_gt_NYSE20pct`) Q5 ann. excess > 0.
- Exploration only: even a full PASS deploys nothing. A pass means writing a *confirmation*
  pre-registration (forward-only paper slot, or a point-in-time small/mid build on data DEV never saw).
  A fail on B2 or B3 means the net-issuance small/mid lead is closed.

## 8. Data windows
- 1970-01 → 2015-12 only. DEV (2016–2022) and holdout (2023+) are **not used**; the script asserts
  every statistic's last month ≤ 2015-12.

## 9. Track
Exploration.

## 10. Trial accounting
Registry rows (`kind="exploration"`, monthly returns saved with `ret`/`bench` columns, `slippage_bps` =
period-weighted average cost per side, notes = "monthly, net of cost"): French NegNI ME1–ME5 × VW/EW
(10) + P1 VW + P1 EW (2) + OSAP ShareIss1Y QuintilesVW, QuintilesEW, LiqScreen, FF93 `SH` (4) +
OSAP ShareIss5Y / CompEquIss / NetEquityFinance in LiqScreen (3) = **19 rows**, all 1970–2015 net of
base cost. Stress, sub-periods and size-matched diffs are reported in the result file, not separate rows.
