# Pre-registration: LH long-history re-tests of three near-miss ideas (C3 growth-trend, TM-B vol-scaled momentum winners, GP profitability long leg)

Registered: 2026-11-18 (UTC), **before any return on any primary window below was computed or read** (only file
coverage was inspected: first/last dates and constituent counts, listed in §8). Registry N = 708 by `trial_stats()`
at registration. Family tag: `lh_near_miss`. Track: **confirmation-candidate on long history** (no holdout look;
the holdout 2023-01-01 → is not touched in any form).

This file has **no runner front-matter on purpose** (as `superbot_2026-11.md` and P7): `research/runner.py` cannot
inject ALFRED vintages into its DEEPHIST panels, run a strategy on a Ken French decile, or read OSAP portfolios.
The family is run by `scripts/long_history_near_misses.py`, which applies the runner's rules itself: it refuses
unless this file and the script are committed and clean; it records this file's sha256 in
`research/prereg_runs.csv` on the first run (any later edit → refused; a re-run logs `kind="rerun"`); it sets
`ALPHA_BOT_RESEARCH_ONLY=1`; every series is clipped at 2022-12-31 on load and the script refuses any row ≥
2023-01-01. It computes everything first, then logs, then prints.

## 0. Why these three (selection reasoning, written before any run)

**Why now.** The G3 gate-power study (`research/results/gate_power_2026-11.md`) showed that a true +1 pp/yr edge at
4% tracking error passes SPA ≈ 27% of the time on 7 years of DEV, ≈ 53% on 30 years and ≈ 90% on 96 years. Our ~175
DEV failures therefore rule out large edges, not small ones. Rule adopted 2026-11-18: small-edge return claims are
judged on the longest available history, not on more DEV trials.

**Screen (all must hold).** From `research/trials.csv` (non-rerun, non-stress rows with CAGR > benchmark CAGR in
some window) and the results files:
1. *Near miss:* positive but insignificant excess vs the market, or passed one regime and failed another.
2. *Mechanism graded B or better* in a topic file.
3. *Aligned with Jeff's goal* (ISSUES.md Decisions 2026-11-17: more money than buy-and-hold SPY after costs, with
   drawdowns no deeper than SPY's): long-only, no borrowing, no leverage, and some reason to expect DD ≤ market.
4. *Low turnover vs edge:* the speed limit at 10 bps needs net edge ≳ 0.35 pp × annual turnover (G3).
5. *Unseen long history exists locally or for free* (RESEARCH.md → long-history-data, the OSAP / French caches).

| Idea (registry) | Seen evidence | Screen result |
|---|---|---|
| **C3 `b1_growth_trend`** (round 4) | PRE_DEV 1993–2015 CAGR 11.1% vs 8.9%, Sharpe 0.93 vs 0.55, DD −16% vs −55%, SPA p 0.32; DEV 7.3% vs 11.6% (FAIL); turnover 2.4 | **Selected.** Passed one regime, failed the other; GTT mechanism B (`results-round4.md`); turnover 2.4 → needs ≈ 0.8 pp; β < 1 in recessions by design; ALFRED UNRATE vintages from 1960-03 + French daily market → **1961–1992 unseen for C3** |
| **TM-B `mom_decile_volscaled_french`** (TM-1) | PRE_DEV analogue 1990–2015 +5.4 pp/yr (t 2.55), DD −35% vs −50%; DEV large-cap version FAIL (PSR 0.46) | **Selected.** Momentum mechanism B/A in the literature (`strategy-evidence.md` → Theme riding); vol scaling for the drawdown; turnover ≈ 7.3 → needs ≈ 2.6 pp, below the seen edge; French momentum deciles daily from 1926-11 → **1927–1989 unseen** |
| **GP `osap_GP` long leg** (round-1 OSAP check) | post-pub 2014–15 +3.2% (t 1.03, INCONCLUSIVE); 1990–2015 +2.5% (t 2.10, descriptive); A1 quality on DEV FAIL | **Selected.** Profitability is the best-supported stock signal (RESEARCH.md conclusion 10, B); annual signal, turnover ≈ 2 → needs ≈ 0.7 pp; OSAP from 1951, Compustat clean from 1963-07 → **1963–1989 unseen** |
| SCV-1 small-cap-value tilt | 1926–2015 +1.2 pp (t 3.3), intl t 1.96 | Rejected: its whole long history is already seen (a re-test would be a rerun); bear DD ratio 1.08 (deeper than market) |
| `qqq_voltarget` (mom-qqq) | PRE_DEV +3.5 pp, SPA p 0.18 | Rejected: no Nasdaq-100 total-return history before 1985; DD ≈ market's |
| GEM dual momentum | PRE_DEV +3.3 pp; DEV −6.7 pp | Rejected: no free EAFE + aggregate-bond history before 1990 in the caches |
| SRS-1 sector rotation | 2000–15 +5.6 pp; DEV FAIL | Rejected: spec needs SPDR sector ETFs (a French-industry proxy changes the spec); turnover 6–9 |
| Unscaled momentum decile, TM-A industry momentum | PRE_DEV +5.8 / +2.3 pp | Rejected: DD deeper than the market (−53% vs −50%), against Jeff's goal |
| SUE (EarningsSurprise) long leg | 1990–2015 +1.3% (t 1.59) | Rejected: quarterly signal, turnover ≈ 5 needs ≈ 1.75 pp > the seen edge |
| R4-1 core, R7-1 growth, B1, R3-1 Carver | many | Rejected: their long histories (R8-BEAR 1926–2015, DEEPHIST 1928–60 / 1970–92) are already seen; R7-1 uses leveraged funds |
| Faber 10-month SMA | PRE_DEV sanity run only | Rejected: not a near miss (never gated); trend-on-market windows 1928–60 / 1970–92 seen via R3-1 and core proxies |

**Ranking** (prior that a real edge ≥ the speed-limit floor exists × how much unseen data): 1. GP (low turnover,
strongest literature, 26.5 years unseen), 2. TM-B (largest seen edge but turnover-heavy, 62.5 years unseen),
3. C3 (32 years unseen, but its edge is a crash-avoidance edge and 1961–92 holds fewer deep crashes).

## 1. Hypotheses (one per member; each falsifiable)

- **LH-C3:** the frozen C3 rule (B1 × growth-trend gate) on the US market (Ken French daily market as "SPY",
  DTB3 cash, real-time UNRATE vintages) earns a higher CAGR than buy-and-hold over 1961–1992 at 10 bps, with a
  smaller max drawdown, and its excess return over the market is significant after the family's SPA.
- **LH-TMB:** the frozen TM-B rule (top momentum decile, value-weighted, exposure min(1, 20% / σ̂₁₂₆) set at each
  month-end, rest in T-bills) beats the market's CAGR over 1927-07 → 1989-12 after rebalancing *and* constituent
  turnover costs, with a smaller max drawdown, significantly after SPA.
- **LH-GP:** the top gross-profitability quintile (OSAP, value-weighted, original breakpoints) beats the market's
  CAGR over 1963-07 → 1989-12 after constituent turnover costs, with a max drawdown no deeper, significantly after SPA.

Expected effect (prior, not a bar): +0.5 to +3 pp/yr each, tracking error 4–10%: power is moderate at best (G3).

## 2. Causal mechanism: who pays us

- **C3:** stock prices fall hardest in recessions; unemployment trend + price trend together flag recessions with
  fewer whipsaws than price trend alone (Philosophical Economics "Growth-Trend Timing", 2016). Counterparty:
  investors who must or choose to hold equities through recessions (pension rebalancing, buy-and-hold capital).
  Disappears if recessions stop coinciding with bear markets.
- **TM-B:** under-reaction to news and slow diffusion (Hong-Stein 1999), plus herding; vol scaling sidesteps the
  momentum crash after market rebounds (Barroso-Santa-Clara 2015, Daniel-Moskowitz 2016). Counterparty: investors
  anchored to old prices, value-rebalancers. Disappears if arbitrage capital crowds it (post-2000 decay is seen).
- **GP:** profitable firms earn more, the market under-prices profitability vs book value (Novy-Marx 2013), or it
  is a risk premium. Counterparty: investors chasing cheap-but-unprofitable or glamour firms. Long leg is weaker
  than the short leg (MPP 2025), so the long-only edge is the honest question.
- No member conditions on post-outcome variables; all signals use data available at the decision date
  (ALFRED vintages; French/OSAP portfolios formed on lagged data).

## 3. Berkin-Swedroe criteria

| Criterion | Evidence |
|---|---|
| Persistent | C3: PRE_DEV yes, DEV no. TM-B: 1990–2015 yes (t 2.55), 2008–15 weak. GP: 1990–2015 +2.5% (t 2.10). This test supplies the pre-1990 half. |
| Pervasive | Not tested here (US only). |
| Robust | Plateau neighbours below (C3, TM-B); GP: decile and liquidity-screened variants. |
| Investable | 10 bps per side + constituent turnover; speed limit at 10 bps; 20 bps stress. Implementation caveat: TM-B and GP are all-CRSP VW portfolios; our top-500 versions failed on DEV. |
| Intuitive | §2. |

## 4. Exact specs (frozen)

Common: costs **10 bps per side base** (stricter than the 5 bps floor), **stress 20 bps**; speed limit at
`gate_bps` 10. Benchmark = Ken French market (Mkt-RF + RF), buy-and-hold, no fee, no cost (conservative).
T-bills for excess Sharpe: French RF spliced to DTB3 (`deephist.tbill_monthly`) for monthly members; DTB3 `CASH`
for C3. All Sharpe / SPA / PSR on **monthly** returns (month-end compounding), ppy = 12.

**LH-C3** = `alpha_bot.strategies.round4_macro:B1GrowthTrend` with default params unchanged (B1 σ* 16%, 20-day
window, 0.10 band; UNRATE, ue_window 12, sma_months 10). Data: `deephist.equity_panels(daily French market,
DTB3 CASH, start 1954-01-04, end 1992-12-31)` with `meta["alfred"]["UNRATE"]` = ALFRED vintages
(`data/alfred.load_vintages`, realtime end 2022-12-31) and `meta["calendar"]` = the panel index. Evaluation:
`research.runner.evaluate_window(strategy, data, 1961-01-03, 1992-12-31, bps)` (causal weights on data ≤ window
end, forced first decision at the window start, vector engine: decide at close t, fill next open = next close on
French data). Monthly returns from the daily equity. Turnover = the engine's `annual_turnover` (both sides).
Comparator (report only, `kind="rerun"`): B1 `library:SpyVolTarget(cash_symbol=CASH)` on identical data/window.

**LH-TMB** = the TM-1 analogue in `scripts/explore_theme_mom.py::predev` (lines "TM-B analogue"), unchanged except
for one stricter cost: hi = French `10_Portfolios_Prior_12_2_Daily` column `Hi PRIOR` (VW), σ̂ = rolling std over
`vol_window` = 126 sessions (min periods round(0.8 × window) = 101) × √252; at each month-end
e = min(1, `target_vol` 0.20 / σ̂); e applies from the next session; daily return = e × hi + (1 − e) × French
daily RF; cost = |Δe| × bps (rebalance) **plus, new and stricter, constituent turnover e × 7.3 / 252 × bps per day**
(7.3×/yr both sides = our measured `momentum_12_1` turnover on DEV, the maximum of its 3 rows). Monthly returns
by compounding.

**LH-GP** = OSAP release 2026.10 `PredictorAltPorts_QuintilesVW`, signal `GP`, port `05` (the long leg, as the
round-1 check), minus constituent turnover 2.0×/yr both sides × bps / 12 per month (2.0 = our measured A1
`quality_core` DEV turnover).

| Member | Free parameter | Value | Source |
|---|---|---|---|
| C3 | ue_window | 12 months | GTT 2016 |
| C3 | sma_months | 10 month-ends | Faber 2007; GTT |
| TM-B | target_vol | 0.20 | Barroso-Santa-Clara 2015 (TM-1) |
| TM-B | vol_window | 126 sessions | TM-1 |
| GP | (none) | top quintile, VW, original breakpoints | Novy-Marx 2013 via OSAP |

## 5. Plateau / neighbours (all logged as trials in the family, all in each member's SPA set)

- C3: ue_window 9 and 15; sma_months 8 and 12 (runner rounding of ×0.75 / ×1.25), one at a time.
- TM-B: target_vol 0.15 and 0.25; vol_window 95 and 158 (min periods round(0.8 × window)), one at a time.
- GP: OSAP `DecilesVW` port `10`; OSAP `LiqScreen_ME_gt_NYSE20pct` port `05` (same cost).
- Pass needs every neighbour's PSR(excess vs market) ≥ 0.70 (TEMPLATE §5: primary 0.80 − 0.10).

## 6. Primary metric

Annualized excess return over the market and PSR of monthly excess returns, on the primary window. Secondary:
CAGR, excess-of-T-bill Sharpe, max drawdown, turnover, per-third excess, vs the market over exactly the same months.

## 7. Pass bars (per member, primary window, 10 bps unless stated; PASS needs every bar)

1. **Hansen SPA_c vs the market** (`validation.spa_test(excess_matrix(...))`, monthly excess, B = 2000, seed 0),
   set = the member's main + its neighbours: **p ≤ 0.10 / 3 = 0.0333** (Bonferroni across the 3 members of this
   family, so the family as a whole is held at the project's 0.10).
2. **CAGR > market CAGR** (Jeff's goal: more money).
3. **|max DD| ≤ |market max DD|** (Jeff's goal), on monthly equity.
4. **Carver speed limit at 10 bps, excess basis** (`validation.speed_limit`, turnover as in §4, tracking error and
   pre-cost excess Sharpe from monthly excess returns with the costs added back).
5. **Excess-of-T-bill Sharpe > market's at 20 bps.**
6. **PSR(excess vs market) ≥ 0.80**; every neighbour ≥ 0.70.
7. **Persistence:** annualized excess > 0 in ≥ 2 of the 3 equal-length thirds of the primary window.

Reported, not bars: SPA over all family members on their common months (1963-07 → 1989-12); vol-matched SPA;
DSR with N = the full registry (report only, as DEEPHIST rows in the runner: monthly data, and the registry's
Sharpe variance is daily and dominated by intraday rows, open validation debt G9; stated up front as a deviation
from TEMPLATE §7; computed with the registry's daily Sharpe variance × 21 as the monthly variance); a
historical-cost stress at SCV-1's small-cap cost schedule (100 bps per side to 1969, 75 bps 1970–1996) as an upper
bound on period costs (C3: a flat 100 bps, since the engine takes one cost level); the seen PRE_DEV / DEV numbers (quoted from the registry, not re-run);
DEV-window analogues 2016-01 → 2022-12 for TM-B and GP on the same French / OSAP data (report only, DEV is seen).

**Grade if a member passes:** at most **B** (unseen by us, but inside the samples later papers used: GTT 1948–2016,
Novy-Marx 1963–2010; momentum pre-1965 is outside Jegadeesh-Titman's sample but inside later long-run studies).
A pass makes the member a candidate for the normal paper path (ISSUES.md backlog), nothing more; no slot or config
changes in this branch. A fail is reported as a fail (with G3's power caveat), and no variant is re-tested.

## 8. Data windows

- **Primary (unseen):** C3 1961-01-03 → 1992-12-31 (daily, ALFRED first release 1960-03-15; panels from
  1954-01-04 for warm-up, DTB3 starts 1954-01). TM-B 1927-07 → 1989-12 (French momentum daily from 1926-11-03;
  warm-up 101 sessions). GP 1963-07 → 1989-12 (Compustat backfill bias before 1963; top-quintile N 170 in 1963-07,
  845 in 1989-12).
- **Seen, report only:** C3 PRE_DEV 1993–2015 and DEV (registry rows of round 4); TM-B 1990–2015 (TM-1 row) and a
  2016–22 French analogue; GP 1990–2015 (round-1 OSAP) and a 2016–22 OSAP analogue.
- **Holdout:** not touched. Every loader clips at 2022-12-31; the script refuses any row ≥ 2023-01-01.

## 9. Track

Confirmation-candidate. A PASS still needs a separately registered forward/paper incubation (and, for the stock
members, an investable top-500 or ETF implementation, which failed on DEV) before any capital.

## 10. Trial accounting

Trials: C3 main + 4 neighbours @10 + main @20 + main at historical costs = 7; TM-B main + 4 neighbours @10 + main
@20 + historical-cost + DEV analogue = 8; GP main + 2 neighbours @10 + main @20 + historical-cost + DEV analogue
= 6. **21 trial rows** (kinds: `robustness_deephist` for French-data rows, `robustness_osap` for OSAP rows, `stress`
for cost stresses) + 2 B1 comparator rows (`rerun`, not trials). All with monthly returns saved.
