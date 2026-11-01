# Evidence map, 2026-11: which routes to beating SPY long-only have *live* evidence?

**Date:** 2026-11-01 · **Author:** campaign agent D4 · **Re-verify by:** 2027-05-01 (fund records, fees, AUM) ·
**Status:** research only. No code, config, trials, or holdout were touched. No row was added to
`research/trials.csv`: the fund-record numbers below are measurements of public funds, not strategy trials.

**Goal being mapped:** beat SPY after costs and taxes, long-only, US-listed stocks and ETFs, no shorting, no margin
loan (leveraged and "capital-efficient" ETFs are allowed), $10k–$1M, fully automated.

**What counts as evidence here.** Only *live* records count: a fund's actual net-of-fee returns since launch, or a
published out-of-sample study. Backtests, index back-fills and vendor simulations are listed only as context and are
marked as such. Grades follow RESEARCH.md → *Research quality standard*:
- **A**: net, out of sample, survives multiple testing, more than one regime.
- **B**: real but regime-dependent or not confirmed out of sample.
- **C**: inside the noise, or no independent test.

---

## 0. How the live numbers were computed (reproducible)

- **Data.** Yahoo Finance chart API, daily, from each fund's first trade to **2026-10-30**. ETFs use `adjclose`.
  - Check on `adjclose`: total return rebuilt from raw close + dividend events (reinvested on the ex-date) matches it
    to within 0.02 pp/yr for SPY, NTSX, DBMF, DFSVX, DFLVX, AQMIX, ASFYX, PSTKX and AQRIX.
  - **Exception: PSLDX.** Yahoo's PSLDX series is corrupt (adjclose implies +69%/yr). It was replaced by Schwab's
    Morningstar-sourced figures (as of 2026-09-30).
  - The risk-free rate is ^IRX (13-week T-bill), lagged one day.
- **Metrics, per fund, on the overlapping window vs SPY total return:**
  - CAGR difference vs SPY ("excess", pp/yr).
  - t-stat of the mean daily active return: IR × √years.
  - Max drawdown, beta, and calendar 2022.
  - **Vol-matched excess:** the fund's excess-of-T-bill return scaled to SPY's vol over the same window, financed at
    T-bills, minus SPY's CAGR. This asks "would it have beaten SPY at SPY's risk?" It is the rf-financed matching rule
    from the 2026-11 audit (B-3).
- **"Stack replicas"** (§3) are frictionless daily-rebalanced combinations of *live* fund returns, financed at T-bills,
  for example SPY + 0.5×(IEF − rf). They show what the overlay idea earned before the wrapper's own costs. They are
  **informal and not trials**.
- **⚠️ Holdout caveat.** Every live record here runs into 2023–2026, the bot's locked holdout. These are public fund
  records, not tests of a bot candidate, but anyone reading this map has now seen how these ideas did in 2023+.
  So **2023+ cannot serve as independent evidence for any experiment chosen from this map.** Experiments must be
  judged on pre-2023 history (PRE_DEV gate, plus DEV and deep history as reports) and on forward paper trading,
  disclosed in each pre-registration's "results already seen" section.
- **Statistical power.** Live records are short. At a tracking error of 5%/yr, telling a +1%/yr edge from zero at
  t = 2 takes about (2 × 5 / 1)² = 100 years. Almost nothing below reaches t = 2. The live data mostly **rules
  ideas out** (large negative records) rather than proving them.

Scratch scripts (`live.py`, `stack.py`, `tr.py`) were run from the session scratchpad and not committed, because this
task allowed no code changes. Re-running is about 60 lines of pandas given the method above.

---

## 1. Summary table: every route, its best live evidence, and its priority

The priority score has four parts, each 1–5, for a total out of 20:
- **E**: strength of the live or out-of-sample evidence that it beats SPY after costs.
- **F**: fit to our constraints and goal (long-only, no margin loan, retail scale, automatable, "beat SPY").
- **N**: novelty vs `research/trials.csv`.
- **K**: cheapness, meaning complexity and data cost.

| # | Route | Best live evidence (net of fees, vs SPY) | Live length | Drawdown behaviour | Capacity at $10k–$1M | Grade (beats SPY) | Already tested by the bot? | E | F | N | K | **Score** |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | **Return stacking: 100% SPY + trend overlay** | Replica SPY + 1.0×(AQMIX − rf), 2010–26: **+3.2 pp/yr** (t 1.38); 0.5× overlay: +1.7 (t 1.38), DD −32% vs −34%. Live RSST (2023-09+): −0.9 vs SPY, and −6.7 vs its own SPY + DBMF replica (manager risk) | 16.8 y (overlay fund); 3.1 y (stack ETF) | Equal or slightly better than SPY; the overlay paid off in 2022 (AQMIX +35%) | Unlimited (ETFs) | **B−** | **No.** The trend sleeve exists (`etf_trend_sleeve` 25 rows, `broad_trend_sleeve` 12) but only *instead of* equity (core, blends), never stacked on top of 100% SPY | 3 | 5 | 5 | 4 | **17** |
| R2 | **Cost minimization** (VOO/IVV for SPY, SGOV for cash, fewer trades) | VOO vs SPY 16.1 y: **+0.04 pp/yr**; IVV vs SPY 26.4 y: +0.04 | 16–26 y | Identical | Unlimited | **A** (small) | No trial needed (implementation) | 5 | 5 | 3 | 5 | **18**\* |
| R3 | **Tax alpha** (lot ledger, HIFO, TLH, deferral; taxable accounts only) | No live account study found. Simulations: Chaudhuri-Burnham-Lo 0.82%/yr under wash-sale rules (B); Vanguard 0.47–1.27%/yr, 0.12% ETF-like case (B); benefits decay to ~30% of capital harvested by years 5–10 (AQR, B) | none live | n/a | Any; needs its own lot ledger (Alpaca has no lot selection) | **B** (sim) | **No** (0 rows); RESEARCH.md flags B1 tax drag as unmeasured | 3 | 4 | 5 | 3 | **15** |
| R4 | **Return stacking: 100% SPY + gold overlay** (GDE-like) | GDE (90 SPY / 90 gold futures) live 2022-03+: **+9.5 pp/yr** (t 1.13) vs SPY, DD −32% vs −22%. Replica SPY + 0.5×(GLD − rf) 2004–22: +3.8 (t 1.86) | 4.6 y fund; 18–22 y replica | Deeper than SPY in 2022 (gold and equities fell together) | Unlimited | **B−** (one asset, one gold bull) | Partly: `b1_gold` (6 rows), `b1_gld_*` informal blends, all **instead of** equity, never stacked | 3 | 4 | 4 | 4 | **15** |
| R5 | **Return stacking: SPY + bonds** (NTSX 90/60, PSLDX, PSTKX) | **NTSX vs SPY 8.2 y: −2.16 pp/yr** (t −0.98); vol-matched −1.67. NTSX tracks its frictionless 0.9 SPY + 0.6 IEF − 0.5 rf replica within −0.26 pp/yr. PSLDX (S&P + long bonds) since 2007-08: ≈ 13.0%/yr vs SPY ≈ 10.9, but 5-y +2.9% (2022 rate shock). PSTKX (S&P + short bonds) 33.5 y: −0.31 vs SPY. Replica SPY + 0.5×(IEF − rf) 2002–22: +1.65 (t 1.78) | 8–33 y | NTSX 2022: −25.8% vs SPY −18.2%; PSLDX worst 3 months −28% (2022-Q2) | Unlimited | **C+** as built (90/60 gives up equity); **B−** as a 100/50 stack before 2022 | **No** stacked-bond test. `core_levered_*` (16 rows) and `core_growth` (20) lever a *diversified, timed* core, not SPY + bonds | 2 | 4 | 4 | 4 | **14** |
| R6 | **Levered beta, no timing** (SSO/UPRO buy-and-hold) | SSO 20.4 y: **+4.2 pp/yr** raw, but vol-matched **−0.81**. UPRO 17.3 y: +17.2 raw (started at the 2009 low), vol-matched −0.80. Fund drag vs frictionless m×SPY − (m−1)×rf: SSO −1.8 pp/yr; UPRO −2.6 (2010–22) and **−3.9 (2023+)** | 17–20 y | SSO −85% (2007–09), UPRO −77% | Unlimited | **B** for "more return for more risk", **A** for "no free lunch: about 0.8 pp/yr worse at equal risk" | Partly: `core_levered_sso` (8), `core_growth` (20) | 3 | 3 | 3 | 5 | **14** |
| R7 | **Small-cap value** (DFA/Avantis) | Beats its *own* index: AVUV vs IWN +4.8 (t 2.05, 7.1 y); DFSVX vs IWN +1.6 (t 1.25, 26 y). **vs SPY:** DFSVX 33.7 y +0.76 (t 0.59); since 2016 −3.1; AVUV −0.36 (7 y); DFSV −2.6 (4.7 y) | 7–34 y | Deeper: DFSVX −67% vs −55%, AVUV −49% vs −34% | ~$10B+ funds; fine for us | **B** vs small-cap index; **C** vs SPY | Not via ETFs. `smallmid_composite` (4 rows, stock-level, failed vs SPY) | 2 | 3 | 4 | 4 | **13** |
| R8 | **Concentration / large growth / momentum** (QQQ, MGK, SPMO) | QQQ 27.6 y: **+2.1** (t 1.33), vol-matched +0.38, DD −83%. MGK 18.8 y: +2.2 (t 1.50). SPMO 11 y: +3.3 (t 1.02). Other momentum funds lost: MTUM +0.5, PDP −1.5, QMOM −3.8 | 11–28 y | QQQ −83% (2000–02); SPMO slightly better than SPY | Unlimited | **C+** (positive but era-dependent, the 2010s mega-cap tech run) | Stock-level only: `momentum_12_1` (3), `stmom` (4), OSAP Mom12m; no QQQ/growth ETF test | 2 | 3 | 4 | 4 | **13** |
| R9 | **Managed futures as a standalone sleeve** | AQMIX 16.8 y: **−9.6 pp/yr** vs SPY; ASFYX −10.2; DBMF −5.8 (7.5 y); KMLM −7.6 (5.9 y); CTA −5.5 (4.6 y). All had 2022 crisis alpha (+10 to +36%) | 5–17 y | DD −20% to −36%, uncorrelated (β ≈ 0) | Unlimited | **C** (as a substitute for equity, it loses badly) | Yes, as our own trend sleeve (R3-2, R5-1; failed vs SPY) | 1 | 2 | 1 | 4 | **8** |
| R10 | **Risk parity / levered diversified multi-asset** (closest live analogue to `core_growth`) | AQR Multi-Asset (ex-Risk Parity) AQRIX 16.1 y: −7.0 raw, **vol-matched −1.72** (2× rf-financed). Invesco Balanced-Risk ABRZX 17.4 y: vol-matched −3.85. RPAR 6.9 y: −11.9; UPAR 4.8 y: −13.3 | 5–17 y | Shallower than SPY unlevered; 2022 −10% to −30% | Unlimited | **B−, against** | Yes: `core_portfolio` (30), `core_growth` (20), `core_levered_*` (16) | 1 | 3 | 1 | 4 | **9** |
| R11 | **Smart-beta factor ETFs** (quality, low-vol, value, dividend, equal-weight, multifactor) | QUAL −0.4, SPHQ −1.2, USMV −3.1 (vol-matched −0.7), SPLV −3.8, VLUE −1.1, RPV −1.6, IWD −0.2, SCHD −1.2, RSP −0.1, MOAT −0.5, AVUS −0.0, DFAC −1.3; AVLV +1.9 (5 y). Meta: Huang-Song-Xiang (JFQA 2024), 238 ETFs: about +3%/yr before listing, about −0.4% to −1% after (B) | 5–21 y | Low-vol halved the 2022 loss; otherwise about SPY | Unlimited | **C** (median fund lags SPY; consistent with the "smart beta mirage") | Stock-level: `quality_core` (15), `quality_plus` (6), lowvol draft (not run) | 1 | 3 | 3 | 5 | **12** |
| R12 | **International diversification** | VXUS −7.5 (15.8 y), EFA −3.2 (25 y), VEA −5.8, EEM −2.0, ACWI −3.6; AVDV (intl small value) +4.6 vs EFA but −1.2 vs SPY | 16–25 y | About SPY's or deeper | Unlimited | **C** for beating SPY; **B** as insurance against a long US slump (Anarkulova-Cederburg-O'Doherty, JFE 2022: 39 countries 1841–2019, non-US long-horizon outcomes far worse than US-only data suggest) | `spy_voltarget@EW*`, `core_portfolio_intl` (7) apply our rules *in* other markets; none holds them as a diversifier | 1 | 2 | 3 | 4 | **10** |
| R13 | **Tail hedges / anti-beta** (TAIL, BTAL) | TAIL −22.0 pp/yr (9.6 y); BTAL −18.1 (15.1 y) | 10–15 y | They pay in crashes and bleed otherwise | Unlimited | **C** (strongly negative) | `b1_plus_put_50_50`, Cboe PUT/CLL (informal) | 1 | 1 | 2 | 4 | **8** |
| R14 | **Vol targeting / trend timing on SPY** (our B1, R6-1, C3, R3-1) | Live funds: none clean. Our own holdout looks #1/#2 failed. Literature: Cederburg et al. 2020 (OOS, the Sharpe gain vanishes, A); drawdown benefit (A) | n/a | Much smaller DD (A) | Unlimited | **C** for return, **A** for drawdown | Heavily: `spy_voltarget` 58 rows, `b1_*` ~50, `spy_carver` 12, `spy_crash_only` 14 | 1 | 3 | 1 | 5 | **10** |

\* R2 is an implementation change, not an experiment; it scores high because it is certain and free.

**Smart-beta context (C, cited, not re-derived):** of 125 Research Affiliates smart-beta indices, live
performance "hovers around the base line" after launch. Soggiu et al. 2020: about 40% of 152 smart-beta ETFs
beat their traditional counterpart after costs.

---

## 2. Route-by-route notes

### R2 Cost minimization [A, small]
- Already in RESEARCH.md → *Structural edges*: VOO/IVV at 0.03% vs SPY 0.0945%, SGOV vs the sweep.
- The live record confirms the size: VOO and IVV beat SPY by **+0.04 pp/yr** with tracking error ≈ 0.
- The other free lever is turnover. B1 trades about 2.7×/yr and `core_growth` 6.5×/yr. At the real 1–2 bps SPY
  spread that is ≤ 0.1 pp/yr, but in a taxable account turnover is what turns gains short-term (see R3).
- **Action:** execute the SPY leg in VOO or IVV and keep SPY as the benchmark. Zero trial cost.

### R3 Tax alpha [B, simulation only; taxable accounts only]
- No live, account-level, peer-reviewed study was found. The only "real accounts" figure seen (Range 2025:
  $18.3k harvested per direct-index account) is secondhand, so it is C.
- The simulations agree on order of magnitude:
  - Chaudhuri-Burnham-Lo (FAJ 2020): 1.08% unconstrained, 0.82% with wash sales.
  - Vanguard (2024): 0.47–1.27%.
  - Sosner-Gromis-Krasner (AQR, JBIS 2022): tax rates and the ability to use losses explain about 60% of the
    variation; regular contributions and gifting appreciated lots raise the benefit.
  - Israelov-Lu (2023): stock-level harvesting realizes about 2.5× the losses of ETF-level harvesting.
- **Benefits decay** with no new cash (AQR: about 30% of capital harvested by years 5–10). Much of the value is
  deferral, not elimination (Morningstar).
- **Why it matters more than any signal here:** for a taxable account, the bot's *active* strategies probably lose
  30–100 bps/yr to realized gains (RESEARCH.md estimate, unmeasured). That is larger than every grade-B edge in this
  map. Buy-and-hold SPY, the benchmark, pays almost no capital-gains tax because of in-kind redemptions.
- **Prerequisites:** a lot ledger (Alpaca uses compressed FIFO and offers no lot choice), a 61-day wash-sale guard
  across all accounts (including IRAs), and substitute pairs that aren't "substantially identical". For example,
  harvest S&P 500 into a total-market or large-cap fund (VTI/ITOT/SCHX), not VOO↔IVV, which is a grey zone.
- **Account type decides everything.** In an IRA, R3 is worth 0.

### R1/R4/R5 Return stacking (highlight): see §3.

### R6 Levered beta via daily-reset ETFs [A: no free lunch; B: more return for more risk]
- **Raw returns.** SSO since 2006 beat SPY by 4.2 pp/yr and UPRO since 2009 by 17 pp/yr, but drawdowns were −85% and
  −77%.
- **At equal risk both lose about 0.8 pp/yr.** That is the cost of the leverage wrapper; leverage itself earns
  nothing extra per unit of risk.
- **Measured wrapper drag** vs frictionless m×SPY − (m−1)×T-bill:

  | Fund | Window | Drag (pp/yr) | t | Drag per borrowed unit |
  |---|---|---|---|---|
  | SSO | 2006–26 | −1.8 | −2.2 | ~1.8 pp |
  | UPRO | 2010–22 | −2.6 | −2.5 | ~1.3 pp |
  | UPRO | 2023–26 | −3.9 | | ~1.9 pp |
  | TMF | 2010–22 | −1.2 | | |
  | TMF | 2023–26 | −2.3 | | |

- **Why 2023+ is worse:** equity financing spreads (futures and swaps over SOFR) hit records in Dec 2024, about 4×
  their 2021–23 average (D. E. Shaw, *Imbalance Sheet*, 2025-01). CME reports the June 2026 roll at +81 bps over
  3-month SOFR, the richest June roll since at least 2007.
- **⚠️ Implication for R7-1 `core_growth` (slot5):** the sim charges ER + 0.50% × (m−1). That matched 2010–22
  (RESEARCH.md data check: UPRO −0.09 pp/yr). In the 2023+ financing regime it likely **understates costs by about
  1–2 pp/yr on UPRO-heavy books**. Track this in the G3 shadow test. It is a cost-model risk, not a re-test, and it
  uses 2023+ only as an implementation measurement.
- **Lifecycle-leverage rationale** (Ayres-Nalebuff): moderate, steady leverage when young diversifies across time.
  Its expected excess is roughly (L − 1) × (ERP − financing spread − fees). At L = 1.5 that is about +1.5–2.5
  pp/yr, with a 1-in-30-year chance of a −70% to −85% drawdown.

### R7 Small-cap value [B vs small-cap benchmark; C vs SPY]
- The DFA/Avantis process adds value *within* small caps: AVUV beat IWN by 4.8 pp/yr (t 2.05), and DFSVX beat IWN
  by 1.6 pp/yr over 26 years.
- But small value as an *asset class* beat SPY by only 0.76 pp/yr over 34 years (t 0.6), lost 3.1 pp/yr since 2016,
  and had deeper drawdowns (−67%).
- It fits the evidence that the size and value premia are small and long-dormant in large US stocks
  (Israel-Moskowitz 2013, in RESEARCH.md).
- **For us:** a possible diversifier inside the equity leg. It is not a route to beating SPY with confidence.

### R8 Concentration / quality-growth [C+]
- QQQ and MGK are the only long-record funds with positive excess vs SPY (+2.1 and +2.2 pp/yr, t ≈ 1.3–1.5). That
  sample covers one of the strongest tech eras ever, and QQQ fell 83% in 2000–02. Vol-matched, QQQ is only +0.4.
- Bessembinder (JFE 2018): a small share of stocks (about 4%) accounts for all US net wealth creation over T-bills.
  Concentration bets are bets on catching those few. That is a skewness gamble, not an edge [A for the fact; not
  re-read this session].
- Momentum ETFs disagree with each other (SPMO +3.3, MTUM +0.5, PDP −1.5, QMOM −3.8): index construction drives the
  result, a classic data-mining signature.
- **For us:** low priority. If tested at all, apply an existing risk rule (B1-style vol targeting) to QQQ with
  Nasdaq-100 history from 1985, so the 2000–02 crash is inside the gate.

### R9/R10 Managed futures and risk parity standalone [C / B− against]
- Every managed-futures fund lost 5–10 pp/yr vs SPY *as a replacement for equity*, despite the 2022 windfall.
- Live risk parity is the closest public analogue to our `core_portfolio`/`core_growth` design (a diversified
  multi-asset book with vol targeting, levered toward equity-like risk). It **lost to SPY even after scaling to
  SPY's vol**: AQRIX −1.7 pp/yr over 16 years, ABRZX −3.9, RPAR and UPAR far worse.
- **This is the most important caution in the map for slot5/slot8.** Our design differs: trend timing on each leg,
  and gold/commodities. But the live record of the "diversify, then lever up" family since 2010 is negative.
  - Partly regime: US equity dominance, then the 2022 stock/bond co-crash.
  - Partly structural: the bond leg's term premium was low and financing was not free.
- **Expect R7-1 to lag SPY in calm US bull markets.** Its holdout-era siblings already did (looks #1/#2).

### R11 Smart-beta ETFs [C]
- Twelve of fourteen single-factor and multifactor US funds with 5+ years of history trailed SPY net.
- Low-volatility funds behaved as designed (half the 2022 loss, beta 0.7), but at equal risk they still lagged
  (USMV −0.7).
- This independently replicates Huang-Song-Xiang's "smart beta mirage". It also matches our own stock-level failures
  (A1 `quality_core`, `quality_plus`, SM-1).
- **No new stock-factor experiments are justified by live evidence.**

### R12 International [C for beating SPY; B as insurance]
- Non-US equity lost 2–7.5 pp/yr vs SPY over 16–25 years.
- The case for holding it is ruin-avoidance, not alpha: Anarkulova-Cederburg-O'Doherty (JFE 2022) show the US
  history is an outlier among 39 developed markets.
- It conflicts with "beat SPY" in the short run and is consistent with it in the very long run. **Out of the top-10
  queue.** Noted for a future "robustness of the benchmark" discussion with Jeff, since it is a goal question, not a
  strategy question.

### R13 Tail hedges [C, strongly negative]
- TAIL −22 pp/yr and BTAL −18 pp/yr. Consistent with AQR's *Pathetic Protection* and our put-write findings.
  Excluded.

### R14 Vol targeting / trend timing [A for drawdown, C for return]
- Already the bot's most-tested family (about 140 rows). No new live evidence; nothing to add. Keep judging B1 on
  drawdowns (audit 2026-11).

---

## 3. Highlight: "return stacking" vs our `core_growth` design

**The idea** (Hoffstein & Gordillo, *Return Stacking: Strategies for Overcoming a Low Return Environment*,
Newfound/ReSolve 2021, vendor paper [C]): keep the full core exposure (for us, 100% SPY), and get a second, low-
correlation return stream *on top* by using capital-efficient funds. The funds use futures or swaps internally, so
the account itself never borrows. For a bot whose benchmark is SPY, the key property is that **the only active risk
is the overlay**. Equity beta stays at about 1.0, so the strategy cannot lag in a calm bull just because it was
under-invested. That is exactly how B1 (look #1) and the core (look #2) failed their holdouts.

### 3.1 Live records of the US-listed stacking funds

| Fund | Structure | Fees | Live since | vs SPY (pp/yr) | vs own frictionless replica | Max DD (fund / SPY) |
|---|---|---|---|---|---|---|
| NTSX (WisdomTree) | 90% US equity + 60% Treasury futures ladder | 0.20% (issuer, via search) | 2018-08 | **−2.16** (t −0.98) | −0.26 (vs 0.9 SPY + 0.6 IEF − 0.5 rf) | −31.3 / −33.7 |
| NTSI / NTSE | Same structure, developed ex-US / EM | 0.26% / 0.32% (unverified) | 2021-05 | −2.8 vs EFA / −0.5 vs EEM | | |
| RSSB (Return Stacked) | 100% global equity + 100% Treasury futures | ~0.39% (aggregators) | 2023-12 | −3.7 (2.9 y) | −0.47 (vs VT + IEF − rf) | −16.1 / −18.8 |
| RSST | 100% US equity + 100% managed futures | ~0.99% (aggregators) | 2023-09 | −0.85 (3.1 y) | **−6.7** (vs SPY + DBMF − rf): manager dispersion | −30.8 / −18.8 |
| RSBT | 100% bonds + 100% managed futures | | 2023-02 | −19.0 (not an equity fund) | | |
| GDE (WisdomTree) | 90% US equity + 90% gold futures | 0.20% (unverified) | 2022-03 | **+9.48** (t 1.13) | −0.46 (vs 0.9 SPY + 0.9 GLD − 0.8 rf) | −32.0 / −22.1 |
| PSLDX (PIMCO, mutual fund) | S&P 500 futures + long-duration bond portfolio | ~0.6% | 2007-08 | ≈ +2.1 since inception (≈ 13.0% vs ≈ 10.9%, Schwab as of 2026-09-30); 10 y 11.9% vs MSCI ACWI 12.4%; 5 y +2.9% | n/a | worst 3 months −27.9% (2022-Q2) |
| PSTKX (PIMCO, mutual fund) | S&P 500 futures + short-duration bond alpha | ~0.5% | 1993-05 | **−0.31** (t −0.23) over 33.5 y | n/a | −62.6 / −55.2 |

### 3.2 What the stacking record says

1. **The wrappers work and are cheap.** NTSX, RSSB and GDE track their frictionless replicas within about 0.3–0.5
   pp/yr. That covers the expense ratio *and* futures financing, on 0.5–1.0 units of embedded leverage. The tracking
   error is 4–9%, so these gaps are noisy (SE ≈ 1.5–4 pp/yr). Structurally, the cost is ER + about 0.3–0.8% futures
   spread per borrowed unit.
   - Daily-reset LETFs cost about **1.3–1.9 pp per borrowed unit** (§2, R6).
   - **So stacking ETFs give leverage at roughly a third to a half of the LETF cost.** They also have no daily-reset
     volatility drag on the stacked part: the fund rebalances, not a 3× multiplier.
2. **What you stack matters more than the wrapper.**
   - NTSX lost to SPY because it *removes* 10% equity and adds Treasuries just before the worst bond bear in 40
     years.
   - GDE won because gold rose sharply in 2024–26.
   - PSTKX (S&P + short-bond "alpha") ran 33 years and shows that a cash-like stacked sleeve adds roughly nothing net
     (−0.3 pp/yr).
   - The live record is too short and too regime-specific to rank overlays.
3. **The overlay asset needs a positive excess-of-financing return and low correlation to SPY.** Frictionless
   replicas using live fund returns (informal, not trials):

   | Overlay on 100% SPY | Window | Excess vs SPY (pp/yr) | t | Note |
   |---|---|---|---|---|
   | +0.5×(IEF − rf) | 2002–22 | +1.65 | 1.78 | +1.23 to 2026 |
   | +0.5×(GLD − rf) | 2004–22 | +3.77 | 1.86 | gold bull era |
   | +0.5×(AQMIX − rf), live managed-futures mutual fund | 2010–26 | +1.74 | 1.38 | max DD −32% vs −34% |

   These are before the wrapper cost of about 0.2–0.5 pp/yr on 0.5 units. None reaches t = 2. Each has a regime story:
   - bonds: falling rates until 2021;
   - gold: the 2001–11 and 2024–26 bulls;
   - trend: 2022.

   Overlay **diversification** (several overlays) is the only free lunch here.
4. **Comparison with our `core_growth` (R7-1, slot5):**

   | | `core_growth` | Stacking (e.g. 100% SPY + 50% trend sleeve) |
   |---|---|---|
   | Equity beta | Varies 0–2.5×, trend-timed | ≈ 1.0 always |
   | Active risk vs SPY | Large: timing + leverage + diversifiers | Only the overlay |
   | Calm-bull behaviour | Lags (the holdout failure mode) | Tracks SPY ± overlay |
   | Leverage cost | LETF swaps, ≈ 1.3–1.9 pp per borrowed unit (worse in 2023+) | Stack ETFs ≈ 0.3–0.8 pp; or SSO ≈ 1.8 pp |
   | Max loss | −100% bound; 1987-type day costs median −30% | Like SPY + overlay; no 3× multiplier |
   | Live analogue | Risk parity: **vol-matched −1.7 to −3.9 pp/yr vs SPY** (B− against) | NTSX −2.2, GDE +9.5, PSTKX −0.3 (mixed, short) |
   | In `trials.csv` | 20 rows + 16 `core_levered_*` | **0 rows** |

   **Verdict:** stacking is a *structurally better fit* for "beat SPY's return" than levering a diversified core.
   1. It keeps SPY's beta, so the dominant risk of losing to SPY in bull markets is removed by construction.
   2. Its active risk is a single, measurable overlay.
   3. Its live wrappers are cheaper than LETFs.

   Its edge is still an *expected* edge (B− at best), and the live evidence doesn't prove it.
5. **Implementation inside our constraints (no margin loan):**
   - **(a) Buy the stacking ETFs directly** (NTSX, GDE, RSSB, RSST). Simple and cheapest, but the overlay mix is
     fixed by the issuer, and there's no history before 2018–2023 to research on.
   - **(b) Build the stack from 2× SPY plus 1× overlay ETFs:** 50% SSO + 50% overlay = 1.0 SPY + 0.5 overlay, with
     no loan.
     - Researchable back to 1993 with our synthetic-SSO module (`data/levered.py`) and existing ETF and trend
       data.
     - Costs about 0.9 pp/yr more than (a) at 0.5 units (SSO drag ≈ 1.8 pp per unit).
     - Lets us stack *our own* frozen trend sleeve.
   - **(c) Hybrid:** research on (b), then implement with (a) where an ETF matches the overlay (GDE for gold). Track
     the gap in paper trading.

---

## 4. Ranked top-10 experiment queue (drafts; each needs a full `research/prereg/TEMPLATE.md` before any run)

Rules for all items:
- Design and bars are fixed **before** any run, under §6. PRE_DEV 1993–2015 is the gate, DEV 2016–22 and deep
  history 1970–92 are reports, and **2023+ is not evidence** (seen via this map).
- Every pre-registration lists this map in its "results already seen" section.
- The family N comes from `trial_stats()` (297 now).
- The SPA is run across the whole **stacking family** (STK-T/B/G/MIX = K ≥ 4 plus cost variants). Items 1, 5, 6 and 7
  are one family and must be pre-registered together, so selection among them is counted.

1. **FWD-0: virtual forward benchmarks for stacking ETFs (zero trials, start now).**
   - Add NTSX, GDE, RSSB, RSST, DBMF, AQMIX and a 50% SSO + 50% IEF mix as *virtual* forward series in the daily
     digest, reported vs slot9 (SPY control). Also log the UPRO/TMF/UGL actual-vs-synthetic gap for slot5.
   - Purpose: build the wrapper-cost and overlay record from today forward, and measure R7-1's cost-model drift in
     the 2023+ financing regime. No pass/fail; information only.

2. **STK-T: 100% SPY + 50% stacked ETF trend sleeve.**
   - Hypothesis: SPY beta plus a stacked, frozen `etf_trend_sleeve` beats SPY's CAGR without a deeper drawdown.
     Live analogue: SPY + 0.5×AQMIX, +1.7 pp/yr, 2010–26.
   - Spec: 50% SSO (synthetic before 2006-06, real after, ER + 0.50% swap; plus a +1.0% stress variant) + 50% trend
     sleeve weights, monthly, 10% band. Two free parameters (overlay 0.5, band), at literature/round defaults.
   - Bars on PRE_DEV at 10 bps:
     - CAGR ≥ SPY + 1.0 pp;
     - max DD ≤ SPY's;
     - excess Sharpe > SPY's;
     - plateau at overlay 0.375 / 0.625;
     - SPA across the stacking family p < 0.10.

3. **COST-1: execution-instrument switch (implementation, not a trial).**
   - Trade VOO (or IVV/SPLG) for every SPY leg and SGOV for cash, with SPY still the benchmark. Expected +4–7 bps/yr
     (live VOO − SPY = +0.04).
   - Pre-state the acceptance check: paper fills vs sim within the G3 tolerance for 20 sessions. Then switch all
     slots except slot9 (control).

4. **TAX-1: after-tax measurement of every running strategy (measurement, 0 trials).**
   - Build a FIFO/HIFO lot ledger simulator and recompute B1, R4-1, R7-1 and SPY on DEV and PRE_DEV after 2026
     federal rates (37%/20% + 3.8% NIIT, and 24%/15% cases), with wash-sale rules.
   - Output after-tax CAGR minus SPY's. **Pre-stated rule:** any strategy whose after-tax edge at the 24%/15%
     bracket is < 0 is flagged "IRA-only" in `config/paper_slots.yml` notes (a docs change).
   - Needs the account type from Jeff: a fact, not a decision.

5. **STK-G: 100% SPY + 50% stacked gold.**
   - Hypothesis: gold's low equity correlation, stacked, adds return. Live: GDE +9.5 pp/yr (4.6 y); replica
     2004–22 +3.8 pp/yr.
   - Spec: 50% SSO + 50% GLD (gold spot before 2004 from the datahub series already in `deephist`), monthly, 10%
     band.
   - Bars as STK-T, **plus a deep-history report 1975–2002 that must not lose to SPY by more than 2 pp/yr**. The
     1980–2001 gold bear is the real test.

6. **STK-B: 100% SPY + 50% stacked intermediate Treasuries.**
   - Hypothesis: a 100/50 stack (unlike NTSX's 90/60) captures the term premium without giving up equity. Replica
     2002–22 +1.65 pp/yr.
   - Spec: 50% SSO + 50% IEF (pre-2002 IEF from the DGS10-based series already used in `deephist`).
   - Bars as STK-T, **plus the 1970–92 deep history (the 1970s inflation and the 1981 rate shock) and a 2022
     rate-shock report**.
   - Prior: weakest of the overlays, since the 40-year bond bull is behind us.

7. **STK-MIX: 100% SPY + 50% equal-risk stack of trend + gold + Treasuries.**
   - Hypothesis: diversifying the overlay beats any single overlay on excess Sharpe vs SPY. This is the
     "diversification is the only free lunch" version and the expected winner.
   - Spec: the 50% overlay split by inverse 63-day vol across the three, quarterly.
   - Same bars, plus "beats the best single overlay's excess Sharpe vs SPY on PRE_DEV" (reported, not a gate,
     because that mixes selection into the bar).

8. **LEV-0: constant-leverage SPY control (a baseline, not a candidate).**
   - Purpose: the dumb benchmark every growth strategy must beat. 1.25× and 1.5× SPY via a SPY/SSO mix, no timing,
     monthly rebalance.
   - Report CAGR, DD and vol-matched excess on PRE_DEV, DEV and deep history. **Pre-stated rule:** if R7-1 or any
     STK candidate fails to beat LEV-0 at equal realized vol on PRE_DEV, it gets no slot.
   - Live evidence: SSO vol-matched −0.81 pp/yr, so LEV-0 is expected to lose slightly at equal risk.

9. **SCV-1: 75% SPY + 25% small-cap value tilt (exploration).**
   - Hypothesis: DFA-style small value adds return over SPY in the long run. Live: DFSVX +0.76 pp/yr vs SPY over 34
     y (t 0.6), but +1.6 vs IWN.
   - Spec: DFSVX NAV 1993+ (a live fund series, so its own 0.30% fee is included) as the sleeve, annual rebalance.
   - Bar: PRE_DEV CAGR > SPY + 0.5 pp and DD no worse than SPY + 5 pp. Prior: probably fails on DEV (2016–22).
   - ✎ Done 2026-11-01 on Ken French 1926–2015 instead of DFSVX NAV: exploration PASS (+1.22 pp/yr; post-1993
     +0.88, t 1.45) → [explore_scv1_smallvalue_tilt.md](explore_scv1_smallvalue_tilt.md).

10. **MOM-QQQ: B1 vol-target rule applied to QQQ (exploration).**
    - Hypothesis: a concentration/growth tilt plus our existing crash control beats SPY. Live: QQQ +2.1 pp/yr over
      27.6 y, DD −83%.
    - Spec: frozen B1 parameters (σ* 16%, 20-day, cap 1) on QQQ, with Nasdaq-100 index history from 1985 so
      2000–02 is in the gate.
    - Bars: PRE_DEV 1993–2015 CAGR > SPY and excess Sharpe > SPY. Prior: probably fails, because the 2000–02
      crash dominates 1993–2015.

**Not queued (and why):**
- Factor ETFs (R11) and standalone managed futures (R9): live records are negative.
- Tail hedges (R13): strongly negative.
- International as alpha (R12): negative live record; it is a goal question for Jeff, not an experiment.
- More vol-timing variants (R14): the family is exhausted, about 140 rows.
- Buying RSST/RSSB/NTSX directly as candidates: under 8 years of history, so they can't be researched; FWD-0 covers
  them.

---

## 5. Plain-English summary

1. We looked for **real track records**, not backtests: how funds that already do each idea have actually done
   since launch, after their fees. Most ideas that sound smart **lost to SPY in real life**:
   - "smart-beta" factor funds (quality, low-volatility, value, dividends);
   - managed-futures funds held on their own;
   - risk-parity funds;
   - international stocks;
   - crash-hedge funds.

   This matches what our own tests found.
2. The few things that reliably help are **boring**: trade the cheaper twin of SPY (VOO/IVV, about +0.04%/yr), and,
   if the account is taxable, **manage taxes**. Tax-loss harvesting is worth roughly 0.5–1%/yr in the early years,
   and frequent trading can quietly cost more than that.
3. The most promising new idea is **"return stacking"**: keep 100% of the money in SPY's exposure, and use the
   built-in leverage of certain ETFs to add a *second* return source on top (trend-following, gold or bonds). The
   bot never has to beat SPY by owning *less* SPY, which is exactly why our last two strategies failed their final
   exams.
4. The live stacking funds are cheap, and they work as built (they do what they promise for about 0.3–0.5%/yr).
   Whether they beat SPY depends on what is stacked:
   - the bonds version (NTSX) lost about 2%/yr;
   - the gold version (GDE) won about 9%/yr;
   - all of these records are only 3–8 years long.
5. **A warning for our current "growth" strategy (slot5):** the closest real-world funds (risk-parity funds that
   diversify and then lever up) lost to SPY over 16 years even at equal risk. Also, the leveraged ETFs it uses have
   cost about 1–2%/yr more since 2023 than our simulation assumes. Paper trading should watch that gap.
6. **Next steps, in order:**
   - start tracking the stacking ETFs alongside our slots (free);
   - switch SPY trades to VOO;
   - measure after-tax results;
   - then pre-register one family of stacking tests (100% SPY plus trend, gold, bonds, or all three), judged on
     1993–2015 history because 2023+ can no longer be a clean test.
7. **Honest expectation:** stacking might add about +1–2%/yr over SPY with SPY-like crashes. No test can prove that
   quickly (proof would take decades of live data), so the case rests on economics and long history.

---

## Sources

**Fund data:** Yahoo Finance chart API (daily, to 2026-10-30), validated against rebuilt total returns as in §0.
**PSLDX:** [Schwab/Morningstar performance page](https://www.schwab.wallst.com/Prospect/Research/mutualfunds/performance.asp?symbol=psldx) (as of 2026-09-30).

**Fees and fund facts** (aggregator or issuer, grade B unless marked):
- [WisdomTree NTSX](https://www.wisdomtree.com/investments/etfs/capital-efficient/ntsx) (0.20%; page returns 403 to
  scripts, figure via search)
- [StockAnalysis RSSB](https://stockanalysis.com/etf/rssb/) · [StockAnalysis RSST](https://stockanalysis.com/stocks/RSST)
- [Seeking Alpha DBMF expenses](https://seekingalpha.com/symbol/DBMF/expenses) · [Seeking Alpha KMLM expenses](https://seekingalpha.com/symbol/KMLM/expenses)
- [AVUV vs DFSV (Kavout)](https://www.kavout.com/compare/avuv-vs-dfsv)
- [KraneShares KMLM factsheet](https://kraneshares.com/resources/factsheet/kmlm_factsheet.pdf) (MLM Index history
  back to 1988 is spliced from three versions, so treat it as a back-fill [C])
- Leveraged-ETF fees: RESEARCH.md → *Leveraged ETFs for the core's legs* (issuer pages, A)

**Papers and primary documents:**
- Huang, Song & Xiang, "The Smart Beta Mirage", JFQA 2024: [Cambridge PDF](https://resolve.cambridge.org/core/services/aop-cambridge-core/content/view/35CA1CEA091A485DDA960BB2D9930BC9/S0022109023000674a.pdf/smart_beta_mirage.pdf) [B]
- Research Affiliates, ["Live from Newport Beach, It's Smart Beta"](https://originpreprod.researchaffiliates.com/content/dam/ra/publications/pdf/626-live-from-newport-beach-its-smart-beta.pdf) [C, vendor]
- Hoffstein & Gordillo, ["Return Stacking: Strategies for Overcoming a Low Return Environment"](https://www.advisorperspectives.com/commentaries/2021/10/21/return-stacking-strategies-for-overcoming-a-low-return-environment) (2021) [C, vendor; page 403 to scripts, summary via search]
- Asness, Frazzini & Pedersen, ["Leverage Aversion and Risk Parity"](https://www.aqr.com/Insights/Research/Journal-Article/Leverage-Aversion-and-Risk-Parity), FAJ 2012 [B; in-sample 1926–2010, AQR-affiliated; the live AQRIX record above does not confirm it]
- Anarkulova, Cederburg & O'Doherty, "Stocks for the long run? Evidence from a broad sample of developed markets", JFE 143(1), 2022: [authors' summary](https://corpgov.law.harvard.edu/2021/12/13/stocks-for-the-long-run-evidence-from-a-broad-sample-of-developed-markets) [A−]
- Sosner, Gromis & Krasner, ["The Tax Benefits of Direct Indexing"](https://www.aqr.com/Insights/Research/Journal-Article/The-Tax-Benefits-of-Direct-Indexing), JBIS 2022 [B, abstract]
- Chaudhuri, Burnham & Lo (FAJ 2020), Vanguard TLH (2024), AQR JBIS 2023: RESEARCH.md → *Structural edges* (audited 2026-11) [B]
- D. E. Shaw, ["Imbalance Sheet"](https://deshaw.com/assets/articles/DESCO_Imbalance_Sheet_20250123.pdf) (2025-01, equity financing spread) [B]
- CME Group, ["Funding the US equity market to new heights"](https://www.cmegroup.com/articles/2026/funding-the-us-equity-market-to-new-heights.html) (2026) [B]
- Cederburg et al. (JFE 2020), Bongaerts et al. (FAJ 2020), Hurst-Ooi-Pedersen (2017), Bessembinder (JFE 2018),
  Israel-Moskowitz (JFE 2013): cited as in RESEARCH.md, not re-read this session.

*Not verified this session:* the NTSI/NTSE/GDE expense ratios, the AQRIX rename date (Yahoo lists "AQR Multi-Asset
I"; formerly AQR Risk Parity), and the Range direct-indexing figures.
