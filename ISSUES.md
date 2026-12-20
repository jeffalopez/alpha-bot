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

- 2026-12-20: **Four order-path bugs fixed** (independent review; tests first; thorough property run 209 green, suite
  2,937). (A) A kill switch set after the morning's submission was never read ("already ran today") and the resting
  opening orders filled: it is now read before every no-op and, before the open, cancels this slot + strategy +
  day's OWN open orders (a failed cancel = `error`; releasing the switch the same morning does not re-submit).
  (B) A position with a null `market_value` (delisted / halted) crashed every run: parsed as unmarked; with a
  `capital_cap` (live only) and no usable price, new buys are held (`capital_cap_unmarked`, fail closed). (C) One
  order's own 422 rejection stopped every later leg, again on each rerun: that symbol is skipped under the
  `MAX_ASSET_REJECTIONS` cap; 401/403, other 4xx, 429/5xx/network and any buying-power/account text still stop.
  (D) `raise_cash_plan` crashed on a NaN close. Also: a property test generated targets with gross 2.0 (never
  planned in production); constrained to gross ≤ 1. Still open in the backlog: flatten's dependencies, the breaker
  and deposits.

- 2026-12-20: The virtual runner's VIX input falls back to **Cboe's own VIX history** when FRED fails (FRED answered
  403 to this Mac and one ledger's error failed a release dry run). Same number (VIXCLS is Cboe's close); a ledger
  needs its exact decision date's bar from either source, so no decision can differ. Plumbing, not a version change.

- 2026-12-20: **Mac-only days made safe** (post-mortem findings 3-4). (1) 12-18: slots 4/7 missed the afternoon and
  close phases: a `dispatch` frozen by sleep held `fallback.lock` and the phases exited at once; trading phases now
  wait up to 240 s for the lock, dispatch holds a keep-awake, a busy exit is an ERROR. (2) Mornings ran 09:12-09:20
  against the 09:25 cutoff: when the dispatch gate reports the billing block, the 08:06 ET tick runs the morning
  phase locally at once (`windows(..., early=True)`: act from 08:05; the cutoff is unchanged). (3) The same tick
  (outside 08:30-17:00 ET) runs `recheck`, so a self-test hold is released before the open.

- 2026-12-20: **All 7 stock slots were on a DEGRADE hold 12-17..12-18** (found by the December post-mortem, not by any
  alert). The Mac's evening self-test (`pytest -q` serial, 15-min limit) exited 124 on 12-16/17/18 while the Mac
  slept lid-closed; "failed tests unknown" = trading-critical = no orders. slot9 shows `held`; the others had
  no rebalance due (cost ≈ 0, luck). Fix: exit 124 is "did not finish" → LOG `selftest_incomplete`, opens no hold and
  clears none (a real failure still holds; unknown non-zero exits still DEGRADE); the Mac self-test runs with xdist
  and passes its FAILED ids to the monitor like monitor.yml. Risk-tier call (mine, CLAUDE.md §3): the release
  pipeline already ran the full suite on the exact sha; a timeout adds no evidence, and a hold also blocks
  risk-reducing trades. research/decisions.md D4.
  Root causes found by re-running it the Mac's way: serial = 13 min of the 15-min limit, and launchd's bare PATH gave
  4 tests macOS's python 3.9 (they failed nightly). Now xdist + the venv first on PATH. New `fallback recheck`:
  re-tests and re-runs the monitors of slots held ONLY by self-test alerts, any day or hour (the monitor decides).

- 2026-12-20: **GitHub Actions billing block** (since 12-16 08:06 UTC: account-wide minutes; every job "not started").
  The Mac's local runs traded every session, but last-green froze (score files stopped reaching trading) and each
  dispatch made a dead run + a failure email. Fixes: `ops/gh_block.py` recognises the block from the newest completed
  run, and the shared dispatch gate then doesn't dispatch (ends by itself when a cron run starts normally);
  `scripts/local_release.sh` runs release.yml's checks on the Mac (clean origin/main, ruff, full suite, every dry
  run) and the same `promote_release.sh` (records named `-run9<yymmddHHMM>`). Same gate, other machine: no check
  loosened. Needs Jeff only for money: a spending limit, or wait for the reset.
  (Slip: b3adaf01 was pushed with 2 doc-listing tests red, a chained command; fixed in the next commit. Lesson L2.)

- 2026-12-15: **Pre-merge check** `.github/workflows/branch-check.yml`: ruff + full suite on every code push to a
  non-main branch (push trigger only; no secrets; budget class `manual`, ~6-8 min). A broken PR now shows red and
  its `mergeable_state` isn't `clean`. Why: PRs #50–#52 froze last-green 12-09 → 12-16 and held back the 12-11 fix.

- 2026-12-15: **Decision journal** (Jeff: learn from mistakes and wins): `research/decisions.md` + CLAUDE.md §7 rule.
  Big calls are logged before the outcome with a checkable expectation; the weekly review grades outcome and process
  separately. Seeded D1 (slot2 → SB-3: too early, process sound), D2 (dispatch design: **flawed**, 12-11 missed:
  a late cron's 01:12 ET no-op read as "ran"; fix 69cb5ae5 was stuck behind the failing release; re-verified today),
  D3 (forward exam as designed).

- 2026-12-15: Release check failed (02:55 UTC): PRs #50–#52 (account-wide minutes guard, from another session) were
  merged with 2 ruff errors and 4 failing tests. Fixed: the lint lines; test_precheck / test_research_runner now allow
  only the guard's read-only `ACCOUNT_ACTIONS_TOKEN` (placement enforced by test_security), no broker key. Suite green.
  Rule reminder for every session: ruff + full pytest before merging any PR to main (CLAUDE.md §7).

- 2026-12-13: Jeff approved: cloud routines open and merge their own PR to `main` when it changes only docs/research
  files and GitHub reports it clean (CLAUDE.md §7). Scout #2 merged as PR #47. Jeff is widening the cloud environment's
  network access so scouts can read paper sites (lehigh.edu, dspace.mit.edu were blocked).

- 2026-12-13: Weekly research scout #2 (scheduled run; risk/allocation again after the morning catch-up): cloud network
  policy blocked the paper PDFs (lehigh.edu, dspace.mit.edu), so all 5 items are C: downside-vol scaling (backlog: read
  first), stop-loss rules and SMA leverage rotation (nothing new), 18f-4 2× stance, Carver's book out. No drafts.
- 2026-12-13: Jeff's Claude usage resets Sunday 12:00 PT and usually runs out by Friday. Jeff moved the cloud routines:
  weekly review → Sun 13:30 PT, weekly scout → Sun 14:30 PT (CRON_TZ=America/Los_Angeles): after the reset all year
  (reset is fixed in UTC: 12:00 PST / 13:00 PDT). Claude's temporary Mac copies deleted; Mac-free. Trading-start
  helpers stay on (GitHub crons fire 10–17 h late).

- 2026-12-13: Weekly review (catch-up for 12-11, research/reviews/weekly_2026-12-11.md). Fixed 3 ops bugs: (1) a 01:12 ET
  "outside the OPG window" no-op from a 17 h-late GitHub cron counted as evidence, so Fri 12-11 went untraded (no twin
  decision that day); (2) a pre-close monitor health file counted as "monitor ran", so nothing was evaluated after
  close 12-08..12-11; (3) same-day SIP `end` → 403 silenced the bar guard/cross-check (`bulk.sip_end_param`).
- 2026-12-13: Weekly research scout (catch-up; risk/allocation): no closure hits our LETFs (A); stock/bond/gold vol control
  cuts DD (B), return edge C; FWD-SBG proposed in docs/BACKLOG_LATER.md → research/topics/leverage-costs-taxes.md.
- 2026-12-07: Release check failed (run 47777324971): one SEC 502 on a 13D filing crashed slot6's dry run after the
  fetcher's retries, so last-green was not promoted (trading unaffected, ran on the previous release). Fix: `Live13D._filing`
  skips a filing that still fails after retries (not cached, retried next run) + regression test. Note: slot6's release
  dry run took 43 min; watch it on the next releases.

- 2026-12-06: Jeff: continue as is. Declined (for now) a separate forward exam for slot2 SB-3 and a $1k live
  S&P-only execution pilot before the May 2027 exam; don't re-propose unless the situation changes.

- 2026-12-05: **Mac backup network resilience**: `ops/fallback.Repo.git` retries network git commands (fetch/push/
  ls-remote/pull) 3× with 5 s/15 s backoff on transient errors (reset, early EOF, timeout, DNS), never on a real push
  rejection; tests added. 2026-12-06 (Jeff approved): both backup clones (~/alpha-bot-fallback/code, /paper-reports)
  switched from SSH to HTTPS via `gh auth setup-git`; fetch and a minimal-PATH `ls-remote` verified.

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

Newest first, one line each; the full text is behind each [full] link. 2026-11-01 decisions: rolled to [Nov 2026][h11] on 2026-11-14.

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] **GitHub Actions billing block (since 2026-12-16)**: the account's included minutes are used up (other repos
      count). Options: a small spending limit ($5-10/month) or wait for the monthly reset. Until then the Mac is
      the only runner: it must stay on power with the lid open (it sleeps lid-closed; 12-18 lost two lab phases).

Go-live itself (a paper book passing the forward exam, earliest 2027-05-06) is Jeff's real-money call;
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

- ai-analyst: 2026-12-19 scored 1 filings (0 earnings releases), 222 rows on file; research/ai-scores-2026-12-19

- ai-analyst-next400: 2026-12-19 scored 2 filings (2 earnings releases), 464 rows on file; research/ai-scores-next400-2026-12-19

- fed-reader: 2026-12-09 scored 2 documents (statement, press_conference), 6 rows on file; research/fed-scores-2026-12-09

## 📋 Backlog

### Forward exam and go-live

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

- [ ] **From the 2026-12-20 reviews** (post-mortem, order-path bug hunt, attribution; evidence in research/decisions.md
      L3-L6 and the 12-20 Decisions):
  - **Buying-power clip leaves cash overnight** (slot5 11-06→11-09 −15 bp; slot2's switch left 43% cash on 12-01):
    one post-open pass at 09:42 can't buy with sells that fill at 09:44-09:49. Check `postopen.due_in` after a
    partly-funded pass and add a second pass (~10:15 ET) the same day. Largest recurring avoidable cost found.
  - **Live path, before any go-live**: (a) kill-switch `flatten` needs strategy, data and reconciliation healthy
    (live.py: decide/check_data/reconcile run before the flatten branch): branch right after positions are read;
    (b) the circuit breaker reads a deposit > 2% or a withdrawal as a loss: net account activities (CSD/CSW/JNLC).
  - **One "session not traded" check per slot** at 09:30 and 16:05 ET: `late_run` and `missed_afternoon_run` are LOG
    while `missed_run` is HALT_SAFE, though all mean no orders; a hold that makes a run a no-op counts too.
  - **Record gaps**: `equity_log` has no 12-10 row (all 7 slots) and no 11-30 row (slots 3, 6). **Blocks the exam:**
    `forward_exam` refuses a verdict when a window session lacks paper equity (slots 1/5/8 miss 12-10). Cause:
    `LiveEngine._performance` logs the prior close only when a run gets that far (12-11 was untraded). Backfill from
    Alpaca's portfolio history (+ log any session a run skipped) before 2027-05-05. The weekly report
    mixes adjusted figures ending 12-14 with a table through 12-17; DASHBOARD.md stale since 11-17; virtual
    `core_growth` vs the engine sim differ 55 bp on 11-09 with identical weights (UPRO/EFO pricing?).
  - **Paper has no opening auction** (639 of 661 whole-share OPG orders expired): benchmark paper tracking against
    the ~09:45 price so that artifact stops masking real shortfall.
  - **G5 forward archives stop on Mac-only days** (weekly review 12-20): borrow fees, FINRA short volume, Form 144,
    ETF shares and options snapshots are monitor.yml-only steps; nothing after 12-15 during the billing block, and
    borrow-fee/options snapshots can't be re-fetched. Add them to the fallback's evening phase (fail-soft, capped,
    slot4 data key for options/events only, as in the workflow); FINRA/Form 144 days can be backfilled.
  - Smaller: monthly "GitHub off" rehearsal (L5); cache + retry the Alpaca calendar call (failed 3× on 12-04);
    a dedicated fine-grained token for the fallback (12-16 `gh auth token` hiccup); rotate `logs/fallback*.log`;
    slot3's 12-01 abort (turnover 29.9% > 25% ops guard on a normal monthly rebalance).

- [ ] **Actions minutes, next check (from 2026-11-25):** a week of `ops/budget.json` after the round-3/4 cuts (gates
  ~1 min, lab ~17 jobs/day, `::notice::` "Self-test reused", release ~3 min faster with xdist, 13:06 lease claims
  in run logs ≤ ~30 s) and refresh `DEFAULT_PROFILE` from it. 11-18 snapshot: RED (used 1,593, reserve floor).

### Exploration ideas (each needs its own prereg; none urgent; full text: [open items][o11])

- [ ] **G5 archive → earliest tests** ([note](research/topics/forward-data-archive.md)): ~~ETF flow reversal on SPDR
      sectors~~ done 2026-11-19 (EFR-1 ❌); FINRA short-volume veto: DEV 2018-08+
      now (low power), clean forward 2027-11; Form 144 retained-shares and borrow-fee veto: forward from 2027-11.
      Check the archive grows (paper-reports `data/forward/*`) at the 2026-12 monthly roll-over; size review 2027-11.
- [ ] **(2026-12-13 scout #2) B1 downside-vol estimator: read Wang-Yan (JBF 2021) first** ([note](research/topics/beat-spy-levers-2026-11.md#5-weekly-research-scout-2026-12-13-2-focus-risk--allocation--trend--vol-targeting--leveraged-etfs)):
      grade C until the PDF's market-factor, real-time and cost results are read (cloud session couldn't reach it).
      If B: draft `w = min(1, σ*/σ̂⁻_20d)` as a new candidate (DEV only); never edit slot1's running B1.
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
2026-12-13: regular Sunday weekly review ([review](research/reviews/weekly_2026-12-13.md)): no new session since the
12-11 catch-up written the same day (data still ends at the 12-09 close); 7 LOG alerts unchanged (class c), no code
bug, no open score PRs, checkpoints unchanged; ruff + pytest (2851) green. 12-13 fixes ship with Mon's release.
2026-12-14: the release check after the account-minutes merge (#50) failed: the workflow security tests counted the
guard's read-only `ACCOUNT_ACTIONS_TOKEN` as a broker key. Tests now exclude it from the key-pair rules and pin it to
step env in `alpha_bot.ops.budget` steps only (`test_account_actions_token_reaches_only_the_budget_guard`).
2026-12-14: Jeff wants nothing to set up, so the token is optional: without it the guard assumes the other repos use
500 min a month (`BUDGET_OTHER_REPOS_MINUTES`), spread over the month, and no longer caps the tier at AMBER.
2026-12-20: regular Sunday weekly review ([review](research/reviews/weekly_2026-12-20.md)): the 12-16..12-18
self-test holds were cleared by today's recheck; the release alerts clear with today's local release (`d543215`); the
other 8 alerts are LOG and classified (b)/(c), no threshold loosened; no open score PRs; no journal entry due. The
12-14 check is closed: `bar_guard.csv` has rows for 12-15..12-18, all `ok`. New gaps logged in the backlog: the
exam's 12-10 equity hole and the forward archives on Mac-only days.

[h10]: ./docs/history/done-2026-10.md
[h11]: ./docs/history/done-2026-11.md
[d10]: ./docs/history/done-2026-10.md#decisions-full-text
[d11]: ./docs/history/done-2026-11.md#decisions-full-text
[o11]: ./docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
[d10i]: ./docs/history/done-2026-10.md#decision-index-removed-from-issuesmd-2026-11-03
