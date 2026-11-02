# SB "super bot" combinations: results (CONFIRMATION-candidate track, run once 2026-11-02)

Prereg: `research/prereg/superbot_2026-11.md` (commit 159788b, before any run). Code: `strategies/superbot.py`,
`scripts/superbot_2026_11.py` (commit 1d119de), run once with `--log`. Generated tables (every run, years, crashes,
correlations, SCV data check): [`superbot_2026-11_tables.md`](superbot_2026-11_tables.md); raw output
`superbot_2026-11.json`. Registry: 31 rows (23 new member configurations + 8 component rows), N = 554 by
`trial_stats()` after the run. Windows: PRE_DEV 1993-01-29 → 2015-12-31 and DEV 2016-01-04 → 2022-12-30, 10 bps
per side (5 and 20 reported), leveraged-fund costs as R7-1. **Nothing from 2023 on was loaded.**

## Plain English (for Jeff)

1. **We tested three ways of combining the pieces that had already passed:** (SB-1) the growth book with a quarter
   of its US stock money in small "cheap" companies; (SB-2) the smooth-ride core with 20% in gold; (SB-3) the
   growth book built on core + 20% gold + the small-company tilt, at the same risk level as the growth book.
2. **Two of the three passed every bar set in advance (SB-2 and SB-3). SB-1 failed:** the small-company tilt alone
   helped in 1993–2015 and hurt in 2016–2022.
3. **SB-3 is the best "super bot" candidate we have.** Over 1993–2015 it earned 12.9% a year vs SPY's 8.9% (and
   the growth book's 11.1%), with a worst fall of −34% vs SPY's −55% (growth book −46%). Over 2016–2022 it earned
   11.9% vs SPY's 11.6%, a bit less than the growth book (12.7%) but with a slightly better return per unit of risk
   and a smaller worst fall (−28% vs −34% SPY, −29% growth book).
4. **But don't read this as proof.** We had already seen how every piece did over these same years, so this is a
   careful recombination of known history, not a new discovery. The improvement over the growth book in 2016–2022 is
   small (inside the noise). And SB-3 holds a lot of gold through 2× gold funds (about half the account's size on
   average in 2016–2022): if gold has a bad decade (as in 2013–2015, when SB-3 lost 12.7% in 2015), SB-3 will
   trail.
5. **What we do:** SB-2 and SB-3 get virtual forward records from Monday 2026-11-02 (simulated on live prices, no
   orders). Paper slot2 is planned to switch to SB-3 as the "flagship" at the 2026-12-01 rebalance if that record and
   slot5's leveraged-fund fills look sound. **No real money** until SB-3 has beaten the growth book (slot5) forward
   for at least 3 months, and that is Jeff's call.

## Verdict: SB-1 ❌ FAIL · SB-2 ✅ PASS · SB-3 ✅ PASS. Grade: SB-2 **B** (risk-adjusted vs SPY), SB-3 **B−** (vs SPY) / **C** ("beats its parent")

**Read this first:** SB-3 beats its parent `core_growth` clearly on PRE_DEV (excess Sharpe 0.603 vs 0.494) but only
**thinly on DEV (0.685 vs 0.660, +0.025: noise-sized)**, so "SB-3 beats core_growth" is grade **C**. SB-3 is a
**forward candidate, not a proven edge**.

| Member | PRE_DEV CAGR | Excess Sharpe (SPY 0.407) | Max DD (SPY −55.2%) | DEV CAGR (SPY 11.6%) | DEV excess Sharpe (SPY 0.613) | DEV max DD (SPY −33.7%) | Verdict |
|---|---|---|---|---|---|---|---|
| SB-1 growth + SCV | 12.4% | 0.572 | −38.0% | 10.7% | **0.589** ❌ | −26.9% | FAIL (B1, B3 on DEV) |
| SB-2 core + gold | 7.9% | 0.652 | −12.8% | 6.9% | 0.819 | −10.8% | **PASS** |
| SB-3 growth + SCV + gold | 12.9% | 0.603 | −34.3% | 11.9% | 0.685 | −27.9% | **PASS** |
| *core_portfolio (slot8)* | 7.6% | 0.631 | −12.8% | 6.5% | 0.726 | −11.4% | parent of SB-2 |
| *core_growth (slot5)* | 11.1% | 0.494 | −46.0% | 12.7% | 0.660 | −29.1% | parent of SB-1/3 |
| *b1_gold (C2)* | 8.0% | 0.456 | −45.3% | 9.3% | 0.765 | −17.3% | component |
| *scv_tilt 75/25* | 9.8% | 0.456 | −57.8% | 11.6% | 0.599 | −36.6% | component |

Worst calendar year (10 bps): SB-1 −13.9% (2008) / −21.4% (2022); SB-2 −4.2% (2002) / −6.7% (2022); SB-3 −12.7%
(2015) / −20.6% (2022); SPY −36.8% (2008) / −18.2% (2022); core_growth −18.7% (2008) / −23.9% (2022).

Bars (prereg §7), at 10 bps: B1 Sharpe > SPY and B2 DD shallower than SPY on both windows; B3 Sharpe > parent and B4
DD ≤ parent + 2 pp on both windows; B5 speed limit on PRE_DEV; B6 family SPA; B7 plateau; B8 Sharpe > SPY at 20 bps.
SB-2 and SB-3 clear all of them; SB-1 fails B1 and B3 on DEV only. Details per bar: the tables file.

- **Family SPA (B6), PRE_DEV, vol-matched with leverage financed at T-bills, 15 series** (3 members, 8 plateau
  neighbours, 4 components): **p = 0.082** (≤ 0.10 ✅). The best series is `core_portfolio` itself, so this mostly
  says "the core family beats SPY at equal risk in 1993–2015", which we knew. Reported, not bars: excess mode p =
  0.19; DEV (7 series) p = 0.30 vol-matched, 0.83 excess. Over the whole ETF family the p would be higher still
  (R7-1's audit: 0.164 over K = 23).
- **PSR of excess vs SPY** (report): SB-3 0.88 PRE_DEV / 0.49 DEV; SB-2 0.21 / 0.15 (lower return than SPY by
  design). **DSR with N = 554: ≈ 0 for every member** (SB-3 0.005 / 0.081; SB-2 0.073 / 0.211). After the whole
  search, no member's Sharpe is distinguishable from the best of 554 tries by luck.
- **Speed limit (B5, PRE_DEV):** SB-3 0.039 vs limit 0.071 (excess); SB-2 0.037 vs 0.254 (absolute). On DEV
  (report) SB-1/SB-3 fail the excess-basis limit, as does `core_growth` (DEV excess-vs-SPY Sharpe is near zero).
- **Plateau (B7):** all neighbours clear B1–B3: SB-3 tilt 18.75% / 31.25% → 0.584 / 0.629, gold 15% / 25% → 0.597
  / 0.599; SB-2 gold 15% / 25% → 0.654 / 0.645.
- **CAGR at SPY's vol** (report: T-bill excess rescaled to SPY's vol): SB-2 14.1% / 16.1%, SB-3 13.1% / 13.1%,
  core_growth 10.7% / 12.6%, SPY 8.9% / 11.6% (PRE_DEV / DEV).

## Where the gains came from (read before trusting them)

- **SB-3 vs core_growth, PRE_DEV:** 2000–02 −30.4% vs −42.8% (the small-value tilt: value stocks rose while growth
  crashed) and 2008 GFC −17.5% vs −35.9% (levered gold rose). Two episodes carry most of the drawdown gain; it gave
  some back in 2013 (+17.2% vs +52.2%, gold −28%) and 2015 (−12.7%).
- **Gold concentration:** SB-3's gold exposure (GLD + 2 × UGL) averaged **0.25× capital on PRE_DEV** (zero before
  GLD's 2004-11 start) and **0.55× on DEV (max 0.87×)**, vs 0.04× / 0.10× for `core_growth`. US stock exposure is
  lower (SPY + 3 × UPRO 0.84× + SCV 0.28× vs 1.31×). SB-3 is partly a levered gold book: a gold bear decade is its
  main risk.
- **SB-2 vs core_portfolio:** +0.02 Sharpe PRE_DEV (gold idle before 2004-11) and +0.09 on DEV, same DD; daily
  correlation 0.94. A small, C2-like diversification gain, not a different book.
- **SB-1 (tilt only)** helped in 1993–2015 and hurt in 2016–22 (2018 −16.7%, 2020 +8.1% vs SPY +18.3%): the
  post-publication small-value story of SCV-1 (flat to negative recently).
- **SCV data check (not a bar):** the French SMALL HiBM sleeve (net 0.25% fee + SCV-1 internal costs) vs real funds:
  IJS 2000-08 → 2022 daily correlation 0.96, monthly 0.97, French +0.73 pp/yr *above* IJS; AVUV 2019-10 → 2022
  correlation 0.98, French −1.68 pp/yr below AVUV. Small-cap daily index returns are slightly stale (autocorrelated),
  which understates their daily vol a little; SB-3's realized vol (18.5%) stayed below the 20% target.

## Is any combination a better real-money candidate than slot5 / slot8 alone?

- **SB-3 vs slot5 (`core_growth`): better on the record we have** (higher excess Sharpe on both windows, smaller
  drawdowns on both, +1.8 pp/yr CAGR on PRE_DEV, −0.8 pp/yr on DEV). But the DEV edge is +0.025 Sharpe (noise), the
  1993–2015 edge rests on 2000–02 and 2008, and it swaps US-equity risk for levered-gold risk. **It is the better
  paper candidate, not yet the better real-money candidate.** It earns that by beating slot5 in forward paper.
- **SB-2 vs slot8 (`core_portfolio`): marginally better** (Sharpe +0.02 / +0.09, same drawdowns), not a different
  book; it stays virtual.
- **Neither is A-grade on "beats SPY"**: windows seen, DSR ≈ 0, and the SPA pass is carried by the core itself.

## Flagship rule (decided 2026-11-02)

Paper slot2 is the **flagship**: the one book we would put real money in first. It changes only when a **new
pre-registered version beats the current one** on its pre-registered bars (including "beats the current flagship"
as a parent bar), and every version is logged with its start/end dates in ISSUES.md → Decisions and in
`config/paper_slots.yml` (`version`). Flagship v1 (planned) = SB-3 `superbot_growth(gold_share=0.2)`, live vehicles AVUV
(small-cap value), BIL (cash), UPRO/EFO/TYD/TMF/UGL: tracked virtually (`sb3_superbot`) from 2026-11-02, on paper
slot2 from the 2026-12-01 rebalance if its forward record and execution look sound (ISSUES.md → Decisions). Real money stays Jeff's decision (CLAUDE.md §3).

## Limitations

- Every component's PRE_DEV and DEV path was seen before this test (prereg §0): the design is a recombination of
  known history, so a PASS can't be grade A. Holdout not touched; forward paper is the only out-of-sample test.
- DEEPHIST (1970–92) and INTL were not run (no daily SCV/gold legs in the monthly proxy; no small-value country ETFs).
- GLD has no daily data before 2004-11-18: the gold sleeve is idle for 1993–2004 (half of PRE_DEV).
- SCV research data is a paper portfolio (French), not a fund, before 2019; live uses AVUV (0.25% ER, profitability
  screen). EFO/TYD are thin (execution_vehicles_2026-11.md): fine for paper, a blocker above ≈ $100k live.
- Taxes: like slot5, SB-3 is IRA-only (mostly short-term gains from the daily-reset funds and frequent L changes).
- The "risk-parity blend of core_growth and B1 + gold" idea was not run (it would double-count B1, prereg §4).
- LAB-TME (TLT month-end) was excluded: it fails the Carver speed limit (0.49 vs 0.24 SR/yr).
