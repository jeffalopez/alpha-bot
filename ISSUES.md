# Issues & Goals

> **Current material only.** The pre-push hook requires this file to be updated on **every** push, and caps it at
> 40,000 chars (warns above 32,000). Finished work goes to `docs/history/done-YYYY-MM.md` (by date), not here;
> keep the newest few Done lines below only until the next monthly roll-over. Decisions stay listed here as one
> line each; their full text is archived. History: [Oct 2026][h10] · [Nov 2026][h11].

## 🎯 Goals

1. **North star (Jeff, 2026-11-17):** end with **more money than buy-and-hold SPY** (higher after-cost, after-tax
   total return), with falls no deeper than SPY's, over a full paper-trading period. Keep improving until a book
   does. Until one proves it on paper, the real-money default is plain SPY, never a book that trails it.
2. Build a trustworthy backtester first. Bad backtests are how most bots "win" on paper
   and then lose money.
3. Never risk real money before a strategy passes backtest *and* paper trading.

**Where things stand (2026-11-30):** nine paper accounts trading since 2026-11-02 (slot1 B1 `spy_voltarget`,
slot2 flagship SB-3 `superbot_growth` from the 12-01 release (was `stmom_top500_long`), slot3 `quality_core`, slot4 +
slot7 day-trade labs, slot5 R7-1 `core_growth`, slot6 `smallmid_composite`, slot8 R4-1 `core_portfolio`, slot9 SPY
control; `config/paper_slots.yml`). Both holdout looks failed; the **forward exam** (earliest verdict 2027-05-06) is the
path to go-live gate G1; after a pass, real money starts at $1,000 in the IRA. No real money yet.

## 📌 Decisions made

- 2026-12-05: **Mac backup network resilience**: `ops/fallback.Repo.git` retries network git commands (fetch/push/
  ls-remote/pull) 3× with 5 s/15 s backoff on transient errors (reset, early EOF, timeout, DNS), never on a real push
  rejection; tests added. Switching the backup clones from SSH to HTTPS (gh credential helper) was blocked by the
  permission check (credential change) and is not done; SSH + retries for now.

- 2026-12-05: GitHub repo setting `delete_branch_on_merge` turned on (Jeff: keep the repo clean): score and research
  branches now disappear once merged. Local Mac checkout pruned to `main`. The 4 salvaged fomc-cycle trial rows +
  prereg_runs row are committed now (missed in the salvage commit).

- 2026-12-05: **GitHub branches cleaned** (Jeff: one clean tree): 70 fully merged branches deleted (only `main` and
  `paper-reports` remain after this). Salvaged before deleting the 5 unmerged ones: fomc-cycle FAIL results, prereg,
  code, 4 trial rows + its prereg_runs row (count every trial; QUEUE → done); the stopped small-account floor study's
  report (reports/live_readiness/small_account_floor.*); the cloud probe note (docs/history/probe_cloud_capability.md).
  Dropped without salvage: rerun-r3-1 smoke test (reproduced on the Mac 11-02), tom-oos (never run; stays queued).

- 2026-12-04: Weekly review 12-04 ([review](research/reviews/weekly_2026-12-04.md)): 10 LOG alerts, no code bug, nothing
  changed. slot2 SB-3 switch verified (11-30 → 12-02; book = `sb3_superbot` target; one-off cost ≈ 0.5 pp vs its twin). Shadow
  TE reviewed (B1 0.43%, core 0.61%; growth 2.78% and slot6 5.06% from known one-off days, decaying). 2 A5 fills explained.

- 2026-12-01: **Month-start incident fixes** (slot6 never traded, slot3 aborted; causes: [done-2026-12](docs/history/done-2026-12.md)). (1) Cache keys: a new
  month's restore now tries the slot's OWN previous-month entry before any other slot's (`live-<prev>-<slot>-`;
  paper-trade, release, monitor). (2) Budget: the prewarm nights before a month's first two weekdays are essential.
  (3) One engine bound for stock slots, `ops/fallback.py STOCK_ENGINE_TIMEOUT_MIN` = 45 (was 22/24/18 by runner;
  paper job 57, lease TTL 60, release dryrun job 100; test-held equal). (4) A calendar-scheduled strategy whose
  latest rebalance never traded (aborted / timed out / not run) is caught up the next session (`missed_rebalance`,
  reason `resume`; daily / banded schedules excluded). (5) Turnover guard history = the strategy's own past
  rebalances measured from the price-drifted book, like the plan (`drifted_turnover_history`); the 25% floor and
  1.5× rule are unchanged, a whole-book spike still aborts (tests both ways). (6) Form 4 404 = gone, skipped for good.
  (7) Mac `fallback prewarm` (launchd 00:20 PT, month-edge nights): warms the fallback's own run/<slot> caches.

- 2026-11-30: Bug-hunt note 1 fixed: `plan_rebalance` day-style (post-open) now drops a fractional leg under Alpaca's $1
  minimum with a note (regression test; could not happen at today's $25 min_notional). Note 2 (cosmetic `clipped`
  flag with no buys) left as is: no behaviour impact.

- 2026-11-30: **Thorough property/stress hunt** (no code bug found, tests only): whole suite under
  `HYPOTHESIS_PROFILE=thorough` + seeds 1–10 + serial / reversed-module / loadfile orders all green. Added
  `tests/property/test_prop_{strategies,postopen,gates}.py` (44 price-only strategies; morning → auction → post-open
  money invariants; never-borrow clip; simulator equity identity; SPA/PBO/speed-limit/bootstrap determinism);
  `test_prop_postopen` joins `selftest.TRADING_CRITICAL`. Two edge notes under *Needs Claude review*, neither
  reachable with production settings, so code left as is.

- 2026-11-30: **Breaker R4 decided**: on a live account's first funded session (no after-close history AND broker
  last_equity 0/missing) the circuit breaker is skipped as not evaluable (report note), never tripped; with any history
  a 0 equity still trips. `circuit_breaker.first_funded_session` + test.

- 2026-11-30: **FWD-TURN registered** (Claude; [prereg](research/prereg/fwd_turn_2026-11.md) committed before any code or
  data run; draft deleted): virtual `fwd_turn_core` = `core_portfolio` with only the trend sleeve's on/off rule swapped
  for the long-only Goulding-Harvey-Mazzoleni dynamic speed (`strategies/rq_core_turn.py`). Formula signs verified on
  the rendered equations of the authors' WP (Prop. 5, eqs. 22–23) + own derivation; the FAJ 2023 eq. 9 "1 −" is a
  misprint. Mixing weights estimated once on ≤ 2022-12-31 longhist data (`scripts/fwd_turn_alpha.py` →
  `research/prereg/fwd_turn_alpha.json`, a prereg artifact, no trial row), frozen in the config. Day 0 = 2026-12-31
  close; looks at sessions 252 (KILL only) and 504 (PASS: NW t ≥ 1.28, DD ≤ core's, fresh audit). Golden test pins
  every running ETF ledger/paper slot byte-identical. No orders, no slot change, no spend.

- 2026-11-30: **FWD-LEAN registered** (Claude; [prereg](research/prereg/fwd_lean_2026-11.md), committed before the ledger;
  draft deleted): virtual `fwd_lean_sb3` = `sb3_superbot`'s exact spec with only `funds` = UPRO ×3, TMF ×3, UGL ×2 (EFA,
  IEF held 1×; EFO, TYD dropped). Zero new code (`CoreGrowth` `funds` param). Day 0 = the 2026-12-31 close (first fill
  2027-01-04 open); looks at sessions 252 (KILL only, ≈ 2028-01) and 504 (verdict, ≈ 2029-01): non-inferiority vs SB-3
  (NW t vs a −1.0 pp/yr margin ≥ 1.28), cap share ≤ 15%, DD ≤ SB-3's + 2 pp, fresh audit. A PASS only sets SB-3's
  vehicle set for live sizes where EFO/TYD block it. Cost ≈ 1–3 s/day in the virtual job (dry run: 5 s CPU for 20
  sessions incl. a 1400-day warm-up); no orders, no slot change, no data/LLM spend.

- 2026-11-30: **Trading-path review (independent, changes since 11-17)**: 3 fixes, all tighten or are report-only
  (`tests/test_review_trading_path_2026_11.py`, trading-critical). R1 live `_final_order_checks` now counts buy
  orders already open at the broker against cash (never borrow; it compared new legs with the full cash). R2
  `alpaca_live.config_problems` halts when the account record lacks `status` / `multiplier` (was read as ACTIVE / 1).
  R3 `last_equity == 0` (funded after the last close): paper_return uses the broker equity like the start does, and no
  0 enters `equity_log`. Reviewed without findings: `decision_marks`, `previous_strategy_holdings` (+ repair/12-01
  rebalance carry the switch's limit), live locks, breaker, order paging, account pin, `StateUnreadable`, lease
  re-sync, monitor/release step-scoped keys, fail-soft archive/event-log steps, merge-scores orphan PRs. slot2's
  11-30 switch behaved as designed: 76 OPG sells + 6 buys clipped to $40k cash (never borrow), turnover 194.9% ≤
  200.9%; post-open pass sold 73, bought $525k from filled sells; the rest is the 12-01 repair under the carried limit.

- 2026-11-30: **Beat-SPY levers research pass (Claude; fresh search, [topic](research/topics/beat-spy-levers-2026-11.md)):** no
  2023–26 source gives an A-grade return lever for SB-3/R7-1/core/B1. Best bets are small: liquid-only leveraged legs
  (drop EFO/TYD; A facts, B effect) and a dynamic-speed trend sleeve (Goulding-Harvey-Mazzoleni, B futures / C+ ours).
  Two forward-only DRAFTS, not registered: [FWD-LEAN](research/prereg/fwd_lean_2026-11.md) (zero-code SB-3 twin; registered later the same day),
  [FWD-TURN](research/prereg/fwd_turn_2026-11.md) (core twin with a sleeve option; registered later the same day). Month-end rebalancing pressure
  (HMM 2026, B): keep decisions out of a month's last week (ours already are). No config, slot or gate change.

- 2026-11-30: **Fed reader calendar gate** (Jeff: cut usage): `ops/routines/fed_reader.md` step −1 stops the run unless a
  Fed release is due (meeting end/minutes day +3 business days) or it's a Monday sweep; ~250 → ~70 full runs a year.
  Scoring, rubric and prereg P3 timing unchanged. AI analysts stay daily (40-filing cap, freshness is part of their test).
  Before 2027-12: add the Fed's 2028 calendar to the gate.

- 2026-11-29: **slot2 → flagship SB-3** (`superbot_growth` {cash BIL, gold_share 0.2, scv AVUV}, the exact
  `sb3_superbot` spec; lookback 1400, collar 5% as slot5; account/keys/`since` kept). Why: the Decision 2026-11-02
  conditions are met (11-27 review: virtual record sound, slot5's 3x fills mechanically sound). Checklist step 4's
  expectation was wrong: a new strategy's first run is a `bootstrap` whose limit (new gross + 5%) assumes cash, but the
  account holds the stmom book, so selling it too gave 194.9% > 127.1% → abort. Fix (not a loosened limit): a
  `strategy_switch` trade reason, only on evidence (another strategy's state in the slot's dir whose positions
  reconcile exactly with the broker), limit = held + new gross + 5%, 205% cap kept; tests + thorough properties green.
  Local dry run (slot2's keys, --now 11-30 08:50): `strategy_switch` from stmom, 76 sells + 6 ETF buys (12 legs
  cash-clipped to the post-open pass), turnover 194.9% ≤ limit 200.9%, status ok. Bands: slot2 = SB-3 rows (PRE_DEV +
  DEV @10 bps, rerun diff 0). Trades from the first verified release carrying it (no rush; expected the 12-01 08:05 UTC
  release). Fallback: if that release fails its checks, slot2 keeps stmom via `last-green`. Not in the forward exam;
  exam and slot-checkpoint preregs unchanged (both already list slot2 as flagship SB-3).

- 2026-11-29: Weekly review 11-27 (catch-up, [review](research/reviews/weekly_2026-11-27.md)): 6 LOG alerts, no code bug;
  `release_stuck` = budget RED (no release since 11-19; first chance the 12-01 ~08:05 UTC December release, before the
  12:50 run). SB-3 checklist item 1: virtual record sound (no errors, turnover 0.73 < core_growth 0.86, de-levered);
  slot5 3x fills sound mechanically (caveats: EFO wide quotes, provisional A1 TE 2.47%). 8 A5 fills explained.

- 2026-11-29: Weekly research scout (catch-up; intraday/auctions/fill realism): 23/5 trading from 12-06 leaves the
  09:30/16:00 auctions and official prices unchanged (A); 0DTE gamma dampens intraday moves (C); paper OPG sells were
  partial 11/13 (paper artefact). No prereg; one forward-only bar check queued in docs/BACKLOG_LATER.md (Ops).

- 2026-11-29: Hand-merged score PRs #31–#34 (ai + next400, 11-25/11-26; files validate) before the 11-30 decision.
  Cause: the ISSUES.md pre-commit pruner ran inside the routines' commits, so score branches also touched
  docs/history and merge-scores (correctly) refused them. Fix: the hook now skips `research/*scores-*` branches.

- 2026-11-24: Jeff: continual improvement at every opportunity. Forward-only, simulated, pre-registered tests (no orders,
  no real money, no backtest selection) may be added any time; the 'no new modules until May 2027' hold applies only to
  backtest-designed strategies headed for paper slots or real money.

- 2026-11-24: **FWD-EVENTS forward event log registered** (Claude; [prereg](research/prereg/fwd_events_2026-11.md), written
  before any event is recorded): (A) top-100 one-day drops ≤ −8% → simulated buy next open, CAR60 vs SPY; (B) US IPOs
  ≥ $1 bn first-day cap (EDGAR 424B4): quiet-period CAR5, lockup CAR(−5,+5) as an avoid signal, index fast-entry windows
  (descriptive). Counting from 2026-12-01; first look 2027-12-01 (KILL only), verdict 2028-11-30; a PASS = candidate
  for a separate strategy prereg only. No orders, no slot change; ≈ seconds/day in the monitor.

- 2026-11-24: IPO event plays researched (Jeff's ask; fresh search → research/topics/behavioral-psychology.md):
  lockup expiry, quiet-period end, index fast entry are real but old/decayed evidence; candidate for a forward-only log only.

- 2026-11-22: **INTL-R: how far to trust the exam books abroad** (Claude; [prereg](research/prereg/intl_robustness_2026-11.md),
  [results](research/results/intl_robustness_2026-11.md), 36 `robustness_intl` rows). Frozen B1/core/growth on 12 untested
  markets vs local buy-and-hold, 10 bps: core HOLDS UP (Sharpe 12/12, DD 12/12, more money 9/12), growth HOLDS UP
  (11/12, 12/12, 12/12; synthetic 2× leg), B1 MIXED (DD 12/12, Sharpe 4/12, money 2/12). Pre-set use: scaling pace only,
  B1's rung times from R2 doubled (GO_LIVE Part D); exam, gates, slots unchanged. Grade B (correlated markets, shared US sleeve).

- 2026-11-22: **Live code path built, tested, INACTIVE** (Claude; GO_LIVE Part F hook 8 + the 11-19 circuit breaker,
  [Part H](docs/GO_LIVE.md#part-h-the-live-code-path-built-2026-11-22-inactive)). `--live` refuses before any broker
  call unless every lock passes (`LIVE_ENABLED`, `config/live.json`, Jeff's dated approval line, live workflow on
  main, live keys, equal caps). Design calls: D.3's 1.10 bound is on post-trade holdings (gains may sit until the
  rebalance); breaker is live-only (not wired to paper, Jeff 11-19); a test fails while anything is armed. No key,
  secret, setting or workflow created; paper orders byte-identical (golden).

- 2026-11-22: **FWD-BENCH forward family registered** ([prereg](research/prereg/forward_bench_2026-11.md); no new module):
  frozen `qqq_voltarget`, `spy_crash_only`, `gem_dual_mom` run as virtual `bench_*` ledgers from the 11-30 close
  (fill 12-01). KILL-only look 2027-12-01; one verdict 2028-11-30 vs SPY + same-risk SPY/BIL mix (power ≤ 13% at
  IR ≤ 0.5); a PASS = grade-C bench candidate only. TMB-I, C3, GP, SCV-INTL, SB-1 rejected (inputs/redundancy). ≈ 1–2 s/day.

- 2026-11-22: **Daily research engineer paused until the May 2027 exam** (inbox `- PAUSED:` line) to save Claude usage;
  its queue has nothing to run under the no-new-modules decision. AI analyst/Fed reader, weekly review and scout keep running.

- 2026-11-22: **Weekly review 11-20 (catch-up) + fix** (maintenance): [review](research/reviews/weekly_2026-11-20.md);
  all 7 open alerts LOG and explained (no code cause). Fixed: report `paper_return` used the pre-open extended-hours
  `acct.equity` vs a close-to-close SPY return (11-20 leaderboard ~0.8 pp low; control noise −0.64%, not −1.46%);
  now `last_equity` (`execution/live.py`, test in `tests/test_preopen_price_time.py`). Report-only; ships next release.

- 2026-11-22: **Weekly research scout (catch-up; data/broker/regulation)**: no new build, no draft. Tick/access-fee rule delayed to
  2027-11 (keep the 5 bps floor); plan to fund the first live $1,000 IRA by direct contribution (rollover support
  unclear); verify IRA fractional/OPG/LETF fields on the live account before its first trade → RESEARCH.md What's new.

- 2026-11-22: **Keep the Mac lean** (Jeff): repo folder 29 GB → 5.4 GB (finished agent worktrees + re-downloadable
  research data deleted; trading caches and built panels kept). Rule in CLAUDE.md §7: research runs delete raw
  downloads they no longer need; target ≲ 10 GB.

- 2026-11-19: **Multi-strategy expansion assessed; plan agreed (Jeff).** Scope stays long-only in the IRA: no shorting,
  margin or crypto in this system (funding-rate arb, if ever, is a separate project). No new strategy or research
  modules until the May 2027 forward exam; pairs/stat-arb and crypto skipped, regime detection skipped (covered by
  B1/R7-1 vol control, timing family exhausted), options overlay later (needs our own IV archive, ~2028), sentiment =
  the running FWD-AI-1/2 forward tests (no expansion before their verdicts), meta-allocator later (needs ≥ 2 proven
  books; slow quarterly risk-based rules, never performance chasing). Normal drawdowns stay "investigate, don't
  auto-stop". **Catastrophic circuit breaker: deferred to the live-mode code path** (Jeff 2026-11-19: not worth it on paper;
  pre-trade checks already block most bad orders). Design for then:
  halt new orders (no liquidation) if after-close broker equity is > 2% of equity below the value implied by
  prior holdings × official closes + cash, or on a one-day loss > 25% (unlevered books) / > 55% (R7-1 growth);
  auto re-check next session (reconcile + second price source), resume if explained.

- 2026-11-19: **Jeff's go-live terms** (chat): (1) **first live size $1,000**, in the IRA, more added step by step as
  the live record proves out (Claude writes the steps in advance, tied to live-vs-paper record length, not to a good
  month); (2) **risk policy = the goal** (beat SPY with falls no deeper than SPY's), no separate tolerance; (3)
  **leverage only on proof**: a book must first win unlevered with real money, then leverage is added in steps; (4)
  **no new paid tools without proof** (E3 Claude filing reader declined); (5) **GitHub Pro deferred**: at $1k it would
  cost ~4.8%/yr, so go live on GO_LIVE Part C Option B (free) with the Mac as backup; buy Pro (~$4/mo) once live
  capital passes ~$10k. Also closed: `no_shorting` account setting (pre-trade validation already blocks shorts) and the
  optional deploy key / data-only account (not needed). Follow-up (Claude): at $1k the engine's $25 minimum trade
  makes the multi-fund books skip top-ups (B1 is unaffected); study a lower floor for small accounts.

Newest first, one line each; the full text is behind each [full] link. 2026-11-01 decisions: rolled to [Nov 2026][h11] on 2026-11-14.

## 🙋 Needs Jeff (decisions Claude can't make)

Nothing open. Go-live itself (a paper book passing the forward exam, earliest 2027-05-06) is Jeff's real-money call;
his terms are recorded in Decisions 2026-11-19 (start $1k, add by proof, leverage only on proof, no new paid tools).

## 🔨 In Progress

- **Verified-release pipeline** ✅ live (`last-green` 3e8e8f7). Review fixes so far: C1, H1–H4, M1, M2 (2026-11-02),
  M3 hash-locked deps, M4 same-day `release_failed`/`release_hold`, M8 cache-format marker (2026-11-02, Done).
  Still OPEN (`reports/preflight/release_pipeline_review.md`): G1 (workflow YAML is main's: reusable workflows
  @last-green), M5 (release minutes vs budget), M6 (lab dry run at a real intraday time), M7 (one bad slot
  blocks every release). Earlier text: [full][o11]
- **Autonomous research runner** ✅ merged (`research/runner.py`, `research-run.yml`); switch on (Decisions
  2026-11-02); helper `scripts/research_dispatch.py`, queue `research/QUEUE.md`. Open: (1) create the routine
  from `ops/routines/research_engineer.md` (main session); (2) merge PASS/FAIL draft PRs from `research/*` after
  review (inbox-line conflicts: keep main's); (3) queue refilled 2026-11-01 (drafts for the top 3); (4) venue: the
  routine's own sandbox (`sandbox-run`, 0 Actions min); Actions only on exit 6 / Alpaca data. Limits: [full][o11]
- **Local fallback runner** ✅ installed (7 launchd agents incl. `dispatch`, `merge-scores`; re-installed 2026-11-03). Second
  backup to the cloud dispatcher; optional after ~2 weeks of cloud dispatch working.
- **Cloud dispatcher** ✅ live 2026-11-03: 10 Haiku routines `alpha-bot dispatch <phase>`; the environment's GH_TOKEN can
  dispatch (`--check-token` OK). First live day: afternoon/close correctly skipped phases the Mac had covered. Watch ~2 weeks.
- **Day-trade labs (slot4, slot7)** start 2026-11-02. Review the fill-realism log after ~20 sessions: if paper fills
  differ from the auction prints by more than the 1 bp the research assumed, record it in
  research/topics/intraday-literature.md (Intraday round 2 → paper fills).

- **News-shock + psychology research** (Jeff 2026-11-14): literature + own tables done → `research/topics/news-shocks.md`,
  `research/topics/behavioral-psychology.md`. No free dip edge; 4 testable ideas queued `blocked` until their strategy
  classes exist (QUEUE: ns1-mac5-tilt, ns3-shock-freeze, ns2-news-veto, lottery-veto). Built + run on branches research/<id>; all 4 merged ❌ FAIL: ns1 (DEV Sharpe 0.53/0.55 vs SPY 0.61), ns2 (veto −0.9%/yr vs A1; vetoed names rebounded),
  ns3 (passes 1993–2015 but fails 1927–92 and family SPA p 0.27), lottery-veto (top 500 −0.03%/yr; ranks 501–2000 +1.9%/yr t 1.0, hint only).
  Gap analysis → `research/topics/gap-analysis-2026-11.md`: top items goal/regret profile, IRA on Alpaca, gate power (✅ G3 2026-11-18), execution pilot.

### Research inbox (the research engineer adds one line per result; the main session removes it on merge/drop)

- PAUSED: no new research modules until the May 2027 forward exam (Jeff 2026-11-19); saves daily Claude usage. Remove this line to resume.

- 2026-11-02: first engineer run (PR #1, rerun-r3-1-spy-carver) was blocked by a queue test that rejected an empty queue;
  test fixed on main, the routine resumes the branch on its next run.
- To stop the daily research routine, add a line here that starts with `- PAUSED:` and a reason
  (`- PAUSED: ai-analyst` / `- PAUSED: fed-reader` stop only that routine; each keeps one `- ai-analyst:` /
  `- fed-reader:` line here).

- ai-analyst: 2026-12-04 scored 1 filings (0 earnings releases), 208 rows on file; research/ai-scores-2026-12-04

- ai-analyst-next400: 2026-12-04 scored 5 filings (5 earnings releases), 448 rows on file; research/ai-scores-next400-2026-12-04

- fed-reader: 2026-11-18 scored 1 documents (minutes), 4 rows on file; research/fed-scores-2026-11-18


## 📋 Backlog

### Forward exam and go-live

- [ ] **By 2026-12-09: verify the 23/5 daily-bar guard on its first sessions (Mon 12-07, Tue 12-08)** (built
  2026-11-30, `monitor/bar_guard.py`): read each slot's `reports/monitor/<slot>/bar_guard.csv` on `paper-reports`
  (rows for 12-07 and 12-08, SPY/QQQ/IWM/TLT + held). Pass = every row `ok` (0.0 bp: Alpaca's daily open equals the
  first trade after 09:30 that its condition rules allow; 140/140 pre-launch). Any `daily_bar_23x5` alert: read the
  rows; if it says SYSTEMATIC, set `ALPHA_BOT_DAILY_OPEN_SOURCE=regular` for the engine and log a Decision. Also
  confirm 23/5 actually launched (SIP readiness; else 24X-only from 2027-01-24 and recheck then). Daily-lab
  `auction_bars` (`data/daylab_data.py`) don't read the flag: patch them too if it is ever turned on.

- [ ] **Weekly maintenance review: slot checkpoints.** Run `PYTHONPATH=src .venv/bin/python scripts/slot_checkpoints.py`
  (read-only); copy each slot's "verdict if today" into the weekly review. Act only on a checkpoint verdict, at the next
  month-end rebalance (prereg §7), logged in Decisions. First: 2027-02-03.
- [ ] **FWD-BENCH evaluator** `scripts/forward_bench.py` (prereg §10): write + synthetic tests before 2027-12-01
  (look 1, KILL only); verdict 2028-11-30 after a fresh audit; log 3 registry rows then (§9).
- [ ] **FWD-AI-2 follow-up**: refresh `next400_us_*.csv` with every `top100_us_*.csv` refresh (`--exclude`, prereg §4.1).
- [ ] **Forward exam verdict** (evaluator built 2026-11-01; real-data dry run done 2026-11-18, see Done; this
  replaces a stale "Build `scripts/forward_exam.py`" line a doc merge had restored). After the session-126 close
  (2027-05-05): a fresh independent audit of evaluator, data and reproducibility (CLAUDE.md §6) as a committed
  `research/audit/<YYYY-MM>_forward_exam_*.md` with the lines `Audit date:`, `Evaluator commit:`, `Candidates:`,
  `Audit verdict: CLEARED`; then `scripts/forward_exam.py verdict --candidate <b1|core|growth> --single-shot` once per
  candidate (refused before 2027-05-06); log each in RESEARCH.md and Decisions (§8.5). Before then: rerun `status`
  monthly (read-only). Explanations for A5 fills > 25 bps and A6 disagreements: append them (order id or
  `slotN YYYY-MM-DD`) to [forward_exam_explanations](docs/history/forward_exam_explanations.md); all 24 through
  2026-12-04 are written there (slot1 2, slot8 5, slot5 17; 2 added 2026-12-04).
- [ ] **Forward exam: prereg ambiguities for the auditor** (2026-11-18 check against §5–§8, no new ones found): the
  evaluator's `AMBIGUITIES` list (19 readings, each the stricter or most literal; printed by `status` and in every
  verdict) is the full list. The auditor must confirm or reject each before the verdict; none may be re-read after a
  forward result is seen. Top ones: ≥ 3 executed rebalances applied to all candidates (§8.1 names B1); A2 read at the
  window end; A4 fails a fill without an official open; A5/A6 "explained" = order id / `slotN date` in ISSUES.md or
  docs/history; B4 day-0 close may be the peak.
- [ ] **Live path, still to build before raising capital** (GO_LIVE Part H): monitor + weekly digest reading
      `reports/live/`, and the live-vs-simulator shadow comparison on the live slot (Part G days 1–30).

### Ops, monitoring and workflows

- [ ] **Actions minutes, next check (from 2026-11-25):** a week of `ops/budget.json` after the round-3/4 cuts (gates
  ~1 min, lab ~17 jobs/day, `::notice::` "Self-test reused", release ~3 min faster with xdist, 13:06 lease claims
  in run logs ≤ ~30 s) and refresh `DEFAULT_PROFILE` from it. 11-18 snapshot: RED (used 1,593, reserve floor).

### Exploration ideas (each needs its own prereg; none urgent; full text: [open items][o11])

- [ ] **G5 archive → earliest tests** ([note](research/topics/forward-data-archive.md)): ~~ETF flow reversal on SPDR
      sectors~~ done 2026-11-19 (EFR-1 ❌); FINRA short-volume veto: DEV 2018-08+
      now (low power), clean forward 2027-11; Form 144 retained-shares and borrow-fee veto: forward from 2027-11.
      Check the archive grows (paper-reports `data/forward/*`) at the 2026-12 monthly roll-over; size review 2027-11.
### Lower priority

Everything else open (audits, data quality, tax, scaling, budget, ops chores, exploration leads): [docs/BACKLOG_LATER.md](docs/BACKLOG_LATER.md). Pull an item back here when it becomes the next thing to do.

## 🔎 Needs Claude review

Nothing open (2026-12-04: the breaker first-session item and hunt note 1 were fixed by e0775f2f / 1d99c161; hunt
note 2 was decided as cosmetic, Decisions 2026-11-30).

## 🐛 Known Bugs

- [ ] **Low priority (noise, not bias):** Alpaca's daily closes differ from the official close on
      volatile days (e.g. SPY 2020-03-12: 255.24 vs 248.11). Note it when an edge vs SPY is under
      ~0.2%/yr.

## ✅ Done (since the last monthly roll-over)

Older items: [docs/history/done-2026-11.md][h11] and [docs/history/done-2026-10.md][h10]. Also logged there on
2026-11-01/02: outcomes report, LAB-TME exploration, expected-range bands, registry hygiene, C6 after-tax analysis,
infrastructure chaos drills (`scripts/push_paper_reports.sh`), slot-5 leveraged-ETF tracking study, coverage audit
of the order path, CG-1 congressional study (❌ FAIL), security review + hardening, pre-flight review fixes
(buying-power clip), cross-source data validation, FWD-0 real-fund forward benchmarks, P7 return stacking (❌ FAIL), fallback waits for in-progress GitHub runs (MR-5), Mac fallback verified for Monday.
Moved there on 2026-11-02: signal → traded symbol map, SCV-1 small-cap value tilt (✅ PASS, B), docs/gate cleanup,
release pipeline hardening (M3, M4, M8), daily cloud research engineer prepared, SCV-INTL (❌ narrow FAIL), dashboard "Today" view,
research engineer sandbox, live.py review fixes (low), Monday rehearsal, lab pre-trade review, TM-1 theme momentum (❌ FAIL), learned-vs-implemented audit.
Moved there on 2026-11-03: FWD-AI-1 wiring, research queue run on the Mac, SB super-bot combinations,
dispatch-first fallback, research batch (EAP / short interest), post-open pass review fix and generalization.
Moved there on 2026-11-03 (FWD-FED-1 session): paper vs live differences measured, day-lab late day-limit entries.
Moved there on 2026-11-02 (merge-scores session): close-review dashboard fixes, NI-Q `ni-quarterly` (❌ FAIL).
Moved there on 2026-11-08: lease contention fix, items dated 11-01..11-04.
Moved there on 2026-11-12: post-open 09:42 dispatch, weekly review 11-06, late-cron cut, duplicate monitor removed.
2026-11-18: coverage audit F2 ✅ (`get_orders` pages overlap 1 µs, de-dupe by id, stop on no new id); chaos-drill
(2), pre-flight L1/L3, sector cap, live-inputs price cache: decided (Decisions 2026-11-18).
Moved there on 2026-11-18: fixed Known Bugs (weekly-report dates, budget-RED releases, lab close entries, wide IEX quotes, EW band/DEEPHIST, monitor date pin).
Also 2026-11-18 (size cap): vector cap property, XLF/EWA bar patches, E-13D forward prereg, CAR delisting haircut, FWD-FED-1 lag note.
2026-11-30: trading-path review since 11-17: R1 live hard cap counts open buys, R2 account check fails closed on a
missing status/multiplier, R3 `last_equity` 0 report/equity_log (Decisions 2026-11-30).
2026-11-30: **docs restructure** — ARCHITECTURE.md is the map (39.2k → ~22k chars; full module rows in
`docs/architecture/modules.md`, scripts/tooling/stack in `docs/architecture/tooling.md`, uncapped; the doc test reads
both); README.md rewritten for current status and how Jeff interacts; docs/BACKLOG_LATER.md deduped and date-tagged.
2026-11-30: thorough hunt: full suite thorough (2754 ✅), hypothesis seeds 1–10, order variations; +3 property suites.
2026-12-04: weekly maintenance + account review ([review](research/reviews/weekly_2026-12-04.md)); slot2 post-switch review and
shadow-TE review done (backlog items closed); stale *Needs Claude review* items cleared; ruff + pytest (2837) green.

[h10]: ./docs/history/done-2026-10.md
[h11]: ./docs/history/done-2026-11.md
[d10]: ./docs/history/done-2026-10.md#decisions-full-text
[d11]: ./docs/history/done-2026-11.md#decisions-full-text
[o11]: ./docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
[d10i]: ./docs/history/done-2026-10.md#decision-index-removed-from-issuesmd-2026-11-03
