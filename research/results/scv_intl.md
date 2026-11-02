# SCV-INTL results: SCV-1's 25% small-value tilt on French international regions, 1990–2015 (EXPLORATION, 2026-11-01)

Prereg: `research/prereg/scv_intl.md` (commit 5e36913, before any return was computed). Runner:
`scripts/scv_intl.py` (commit 739b292; reuses the SCV-1 simulator unchanged), run once with `--log` after one
pre-run loader fix (3446498: the USD guard tripped on a 0.01% RF rounding difference in 1995-04; no return had
been computed). Full output: `research/results/scv_intl.json`. Registry: 13 rows, `strategy = scv_tilt`,
`kind = exploration`, monthly returns saved (registry N after the run: 486 counted trials; `scv_tilt` family 20). Data: Ken French
international `<region>_6_Portfolios_ME_BE-ME` (value-weighted `SMALL HiBM`) and `<region>_3_Factors`
(Bloomberg vintage 202609, USD; loader `academic.load_french_intl`, clipped at 2022-12). Primary window
1990-07 → 2015-12 (306 months). DEV 2016–2022 is report-only. Nothing from 2023 on was loaded.

## Plain English (for Jeff)

1. **Outside the US the small-cheap-stock tilt pointed the same way everywhere:** it beat its home market in all
   four regions (Europe, Japan, Asia-Pacific, North America) by about +0.65 to +0.8 pp a year after costs.
2. **But each win is small and could still be luck.** Pooled together the evidence is t 1.96, just under the
   t ≥ 2 bar we set in advance, so by our own rule this is a narrow fail. On 2016–2022 it was flat again.
3. **Verdict: not confirmed.** It stays a reasonable, cheap long-run tilt for the stock part of the book (grade
   B), not a proven way to beat the market. No change to any trading.

## Verdict: ❌ FAIL (narrowly, on B2 only). SCV-1 stays grade **B**

| Bar (prereg §7), 1990-07 → 2015-12, tilt 25% | Result | Pass |
|---|---|---|
| B1 CAGR excess > 0 in ≥ 3 of 4 disjoint regions | **4 / 4** (+0.67, +0.65, +0.65, +0.78 pp) | ✅ |
| B2 Pooled t ≥ 2.0 (equal-weight average monthly difference, 4 regions) | **t 1.96** (+0.67 pp/yr) | ❌ |
| B3 No region below −1.0 pp/yr | worst +0.65 pp | ✅ |
| B4 Developed ex-US CAGR excess > 0 | **+0.90 pp** (t 1.81) | ✅ |

**Fresh-only reading (report, no bar; North America overlaps the US sample already seen):** Europe, Japan and
Asia-Pacific ex Japan positive 3 of 3, pooled +0.64 pp/yr, **t 1.71**.

## Per region (tilt 25%, net; Sharpe = excess of the US T-bill)

| Region | Blend CAGR | Market CAGR | Excess | t | Sharpe blend / mkt | Max DD blend / mkt | Years won |
|---|---|---|---|---|---|---|---|
| Europe | 7.74% | 7.06% | +0.67 pp | 1.45 | 0.359 / 0.320 | −59.7% / −59.0% | 13 / 26 |
| Japan | 1.48% | 0.83% | +0.65 | 1.21 | 0.037 / 0.004 | −59.0% / −58.2% | 14 / 26 |
| Asia Pacific ex Japan | 9.79% | 9.15% | +0.65 | 1.04 | 0.418 / 0.391 | −61.6% / −60.1% | 15 / 26 |
| North America (≈ US, not fresh) | 10.19% | 9.41% | +0.78 | 1.63 | 0.535 / 0.492 | −52.1% / −51.1% | 17 / 26 |
| **Developed ex-US** (aggregate) | 5.93% | 5.04% | **+0.90** | 1.81 | 0.263 / 0.210 | −55.2% / −56.0% | 15 / 26 |

"Years won" counts calendar years (1990 is July–December only).

**Subperiods (excess, pp/yr):**

| Region | 1990-07 → 2002 | 2003 → 2015 | DEV 2016–22 (report only) |
|---|---|---|---|
| Europe | +0.62 (t 0.67) | +0.73 (t 1.53) | +0.46 |
| Japan | −0.13 | +1.50 (t 2.24) | +0.29 |
| Asia Pacific ex Japan | +0.34 | +0.96 | −0.43 |
| North America | +1.28 | +0.31 | −0.27 |
| Developed ex-US | +0.82 | +0.97 (t 1.83) | +0.30 |
| Pooled 4 regions | | | **+0.03 (t 0.07)** |

**Report-only checks (Developed ex-US)**
- Plateau: 15% tilt +0.54 pp (t 1.81), 35% tilt +1.24 pp (t 1.82); Sharpe above the market's at both.
- Stress (sleeve fee 0.40%/yr ≈ AVDV/DLS-like, rebalance 20 bps, 2× internal cost): +0.77 pp (t 1.54).
- The sleeve alone, net: +3.30 pp/yr over the market (t 1.85), max DD −52.7% vs −56.0%. Regions: +1.7 to +2.5 pp.
- Rebalance tax at 15% (taxable account): 0.04–0.18 pp/yr by region.
- Drawdowns: the blend's worst drawdown was within ±1.5 pp of its market's in every region.

## What it means

- **Direction confirmed, strength not.** The sign is pervasive: positive in every region, both halves of the
  sample in 4 of 5 series (Japan 1990–2002 flat), at both plateau neighbours and under stress. That fits
  Fama-French (2012) value-in-small-stocks evidence. But a 25% tilt dilutes a 2–3 pp/yr premium to about 0.7 pp,
  and 25 years cannot tell that apart from zero (t 1.96 pooled; 1.71 on the fresh regions only).
- **No re-test.** The bar was set in advance and missed by 0.04 of a t. Under §6 this is a FAIL; the window is
  now seen and cannot be re-used for this idea with a different bar or region set.
- **Post-2015 is flat again** (pooled DEV +0.03 pp, report only), the same pattern as SCV-1's US DEV result.
- For the bot: unchanged. SCV-1 remains an **equity-leg tilt choice** [B] that may be held for long-run
  diversification reasons, never claimed as "beats SPY". The only remaining unseen evidence is forward paper data.

## Limitations

- French international regions start 1990-07 (Bloomberg data), so 25.5 years per region. Regions are
  correlated; the pooled t uses the average monthly difference, so the correlation is in its standard error.
- The regional market includes the sleeve; it stands in for VEA/IEFA-type funds. Fees and internal costs are
  the SCV-1 (US) schedule; international small caps trade wider, which the stress run covers only roughly.
- North America is mostly the US, already seen in SCV-1 (1990–2015 overlaps its post-publication window).
- Currency: USD returns (French's convention); no hedging cost or FX effect is modelled beyond that.
- 13 configurations were run (all logged). Free parameter: the tilt only (0.25, from SCV-1); nothing new.
