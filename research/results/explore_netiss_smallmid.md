# NI-SM `netiss_smallmid_longonly`: net-issuance long-only small/mid sleeve, 1970–2015 (EXPLORATION)

Run 2026-11-01 (Claude). Pre-registration `research/prereg/explore_netiss_smallmid.md`, committed
(bed38d0) before any return was read. Runner `scripts/explore_netiss_smallmid.py --log`. 19 registry rows
(`kind="exploration"`, monthly net returns + market saved). Registry N after this run: 316
(`trial_stats()`). **No DEV (2016–22) or holdout (2023+) month is used**: every statistic ends 2015-12
(asserted in the script). Evidence grade: **B−** (academic CRSP portfolios, assumed costs, not our
implementation; pre-registered, but large-cap VW issuance results 1990–2015 had been seen in round 1).

## Verdict: PASS on all five pre-registered exploration bars, but weak after 1993

| Bar | Result | Pass |
|---|---|---|
| B1 P1 net 1970–2015: excess > 0, t ≥ 2, Sharpe ≥ mkt | +3.1%/yr (t 2.6); Sharpe 0.53 vs 0.39 | ✅ |
| B2 P1 net 1994–2015: excess > 0, t ≥ 1, Sharpe ≥ mkt | +2.3%/yr (t 1.3); Sharpe 0.60 vs 0.48 | ✅ |
| B3 P1 2× costs 1994–2015: excess ≥ 0 | +1.4%/yr (t 0.8) | ✅ |
| B4 P1 gross minus size-matched bucket, 1970–2015: t ≥ 2 | +2.2%/yr (t 2.9); **1994–2015 only +1.7% (t 1.1)** | ✅ |
| B5 1994–2015 net: SMID EW > 0 and OSAP micro-excluded Q5 > 0 | +2.5% (t 1.3) and +2.5% (t 1.5) | ✅ |

P1 = 50/50 of Ken French ME2 and ME3 (NYSE 20th–60th size pct) **net repurchasers** (NegNI), value-weighted,
re-formed each June; benchmark = French VW market (Mkt-RF + RF; stands in for SPY, which starts 1993).
Costs: 100%/yr one-way turnover (VW; 150% EW) × 75 / 50 / 37 bps per side (1970–96 / 1997–2000 /
2001–15) → 1.2%/yr drag (EW 1.8%).

## P1 vs market (net of base cost)

| Window | Ann. excess (t) | Sharpe (excess of T-bill) P1 / mkt | CAGR P1 / mkt | Max DD P1 / mkt |
|---|---|---|---|---|
| 1970–2015 | +3.1% (2.6) | 0.53 / 0.39 | 13.4% / 10.3% | −48% / −50% (both 2009-02) |
| 1994–2015 | +2.3% (1.3) | 0.60 / 0.48 | 11.5% / 9.1% | −48% / −50% |

Gross annual excess vs market by period (net in brackets):

| 1970s | 1980s | 1990s | 2000s | 2010–15 | pre-1994 | post-1993 | 2009–15 |
|---|---|---|---|---|---|---|---|
| +7.7 (+6.2) | +3.4 (+1.9) | −2.3 (−3.7) | +10.5 (+9.8) | +1.2 (+0.4) | +5.4 t 3.4 (+3.9) | +3.2 t 1.8 (+2.3) | +1.5 t 0.6 (+0.7) |

Per year (net P1 − market): beats the market in 25 of 46 years. Post-1993 the edge is almost entirely
2000–2004 (+27, +28, +17, +11, +10 pts: the post-tech-bubble small/value rebound) and 2008 (+12);
1995–1999 lost (1998 −24, 1999 −20 pts) and 2005–2015 is roughly flat (+0.3 pts/yr average).

**Decay** (1993 split asked for; the actual publications are Loughran-Ritter 1995, Ikenberry et al. 1995,
Daniel-Titman 2006, Pontiff-Woodgate 2008): gross excess vs market halves from +5.4% to +3.2%, then
+1.5% after 2008. Versus its own size bucket (signal only): ME2/ME3 +2.5% / +3.1% pre-1994 (t 2.7 / 3.8)
→ +1.4% / +1.9% post-1993 (t 0.9 / 1.3) → −1.3% / +0.7% 2009–15. That is the McLean-Pontiff pattern.

**How much is just size:** the ME2+ME3 size-matched bucket alone beat the VW market by +2.1%/yr
1970–2015 (t 1.7), +1.6% (t 0.8) post-1993. Roughly half of P1's post-1993 excess vs the market is a
small/mid tilt, half is the repurchaser signal, and neither half is significant on its own after 1993.

## Size buckets (NegNI, gross excess vs market 1970–2015 / 1994–2015; net 1994–2015 Sharpe vs mkt 0.48)

| Bucket | VW gross | VW net post-93 (Sharpe) | EW gross | Break-even cost/side post-93 (VW) |
|---|---|---|---|---|
| ME1 micro (descriptive, excluded) | +5.4 / +4.4 | +2.6 (0.57) | +7.8 / +6.9 | 322 bps |
| ME2 | +4.1 / +3.1 | +2.2 (0.57) | +4.4 / +3.9 | 257 |
| ME3 | +4.5 / +3.3 | +2.4 (0.62) | +5.0 / +3.9 | 282 |
| ME4 | +4.8 / +3.3 | +3.0 (0.68) | +5.1 / +3.6 | 313 |
| ME5 big | +1.7 / +1.5 | +1.2 (0.62) | +3.3 / +2.8 | 91 |
| **P1 SMID (ME2+ME3)** | +4.3 / +3.2 | +2.3 (0.60) | +4.7 / +3.9 | 270 (EW 182) |

## OSAP corroboration (net, 1970–2015 / 1994–2015, ann. excess vs market (t))

| Series | Net 1970–2015 | Net 1994–2015 | 2009–15 gross |
|---|---|---|---|
| ShareIss1Y Q5, VW all stocks (large-cap dominated; round-1 series) | +1.5 (2.6) | +1.6 (1.7) | −0.7 |
| ShareIss1Y Q5, EW all stocks (incl. micro) | +3.6 (2.3) | +4.0 (2.3) | +4.0 |
| **ShareIss1Y Q5, ME > NYSE 20th pct, EW** (micro excluded) | +1.9 (1.9) | +2.5 (1.5) | +2.7 |
| ShareIss1Y FF93 small × low-issuance (`SH`, VW) | +2.6 (1.9) | +3.2 (1.6) | +1.6 |
| ShareIss5Y, micro excluded | +3.0 (2.8) | +2.3 (1.3) | +4.6 |
| CompEquIss, micro excluded (Sharpe below market) | +1.8 (1.3) | +2.3 (1.0) | +6.8 |
| NetEquityFinance, micro excluded | +1.1 (1.3) | +1.8 (1.2) | +2.4 |

Every definition is positive net of costs post-1993; none has t ≥ 2 after 1993 except EW all-stock
(which includes micro caps).

## Would it survive our costs?

Yes, costs are not the binding problem. P1's post-1993 break-even is ≈ 270 bps per side at the
conservative 100% turnover (≈ 7× our measured 37 bps for ranks 501–2000); even 2× costs leave +1.4%/yr.
The binding problem is **statistical**: the post-1993 edge is t ≈ 1.3, concentrated in 2000–2004, and
≈ 0.7%/yr net after 2008.

## Checks

- Size-matched bucket built from n_firms × avg cap matches French's `Portfolios_Formed_on_ME` quintiles
  (corr ≥ 0.999; mean diff 0.04–0.2%/yr for ME2–ME5).
- OSAP FF93 `LS` = mean(SH, BH) − mean(SL, BL) exactly, so `H` (pre-signed high) is the low-issuance leg.
- All French/OSAP portfolios use CRSP with delisting returns (no survivorship). OSAP 2026.10 / French
  CRSP 202609 vintages.

## Limitations

- Academic portfolios, not our implementation: turnover and cost per side are assumptions (literature +
  SM-1's measured cost), not measured; no price impact; NYSE breakpoints, not our dollar-volume ranks.
- Market (all CRSP VW) is a proxy for SPY pre-1993; no ETF fees.
- B2's bar (t ≥ 1) is deliberately an exploration bar: the post-1993 evidence alone would not pass a
  confirmation bar (t ≥ 2). B4 passes only because of 1970–1993.
- Round 1 had already shown large-cap VW issuance ≈ 0 after 2008; the effect here lives in ME2–ME4.
- Our own DEV run (SM-1) found small/mid caps lagged SPY 2016–22, so the size half of the edge was
  negative recently (not used as evidence here, but relevant for expectations).

## What this means / next step

An exploration PASS: the net-issuance small/mid lead stays open, but it is a modest, decayed edge
(plan on +1–2%/yr vs the market, half of it a size tilt, with long losing stretches like 1995–99).
It cannot be deployed from this. Promotion needs a **confirmation pre-registration**: a point-in-time
small/mid net-repurchaser sleeve in our own pipeline, judged forward-only (paper) because DEV is seen,
with the pass bar against SPY, not IWM.
