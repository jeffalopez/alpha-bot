# Learned vs implemented: audit before the first paper trades (2026-11-02)

**Date:** 2026-11-02 05:40–06:30 UTC · **Author:** Claude (audit agent) · **Asked by:** Jeff: "if there's something we
learned and isn't implemented, implement it. At the very least, the current code should have rolled everything in
that we built or learned."

**Scope:** RESEARCH.md (What's new, Current conclusions, slot table), ISSUES.md (Decisions, In Progress, Backlog),
`research/results/*.md` next-step sections, `research/topics/broker-alpaca-live.md` and `intraday-literature.md`,
`config/paper_slots.yml`, and the engines (`execution/live.py`, `daylab.py`, `virtual.py`, `backtest/small_account.py`).
No holdout data was touched, no paid data was used, and no strategy logic changed. Live paper slots are frozen by
`research/prereg/forward_exam_2026-11.md` (CLAUDE.md §6), so category C items are listed here, not changed.

Categories: **A** execution/ops lesson · **B** forward-test candidate · **C** strategy/parameter change to a live
paper slot (frozen) · **D** doc/code contradiction.

## Implemented in this change

| # | Finding | Source | Grade | Cat | Was implemented? | Action taken (where) |
|---|---|---|---|---|---|---|
| 1 | C2 `b1_gold` (80% B1 + 20% GLD) PASSED its pre-registered round-4 bars; it is registered but was listed as "not implemented" and was running nowhere | research/topics/results-round4.md:20-34,79; ISSUES.md Backlog (old item "still lists `b1_gold` under virtual `skipped`") | B (ρ 0.94 with B1; one gold cycle) | B + D | **No.** config/paper_slots.yml listed it under `skipped` as "no registered strategy" (false: strategies/round4.py:71) | Added `virtual.strategies.b1_gold` (SPY/GLD/BIL, lookback 320, start 2026-10-30 → first simulated fill Mon 11-02 open), removed the false `skipped` entry; tests/test_slots.py pins it; dry run on live Alpaca data gave target SPY 0.774 / GLD 0.200 / BIL 0.026. ARCHITECTURE.md, ISSUES.md Decisions |
| 2 | TAX-1 pre-stated rule: a strategy whose after-tax edge is < 0 in a taxable account is flagged "IRA-only" in `config/paper_slots.yml` notes | research/results/evidence_map_2026-11.md:316-321; research/results/c6_after_tax.md:189 (`core_growth`: Roth/traditional IRA only) | B (own simulation) | D | **No** flag in config | Comment on slot5 in config/paper_slots.yml (no behaviour change). B1 and core were not flagged: C6 rates them "within noise" / "acceptable in taxable", not a negative edge |
| 3 | RESEARCH.md slot table listed only 3 virtual forward tests | RESEARCH.md "Evidence per paper slot" footer | n/a | D | Doc stale (13 virtual entries run) | RESEARCH.md: full virtual list with grades |
| 4 | RESEARCH.md said the trial registry has N = 297 | RESEARCH.md "Our backtest results" | n/a | D | Doc stale: `trial_stats()` = 523 on 2026-11-02 | RESEARCH.md updated (297 kept as the post-dedup figure) |

## Already implemented (checked, no action)

| # | Finding | Source | Grade | Implemented where |
|---|---|---|---|---|
| 5 | Auction orders (OPG/CLS) are the main execution-cost lever | RESEARCH.md conclusion 14; intraday-literature.md:88 | A | live.py OPG whole + fractional `day` leg; daylab.py auction orders (OPG/CLS) |
| 6 | Collar 2% for B1 and the ETF books (pre-set rule); per-leg 2% for SM-1; 5% for slot5 | broker-alpaca-live.md:240-250; config/paper_slots.yml header | B (own simulation) | `order_policy: collar` on all 7 trading slots (slot1/2/3/6/8/9 0.02, slot5 0.05); execution/orders_policy.py |
| 7 | Regulatory fees: SEC $20.60/$1M (from 2026-04-04), FINRA TAF $0.000195/share capped at $9.79, rounded up per order | broker-alpaca-live.md:198-216 | B | backtest/small_account.py:82-103 (`FeeSchedule`) |
| 8 | Day-lab model cost 1 bp/side; measure paper fills vs the auction print | ISSUES.md In Progress (Day-trade labs); intraday-literature.md | B | daylab.py:132 `MODEL_COST_BPS`, `fill_realism.csv` (FILL_COLUMNS, daylab.py:1151) |
| 9 | Execution vehicles SPY→IVV etc. for live only; paper keeps research symbols | execution_vehicles_2026-11.md:14,74 | A facts / B $ | execution/vehicles.py; no paper slot has `vehicles:` (tests/test_vehicles.py) |
| 10 | Risk policy: no leverage, no shorts, ≤ 10% per stock | ISSUES.md Decisions 2026-10-31 | decision | risk/manager.py:23; live.py `--max-stock-weight 0.10` |
| 11 | Never borrow (buys within min(buying power, cash)); post-open buy leg | ISSUES.md Decisions 2026-11-01/02 | decision | live.py never-borrow clip, execution/postopen.py |
| 12 | SCV-1 forward check | explore_scv1_smallvalue_tilt.md:142; scv_intl.md:73 | B | `fwd0_scv_avuv`, `fwd0_scv_ijs` (added earlier the same night; not duplicated) |
| 13 | FWD-0 stacking-fund benchmarks and slot5 financing gap | evidence_map_2026-11.md:292-297 | none (information) | config/paper_slots.yml `fwd0_*`, `financing_gap` (AQMIX skipped: not on Alpaca) |
| 14 | Live insider inputs: daily Form 4 feed tops up the quarterly sets; coverage warning | ISSUES.md Backlog (insider signals) | A (data facts) | data/live_inputs.py:38-44 (`meta["insider_coverage"]`, warnings). The "> 1 business day old" alert is not a separate alert yet (row 27) |
| 15 | Report Sharpe in excess of T-bills; leverage financed at T-bills | RESEARCH.md conclusion 6 | A | research harness (`excess_matrix(mode="vol_matched_rf")`); forward_exam.py |
| 16 | Execution telemetry (fill vs decision/open/mid) on every slot | ISSUES.md Decisions 2026-11-02 | decision | execution/telemetry.py |

## Not implemented: frozen strategy/parameter changes (category C, CLAUDE.md §6 + forward exam prereg)

| # | Finding | Source | Grade | Why not now | Next action |
|---|---|---|---|---|---|
| 17 | LAB-TME `tlt_month_end` should replace slot7's `o_tlt` sleeve (o_tlt ≈ −417 bp/yr of slot7 on DEV) | research/results/lab_tme_tlt_month_end.md:52-54,85-86 | C as an edge (exploration PASS, speed-limit FAIL) | Lab rule: ≤ 1 sleeve change per lab per quarter via a committed prereg; the engine already supports it (daylab multi-night sleeves) | Write the lab-change prereg at the next quarterly lab review (2027-Q1); measure `o_tlt` paper fills meanwhile |
| 18 | SCV-1 as the equity-leg choice (25% small value) inside slot books | explore_scv1_smallvalue_tilt.md:143 | B | Changes the traded symbols of frozen slots | Revisit after ≥ 1 year of `fwd0_scv_*` forward data, with a prereg |
| 19 | Thin legs (EFO, TYD) should trade with `day` limits, not OPG, before R7-1 sees real money | ISSUES.md Backlog (scaling playbook b); 2026-11_scaling_playbook.md §7 | B | Changes slot5's order style mid-exam; only matters at live size ≥ ≈ $100k | Implement with the live-mode code path (GO_LIVE Part F), not on paper |
| 20 | Tax-aware trading tweaks (wash-safe re-entry, holding-period band, December TLH) | c6_after_tax.md; ISSUES.md Tax follow-ups | B | Trade-changing; need a prereg and a taxable account at scale | Only if real money goes taxable at scale |
| 21 | COST-1: switch SPY legs to VOO/IVV and cash to SGOV on paper | evidence_map_2026-11.md:310-314 | B | Superseded by execution_vehicles_2026-11.md: paper keeps research symbols for the forward record | At go-live (GO_LIVE Part G) via the `vehicles:` map |
| 22 | Sector cap in the risk policy | ISSUES.md Backlog (risk policy items) | decision | SIC codes are today's, not point-in-time; adding a cap changes stock-slot weights mid-exam | Build after the exam, with a PIT SIC source |

## Not implemented: other open items (with next action)

| # | Finding | Source | Grade | Cat | Next action |
|---|---|---|---|---|---|
| 23 | Collared orders: verify paper accepts OPG *limit* and fractional `day` *limit*; fall back to `opg_whole` if rejected | ISSUES.md:180-185 | n/a | A (verification) | Check the first execute reports (Mon 11-02 broker_status); count G6 from the first collared fill. Cannot be done before the run |
| 24 | Pending sells must not count as buying power at multiplier 1 | ISSUES.md:187-191 (a) | n/a | A (verification) | Observe on slot7/slot9 in the first week |
| 25 | Same-day VIX source for `spy_vixtarget` (FRED VIXCLS lags 1-2 sessions) | ISSUES.md Backlog (virtual follow-ups) | n/a | A | Only needed before it could ever run on a paper slot; it FAILED its bar, so low priority |
| 26 | `stmom_top500_long` / `quality_core` as virtual tests | ISSUES.md Backlog | n/a | B | Not needed: they run on paper slots 2 and 3; the virtual runner lacks a monthly top-500 universe |
| 27 | Insider feed staleness alert (> 1 business day) as a monitor alert | ISSUES.md Backlog (insider signals) | n/a | A | Small monitor change; do it after the first week, once the live feed's real timing is seen in `meta["insider_coverage"]` |
| 28 | Maintenance agent checks `health.json` age ≤ 3 days; crons kept alive | ISSUES.md Backlog (monitoring follow-ups) | n/a | A | Ops routine change, not trading code; after the first week |
| 29 | Net-issuance small/mid sleeve | explore_netiss_smallmid.md:103-109 | B− (weak after 1993) | B | No registered strategy implements it; needs a confirmation prereg first |
| 30 | DSR variance rule (daily-return rows only) not applied in `trial_stats()` | ISSUES.md Backlog (research process) | n/a | D | Needs a written decision before the next DSR-based verdict; no trading impact |
| 31 | B1 deployment row (kill rules, SGOV cash) in `research/deployments.csv` | ISSUES.md Backlog | n/a | A | Before any live proposal (re-run `stress_rehearsal.py` with SGOV first) |
| 32 | RESEARCH.md: add "no cash accounts", account-config fields, 2026-10 liquidity snapshot | ISSUES.md:187-191 (d) | n/a | D | Next RESEARCH.md prune pass (doc only) |

## Notes

- Test runs in this worktree must use `PYTHONPATH=src`: the venv's editable install points at the main checkout,
  so without it pytest silently tests main's `config/paper_slots.yml` and code.
- `b1_gold`'s gold drift is path-dependent within a month; with a 320-session rolling window it re-derives from the
  window start, and the month-end reset bounds the effect to under one month. It is a forward check, not an exam
  candidate, and no live slot reads it.
