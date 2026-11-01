# Pre-registration: SCV-1 `scv_tilt` 75% market + 25% small-cap value, annual rebalance (EXPLORATION track)

Registered: 2026-11-01, before any return of the series below was computed or read. Only file *structure* was
inspected (column labels, table headers and the first/last dates of `6_Portfolios_2x3` and `25_Portfolios_5x5`,
CRSP vintage 202609). Nothing below may change after a result is seen; amendments only before any result, dated,
and only stricter. Queue item: `research/results/evidence_map_2026-11.md` §4 item 9 (SCV-1).

**Results seen so far for this idea (disclosed; none of them counts as evidence here):**
- Evidence map 2026-11 (R7), live fund records vs SPY, all running into DEV and the 2023+ holdout: DFSVX
  1993–2026 +0.76 pp/yr (t 0.59), −3.1 pp/yr since 2016; AVUV −0.36 pp/yr (7 y); DFSV −2.6 pp/yr (4.7 y);
  max DD DFSVX −67% vs SPY −55%. These are reported again in the result file only as already-seen numbers.
  Because DFSVX covers 1993–2015 in aggregate, the post-1993 subperiod here is **not fully fresh**.
- `research/topics/strategy-evidence.md`: Ken French HML long-short +4.2%/yr 1963–2015, +0.2% 2016–2026
  (long-short, all sizes, not this long-only small-value leg). Israel-Moskowitz (2013): value weak in large caps,
  size premium mostly in the long leg. McLean-Pontiff: −58% after publication.
- Literature prior (Fama-French 1992/1993; Davis-Fama-French 2000 for 1926–1963 book data): small value had
  the highest long-run average return of the 2×3 sorts. We have never computed the French small-value series,
  the blend, its decades, or its drawdowns ourselves.
- SM-1 (stock-level small/mid composite, DEV) failed vs SPY; different universe and signal.

**Fresh:** the whole 1926-07 → 2015-12 blend path, every decade, every crash episode, the tax-drag estimate.
DEV 2016–2022 is computed **report-only** (no bar). Nothing from 2023+ is loaded (`academic.LAST_MONTH` clips
French data at 2022-12; the script also asserts no month ≥ 2023-01).

## 1. Hypothesis
A long-only portfolio of 75% US market + 25% small-cap value (Ken French 2×3 "SMALL HiBM", value-weighted),
rebalanced each December, net of ETF-like fees (0.25%/yr on the sleeve, 0.09%/yr on the market leg) and
realistic trading costs, beat the market over 1926-07 → 2015-12 by ≥ 0.5 pp/yr CAGR with an excess-of-T-bill
Sharpe at least the market's, did so in ≥ 6 of 9 decades, was not negative after publication (1994–2015), and
had a max drawdown no more than 5 pp deeper than the market's. Expected effect if real: +0.5–1.0 pp/yr,
roughly halved after 1993.

## 2. Causal mechanism: who pays us, and why
- **Risk story** (Fama-French 1993): small distressed firms carry a priced distress / recession risk; holders
  are paid for bearing losses in bad times. **Behavioral story** (Lakonishok-Shleifer-Vishny 1994): investors
  extrapolate past bad news and overprice glamour firms. Small caps add limits to arbitrage (illiquid, costly
  to short, ignored by large institutions with capacity and tracking-error constraints).
- **Other side:** benchmark-hugging institutions and growth-chasing investors who prefer large, liquid,
  "good-story" stocks and avoid tracking error vs the S&P 500.
- **Why it could disappear:** publication (1992–93) and cheap small-value funds (DFA 1993, ETFs 2000+) let
  money crowd in; intangibles make book value a weaker measure; the 2007–2020 value drought. Our prior is that
  the long-run premium is real but much smaller post-publication; a 25% tilt dilutes it 4×.
- No conditioning on post-outcome variables: weights are fixed (75/25), the sleeve is a pre-defined published
  portfolio formed each June with lagged accounting data (French's construction).

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | This test: 1926–2015 by decade (Fama-French 1993; Davis-Fama-French JF 2000) |
| Pervasive | Value across countries and asset classes (Asness-Moskowitz-Pedersen JF 2013); size not pervasive (Jensen-Kelly-Pedersen JF 2023) |
| Robust | Plateau 15% / 35% tilt; report-only sensitivity to ME1/ME2 × BM5 of the 5×5 sorts |
| Investable | AVUV / DFSV / VBR / IJS exist (2000+); fees 0.07–0.31%; annual rebalance only |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Data:** Ken French `6_Portfolios_2x3` table 0 (value-weighted monthly) column `SMALL HiBM` = sleeve;
  `F-F_Research_Data_Factors` Mkt-RF + RF = market (CRSP value-weighted, proxy for the S&P 500 / SPY), RF =
  T-bill. Via `backtest/academic.py` (`load_french`, `market_and_rf`). Window 1926-07 → 2015-12.
- **Portfolio:** start 1926-07 at target weights (w = 0.25 in the sleeve, 1 − w in the market). Weights drift
  with monthly returns; at each **December month-end** reset to target (decision and trade at the same close
  using only the known weights; no signal, so no look-ahead).
- **Fees (continuous, monthly = annual / 12):** sleeve 0.25%/yr (AVUV-like), market leg 0.09%/yr (SPY-like).
  The benchmark is the market **net of the same 0.09%/yr**.
- **Fund internal trading cost (sleeve only):** one-way annual turnover 0.30 (small-value index reconstitution)
  × per-side cost by era: 1926–1969 100 bps, 1970–1996 75, 1997–2000 50, 2001+ 37 (the NI-SM small/mid
  schedule plus a pre-1970 era) → drag 0.60 / 0.45 / 0.30 / 0.22 %/yr, via `academic.cost_drag`.
- **Our rebalance cost:** 10 bps per side on the traded fraction of the portfolio each December
  (traded = Σ|w_target − w_drifted|), deducted that month.
- **Free parameters: 1** (`tilt` = 0.25, fixed by the queue item; Swedroe-style 20–30% tilts). Rebalance
  frequency (annual, December) and sleeve definition (2×3 SMALL HiBM) are fixed design choices of the queue
  item, not tuned.

| Parameter | Value | Source |
|---|---|---|
| tilt | 0.25 | Evidence-map SCV-1 queue item; plateau 0.15 / 0.35 |

- Code path: `scripts/explore_scv1_smallvalue_tilt.py` (monthly academic returns; the daily prereg runner does
  not handle French monthly portfolios, like NI-SM). For reference, the runner-style spec is:

```yaml
# informational only: NOT runner-executable (monthly academic data)
id: explore_scv1_smallvalue_tilt
kind: exploration
family: scv_tilt
free_params: [tilt]          # 0.25; plateau 0.15 / 0.35
data: {source: ken_french, files: [6_Portfolios_2x3, F-F_Research_Data_Factors]}
benchmark: French market (Mkt-RF+RF) net 0.09%/yr
costs: {rebalance_bps: 10, stress_bps: [20], internal: era schedule above}
windows: [DEEPHIST 1926-07..2015-12 (primary), POST_PUB 1994-01..2015-12, DEV 2016..2022 (report only)]
```

## 5. Plateau test
tilt 0.15 and 0.35 (other settings unchanged). Each neighbor must pass bars B1, B4 and the scaled CAGR bar
(excess ≥ 0.5 pp × tilt / 0.25, i.e. ≥ 0.30 pp at 0.15 and ≥ 0.70 pp at 0.35). All logged as trials.

## 6. Primary metric
CAGR difference (blend − market, both net) over 1926-07 → 2015-12. Secondary: excess-of-T-bill Sharpe, max DD,
by-decade CAGR difference, post-1993 difference, t-stat of the mean monthly difference (report only).

## 7. Pass bars (all must hold; decided now)
- **B1** Sharpe (monthly excess over RF, ×√12) of the blend ≥ the market's, 1926-07 → 2015-12.
- **B2** CAGR(blend) ≥ CAGR(market) + 0.50 pp, same window.
- **B3** Decades: CAGR(blend) − CAGR(market) > 0 in ≥ 6 of these 9: 1926-07→1935, 1936–45, 1946–55, 1956–65,
  1966–75, 1976–85, 1986–95, 1996–2005, 2006–15.
- **B4** Post-publication 1994-01 → 2015-12: CAGR(blend) − CAGR(market) ≥ 0 (reported separately).
- **B5** Max DD(blend) ≥ max DD(market) − 5 pp (monthly, full window).
- **B6** Plateau (§5).
- Verdict PASS only if B1–B6 all hold. A PASS is exploratory: it earns a confirmation prereg, not a slot.

**Report-only (no bar):** stress (rebalance 20 bps per side and 2× internal drag); sensitivity sleeves 5×5
`ME1 BM5` (micro value, not investable) and `ME2 BM5`, at tilt 0.25 with the same costs; pre-1963 vs
1963–2015 split (pre-1963 book data are hand-collected); DEV 2016–2022; crash-episode table; tax drag; the
already-seen ETF live records.

**Crash-episode table (method of `round8_bear_markets_oos.md`):** bears dated with `bear_episodes.date_episodes`
(θ = 20%) on the French **daily** market total return 1926-07 → 2015-12; each mapped to month-ends with the R8
`to_monthly` rule (peak → last month-end ≤ peak, trough → first month-end ≥ trough); market drawdown re-measured
on the same monthly series; per episode report market DD, blend DD, DD ratio and the 12-month recovery
(`episode_metrics`, horizon 12). Report only: share of bears where the blend lost more than the market.

**Tax drag (report only):** taxable account, average-cost basis per leg; each December sale realizes
gain = sold × (1 − basis / value), taxed at 15% (long-term; holdings ≥ 1 y by construction except the first
year); drag = mean annual tax ÷ portfolio value. Dividend-yield differences are noted qualitatively (French
returns are total returns; no yield split is used).

## 8. Data windows
- Primary: 1926-07 → 2015-12 (never touched for this idea). Post-publication 1994–2015 reported separately.
- DEV 2016–2022: report only, no bar, no decision.
- **Holdout 2023+: never loaded.** ETF live records are quoted from the evidence map only.

## 9. Track
Exploration. Never deployable directly.

## 10. Trial accounting
Registry rows (kind `exploration`, monthly returns saved): tilt 0.25 base; 0.15; 0.35; 0.25 stress;
ME1 BM5 and ME2 BM5 sensitivity; DEV report-only row at 0.25 → **7 rows**.
