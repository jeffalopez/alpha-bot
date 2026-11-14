---
schema: 1
id: ns3-shock-freeze
kind: exploration
family: spy_vol_timing
strategy: alpha_bot.strategies.rq_ns3_shock_freeze:SpyVolTargetShockFreeze
params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH, shock_threshold: -0.03, freeze_sessions: 5}
free_params: []
plateau: false
data: {source: longhist, symbols: [SPY, CASH], extend: true}
benchmark: SPY
costs: {base_bps: 10, stress_bps: [5], gate_bps: 10}
speed_limit_basis: absolute
windows:
  - {name: PRE_DEV, start: 1993-01-29, end: 2015-12-31, bps: [10, 5]}
  - {name: DEEPHIST, start: 1927-01-31, end: 1992-12-31, bps: [10]}
  - {name: DEV, bps: [10]}
comparators:
  - {label: b1, strategy: alpha_bot.strategies.library:SpyVolTarget, params: {sigma_target: 0.16, vol_window: 20, band: 0.1, cash_symbol: CASH}}
bars:
  # Gate 1: SPY (VFINX-spliced history for warm-up) 1993-01-29 -> 2015-12-31, daily. Improvement vs plain B1.
  - {window: PRE_DEV, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: PRE_DEV, bps: 5, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: PRE_DEV, metric: cagr, op: ">", ref: b1.cagr}
  - {window: PRE_DEV, metric: abs_max_drawdown, op: "<=", ref: b1.abs_max_drawdown, plus: 0.03}
  - {window: PRE_DEV, metric: turnover, op: "<", ref: b1.turnover}
  - {window: PRE_DEV, metric: speed_limit_pass, op: "==", value: 1}
  # Gate 2: Ken French daily US market 1927-01-31 -> 1992-12-31 (1929-32, 1937, 1962, 1973-74, 1987), monthly stats.
  - {window: DEEPHIST, metric: sharpe_tbill, op: ">", ref: b1.sharpe_tbill}
  - {window: DEEPHIST, metric: abs_max_drawdown, op: "<=", ref: b1.abs_max_drawdown, plus: 0.03}
notes: >
  Registered 2026-11-14 from research/QUEUE.md ns3-shock-freeze (research/topics/news-shocks.md -> NS-3). B1
  spy_voltarget exactly as registered, plus one rule: after a session whose SPY close-to-close return is <= -3%, the
  target weight may not fall below its pre-shock value for the next 5 sessions. Family spy_vol_timing is exhausted
  (~144 registry rows) and B1's DEV and holdout are spent, so the gate is pre-2016 only; DEV is a report. Trial 1 of
  2 (trial 2: research/prereg/ns3-shock-freeze-2p5.md, -2.5%). An extra family SPA bar over every existing family
  row (the registry rows carry no family tag, so the runner cannot see them) is computed by
  research/prereg/ns3_shock_freeze_analysis.py exactly as specified in section 7 of this file.
---
# Pre-registration: NS3-SHOCK-FREEZE, B1 with a 5-session no-de-risk freeze after a -3% day (EXPLORATION, 2nd-look rules)

Registered: 2026-11-14, before any result. Written from the `ns3-shock-freeze` entry of `research/QUEUE.md` (source:
`research/topics/news-shocks.md` → *Testable hypotheses (ranked)* → NS-3). Run on the Mac (venue `mac_sandbox`,
scrubbed env, empty HOME, fresh free data) by a research agent of the main session.

**Results seen so far for this idea:** none for the freeze rule on any window. Plain B1 has been seen on every window
used here: PRE_DEV 1993–2015 (rounds 1–4, many reruns), DEV 2016–2022, the 1926-07 → 2015 French-daily robustness
row, the 1970–1992 DEEPHIST reruns, the 1980–2022 stress rehearsal (`research/topics/results-audit-holdouts.md` →
*Stress rehearsals*), and its holdout (spent). The news-shocks event catalog (21 hand-picked shocks 1987–2022, median
17 sessions to regain the pre-shock close) is descriptive and motivated the idea. So only the *difference* made by
the freeze is untested. Because DEV has been seen for B1 and the family `spy_vol_timing` is exhausted, the decision
gate is pre-2016 data (QUEUE rule 3); **DEV 2016–2022 is reported as already-seen context, not evidence**. Nothing on
or after 2023-01-01 is touched; there is no holdout look.

## 1. Hypothesis
Adding a shock freeze to B1 (after any session t with SPY close-to-close return r_t ≤ −3%, the target weight decided
at the closes of t … t+4, i.e. held in sessions t+1 … t+5, may not be below the weight held in session t) raises B1's
excess-of-T-bill Sharpe and CAGR over 1993-01-29 → 2015-12-31 at 10 bps (and at 5 bps), with at most 3 pp more max
drawdown and lower turnover, and raises excess Sharpe on the US market 1927–1992 with at most 3 pp more max
drawdown. Expected effect: small, +0.00 to +0.05 excess Sharpe, +0.0 to +0.3 pp/yr; prior: coin flip, because 1929–32,
1987-10-19 → 10-26 (partly), 2000–02 and 2008-09/10 are exactly the cases where freezing hurts.

## 2. Causal mechanism: who pays us, and why
- B1 reacts with a lag: the 20-day vol estimate jumps on the shock day, so B1 sells at the next open, close to a
  short-horizon low. Liquidity-driven sell-offs partly revert within days (Nagel, RFS 2012, liquidity provision
  premium rising with VIX [B]; Baltussen-van Bekkum-Da, JFE 2019, index-level short-horizon reversal [B]; our catalog:
  14 of 21 shocks regained the pre-shock close in 3–22 sessions [C]).
- Who pays: forced and volatility-targeting sellers (risk-parity, vol-control funds, margin calls) who must sell after a
  vol spike regardless of price; the freeze is a delayed version of the same rule, i.e. it supplies liquidity to them
  for 5 sessions.
- What would kill it: shocks that are the start of a fundamental bear (1929-10, 2008-09/10, 2020-02): then the delay
  costs the drop of the next 5 sessions. The result may hinge on 2–3 events, so per-event attribution is reported.
- No conditioning on post-outcome variables: the trigger uses only the close of t; the floor is the weight held at t.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | Index-level short-horizon reversal after 1999 out of sample (Baltussen-van Bekkum-Da 2019) [B]; tested here 1927–2015 |
| Pervasive | Not tested here (US only); BvBD find it across index futures [B] |
| Robust | 2 trials: −3% (this file) and −2.5% (`ns3-shock-freeze-2p5.md`); the idea needs both to clear the PRE_DEV Sharpe bar (§7) |
| Investable | Trades less than B1 by construction (it can only delay or skip a cut); turnover and speed-limit bars |
| Intuitive | §2 |

## 4. Exact spec (frozen)
- Code: `alpha_bot.strategies.rq_ns3_shock_freeze:SpyVolTargetShockFreeze` (`spy_voltarget_shockfreeze`), a subclass of
  `library.SpyVolTarget`. With no shock it is bit-identical to B1 (unit test).
- Raw exposure: B1's, w_raw,t = min(1, 0.16 / σ̂₂₀,t), σ̂ from SPY daily close-to-close returns ≤ t (annualised).
- Shock: r_t = close_t / close_{t−1} − 1 of the panel's SPY close (total-return adjusted; VFINX proxy before 1993-01-29;
  the French daily market in DEEPHIST) with r_t ≤ `shock_threshold` = −0.03.
- Floor: for every decision date u with t ≤ u ≤ t+4 (sessions), floor_u = held_{t−1}, the banded weight decided at the
  close of t−1 (held during session t). Several active shocks: the highest floor applies. Target
  x_u = max(w_raw,u, floor_u) on frozen dates, w_raw,u otherwise; then B1's band unchanged: the held weight changes to
  x_u only if |x_u − held| > 0.10 (first valid evaluation always sets it). Increases are never blocked. Normal B1
  targeting resumes at the close of t+5.
- Weight 1 − held in CASH (FRED DTB3 T-bills). Decision at close t, fill at the open of t+1 (runner engine; DEEPHIST:
  next close, OHLC equal).
- Comparator `b1`: `library:SpyVolTarget` with the same frozen params (rows `kind=rerun`, must reproduce the registry).

| Parameter | Value | Source |
|---|---|---|
| sigma_target | 0.16 | B1 frozen (round 1) |
| vol_window | 20 | B1 frozen |
| band | 0.10 | B1 frozen |
| shock_threshold | −0.03 | NS-3 as written in news-shocks.md (fixed before any run) |
| freeze_sessions | 5 | NS-3 (one trading week; BvBD's 5-day reversal horizon) |

The NS-3 text's alternative trigger "or a VIX one-day rise ≥ 30%" is **not** tested (VIX starts 1990, so it cannot run
on the 1927–1992 gate); it is not a trial. Free parameters: none estimated; both NS-3 values are fixed above.

- Costs: 10 bps gate; 5 bps base-cost sensitivity on PRE_DEV (bars at both).

## 5. Plateau test
No free parameter is estimated. The only neighbour is the pre-registered second trial at −2.5% (§7, §10).

## 6. Primary metric
Excess-of-T-bill Sharpe (`sharpe_tbill`) vs the b1 comparator on PRE_DEV 1993–2015 at 10 bps. Secondary: CAGR, max
drawdown, turnover, DEEPHIST 1927–1992, DEV report, the crash-episode table and the per-event attribution below.

## 7. Pass bars (all must hold; decided now)
Runner front-matter bars (verdict of this file's run):
- PRE_DEV 1993-01-29 → 2015-12-31: `sharpe_tbill` > b1's at 10 bps **and** at 5 bps; `cagr` > b1's at 10 bps;
  `abs_max_drawdown` ≤ b1's + 0.03; `turnover` < b1's; Carver speed limit passes at 10 bps (absolute basis: B1 is a
  risk-reduction sleeve, its pre-cost Sharpe vs SPY's excess is not the claim; same basis as every B1 variant).
- DEEPHIST 1927-01-31 → 1992-12-31 @10 bps: `sharpe_tbill` > b1's; `abs_max_drawdown` ≤ b1's + 0.03.

**Family SPA bar (extra, computed by `research/prereg/ns3_shock_freeze_analysis.py` after both trials ran):**
Hansen SPA vs SPY, consistent p (`validation.spa_test`, stationary bootstrap, 2000 draws, seed 0, Politis-White block
length), mode `vol_matched_rf` (each series levered ex post to SPY's volatility, financed at T-bills: a positive mean
⇔ a higher excess-of-T-bill Sharpe than SPY; the audit-preferred mode), on the common dates of the members, p ≤ 0.10.
Members: every row of `research/trials.csv` (after both runs) whose strategy is one of `spy_voltarget`,
`spy_trend_vol`, `spy_vixtarget`, `spy_crash_only`, `spy_carver`, `spy_voltarget_shockfreeze` (SPY only, no `@country`
swap), with `cash_symbol` CASH or BIL (the SHY row belongs to family `riskoff_asset`), `slippage_bps` = 10,
`period_start` 1993-01-29 and `period_end` 2015-12-31, and a saved return series, any kind, one per `returns_hash`.
Series are read from the main return store (`~/alpha-bot/data/cache/research_returns`, read-only) and the run's
sandbox store. A member row whose series is found nowhere is listed; if any such row is a trial (not `rerun`), the bar
fails closed. The raw-excess SPA p (mode `excess`) over the same members is reported, not a bar (B1-type sleeves have
a negative mean excess return over SPY by design).

**Idea verdict:** PASS only if (a) every front-matter bar of this file passes, (b) the family SPA bar passes, and
(c) trial 2 (−2.5%) also has `sharpe_tbill` > b1's on PRE_DEV at 10 bps (its own front-matter verdict is reported).
If this file fails and trial 2 passes, the idea FAILS: no switch to the neighbour (that would be selection on the
gate); any follow-up is a new hypothesis on unseen data. Kill rule: any bar fails.
Too-good check: an excess-Sharpe gain over B1 above +0.15, or a max-drawdown cut above 10 pp, is treated as a probable
bug (look-ahead in the trigger) and investigated before any reading.

**Reported (not bars):** for both gate windows, per crash episode, B1 vs freeze vs the market: return, max drawdown,
sessions from trough to recovery of the prior peak (`backtest.stress.window_stats`). Episodes fixed now:
1929-09-03 → 1932-06-01, 1937-03-06 → 1938-03-31, 1940-05-09 → 1940-06-10, 1946-05-29 → 1946-10-09,
1962-03-15 → 1962-06-26, 1969-11-28 → 1970-05-26, 1973-01-11 → 1974-10-03, 1987-08-25 → 1987-12-04,
1989-10-09 → 1989-10-31 (DEEPHIST); 1997-10-07 → 1997-10-28, 1998-07-17 → 1998-10-08, 2000-03-24 → 2002-10-09,
2007-10-09 → 2009-03-09, 2010-04-23 → 2010-07-02, 2011-07-07 → 2011-10-03, 2015-08-10 → 2015-09-29 (PRE_DEV); DEV's
2018-Q4 and 2020-02/03 as context. Plus per-event attribution: for every shock date, freeze minus B1 cumulative return
over the 5 frozen sessions and over the next 25 sessions, the number of shock events, and the share of the total
log-return difference explained by the top 3 events.

## 8. Data windows
- PRE_DEV 1993-01-29 → 2015-12-31 (gate), `longhist` SPY (VFINX before 1993-01-29 for warm-up) + CASH; 10 and 5 bps.
- DEEPHIST 1927-01-31 → 1992-12-31 (gate): Ken French daily market (CRSP VW) + T-bills (French RF before DTB3),
  runner `_deep` (daily rule, monthly evaluation). Warm-up from 1926-07.
- DEV 2016-01-01 → 2022-12-31 at 10 bps: report only (seen for B1).
- Nothing on or after 2023-01-01. No holdout look (B1's holdout is spent; a later look for a *new* hypothesis would be
  a 2nd look and needs its own audit).

## 9. Track
Exploration (2nd-look rules). A PASS makes the freeze a candidate for a confirmation prereg on unseen data (e.g.
other countries' daily indices) and a virtual forward test; it never changes a live slot by itself.

## 10. Trial accounting
This file: PRE_DEV main × 2 costs (1 robustness_predev + 1 stress) + DEEPHIST main × 1 + DEV main × 1 (exploration) =
4 trial rows, plus 4 b1 comparator rows (kind=rerun) = 8 registry rows. With trial 2: 8 trial rows, 16 rows in all,
2 idea-level trials, family `spy_vol_timing`. Bug-fix re-runs are logged `kind=rerun`.
