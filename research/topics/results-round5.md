# Results: round 5 (levered core exploration, R5-1 broad trend sleeve)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results)
> **Grade summary:** C / FAIL
> **Related slots:** slot5 R7-1 (successor)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): Our backtest results → Round 5 levered core, Round 5 broad trend sleeve.

### Round 5 (exploration): levered core portfolio, run once 2026-10-31: beats SPY only partially

**Information only. Leverage is a policy change Jeff hasn't approved; nothing here is deployable.**
Pre-registration: `research/prereg/round5_core_levered.md` (commit 29eae58, before the run). Code:
`backtest/leverage.py`, runner `scripts/round5_core_levered.py --log` (one run), report
`reports/leverage/round5_core_levered.md`. 11 registry rows: 9 trials (`exploration` / `stress`) and 2
`rerun`. Registry N = 165.

**Spec:** the registered R4-1 core (`CorePortfolio`, CASH, frozen FDM) levered by L = σ_SPY / σ_core
(trailing 252 days, set at month-ends, 0.10 band, **L capped at 2.0**, gross ≤ 2). (a) **Margin**: debit
at T-bill (FRED DTB3) + 2.6 pp, accrued daily on act/360; credit balance earns T-bills; 30% maintenance
on longs, with forced pro-rata selling back to 50% equity. (b) **2× ETF proxy**: only the SPY leg is
levered, through a synthetic SSO (2·r_SPY − r_T-bill − 0.89%/yr, daily reset) with the same capital;
other legs unlevered, no borrowing. 5 bps; longhist (Yahoo + DTB3). Sharpe uses rf = 0 (house
convention); "ex T-bill" = Sharpe of returns over T-bills.

| Window (5 bps) | Curve | CAGR | Sharpe | Sharpe ex T-bill | Vol | Max DD |
|---|---|---|---|---|---|---|
| **PRE_DEV 1993-01-29 → 2015** | (a) margin | **10.3%** | 0.79 | 0.59 | 13.6% | −28.5% |
| | (b) 2× ETF leg | 9.7% | 0.77 | 0.57 | 13.2% | −30.7% |
| | core, unlevered | 7.8% | 0.99 | 0.65 | 7.9% | −12.5% |
| | SPY | 8.9% | 0.55 | 0.41 | 18.9% | −55.2% |
| **R4-1 window 2007-02-28 → 2015** | (a) margin | **10.0%** | 0.74 | 0.70 | 14.3% | −19.7% |
| | (b) 2× ETF leg | 9.4% | 0.72 | 0.68 | 13.8% | −22.7% |
| | core | 6.4% | 0.82 | 0.74 | 8.0% | −10.2% |
| | SPY | 6.6% | 0.40 | 0.38 | 21.7% | −55.2% |
| **DEV 2016–2022** | (a) margin | 10.5% | 0.80 | 0.72 | 13.7% | −21.8% |
| | (b) 2× ETF leg | 10.4% | 0.81 | 0.73 | 13.3% | −20.7% |
| | core | 6.7% | 0.90 | 0.75 | 7.5% | −11.3% |
| | SPY | **11.6%** | 0.67 | 0.61 | 19.0% | −33.7% |

PRE_DEV at 10 bps: (a) 10.1% / 0.77 / −28.9%, (b) 9.5% / 0.75 / −31.1%. Margin diagnostics: mean L 1.69
(PRE_DEV) / 1.79 (2007+) / 1.83 (DEV), but **mean gross only 1.27–1.34**, because the core holds ~25–35%
T-bills inside its sleeves and L multiplies only the risky part. Max gross 2.01–2.04 (drift between
trades), minimum equity / LMV 0.49–0.50, **no margin call in any window**. Financing cost (all debit
interest) 1.1–1.3% of equity per year. In (b), the mean SSO weight is 0.33–0.41.

**Margin stress, 1980–2022** (full longhist history from the core's first decision, 1980-01-30; a
rehearsal, not logged):

| Episode | (a) margin ret / max DD / worst day | (b) 2× ETF | Core | SPY | (a) L, gross at start | (a) min equity/LMV | Fall that would trigger a call (start → min) |
|---|---|---|---|---|---|---|---|
| 1987-08-25 → 12-04 | −20.8% / −22.3% / −12.1% | −20.8% / −22.3% | −18.1% / −20.4% | −32.9% / −33.1% / −20.5% | 1.10, 0.87 | 1.15 (no loan) | never (no loan) |
| 2007-10-09 → 2009-03-09 | −17.2% / −19.7% / −2.4% | −21.7% / −22.7% | −8.3% / −10.2% | −54.8% / −55.2% / −9.8% | 1.58, 1.55 | 0.64 | −49% → −48% |
| 2020-02-19 → 03-23 | −19.1% / −21.8% / −5.2% | −19.6% / −20.7% | −9.8% / −11.3% | −33.4% / −33.7% / −10.9% | 2.00, 1.80 | 0.54 | −37% → −35% |

Full 1980–2022: (a) 10.6% / Sharpe 0.78 / −28.5%, (b) 10.2% / 0.76 / −30.7%, core 8.3% / 0.94 / −20.4%,
SPY 10.4% / 0.64 / −55.2%. Zero margin calls and no wipe-out in 43 years.

**Pre-committed reading: NO, only partially.** (a) beats SPY on CAGR **and** Sharpe on PRE_DEV 1993–2015
(+1.4 pp CAGR, Sharpe 0.79 vs 0.55, half the drawdown), but **not on DEV** (CAGR 10.5% vs 11.6%; Sharpe
is still higher, 0.80 vs 0.67, and the drawdown smaller, −21.8% vs −33.7%). The rule needed both.

**Plain English:**
- Borrowing to scale the core up makes it *safer than SPY* (lower vol, about half SPY's worst drop),
  and it earned *more* than SPY in 1993–2015, a period with two −50% crashes. In 2016–2022, a strong bull
  market, it earned about 1 pp/yr *less* than SPY.
- The financing is real but isn't the main reason. The spread part (2.6 pp on the borrowed ≈ 25–35% of
  equity) costs about 0.7 pp/yr in PRE_DEV and 0.9 pp/yr in DEV. Even borrowing at the T-bill rate with
  no spread would have left DEV about 0.2 pp short of SPY (arithmetic from the reported drag, not a
  backtest). The bigger limit is the 2.0 cap on
  L: the core is so low-vol (≈ 8%) that matching SPY's vol needs ≈ 2.3–2.5×, so the levered core ran at
  ≈ 13.5% vol, not SPY's 19%. It's a higher-Sharpe, lower-vol portfolio. It isn't an "SPY-risk" one.
- **The 2× ETF route gives almost the same answer without a margin loan** (−0.1 to −0.6 pp CAGR vs
  margin). It can't get a margin call, but it carries the same crash exposure through the fund (1987:
  −20.8%, like margin).
- **Margin-call risk was small at this sizing.** The worst case was COVID: it entered at gross 1.8, and a
  one-day fall of ≈ 35% in the long book would have been needed for a call, against an actual worst day of
  −5.2%. In 1987 the strategy held no loan (calm markets had already pushed L to 1.1, and the trend
  sleeve held cash). Caveats: the trend and vol rules had already de-risked before these crashes.
  A 1987-style gap from a calm, fully levered start (gross 2 → a −28.6% one-day fall triggers a call) is
  the scenario to fear, and it didn't occur in the sample.

**Limitations:**
- One spec, no plateau. L cap = 2 was frozen, so the result can't say what 2.5× would have done (that
  needs portfolio margin, which isn't Reg T).
- Margin rate fixed at T-bill + 2.6 pp over 1980–2022. Real retail spreads were wider before ~2010 (an
  optimistic assumption for (a)).
- The synthetic SSO has no tracking error and charges the 0.89% fee from 1980 (SSO launched 2006).
  Pre-1993 SPY is VFINX NAV (no intraday gaps), so the open-gap check is weak before 1993.
- Liquidation is pro rata at the next open with 5 bps. A real broker can liquidate intraday at worse
  prices. Taxes are ignored (higher turnover and interest deductibility both matter in a taxable account).
- The DEV result was seen for the unlevered core, and the ex-post vol-matched SPA had previewed the
  frictionless direction (Round 4). The same R3-2 caveats apply: a secular bond bull, with 2022 as the
  only stock-bond-down year.
- **Decision (Claude):** no proposal to Jeff. The pre-committed answer is NO, and the case for margin is
  "lower risk at roughly SPY's return", not "beats SPY". Margin stays off. If Jeff ever wants a
  higher-return version of the core, the 2× ETF route is the one to consider first (no margin account, no
  call risk), and it would need its own confirmation pre-registration and holdout look.

### Round 5: R5-1 `broad_trend_sleeve` (33 ETFs, 9 groups), run once 2026-10-31: ❌ FAIL

Pre-registration: `research/prereg/round5_broad_trend.md` (commit dc88559, before any run; code
committed de9bb41 before the run). Code: `strategies/round5.py`; runner `scripts/round5_trials.py`
(one run, `--log`). **The question:** does more *breadth* help the diversifying trend sleeve
(Grinold-Kahn IR ∝ IC·√breadth; Hurst-Ooi-Pedersen: trend Sharpe rises with the number of
markets)? Same trend rule and parameters as R3-2 (1/3/6/12-month return vs T-bills, 63-day vol),
on 33 US-listed ETFs in 9 groups: US equity (SPY, QQQ, IWM, MDY), international developed (EFA, EWJ,
EWG, EWU, EWC, EWA), emerging (EEM, EWZ, FXI), the nine original sector SPDRs, real estate (VNQ),
Treasuries (SHY, IEF, TLT, TIP), credit (LQD, HYG), commodities (GLD, SLV, DBC) and USD (UUP).
Weights: Carver handcrafting on vol-normalized assets, so every group carries the same standalone
risk, inverse 63-day vol within a group, and the weight of any "off" ETF goes to T-bills. Data:
longhist Yahoo, `extend=False` (no proxies needed). **30 registry rows: 12 trials + 18 `rerun`
comparators** (R3-2 sleeve, R3-2 blend, B1 on identical windows), all with daily returns saved;
registry N = 168.

**Inceptions (Yahoo first bars, checked before registration):** every requested ETF starts before
the 2007-06 cutoff, so none was dropped. SPY 1993-01-29, MDY 1995-05-04, EWJ/EWG/EWU/EWC/EWA
1996-03-18, XL* 1998-12-22, QQQ 1999-03-10, IWM 2000-05-26, EWZ 2000-07-14, EFA 2001-08-27,
SHY/IEF/TLT/LQD 2002-07-30, EEM 2003-04-14, TIP 2003-12-05, VNQ 2004-09-29, FXI 2004-10-08,
GLD 2004-11-18, DBC 2006-02-06, SLV 2006-04-28, UUP 2007-03-01, HYG 2007-04-11 (IYR 2000-06-19 also
qualified; VNQ was preferred for its lower fee). UUP becomes eligible at the 2008-02-29 month-end and
HYG at 2008-04-30. No calendar gaps. Zero-volume bars appear only before 2004 (EWC, EWU, EWZ, EWA).
**Alpaca cross-check, DEV** (22 added ETFs, `longhist_checks.py crossval --fetch`): CAGRs agree
within ±12 bp/yr except **XLF**, where Alpaca's adjusted bars miss the 2016-09-19 XLRE spin-off
(a fake −17.8% day, −282 bp/yr). Alpaca also has a bad **EWA** print on 2019-03-06 (+10.0%, then
−9.3%). Yahoo is right in both cases (see Long price history).

**Results** (rf = 0; PRE_DEV = 2008-01-02 → 2015-12-31, DEV = 2016-01-04 → 2022-12-30):

| Window, bps | Broad sleeve CAGR / Sharpe / vol / DD | R3-2 sleeve | Broad blend | R3-2 blend | B1 |
|---|---|---|---|---|---|
| PRE_DEV, 5 | 3.4% / **0.839** / 4.1% / **−5.0%** | 4.0% / 0.679 / 6.1% / −9.2% | 5.1% / 0.703 / 7.4% / −11.2% | 5.9% / **0.748** / 8.0% / −13.6% | 7.7% / 0.598 / 14.1% / −30.4% |
| PRE_DEV, 10 | 3.2% / **0.800** / / −5.0% | 3.8% / 0.645 / / −9.2% | 4.9% / 0.682 / / −11.4% | 5.7% / 0.726 / / −13.7% | 7.6% / 0.590 / / −30.6% |
| PRE_DEV, 20 | 2.9% / 0.723 / / −5.0% | 3.4% / 0.576 | 4.6% / 0.640 | 5.3% / 0.684 | 7.3% / 0.572 |
| DEV, 5 | 2.8% / **0.902** / 3.1% / −6.1% | 3.5% / 0.748 / 4.8% / −6.3% | 5.4% / 0.865 / 6.3% / −10.9% | 6.6% / 0.902 / 7.4% / −11.2% | 9.6% / 0.755 / 13.3% / −19.5% |
| DEV, 10 / 20 | 0.841 / 0.716 | 0.702 / 0.609 | 0.838 / 0.784 | 0.877 / 0.829 | 0.745 / 0.725 |

SPY B&H: PRE_DEV Sharpe 0.40, max DD −51.9%; DEV 0.67, −33.7%. Turnover per year: broad 3.3
(PRE_DEV) / 3.9 (DEV), R3-2 sleeve 4.2 / 4.5, broad blend 3.1 / 3.5, R3-2 blend 3.5 / 3.6.

**Correlations (daily, 5 bps):** broad vs B1 **0.588** PRE_DEV (monthly 0.540) and 0.655 DEV. R3-2
sleeve vs B1 0.144 and 0.301. Broad vs SPY 0.375 and 0.578. Broad vs R3-2 sleeve 0.684 and 0.645.

**Bars:**

| # | Bar | Result | |
|---|---|---|---|
| 1 | PRE_DEV Sharpe ≥ R3-2 + 0.05 at 5 and 10 bps | 0.839 vs 0.729; 0.800 vs 0.695 | ✅ |
| 2 | PRE_DEV max DD ≤ R3-2's + 3 pp | −5.0% vs −12.2% (both costs) | ✅ |
| 3 | Correlation with B1 < 0.5 | **0.588** | ❌ |
| 4 | Speed limit, absolute, 10 bps | 0.079 vs 0.220 (DEV 0.125 vs 0.241) | ✅ |
| 5 | DEV Sharpe ≥ R3-2's − 0.10 | 0.902 vs 0.648 | ✅ |
| S | Secondary: blend Sharpe > R3-2 blend's (PRE_DEV 5 and 10), DEV ≥ −0.10 | 0.703 vs 0.748; 0.682 vs 0.726; DEV 0.865 vs 0.802 | ❌ |

**Verdict: ❌ FAIL** on bar 3. The secondary blend comparison also fails. No re-run, no variants
(prereg §5).

**Reported gates (not bars):** SPA vs SPY on excess returns over the family {broad, broad blend,
R3-2 sleeve, R3-2 blend, B1}: p(SPA_c) = 1.00 on PRE_DEV and on DEV, because every member has a
negative mean excess (broad −5.4%/yr PRE_DEV). Vol-matched: p = 0.069 on PRE_DEV (best = R3-2 blend,
t 2.0; broad t 1.4) and 0.150 on DEV. PSR(excess vs SPY) is 0.23 PRE_DEV and 0.07 DEV. DSR
(registry) ≈ 0.001. Carver ×0.75 haircut Sharpe 0.63.

**Group contributions (broad sleeve, 5 bps):**

| Group | Mean capital PRE_DEV / DEV | Share of base "on" | Return contribution %/yr PRE_DEV / DEV | Variance share PRE_DEV / DEV |
|---|---|---|---|---|
| US equity | 4.6% / 4.3% | 76% / 75% | +0.38 / +0.42 | 17% / 17% |
| Intl developed | 2.9% / 3.7% | 56% / 63% | −0.03 / +0.07 | 13% / 11% |
| Emerging | 2.2% / 2.2% | 53% / 58% | −0.01 / +0.11 | 12% / 9% |
| US sectors | 4.8% / 4.3% | 76% / 78% | +0.42 / +0.38 | 15% / 14% |
| Real estate | 3.9% / 4.0% | 75% / 67% | +0.47 / +0.11 | 16% / 14% |
| Treasuries | 35.2% / 20.3% | 89% / 51% | +0.84 / +0.35 | 3% / 4% |
| Credit | 12.9% / 10.9% | 80% / 67% | +0.85 / +0.38 | 11% / 17% |
| Commodities | 2.8% / 3.2% | 48% / 59% | +0.24 / +0.26 | 9% / 7% |
| USD | 6.5% / 9.4% | 52% / 58% | +0.12 / +0.40 | 5% / 7% |
| CASH (off weight) | 24.1% / 37.3% | | +0.09 / +0.51 | 0% |
| Total (residual = costs, open fills) | | | 3.44 / 2.82 (+0.08 / −0.17) | |

Equal *standalone* risk per group means **73% of the PRE_DEV variance came from the five
equity-like groups** (their composites correlate 0.84 with each other, and 0.79–0.99 with SPY).
SHY makes up 72% of the Treasury group's capital (inverse vol), so the Treasury group carries little
duration.

**Crisis returns (5 bps; 2008 is measured from the 2008-01-02 close):**

| Episode | Broad | R3-2 sleeve | Broad blend | R3-2 blend | B1 | SPY |
|---|---|---|---|---|---|---|
| 2008 | +1.7% | **+12.4%** | −7.8% | −5.3% | −21.6% | −36.3% |
| 2011 | +2.3% | +9.3% | +0.7% | +3.1% | −1.7% | +1.9% |
| 2011-07-07 → 10-03 | −2.5% | +3.6% | −8.6% | −7.3% | −15.2% | −17.5% |
| 2015 | −0.6% | −3.5% | 0.0% | −1.4% | +1.2% | +1.2% |
| 2015-08-10 → 09-29 | −1.7% | −2.0% | −4.1% | −4.7% | −7.9% | −9.1% |
| 2018-Q4 (10-01 → 12-31) | −1.6% | −2.8% | −5.3% | −6.7% | −11.7% | −13.5% |
| 2018-09-20 → 12-24 | −1.8% | −2.9% | −6.6% | −8.2% | −14.9% | −18.7% |
| 2020 | +1.5% | +6.6% | +4.6% | +8.7% | +9.5% | +18.3% |
| COVID 2020-02-19 → 03-23 | −4.8% | −0.5% | −10.5% | −9.6% | −19.1% | −33.4% |
| 2022 | −0.1% | −0.5% | −5.5% | −7.6% | −15.5% | −18.2% |
| 2022-01-03 → 10-12 | +0.9% | −0.6% | −6.1% | −9.2% | −18.8% | −24.1% |

**Diagnostics (descriptive, same run, nothing logged):**
- **Breadth added no independent bets.** The participation ratio of the correlation-matrix
  eigenvalues (an "effective number of bets") is 2.83 for R3-2's 6 ETFs vs 2.68 for all 33 ETFs (2.72
  for the 9 group composites) on 2008-05 → 2015, and 3.27 vs 3.20 (2.91) on DEV. The fundamental law's
  breadth counts *independent* bets, and the 27 added ETFs are mostly more equity beta.
- **The rf = 0 convention flatters a half-cash book.** Sharpe on returns *in excess of T-bills*:
  broad 0.780 vs R3-2 sleeve 0.639 on PRE_DEV (the gain holds, +0.14), but 0.546 vs 0.516 on DEV
  (+0.03, vs +0.15 at rf = 0). The broad sleeve holds 24% CASH plus about 25% SHY on PRE_DEV (37%
  and about 14% on DEV).
- A real-data truncation check (2008-02, 2008-09, 2008-10, 2011-08, 2015-08, 2018-12, 2020-03,
  2022-06) is clean. B1's weights on the extend=False panel equal those on the registered
  extend=True panel from 2007 on (max difference 3e-15).

**Honest reading:**
- **The breadth hypothesis failed in the way bar 3 was written to catch.** Equal risk per group,
  with 5 of 9 groups equity-like, moves the sleeve's risk from bonds, gold and commodities to equity
  trend: correlation with B1 goes from 0.14 to 0.59. A sleeve meant to diversify B1 now mostly
  repeats it.
- The standalone Sharpe gain (+0.16 PRE_DEV, about +0.14 net of T-bills) is real on this window. But
  it doesn't come from breadth. It comes from a lower-vol mix of short Treasuries and credit (LQD/HYG
  contributed as much as all Treasuries) with smaller drawdowns. Where the bot needs the sleeve,
  inside the B1 blend and in fast equity crashes, it is **worse**: blend 0.703 vs 0.748, 2008 −7.8% vs
  −5.3%, COVID −10.5% vs −9.6%. Its crisis alpha shrank (2008 +1.7% vs +12.4%, 2011-08 −2.5% vs
  +3.6%) because Treasuries get 1/9 of the risk budget instead of R3-2's 1/3 (IEF + TLT), mostly as
  SHY, and gold 1/27 instead of 1/6. It did better in the slow
  2022 bear (+0.9% vs −0.6%), where USD (+2.1 points in 2022) did the work.
- **Decision:** the R3-2 sleeve stays as the trend sleeve in R4-1 / R3-2. Nothing in the paper
  slots changes.
- Side finding for R3-2: its Sharpe from 2008-01 is 0.679 vs 0.817 from 2007-02. The first 11
  months (gold and the H2-2007 bond rally) are worth 0.14 of Sharpe, so R3-2's registered window was
  a favorable start.
- **Lessons for any future breadth idea** (each would be a new pre-registration; PRE_DEV 2008–2015
  and DEV have now been seen for these ETFs, so neither can be the evidence): (i) nest the groups
  (one equity super-group with country/sector sub-groups) so breadth diversifies *within* the equity
  bet instead of adding to it; (ii) count effective bets, not tickers, before expecting the
  fundamental law to help; (iii) the return sources that would add real breadth (currency long/short,
  commodity sectors, short trend legs) mostly aren't available long-only in US ETFs.
- Limitations: an 8-year PRE_DEV window with one credit recovery and a secular bond bull; the
  group taxonomy and VNQ-over-IYR are judgment calls; the ETF menu was chosen in 2026 (all 33 still
  trade, so it has mild survivorship); 33 positions of about 1% each need fractional shares in a
  small account; Sharpe uses rf = 0 (see above).

**Crash rehearsal** (`scripts/stress_rehearsal.py --set round5`; `reports/stress/broad_trend_sleeve.md`,
`b1_broad_blend.md`; report only, not trials, nothing logged). Data: 1980–2022 on longhist
`extend=True`. Before ~1993 the sleeve is mostly an SPY/IWM trend book (VFINX/NAESX NAVs, plus QQQ
from 1985, TLT 1986, IEF/SHY 1991), and the rest enter at inception. Synthetic shocks hit all 23
equity-like ETFs. That is harsher than the round-4 rehearsals, which shocked only SPY and EFA, so
the shock rows aren't like-for-like with `b1_trend_blend.md`.

| Curve | Full CAGR / Sharpe (rf 0) / Sharpe (excess of T-bills) / Max DD | 1987 | 2000–02 | 2008 GFC | COVID | 2022 bear | p99 DD 1y / 3y |
|---|---|---|---|---|---|---|---|
| Broad sleeve (from 1981) | 7.1% / 1.24 / 0.54 / −13.7% | −9.2% | +16.8% | +4.9% | −4.8% | +0.9% | −14.0% / −16.6% |
| R3-2 sleeve (from 1981; recomputed here, descriptive) | — / 1.02 / 0.45 / — | | | | | | |
| Broad blend (from 1980) | 8.4% / 0.98 / 0.50 / −20.1% | −19.0% | −8.5% | −12.3% | −10.5% | −6.1% | −20.2% / −26.7% |
| R3-2 blend (round-4 report) | 8.7% / 0.96 / — / −21.4% | −19.6% | −9.1% | −11.6% | −9.6% | −9.2% | −20.8% / −27.2% |
| SPY | 10.2% / 0.62 / — / −55.2% | −32.9% | −47.2% | −54.8% | −33.4% | −24.1% | −38.9% / −49.1% |

- **rf = 0 again inflates the cash-heavy sleeves:** at 5–8% T-bill yields in 1980–2000, a book that's
  half T-bills and SHY earns a high rf-0 Sharpe without timing anything. In excess of T-bills, the
  broad sleeve is 0.54 vs R3-2's 0.45 over 1981–2022 (0.98 vs 0.75 on 1993–2015, 0.22 vs 0.16 on
  1980–92, 0.54 vs 0.52 on DEV). That's a standalone gain like the PRE_DEV one; it doesn't change
  the bar-3 failure.
- The blends are near-identical over 43 years (broad 0.98 vs R3-2 0.96, max DD −20.1% vs −21.4%).
  The broad blend lost less in 2022 (−6.1% vs −9.2%) and slightly more in 2008 and COVID. 1987 is
  still the worst episode for both.
- Equity gap shocks (all equity ETFs): −20% gap → sleeve −7.0 to −8.6% impact, blend −13.2 to −13.8%.
  Recovery after a −20% gap in 2017 took 652 sessions for the sleeve (SPY 476), because it de-risks and
  then re-enters slowly. Flash crashes on a fill day *helped* by +0.8 to +3.3% (month-end buys at
  the crashed open), the same open-fill caveat as round 4.
- Draft demotion bands (p99): sleeve −8.3% in a quarter, −14.0% in a year, −16.6% over three years.
  Blend −12.4% / −20.2% / −26.7%.
