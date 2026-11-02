# Architecture detail moved 2026-11-02 (archived from ARCHITECTURE.md)

> Moved verbatim from `ARCHITECTURE.md` (Data flows) to keep it under the 32,000-char warning (CLAUDE.md §2).
> It describes the code as of 2026-11-02; the module docstrings are authoritative. Not maintained.

### Research

```
Alpaca assets + corporate actions + KNOWN_DELISTED (+ EDGAR dead tickers, data/delisted.py) ─► candidates
  └─► BulkBars raw ─► split_segments ─► build_membership (month-end top N) ─► members
        └─► BulkBars adjusted, split-repaired (+ SPY) ─► Panels ─► clip_to_dev ─► SPY dividend patch
              ─► SignalStrategy.weights ─► run_vector_backtest ─► metrics vs SPY
                    ─► research/trials.csv (+ returns parquet in the cache) ─► validation.py (DSR, SPA, PBO, speed limit)
EDGAR companyfacts / submissions / Form 4 ─► data/stock_inputs (PIT month-end panels) ─► strategies/library
EDGAR indexes, 13D, 8-K, FTS, 13F, 10-K text, Wikipedia ─► data/{events,thirteenf,filing_text,…} ─► backtest/{events,xsection}
House Clerk PTR zips/PDFs + GPO CDIR ─► data/congress (filing-date PIT, leaders) ─► scripts/explore_congress (backtest/events CARs)
Alpaca research panels vs Yahoo ─► data/crosscheck ─► scripts/data_crosscheck (audit)
  universe pickle + corporate actions + minute closes + Yahoo ─► data/panel_fixes ─► universe_*dq1_*.pkl (load_universe default)
data/longhist ─► long_panels ─► periods.run_predev (PRE_DEV only) ─► trials.csv (robustness_predev)
data/deephist ─► backtest/monthly_proxy (1970–1992 report-only check)
sleeve strategies ─► portfolio/allocator ─► vector engine ; stress.rehearse ─► reports/stress/ ─► kill rules
holdout.py (flag-gated, logged) is the only consumer of data after 2022-12-31.
```

Survivorship limits: SIP history starts 2016-01-04; dead names come from Alpaca's inactive list, corporate
actions (mid-2018+), `KNOWN_DELISTED` and (`v2`) SEC insider-filing tickers; exchange and common-stock status are
today's (`research/topics/survivorship-universe.md`).

### Autonomous research runner (`research/runner.py`, `.github/workflows/research-run.yml`)

```
cloud agent: strategies/<module>.py + research/prereg/<id>.md (front-matter) ─► commit on a research branch
  ├─ venue A (local): python -m alpha_bot.research.runner run research/prereg/<id>.md
  └─ venue B: dispatch research-run.yml {prereg, ref} ─► budget guard (--job research: SURPLUS tier only,
        switch read from the default branch's config/budget.yml) ─► runner with ALPHA_BOT_RESEARCH_ONLY=1
cloud routine (ops/routines/research_engineer.md, daily 23:00 UTC): research/QUEUE.md ─► branch research/<id> ─►
  scripts/research_dispatch.py: local checks (runner validate, branch allow-list, pushed head) ─► one dispatch per
  UTC day ─► budget pre-check ─► dispatch + poll ─► artifact ─► exit 0 ran | 75 try tomorrow | 2/3/4/5 ─► draft PR
runner: prereg.parse (schema, ≤ 3 free params, no holdout) ─► prereg + code committed, sha256 unchanged since the
  first run (research/prereg_runs.csv) ─► data provider (longhist / country panels / deephist / Alpaca universe,
  every panel < 2023-01-01) ─► run_dev | evaluate | deephist ─► log_trial ─► DSR, family SPA, speed limit ─► bars
  ─► research/results/<id>.{md,json} ─► (venue B) commit to the research branch, never to main
```

The runner has no holdout window and no flag for one. `ALPHA_BOT_RESEARCH_ONLY=1` makes `AlpacaBroker`
order submit/cancel raise before the client is touched.

### Day-trade labs (`.github/workflows/daylab.yml`, slots 4 and 7)

```
8 weekday crons (morning, 14:45 UTC `repair`, afternoon) ─► slot keys missing? no-op
  └─► daylab.py run --execute: account check ─► clock/calendar ─► refresh lab orders ─► reconcile lots
        ├─► exits: per-lot plan ─► one-night: OPG sells (before 09:27 ET) or market (late)
        │          multi-night (exit_session E): held; on E a CLS sell in [open, close−12); missed ─► next chance + alert
        ├─► entries in [close−60, close−12) min: data/daylab_data bars ─► each sleeve's signal ─► CLS buys
        └─► measure: real auction open/close prints ↔ fills ─► fill_realism.csv, trips.csv
monitor.yml `daylab` job ─► daylab.py monitor: checks ─► health/<slot>.json, flags, Friday lab reports
```

Labs are a learning track: measurement only, never a promotion path. Lots are per sleeve. A multi-night lot (sleeve
type `tlt_month_end`, exit = the month's last session from the Alpaca calendar) blocks only its own sleeve. It is
sized against cash like every buy, so concurrent lots never borrow. `tests/daylab_replay.py` and its golden file
`tests/fixtures/daylab_replay_head.json` pin the behaviour of the one-night sleeves.

### Local fallback (`ops/fallback.py`, launchd on Jeff's Mac)

```
launchd (weekdays: morning / afternoon / evening) ─► fallback run --phase P ─► lock; DISABLE file? exit
  ─► Alpaca calendar (non-session → exit) ─► code/ := release.py's pick (last-green; moved? re-exec once)
  ─► plan(): per job, evidence that GitHub ran today on paper-reports? present → skip, else run in the act window
  ─► Actions API: a GitHub run in progress → wait, re-plan; still running at cutoff → skip
  ─► run missing jobs with the workflow's exact argv (own cwd/cache, that job's two key variables only)
  ─► one commit per job + a separate runs.log commit, push with cherry-pick retry; a conflicting commit is
     saved to rejected/ and dropped; GitHub unreachable → work from the local copy, replay commits later
```

Any execute trace counts as "ran". No duplicate orders by construction (deterministic client ids, the
engine skips ids already at the broker). Kill switch and flags come from the state files, as on GitHub.
Local dirs: `~/alpha-bot-fallback/`; log `~/alpha-bot/logs/fallback.log`.

### Monitoring (`.github/workflows/monitor.yml`, weekdays 21:30 UTC)

```
selftest (pytest once; budget-guarded) ─► per-slot matrix: engine --dry-run on a copy of state ─► monitor/run.py:
  calendar ─► heartbeat ─► broker checks (own leftover orders, fills, equity sanity) ─► drift
    ─► crosscheck (LOG: held symbols vs Yahoo ─► reports/monitor/<slot>/crosscheck.csv) ─► tiers.apply_findings
    ─► state/<slot>/{HALT_SAFE,DEGRADE,RESYNC}, alerts/<slot>/, health/<slot>.json, Friday weekly report
daylab job ─► lab monitors ─► ops.budget refresh + surplus (after_close) ─► monitor.combined (health.json, digest)
     (+ monitor/bands: config/expected_bands.json × each slot's equity log ─► outside 5–95 = LOG note)
  ─► monitor.dashboard (DASHBOARD.md + dashboard/<slot>.svg) ─► scripts/push_paper_reports.sh
```

Tiers: HALT_SAFE (hold), DEGRADE (plan but submit nothing), LOG (record only). HALT_SAFE clears after 2 clean
evaluated checks, the others after 1 (one check per day, except that a same-day re-run with a passing self-test
clears the self-test DEGRADE). Self-healing is operational only: nothing changes a strategy, its params,
or a threshold. A scheduled maintenance agent reads `health.json` and `alerts/`.

### Actions minute budget (`ops/budget.py`, `config/budget.yml`)

```
Actions API (runs + jobs) ─► ops/budget.json on paper-reports ─► used, profile, projection, reserve, tier,
  P(month-end ≥ 2,000)
guarded job: "Budget guard" step ─► run=true|false ─► rest of the job
monitor daylab job: refresh ─► surplus after_close ; daylab 19:20 UTC: surplus intraday ─► dispatch optional.yml
```

Essential jobs (paper `paper`, daylab `lab`, monitor `slot` + `daylab`) are never guarded. Guarded: monitor
`selftest`, paper-trade `prewarm` and `virtual`, optional.yml, research-run.yml (SURPLUS tier only; `research_run` enabled
on the default branch since 2026-11-02, proof in `tests/test_research_budget_safety.py`), release.yml `tests` (+ its dry runs and promote; release.yml
`workflows` is essential). `tests/test_budget.py` fails if a job is in neither class.

### Live paper trading (`.github/workflows/paper-trade.yml`)

Moved from ARCHITECTURE.md on 2026-11-03 (size cap); verbatim except the keyless paper gate on the 14:45 line.

```
cron 12:50 / 13:50 UTC ─► live.py --slot slotN (that slot's keys only): Alpaca clock + calendar ─► in the pre-open
  window on a session? else no-op (runs.log)
  └─► state (paper-reports) ─► reconcile broker vs baseline + last run's fills ─► halt on mismatch
        └─► data/live.py bars through t (+ monthly top-N universe) ─► check_data (stale/missing/implausible)
              ├─► [--fundamentals] data/live_inputs (+ form4_live, live_13d) ─► month-end signal panels
              └─► strategy weights at t ─► validate ─► RiskManager.apply ─► plan_rebalance ─► check_orders
                    ─► clip buys to min(order buying power, cash) (− 0.5%; `report.bp_clipped`; clipped symbols →
                       `last_target.postopen = due`)
                    └─► intents saved ─► OPG whole + day fractional orders (collared limits per slot policy),
                        deterministic client ids ─► shadow test ─► reports/<slot>/YYYY-MM-DD.{md,json}
cron 14:45 UTC (+ 13:50 UTC in EDT) ─► keyless paper gate (ops/precheck.py, fail open) ─► stdlib "Post-open pass due?" step (state/<slot>/ on paper-reports) ─► only if
  due: live.py --phase postopen in [open + 5, 11:00) ET ─► auction settled? ─► same-day reconcile ─► re-plan toward
  the same target at the prior close, clipped symbols' BUYS only (shadow.plan_postopen_legs) ─► same never-borrow
  budget from the filled sells' cash ─► day limits ``…-bp`` ─► reports/<slot>/YYYY-MM-DD.postopen.{md,json},
  postopen.log (runs.log stays the morning's record)
then: execution/virtual.py --all ─► each virtual strategy's decisions on live bars ─► simulated equity
      (next open, 5 bps) ─► state/virtual/ + reports/virtual/
```
