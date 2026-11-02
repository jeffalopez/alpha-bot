# Pre-registration: SCV-INTL `scv_tilt` 75% regional market + 25% small-cap value, international (CONFIRMATION of SCV-1, exploration track)

Registered: 2026-11-01, before any return of the series below was computed or read. Only file *structure* was
inspected: table titles, column labels and first/last months of the ten French files listed in §4 (Bloomberg
vintage 202609; every table runs 1990-07 → 2026-09, 435 months), plus the Data Library page text
(`f-f_developed.html`: "All returns are in U.S. dollars ... The market factor is the return on a region's
value-weight market portfolio minus the U.S. one month T-bill rate"). Nothing below may change after a result is
seen; amendments only before any result, dated, and only stricter. Queue item: `research/QUEUE.md` → `scv-intl`.

**Results seen so far for this idea (disclosed):**
- SCV-1 (`research/results/explore_scv1_smallvalue_tilt.md`, US French 1926–2015): PASS, grade B; +1.22 pp/yr
  full, **+0.88 pp/yr 1994–2015 (t 1.45)**, −0.51 pp/yr 2006–15, DEV 2016–22 +0.02. Same rule as here.
- Literature prior (not computed by us): Fama-French (JFE 2012, "Size, value, and momentum in international
  stock returns", 1989–2011): value premiums in all four regions (North America, Europe, Japan, Asia Pacific),
  strongest in small stocks; no size premium in any region. Asness-Moskowitz-Pedersen (JF 2013): value
  pervasive across countries.
- We have **never** computed any French international series in this repo. The regional data are fresh.
- **Not fresh:** `north_america` is US + Canada (US ≈ 90% of its cap), so its 1990–2015 path overlaps the US
  1990–2015 SCV-1 path already seen. It is kept as one of the four disjoint regions (the queue's design), but
  the fresh evidence is Europe, Japan, Asia Pacific ex Japan and the Developed ex-US aggregate.

## 1. Hypothesis
In Ken French's international data (USD), a long-only 75% regional market + 25% regional small-value (2×3
`SMALL HiBM`, value-weighted) portfolio, rebalanced each December, net of the SCV-1 fees and costs, beat its
regional market over 1990-07 → 2015-12 in most regions, with a pooled excess clearly different from zero.
Expected effect if real: +0.5–1.0 pp/yr per region (a 25% tilt of a 2–4 pp/yr small-value premium).

## 2. Causal mechanism: who pays us, and why
Same as SCV-1 §2 (distress-risk premium, Fama-French 1993; extrapolation of bad news, Lakonishok-Shleifer-Vishny
1994; limits to arbitrage in small caps). The other side is benchmark-hugging institutions and growth-chasing
investors. The international test is the "pervasive" leg of Berkin-Swedroe: a real premium must show up outside
the US sample it was discovered in. It could fail because the size premium is weak internationally (Fama-French
2012) and Japan's 1990–2015 market was a long bust in which small caps behaved differently.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence |
|---|---|
| Persistent | SCV-1 1926–2015 (US); this test 1990–2015 |
| Pervasive | **This test** (four disjoint developed regions) |
| Robust | Report-only plateau 15% / 35% and stress on Developed ex-US |
| Investable | International small-value ETFs exist (AVDV 2019, DISV 2022, DLS 2006); market legs VEA / IEFA / VXUS |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- **Data:** `backtest/academic.load_french_intl(region)` (new loader, tested in `tests/test_academic.py`). For each
  region R ∈ {`developed_ex_us`, `europe`, `japan`, `asia_pacific_ex_japan`, `north_america`}: sleeve =
  `<R>_6_Portfolios_ME_BE-ME` table 0 (value-weighted, monthly) column `SMALL HiBM`; market = `<R>_3_Factors`
  Mkt-RF + RF (regional value-weighted market, USD); RF = U.S. one-month T-bill (the loader fails if the
  regional RF is not the US RF, i.e. not USD). All files are clipped at 2022-12-31 by the loader (they run to
  2026-09); the script also asserts no month ≥ 2023-01 and no missing month inside a window.
- **Rule (identical to SCV-1, its simulator reused unchanged: `scripts/explore_scv1_smallvalue_tilt.simulate`):**
  start at target weights (25% sleeve, 75% market); weights drift with monthly returns; reset to target at each
  December month-end. Fees monthly = annual / 12: sleeve 0.25%/yr, market leg 0.09%/yr; the benchmark is the
  regional market net of the same 0.09%/yr. Sleeve internal trading cost: one-way turnover 0.30 × the SCV-1 era
  schedule (75 bps per side to 1996, 50 bps 1997–2000, 37 bps 2001+). Our December rebalance: 10 bps per side
  on the traded fraction.
- **Free parameters: 1, none new** (`tilt` = 0.25, as SCV-1). Regions, sleeve, fees, costs and windows are fixed
  by SCV-1 and the queue item.
- **Runner:** `research/runner.py` has no monthly French source (`prereg.SOURCES = longhist, alpaca_universe`,
  daily signal back-tests); adding one is not trivial, so this is a script run like SCV-1:
  `scripts/scv_intl.py`. Informational runner-style spec:

```yaml
# informational only: NOT runner-executable (monthly academic data)
id: scv_intl
kind: exploration
family: scv_tilt
free_params: [tilt]          # 0.25 (SCV-1); no new parameter
data: {source: french_intl, regions: [europe, japan, asia_pacific_ex_japan, north_america, developed_ex_us]}
benchmark: regional French market (Mkt-RF+RF, USD) net 0.09%/yr
costs: {rebalance_bps: 10, stress_bps: [20], internal: SCV-1 era schedule}
windows: [1990-07..2015-12 (primary), DEV 2016-01..2022-12 (report only)]
```

## 5. Plateau test
Report only (the tilt is not re-chosen here): tilt 0.15 and 0.35 on Developed ex-US.

## 6. Primary metric
Per region: CAGR(blend) − CAGR(regional market), both net, 1990-07 → 2015-12. Pooled: the equal-weight average
across the four disjoint regions (Europe, Japan, Asia Pacific ex Japan, North America) of the monthly
difference (blend − benchmark); t = mean / (sd / √n) of that average series (this keeps the cross-region
correlation in the standard error).

## 7. Pass bars (all must hold; decided now). Window 1990-07 → 2015-12, tilt 0.25.
- **B1** CAGR excess > 0 in **≥ 3 of the 4** disjoint regions (Europe, Japan, Asia Pacific ex Japan, North America).
- **B2** Pooled t ≥ 2.0 (§6).
- **B3** No region of the four has CAGR excess below −1.0 pp/yr.
- **B4** Developed ex-US (the queue's headline hypothesis, fresh data) CAGR excess > 0.
- Verdict PASS only if B1–B4 all hold. A PASS **confirms SCV-1's pervasiveness** (raises the tilt's grade
  toward A− for "beats its market net", long-run); it does not make a slot or touch the holdout.
- **Fresh-only reading (report, no bar):** the same B1 / B3 on the three ex-US regions (≥ 2 of 3 positive) and
  the pooled t on those three, because North America overlaps the US sample already seen.

**Report-only (no bar):** per-region Sharpe (excess of US T-bill), max DD, t of the monthly difference, sleeve
alone; subperiods 1990-07 → 2002-12 and 2003 → 2015; plateau 0.15 / 0.35 and stress (rebalance 20 bps, 2×
internal drag, sleeve fee 0.40%/yr ≈ AVDV/DLS-like) on Developed ex-US; DEV 2016–2022 for all five regions.

## 8. Data windows
- Primary 1990-07 → 2015-12 (306 months; never computed here). DEV 2016-01 → 2022-12 report only.
- **Holdout 2023+: never loaded** (loader clip at 2022-12-31 + script assert).

## 9. Track
Exploration (confirmation of an exploration result). Never deployable directly.

## 10. Trial accounting
Registry rows (`strategy = scv_tilt`, `kind = exploration`, monthly returns saved): 5 regions × tilt 0.25
primary; Developed ex-US 0.15, 0.35 and stress; 5 DEV report-only rows → **13 rows**.
