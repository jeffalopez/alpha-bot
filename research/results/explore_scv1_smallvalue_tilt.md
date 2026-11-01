# SCV-1 results: 75% market + 25% small-cap value, annual rebalance, 1926–2015 (EXPLORATION, 2026-11-01)

Prereg: `research/prereg/explore_scv1_smallvalue_tilt.md` (commit 743a93b, before any result). Runner:
`scripts/explore_scv1_smallvalue_tilt.py` (commit 03c5c8e), run once with `--log`; full output in
`research/results/explore_scv1_smallvalue_tilt.json`. Registry: 7 rows, `strategy = scv_tilt`,
`kind = exploration`, monthly returns saved (registry N after the run: 473). Data: Ken French
`6_Portfolios_2x3` (SMALL HiBM, value-weighted), `25_Portfolios_5x5`, `F-F_Research_Data_Factors` (CRSP vintage
202609 for the portfolio files) and the French daily market for crash dating. Primary statistics stop at
2015-12 (asserted). DEV 2016–2022 is report-only. Nothing from 2023 on was loaded.

## Plain English (for Jeff)

1. **Over 90 years, putting a quarter of the stock money into small "cheap" companies beat the plain market by
   about 1.2 percentage points a year, after fees and trading costs.** It won in 7 of 9 decades and had about
   the same worst crash.
2. **The edge got smaller and noisier after it became famous in 1993:** about +0.9 pp a year, which is within
   luck (t 1.45). It lost in 2006–2015, was flat in 2016–2022, and the real funds have trailed SPY since 2016.
3. **Verdict: a pass on the history test, not a proven way to beat SPY.** It is a reasonable, cheap long-run
   tilt for the stock part of the book. It is not a reason to expect to beat SPY in any given 10 years.

## Verdict: ✅ PASS (exploration; every pre-set bar met). Grade **B** (long history, net; not confirmed after publication)

| Bar (prereg §7) | Result | Pass |
|---|---|---|
| B1 Sharpe (excess of T-bill) ≥ market's, 1926-07 → 2015-12 | 0.442 vs 0.412 | ✅ |
| B2 CAGR ≥ market + 0.50 pp | 10.95% vs 9.74% (**+1.22 pp**, t 3.34) | ✅ |
| B3 ≥ 6 of 9 decades with positive excess | **7 / 9** | ✅ |
| B4 Post-publication 1994–2015 excess ≥ 0 | **+0.88 pp** (t 1.45) | ✅ |
| B5 Max DD ≥ market's − 5 pp | −84.7% vs −83.7% (1 pp deeper) | ✅ |
| B6 Plateau 15% / 35% (B1, scaled B2, B4) | 15%: +0.75 pp, Sharpe 0.433, post-pub +0.54; 35%: +1.66 pp, 0.450, post-pub +1.19 | ✅ |

Settings (frozen): sleeve fee 0.25%/yr, market leg and benchmark 0.09%/yr, sleeve internal trading cost 0.30
one-way turnover × 100 / 75 / 50 / 37 bps per side by era (0.60 → 0.22%/yr), our December rebalance at 10 bps per
side on the traded fraction (≈ 4.4% of the book a year).

## Subperiods (tilt 25%, net)

| Window | Blend CAGR | Market CAGR | Excess | t | Sharpe blend / mkt | Max DD blend / mkt |
|---|---|---|---|---|---|---|
| 1926-07 → 2015-12 | 10.95% | 9.74% | +1.22 pp | 3.34 | 0.442 / 0.412 | −84.7% / −83.7% |
| 1926-07 → 1963-06 (hand-collected book data) | 10.35% | 9.41% | +0.94 | 1.76 | 0.452 / 0.452 | −84.7% / −83.7% |
| 1963-07 → 2015-12 (Compustat era) | 11.38% | 9.97% | +1.41 | 3.67 | 0.461 / 0.386 | −52.5% / −50.4% |
| **1994 → 2015 (post-publication)** | 9.86% | 8.98% | **+0.88** | 1.45 | 0.520 / 0.475 | −52.5% / −50.4% |
| DEV 2016 → 2022 (report only) | 11.26% | 11.23% | +0.02 | 0.15 | 0.634 / 0.658 | −25.3% / −24.9% |

| Decade | Excess (pp/yr) | | Decade | Excess (pp/yr) |
|---|---|---|---|---|
| 1926-07 → 1935 | +0.17 | | 1976–85 | +3.50 |
| 1936–45 | +3.04 | | 1986–95 | +0.14 |
| 1946–55 | −0.14 | | 1996–2005 | +2.53 |
| 1956–65 | +1.10 | | 2006–15 | **−0.51** |
| 1966–75 | +1.22 | | | |

Two of the seven winning decades are within ±0.2 pp (1926–35, 1986–95), so at a ±0.25 pp "clearly positive"
threshold the count would be 5 of 9 (not a bar; reported for honesty). Calendar years: the blend beat the market in
56 of 90.

**Report-only checks**
- Stress (rebalance 20 bps, 2× internal cost): +1.08 pp full, +0.80 pp post-1993.
- Other small-value definitions (5×5 sorts, same costs): micro value `ME1 BM5` +1.72 pp (post-1993 +1.29), not
  investable at these costs; `ME2 BM5` +1.37 pp (post-1993 +0.63, t 1.01).
- The sleeve alone, net: 13.71% vs 9.74% CAGR (+3.97 pp), vol 28.5% vs 18.6%, max DD −89%. About 0.2 pp of the
  blend's +1.22 is rebalancing (diversification) return beyond 25% × the sleeve's excess.

## Crash episodes (R8 method: θ = 20% bears dated on the French daily market, mapped to month-ends)

DD ratio = blend drawdown ÷ market drawdown over the bear (monthly). 28 bears 1929–2011. **Median ratio 1.08;
the blend lost more than the market in 19 of 28** (median 1.11 before 1946, 1.04 after), typically 1–4 pp more.
It lost clearly less only in 1981–82 (0.78) and 2000–01 (0.68), when value stocks were cheap going in. Worst:
1932-09 → 1933-02 (1.37). The 12-month rebound after the trough was larger than the market's in 20 of 28.

| Bear (daily dates) | Daily depth | Market DD (monthly) | Blend DD | Ratio | 12-m rebound mkt / blend |
|---|---|---|---|---|---|
| 1929-09 → 1929-11 | −44% | −33% | −33% | 1.00 | −22% / −25% |
| 1930-04 → 1930-12 | −44% | −39% | −44% | 1.12 | −44% / −46% |
| 1931-02 → 1931-06 | −32% | −27% | −29% | 1.08 | −66% / −66% |
| 1931-06 → 1931-10 | −42% | −33% | −35% | 1.07 | −27% / −20% |
| 1931-11 → 1932-07 | −57% | −53% | −52% | 0.99 | +73% / +101% |
| 1932-09 → 1933-02 | −36% | −29% | −40% | 1.37 | +101% / +142% |
| 1933-07 → 1933-10 | −29% | −18% | −23% | 1.30 | +6% / +4% |
| 1934-02 → 1934-07 | −25% | −19% | −23% | 1.23 | +32% / +30% |
| 1937-03 → 1938-03 | −51% | −50% | −55% | 1.11 | +35% / +32% |
| 1938-11 → 1939-04 | −22% | −15% | −17% | 1.20 | +21% / +24% |
| 1940-04 → 1940-06 | −26% | −22% | −25% | 1.12 | +6% / +10% |
| 1940-11 → 1942-04 | −26% | −23% | −23% | 0.98 | +61% / +81% |
| 1946-05 → 1947-05 | −28% | −24% | −27% | 1.10 | +23% / +27% |
| 1957-07 → 1957-10 | −21% | −14% | −15% | 1.07 | +32% / +36% |
| 1961-12 → 1962-06 | −28% | −23% | −22% | 0.96 | +30% / +32% |
| 1966-02 → 1966-10 | −20% | −16% | −17% | 1.09 | +26% / +35% |
| 1968-11 → 1970-05 | −37% | −30% | −32% | 1.06 | +36% / +39% |
| 1973-01 → 1974-10 | −48% | −47% | −44% | 0.95 | +27% / +28% |
| 1981-08 → 1982-08 | −20% | −15% | −12% | 0.78 | +48% / +55% |
| 1987-08 → 1987-12 | −33% | −30% | −30% | 1.01 | +18% / +21% |
| 1990-07 → 1990-10 | −21% | −17% | −19% | 1.15 | +39% / +41% |
| 1998-07 → 1998-10 | −22% | −17% | −19% | 1.10 | +26% / +21% |
| 2000-03 → 2001-04 | −32% | −26% | −18% | 0.68 | −10% / −0% |
| 2001-05 → 2001-09 | −27% | −17% | −16% | 0.94 | −18% / −12% |
| 2002-03 → 2002-10 | −32% | −28% | −26% | 0.95 | +24% / +33% |
| 2007-10 → 2008-11 | −51% | −41% | −41% | 1.01 | +27% / +27% |
| 2009-01 → 2009-03 | −27% | −17% | −20% | 1.16 | +52% / +60% |
| 2011-04 → 2011-10 | −20% | −18% | −20% | 1.11 | +15% / +15% |

**Reading:** the tilt is not a crash shield. It adds a little crash depth in most bears and recovers faster.
That is the risk-premium story (paid for bad-times losses), not a free lunch.

## Tax drag (annual rebalance, taxable account)

Model (prereg §7): average-cost basis per leg, December sales taxed at 15% long-term. **Realized-gain tax ≈ 0.23
pp/yr of the portfolio (1926–2015), 0.25 pp/yr in 1994–2015**, because each December the winning leg is trimmed.
That is about a fifth of the full-period edge and **over a quarter of the post-1993 edge (+0.88 → ≈ +0.63 pp)**.
Small-value funds also yield a bit more than SPY (on the order of 0.3–0.5 pp), which on a 25% sleeve costs only
about 0.02 pp/yr more at 15%. Ways to cut the drag: hold the tilt in a tax-advantaged account (drag ≈ 0), or
rebalance with new cash and dividends instead of sales. Not modeled: state tax, wash sales, short-term lots.

## Implementation: US-listed small-value ETFs (facts checked 2026-11-01 by web search; re-verify by 2027-05-01)

| Fund | Type | Inception | Expense ratio | Live record vs SPY (already seen, evidence map 2026-11; runs into the holdout, **not new evidence**) |
|---|---|---|---|---|
| AVUV (Avantis) | active, small value + profitability screen | 2019-09-24 | 0.25% | −0.36 pp/yr (7 y); vs IWN +4.8 (t 2.05); max DD −49% vs −34% |
| DFSV (Dimensional) | active, small value | 2022-02 | 0.22–0.31% (sources disagree; check the issuer page) | −2.6 pp/yr (4.7 y) |
| VBR (Vanguard) | index, CRSP US Small Cap Value (includes mid caps, milder tilt) | 2004-01 | 0.05–0.07% (sources disagree) | not in the evidence map; not computed (it would be holdout-contaminated) |
| IJS (iShares) | index, S&P SmallCap 600 Value | 2000-07-24 | 0.18% | not in the evidence map; not computed |
| DFSVX (DFA mutual fund, reference) | active | 1993-03 | ≈ 0.30% | +0.76 pp/yr over 33.7 y (t 0.59); −3.1 pp/yr since 2016; max DD −67% vs −55% |

- The 0.25% fee in this test matches AVUV. VBR is cheaper but holds bigger, less-value stocks, so expect a
  smaller premium. AVUV and DFSV add profitability screens that the French sleeve does not have.
- The **only** evidence for implementation is the 1926–2015 French test plus the DFSVX record (34 years, t 0.6,
  already seen). AVUV and DFSV are too young to tell skill from luck.

## What it means

- The long-run small-value premium survives realistic ETF fees and costs at a 25% tilt, in a wide plateau
  (15–35%), and the full-sample t of 3.3 clears the Harvey-Liu-Zhu t > 3 hurdle. It is one of very few
  "beats the market net" results in this repo's own testing, and it is consistent with Fama-French and
  Davis-Fama-French.
- **But the part we care about (after 1993) is weak:** +0.88 pp at t 1.45, the last decade negative, DEV flat,
  live funds behind SPY since 2016. That fits the decay evidence in `research/topics/strategy-evidence.md`
  (McLean-Pontiff −58% after publication; HML +0.2%/yr 2016–2026). After tax in a taxable account the
  post-1993 edge is about +0.6 pp.
- **Taking it further:** this is exploration, so it is not deployable as is. A confirmation would need data we
  have not seen. Candidates: Fama-French *international* 2×3 size/value portfolios (developed ex-US, 1990–2015),
  and forward paper trading. 2023+ cannot be used: the evidence map has already shown the live funds' records.
  Sensibly, it is an **equity-leg tilt choice** (which stock ETF to hold), not a new strategy slot.

## Limitations

- French's market (all CRSP stocks) stands in for the S&P 500 and SPY. The two differ slightly, and the market
  includes the small-value sleeve itself.
- French SMALL HiBM = below-NYSE-median size, top 30% B/M, value-weighted, formed each June. It is a paper
  portfolio. No fund held it before 1993, and costs before 1970 are guesses (100 bps per side).
- Pre-1963 book equity is hand-collected (Davis-Fama-French 2000). The 1926–63 excess (+0.94, t 1.76) is weaker
  than 1963–2015.
- Monthly data hide moves inside a month, so the crash ratios are on month-ends (the R8 monthly-proxy rule).
- The post-1993 window overlaps the DFSVX record that was already seen in aggregate, so it is not fully fresh.
- 7 configurations were run (all logged). Free parameter: the tilt only, fixed at 25% by the queue item.
