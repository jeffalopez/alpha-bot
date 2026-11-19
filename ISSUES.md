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

**Where things stand (2026-11-01):** nine paper accounts start trading Mon 2026-11-02 (slot1 B1 `spy_voltarget`,
slot2 `stmom_top500_long`, slot3 `quality_core`, slot4 + slot7 day-trade labs, slot5 R7-1 `core_growth`, slot6
`smallmid_composite`, slot8 R4-1 `core_portfolio`, slot9 SPY control; `config/paper_slots.yml`). Both holdout looks
failed; the **forward exam** (earliest verdict 2027-05-06) is now the path to go-live gate G1. No real money.

## 📌 Decisions made

- 2026-11-18: **Actions minutes, round 3: merge per-slot jobs only where no slot waits on another's clock** (Claude).
  monitor.yml's 9 slot/lab jobs and release.yml's 9 dry-run jobs are now steps of one job each, keys step-scoped
  (each step holds one account's pair; its own worktree, temp dir, cache, push; `!cancelled()`); paper-trade and the
  labs stay one job per slot (OPG / close windows: a slow or hung slot must never delay another's orders).

- 2026-11-18: **Jeff pre-approves improvements** ("yes to all future ideas that would improve the bot"; also yes to the
  G10 options archive using the read-only paper data key). Claude no longer asks about engineering/research choices or
  paper/data-only keys; still asks for real money, new spending, live-account settings (CLAUDE.md §3/§4). No scheduled
  improvement session (Jeff: "I'm here now to keep you going"; created then removed the same evening): Claude keeps
  working through open items within the conversation instead of stopping after each reply.

- 2026-11-18: **Standing order (Jeff): keep improving the bot at a professional level until a book beats SPY, then keep
  going to widen the gap.** Never "done": each session with no direct ask picks the top item from the improvement
  queue (gap analysis G5+, long-history reruns of near-misses, implementation-change track), under §6 rules unchanged.

- 2026-11-18: **GTAA-5 closed as a duplicate, no run, 0 trials** (Claude): Faber's 5-ETF 10-month-SMA sleeve is a
  lookback/weighting variant of the tested etf_trend family (4 of 5 assets in R3-2, VNQ in R5-1); no free DBC proxy
  before 2006, so every reachable window is already seen → [check](research/results/gtaa5-duplicate-check.md).

- 2026-11-19: **Long-history near-miss re-tests (LH family): C3 growth-trend closed, GP underpowered, TM-B momentum
  winners to an investable-implementation test** (Claude). One pre-registered run on unseen 1927–92 data
  ([results](research/results/long-history-near-misses.md)). A long-history pass on a published anomaly is evidence the
  anomaly *existed*; every such verdict must sit next to its post-2008 / DEV decay check before it changes anything.

- 2026-11-18: **Return claims vs implementation changes get different bars** (Claude, from the G3 gate-power study).
  Return claims keep today's gates (they hold their 10% size but see a +1 pp/yr edge only ≈ 27% of the time on DEV;
  verdicts below ≈ 2 pp/yr say "underpowered"; prefer ≥ 30y history). Implementation changes (vehicle, cash parking,
  execution timing, rebalance mechanics, tax lots; same exposure, TE ≤ 1%/yr vs the base book, A/B-graded mechanism,
  no DEV-fitted parameter) pass on a prereg'd non-inferiority check (core-lag1 bars) + expected value net of costs
  ≥ 0 + worst 12-month shortfall ≤ 1 pp; no SPA vs SPY. No existing gate, prereg or slot changed.
  [rule](research/results/gate_power_2026-11.md#rule-return-claims-vs-implementation-changes-claude-2026-11-18)

- 2026-11-18: **Real money targets an IRA (Roth if Jeff qualifies), not taxable** (Jeff deferred to Claude). Why: C6, in
  taxable no book beats SPY after tax; the growth book only works tax-free. Open at go-live (GO_LIVE Part A): annual
  contribution cap vs a rollover/ACATS of existing IRA/401(k) money (Alpaca: rollovers maybe unsupported, gap G2), Roth
  income limit, withdrawal lock. Next: G5 forward-data archive (G3 gate power done 2026-11-18; G5 done 2026-11-18).

- 2026-11-18: **Audit follow-ups decided** (Claude): R7-1 live cap ≤ $25k until a new prereg (EFO/TYD); role key
  `champion` kept (an identifier), digest says "drawdown-control book"; lab cadence adopted; no R2I-2 re-proposal on
  auction costs. Text: `docs/GO_LIVE.md` Part B → "How each book is judged".

- 2026-11-18: **Jeff reads nothing but this chat** (no boards, reports or dashboards). Removed the phone dashboard
  (`monitor/dashboard.py`, `DASHBOARD.md` + SVGs, its monitor/release/dry-run steps, 27 tests). Reports, health
  files, alerts and the weekly digest stay: Claude and the self-healing code read them. New output for Jeff = a chat
  answer, never a page to keep up. The last `DASHBOARD.md` on `paper-reports` is left as is (stale, unused).

- 2026-11-17: **Jeff picks "beat the S&P 500" over options A (smooth, trails) and B (S&P-like risk).** Target = beat
  SPY's after-cost total return at no more than SPY's drawdown; keep researching until a book does. Consequences
  (Claude): (1) research priority moves to raw-return-beating ideas at S&P-like risk (the growth line; core-style
  "smooth but trails" books are no longer go-live candidates on their own); (2) real money goes only into a book
  that beat SPY's return on paper, otherwise into SPY itself, so the downside is matching the S&P, not trailing it;
  (3) no pre-registered exam rule, gate or holdout changes (changing them after seeing results would be tuning);
  (4) leveraged ETFs at go-live stay Jeff's call (Needs Jeff).

- 2026-11-03: **Slot checkpoints SC-2026-11 registered** ([prereg](research/prereg/slot_checkpoints_2026-11.md)): KEEP/REPLACE at
  sessions 63/126/252 (+252; labs quarterly). Learning slots 2/3/6: REPLACE if excess vs slot9 < own band p1 (from 126),
  broken premise, or forward corr > 0.90 at two looks; slots 1/5/8 stay under the forward exam; slot9 never; ranked
  bench (SB-3 first for slot2). Clear failures only; no real-money rule; no slot changed.
- 2026-11-02: **Score-only PRs merge daily from the Mac** (`fallback merge-scores`, `ops/merge_scores.py`; launchd 16:45 /
  22:40 / 23:10 PT weekdays): fed-scores / ai-scores / ai-scores-next400 PRs whose only change is one new dated score
  file (+ the routine's own inbox line) and that pass main's validator; merge commit pinned to the checked sha; a
  conflict or any failed check leaves the PR open. Weekly maintenance step 5b stays as the backup.
- 2026-11-02: **FWD-FED-1 AI Fed reader registered** ([prereg](research/prereg/forward_fed_reader_2026-11.md), family
  `fwd_fed_reader`): Claude scores each FOMC statement / Chair press conference / minutes (change in tone, rubric
  1.0); virtual `fed_dial_b1` = B1 × (1 + 0.5 s) for 21 days vs `fed_b1_control`. Evidence C (priced on the day;
  drift one in-sample WP): likely FAIL by power, kept because it costs no money (~1/10 of the AI analyst's usage).
- 2026-11-02: **FWD-AI-2 AI-analyst variants registered** ([prereg](research/prereg/forward_ai_analyst_2026-11-02_v2.md)): V2 = same rubric on the next 400 (ranks 101–500), earnings releases only, own routine (`ops/routines/ai_analyst_next400.md`, ≈ 1× v1's plan usage); zero-cost diagnostics D-H (3-month hold) and D-D (q5/q1 spread). 5 virtual ledgers from the 11-30 close. Cost: v1 §8 raises both versions' IC bar to t ≥ 3.17. Verdicts 2027-12-01 / 2028-12-01 (V2 the only realistic 12-month PASS: IC ≳ 0.046).
- 2026-11-03: **Day labs enter via a late `day` limit on PAPER, not CLS** (paper has no closing auction; execution venue only, no rule changed). [full][d11]
- 2026-11-03: **Kill-switch flatten and `raise_cash` get a sell-only post-open pass** (never a buy). [full][d11]
- 2026-11-03: **The post-open pass completes every unfilled leg** (sells first, collar-bounded; simulators unchanged; no exam clock restart). [full][d11]
- 2026-11-02 (✅ 11-03): launchd `dispatch`/`status` self-update the clone before parsing. [full][d11]
- 2026-11-02: **Release promote fix** (`!cancelled() && !failure()` gate); AI analyst routine created (03:30 UTC Tue–Sat, PR-only). [full][d11]
- 2026-11-02: slot2 stays stmom_top500_long; switch to flagship SB-3 at the 2026-12-01 rebalance if its record looks sound. [full][d11]
- 2026-11-02: **C2 `b1_gold` forward check starts Mon 11-02** (virtual, no orders; PASSed round 4, ρ 0.94 with B1; it was mislabeled "not implemented"). Not part of the pre-registered exam.
- 2026-11-02: **SCV-1 forward check starts Mon 11-02** (virtual `fwd0_scv_avuv`/`_ijs`; not in the exam). [full][d11]
- 2026-11-02: Merged the Linux-CI parity fixes (conftest strips workflow env; `tests/test_ci_env_parity.py`). [full][d11]
- 2026-11-02: Roni's method (steps 3–7, rules-based) ❌ FAIL on DEV: 6.7%/yr vs SPY 11.2%, Sharpe 0.40 vs 0.57 (grade C; family roni_method, 13 rows) → [roni_method_2026-11](research/results/roni_method_2026-11.md).
- 2026-11-02: Merged the P9 data-fix follow-ups: no verdict, grade or band changed; 83 `kind=rerun` rows → [data_fixes_followup_2026-11](research/results/data_fixes_followup_2026-11.md).
- 2026-11-02: **Execution telemetry merged** (every paper slot; observation only, orders byte-identical). [full][d11]
- 2026-11-02: **Post-open buy leg merged** (14:45 UTC cron, fallback `postopen` phase; re-run `install_fallback.sh` on the Mac). [full][d11]
- 2026-11-02: **Mac practice-run tool merged** (`scripts/local_dryrun_all.sh`, 21/21 on main and last-green). [full][d11]
- 2026-11-02: **OPG submission resilience merged** (`RequestPacer`, 429 backoff, mid-loop cutoff checks). [full][d11]
- 2026-11-02: **Rule (Jeff): interactive work runs on the Mac.** Practice runs, backtests and checks run locally; Actions is for scheduled jobs plus one release verification per batch (CLAUDE.md §7).
Newest first, one line each; the full text is behind each [full] link. 2026-11-01 decisions: rolled to [Nov 2026][h11] on 2026-11-14.

- 2026-11-03: **Actions minutes: cut waste, never genuine work** (fail-open gates; no key-holding jobs merged). [full][d11]
- 2026-11-02: **`research_run` enabled** (SURPLUS tier only; essential decisions proven unchanged). [full][d11]
- 2026-11-02 01:02 UTC: **First verified release promoted** (`last-green` = 3e8e8f7, run 41369707547). [full][d11]
- 2026-11-02: **Release pipeline + review fixes and the vehicle map merged**; post-open buy leg held. [full][d11]
- 2026-11-02: **Release pipeline adversarial review**: 1 critical (budget burn per push) + 4 high fixed, open
  items ranked in `reports/preflight/release_pipeline_review.md`.
- 2026-10-31: **No notifications to Jeff; the bot self-heals** (Jeff). [full][d10]
- 2026-10-31: **Foundational decisions** (scope US stocks/ETFs, research tracks and rounds 1-2, hosting, B1 as DEV candidate, OPG execution design, hands-off, medium risk, Python, Alpaca, Claude picks strategies, one engine, paper first): one-line index in [done-2026-10][d10i], full text [full][d10]
- 2026-10-31: earlier one-line decisions rolled to [done-2026-11](docs/history/done-2026-11.md#decisions-rolled-from-issuesmd-on-2026-11-03).

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] **Later, only at go-live for the growth book:** it holds 2×/3× daily-reset leveraged ETFs (no margin, no loan,
      but leveraged exposure: in a 1987-style crash it can lose about a third in days, like SPY, and about half in
      the worst one-day case). Whether real money may use leveraged ETFs is your call then; nothing to do now.
- [ ] **Optional spend:** E3, a forward-only Claude filing reader (about $8–10/month, $25 hard cap). It logs only, with no trading for 12–24 months. (Also covers the older "LLM analysis of 10-Ks and earnings calls" idea.)
- [ ] **Later, after paper trading proves out (see [`docs/GO_LIVE.md`](./docs/GO_LIVE.md) Part A):**
      first live test size (Claude recommends **$5,000**, or $25,000 / wait for a fix if fractional `day` orders
      fail; an amount you'd be fine losing, no borrowing), account type (IRA, Decisions
      2026-11-18), and consent of anyone who co-owns the money. Nothing to do now.
- [ ] **Spend, only at go-live (now a precondition, not optional): GitHub Pro (about $4/month)**, then a `protect`
      ruleset, a `live` environment on a PR-only `live` branch, and live keys never on the Mac (security review
      #1, `docs/GO_LIVE.md` Part C). Nothing to do until go-live; click-by-click steps: [full][o11]
      (2026-11-18 minutes cut: a normal month now projects ≈ 1,000–1,050 of the 2,000 free minutes, so Pro is not
      needed earlier; Claude recommends against making the repo public for unlimited minutes: it would publish the
      strategy/research code and the paper account numbers.)
- [ ] **Optional, low priority:** a deploy key that can only touch this repo for the Mac, and a data-only paper
      account (keys `ALPACA_DATA_*`) for price reads that use slot1's trading keys today. [full][o11]
- [ ] **Risk tolerance & eventual live capital** (e.g. "max $X, stop if down Y%").
- [ ] **Account setting (from the data/broker audit, Known Bugs #2):** whether to set `no_shorting=true` on the paper
      accounts as a broker-side backstop. Account settings need Jeff (CLAUDE.md §3).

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
- **Score PR #2** ✅ merged by hand 2026-11-03 (inbox-line conflict); later ones merge daily via `merge-scores`.
- **Day-trade labs (slot4, slot7)** start 2026-11-02. Review the fill-realism log after ~20 sessions: if paper fills
  differ from the auction prints by more than the 1 bp the research assumed, record it in
  research/topics/intraday-literature.md (Intraday round 2 → paper fills).

- **News-shock + psychology research** (Jeff 2026-11-14): literature + own tables done → `research/topics/news-shocks.md`,
  `research/topics/behavioral-psychology.md`. No free dip edge; 4 testable ideas queued `blocked` until their strategy
  classes exist (QUEUE: ns1-mac5-tilt, ns3-shock-freeze, ns2-news-veto, lottery-veto). Built + run on branches research/<id>; all 4 merged ❌ FAIL: ns1 (DEV Sharpe 0.53/0.55 vs SPY 0.61), ns2 (veto −0.9%/yr vs A1; vetoed names rebounded),
  ns3 (passes 1993–2015 but fails 1927–92 and family SPA p 0.27), lottery-veto (top 500 −0.03%/yr; ranks 501–2000 +1.9%/yr t 1.0, hint only).
  Gap analysis → `research/topics/gap-analysis-2026-11.md`: top items goal/regret profile, IRA on Alpaca, gate power (✅ G3 2026-11-18), execution pilot.

### Research inbox (the research engineer adds one line per result; the main session removes it on merge/drop)

- 2026-11-02: first engineer run (PR #1, rerun-r3-1-spy-carver) was blocked by a queue test that rejected an empty queue;
  test fixed on main, the routine resumes the branch on its next run.
- To stop the daily research routine, add a line here that starts with `- PAUSED:` and a reason
  (`- PAUSED: ai-analyst` / `- PAUSED: fed-reader` stop only that routine; each keeps one `- ai-analyst:` /
  `- fed-reader:` line here).

- ai-analyst: 2026-11-17 scored 3 filings (2 earnings releases), 166 rows on file; research/ai-scores-2026-11-17

- ai-analyst-next400: 2026-11-17 scored 40 filings (40 earnings releases), 320 rows on file; research/ai-scores-next400-2026-11-17

- fed-reader: 2026-11-18 scored 1 documents (minutes), 4 rows on file; research/fed-scores-2026-11-18

- 2026-11-04 research/fomc-cycle: FAIL (FOMC even weeks: gross Sharpe replicates 1994–2015 but ~50 switches/yr cost 0.69 Sharpe; DEV gross 0.24 vs SPY 0.67), PR #5; merge or drop: main session

## 📋 Backlog

### Forward exam and go-live

- [ ] **Weekly maintenance review: slot checkpoints.** Run `PYTHONPATH=src .venv/bin/python scripts/slot_checkpoints.py`
  (read-only); copy each slot's "verdict if today" into the weekly review. Act only on a checkpoint verdict, at the next
  month-end rebalance (prereg §7), logged in Decisions. First: 2027-02-03.
- [ ] **2026-12-01: slot2 → flagship SB-3** (`superbot_growth`, gold_share 0.2, scv AVUV, BIL; collar 5% as slot5) if
  `sb3_superbot`'s virtual record and slot5's 3× fills look sound. Re-point slot2-as-stock-slot tests to slot3/6:
  test_rehearsal_monday/_week/_scenarios, test_fallback, test_slots, test_local_dryrun, prewarm slot2
  (paper-trade.yml, test_budget, test_research_budget_safety); then a local dry run of slot2.
- [ ] **FWD-AI-2 follow-ups** (routine live; next400 score PRs merging since 11-14): extend weekly maintenance 5b to it.
  Refresh `next400_us_*.csv` with every `top100_us_*.csv` refresh (`--exclude`, prereg §4.1). Before 2027-06-01:
  a readout script for the IC/IR/SPA bars of both preregs.
- [ ] **Forward exam verdict** (evaluator built 2026-11-01; real-data dry run done 2026-11-18, see Done; this
  replaces a stale "Build `scripts/forward_exam.py`" line a doc merge had restored). After the session-126 close
  (2027-05-05): a fresh independent audit of evaluator, data and reproducibility (CLAUDE.md §6) as a committed
  `research/audit/<YYYY-MM>_forward_exam_*.md` with the lines `Audit date:`, `Evaluator commit:`, `Candidates:`,
  `Audit verdict: CLEARED`; then `scripts/forward_exam.py verdict --candidate <b1|core|growth> --single-shot` once per
  candidate (refused before 2027-05-06); log each in RESEARCH.md and Decisions (§8.5). Before then: rerun `status`
  monthly (read-only). Explanations for A5 fills > 25 bps and A6 disagreements go here or in docs/history with the
  order id or `slotN YYYY-MM-DD`; the 2026-11-02 day-0 fills already need them (OPG-expiry artifact, exam notes):
  slot1 `ab-20261102-slot1-448013-SPY-bp`, slot8 `…-028f07-EFA-bp`/`-SPY-bp`, slot5 11 fills (see the status output).
- [ ] **Forward exam: prereg ambiguities for the auditor** (2026-11-18 check against §5–§8, no new ones found): the
  evaluator's `AMBIGUITIES` list (19 readings, each the stricter or most literal; printed by `status` and in every
  verdict) is the full list. The auditor must confirm or reject each before the verdict; none may be re-read after a
  forward result is seen. Top ones: ≥ 3 executed rebalances applied to all candidates (§8.1 names B1); A2 read at the
  window end; A4 fails a fill without an official open; A5/A6 "explained" = order id / `slotN date` in ISSUES.md or
  docs/history; B4 day-0 close may be the peak.
- [ ] Review the shadow-test tracking error after ~20 paper sessions. It must be small and
      explained before any live proposal (CLAUDE.md §4).
- [ ] **Live mode code path (only after G1, before G7):** hook 8 in `docs/GO_LIVE.md` Part F (`--live`, live
      settings/broker, four-lock check, hard caps) + scaling-playbook scope (GO_LIVE D.4/D.6). [full][o11]

### Ops, monitoring and workflows

- [ ] **slot5 fund-closure contingency, rest** (weekly scout 2026-11-15): add a cheap EDGAR full-text check for 497
  liquidation supplements naming slot5's five funds to weekly maintenance (early warning only; the fallback itself is
  tested, Done 2026-11-18).
- [ ] **Actions minutes, next candidates** (2026-11-18 cut): the prewarm cron fires 7–8 h late (≈13:00 UTC, on top of
  the morning run, sharing its per-slot concurrency group): dispatch it at night instead; per-slot lease claims and
  pushes contend at 13:06 (54–85 s claims push jobs past the minute: ~5 min/weekday); pytest-xdist for the 7-min suite
  (~3 min per verification / self-test; new dev dependency).
- [ ] **DSR variance is dominated by the intraday rows** (Sharpe −2.6 … +0.2), so DSR ≈ 0 for any daily ETF/stock
      trial. `trial_stats()`: apply the decided variance rule (daily-return rows only) and consider per-family
      variance (keep N global). Needs a written decision before the next DSR-based verdict
      (research/topics/results-rounds2-3.md → Round 3).

### Exploration ideas (each needs its own prereg; none urgent; full text: [open items][o11])

- [ ] **G5 archive → earliest tests** ([note](research/topics/forward-data-archive.md)): ETF flow reversal on SPDR
      sectors is testable **now** on SSGA's free history (new prereg, DEV only); FINRA short-volume veto: DEV 2018-08+
      now (low power), clean forward 2027-11; Form 144 retained-shares and borrow-fee veto: forward from 2027-11.
      Check the archive grows (paper-reports `data/forward/*`) at the 2026-12 monthly roll-over; size review 2027-11.
- [ ] **TM-B investable momentum (candidate, grade B, from LH 2026-11-19):** French VW winner decile × 20%-vol brake
      PASSED every bar on 1927–89 (+4.6 pp/yr, t 2.9, DD −74% vs −84%) but lost at period costs, fades after 2008 and
      trailed on 2016–22 (−4.5 pp). Next: a new prereg for an *investable* version (VW momentum decile of the top 1000,
      or MTUM-like), first checked for tracking to French `Hi PRIOR` on DEV, then the normal backtest → paper path.
      No slot/config change until that passes ([results](research/results/long-history-near-misses.md)).

### Lower priority

Everything else open (audits, data quality, tax, scaling, budget, ops chores, exploration leads): [docs/BACKLOG_LATER.md](docs/BACKLOG_LATER.md). Pull an item back here when it becomes the next thing to do.

## 🔎 Needs Claude review (weekly maintenance 2026-11-13; code not changed unattended)

(none open)

## 🐛 Known Bugs

- [ ] **FWD-FED-1 lost one decision to the release lag** (2026-11-11 check): `fed_dial_b1` decided 11-06 and 11-09 on 11-04
      code (no scores), so it missed the 11-06 move to ~96% SPY (s = +0.39). From 11-10 the scores count; the dial
      (0.87 → 0.85) stays inside B1's 0.10 band around the held 0.80, so equal to control is correct now. Note at verdict.
- [ ] **Flaky thorough-profile property test** (2026-11-03): `tests/property/test_prop_vector.py::test_caps_hold_right_after_each_rebalance`
      found weight 0.050138 vs bound 0.050075 (vector backtest engine, research only; not trading). Check tolerance vs a real cap breach.
- [ ] **Pre-flight review 2026-11-02, open items** (`reports/preflight/2026-11-02_review.md`). H1, H2, M3, M4, M5, M6
      ✅ fixed (M5 2026-11-03, reviewed twice; paper job 33 min, engine 22, lease TTL 35: per-slot lease `leases/<slot>.json`, `ops/lease.py`: paper + lab jobs (Actions and
      fallback) claim it by push before the engine, release it in the result commit; a 2nd runner no-ops/waits, so
      no state is dropped; fail open; `tests/test_lease.py`, both arrival orders). Live only after a release promotion;
      watch 1 week: `lease … held` notices in runs / fallback.log, `leases/` left unreleased. Open, low: account pin fails open
      without `account_number`; a held run isn't retried at 13:50; slot6 near 200 calls/min. Full text: [full][o11]
- [ ] **Coverage audit 2026-11, open findings** (`reports/quality/coverage_2026-11.md` → Open findings): (1) and (3)
      ✅ fixed; open: (2) `alpaca_broker.get_orders` paging can skip orders sharing a boundary timestamp (only
      above 500 orders per window). [full][o11]
- [ ] **Research audit 2026-11 (data/broker/ops)** (`research/audit/2026-11_data_broker_ops_audit.md`): items 1, 3,
      4 fixed 2026-11-01. Open: (2) paper accounts allow shorting; `no_shorting=true` is an account setting (Needs
      Jeff); (5) never change the fractional leg to `notional`.
- [ ] **Chaos-drill follow-ups (2026-11-01):** (1) ✅ fixed 2026-11-01: a corrupt `state/<lab>/daylab.json` now gives
      a HALT_SAFE `state_unreadable` finding instead of a crash; (2) `execution/state.load_state`
      and `execution/virtual.load_ledger` raise on a corrupt file; decide whether restoring stays manual.
- [ ] **Low priority (no live strategy holds these yet):** Alpaca adjusted bars for **XLF** ignore the 2016-09-19 XLRE
      spin-off (fake −17.8% day) and **EWA** has a bad 2019-03-06 print; `data/corporate_actions.py` only repairs
      splits. Patch before anything trades XLF or EWA (research/topics/long-history-data.md → Long price history).
      Root-caused 2026-11-01 (`research/results/data_crosscheck_2026-11.md`): XLF = ignored spin-off plus 2016
      dividends applied 2-4×; EWA = a late FINRA TRF print taken as the daily close.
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
Moved there on 2026-11-18: fixed Known Bugs (weekly-report dates, budget-RED releases, lab close entries, wide IEX quotes, EW band/DEEPHIST, monitor date pin).

- 2026-11-18: **Actions minutes cut ~250/month** (budget RED: 1,593 used by 11-18, essential projected 1,904; measured
  per-job times from the Actions API). (1) monitor.yml: `selftest` → ONE `slots` job (a step per trading slot + lab,
  own keys in the step env, own fresh paper-reports worktree + push, so a failed push/conflict never reaches the next
  slot; drilled in `tests/test_chaos_push.py`) → `combined` (no monitor keys; only the options-archive step
  holds slot4's data pair): ~11 → ~5 billed min a
  weekday. (2) release.yml: `slot` ×7 + `lab` ×2 → one `dryrun` job (fail-fast as before): ~19 → ~12 per verification;
  a dispatch now takes the docs-/score-only shortcuts too (`force=true` verifies anyway). (3) paper-trade.yml: the 13:50
  retry cron dropped (all November crons fired 7–9 h late: a billed no-op behind the late gate; 12:50 stays as backup).
  (4) budget.py: the profile counts non-practice dispatches (the real trading runs since 11-08; it counted only late
  crons), measures the last 7 weekdays, ignores 0-minute legs; priors and RELEASE_COST (16 → 13) updated. Expected
  normal month ≈ 1,000–1,050 incl. ~8 verified releases (was ≈ 1,300). Not merged: paper/lab matrix legs (timing).
- 2026-11-18: **2026-11 audit follow-ups closed**: literature + own-research (a) → GO_LIVE Part B "How each book is
  judged" + digest words; intraday → lab note per lab section, `research/prereg/lab_tme_confirm.md` (no run), DatedGPT
  = QUEUE `llm-pit`, decay chart → quarterly CI; tax items closed (IRA; fallback in GO_LIVE A.2); scaling (d) → topic
  `alpaca-accounts-liquidity`; tech links, CL-1 dropped; E-13D forward design → topic `forward-data-archive`.
- 2026-11-18: **Forward exam evaluator: first real-data dry run, two bugs fixed** (`scripts/forward_exam.py status`,
  paper-reports to 11-17, 11 sessions, PROGRESS ONLY). (1) Holdings were baseline + every fill, but the engine's
  `baseline` is the broker count AFTER those fills: positions doubled, so B3 showed false 197% gross / SPY > 100% and
  dividends would have doubled. Now baseline − earlier fills (`paper_adjust.start_from_baseline`, also fixes the same
  latent fallback in paper_adjust; no report used it yet). (2) A same-day run died on HTTP 403 (SIP bars for today):
  data now ends yesterday. Added `--as-of`/`--paper-root`, `--single-shot` (required for verdict/review), a 2027-05-06
  calendar floor read from the prereg, ambiguities in the status output, and `golive_verdict` (G1 read
  `ops/golive.py` expected; verdict JSONs use `result`, so G1 could never have passed). No number or rule changed.
  Readings so far (not scored): A1–A3, A6, C, B3 inside for all three; A7 slightly above for B1 (1.86% vs 1.5%) and
  core (1.77%); A4 core 10 / growth 11 bps (post-open fills); growth A1 3.0%, A7 10.7%, B2 25.8× on 11 sessions;
  A5 needs written explanations of the day-0 fills. Tests +6 (`tests/test_forward_exam.py`, `test_paper_adjust.py`).
- 2026-11-18: **Fixed: pre-open sizing mixed two price times** (was "Needs Claude review"). Root cause: the pre-open
  plan took equity from the broker's `acct.equity` (marked at the extended-hours price) while weighing holdings at
  the decision close, so after an up evening a slot's weight read low (slot9: ~$14–15k SPY top-ups on 11-04/09/11 at
  a real 98.4%) and after a down one high (a needless sell). It also broke the capital cap: cash = cash − (broker
  equity − cap) went negative after an up evening and the leverage check aborted the slot. Fix (`execution/live.py`
  `decision_marks`): equity = cash + Σ qty × decision close. Dead / ex-date-today / frozen names, or names with no
  usable close, keep the broker's mark. The cap offset, buying-power offset, clip and `equity_adj` all use the same
  basis; the report logs `plan.equity_basis` when the two figures differ. Interactions checked: **post-open pass**
  and **shadow simulator** (collar branch, `equity_ref`) already used close-based equity, so the pre-open plan now
  matches both and tracking error can only shrink. **Reconciliation** compares shares, not equity, and the monitor's
  `equity_sanity` still reads the broker, so there are no new halts. **raise_cash / kill-switch flatten**: sell-only,
  same basis, otherwise unchanged. **Day labs (slots 4/7)** size in `daylab.py` from a flat book, so they are
  unaffected. **`paper_adjust`** is monitor-only. Paper split ledger: `planning_view` gets the same close marks.
  When marks equal the close, behaviour is byte-identical (the vehicles no-map golden passes unchanged). Forward
  exam: an engine bug fix, not a strategy change (§8.3 not invoked, no A item failed, no clock restart, prereg
  unchanged; dated note in `forward_exam_2026-11_notes.md`). Tests: `tests/test_preopen_price_time.py` reproduces the
  11-11 numbers (failed before the fix), plus down-evening, out-of-band, capital-cap and a property test (orders
  invariant to the evening mark). Two tests that leaned on the old basis were updated: the `test_bp_clip` gap-up D2
  buy, and the `test_corporate_actions` unbooked-split fail-safe, which now aborts on the turnover guard as the old
  engine did the day after. The full suite and the thorough property profile pass.
- 2026-11-18: **G10 options archive** (Jeff approved the key 2026-11-18): `forward_archive` source `options` saves
  Alpaca's free *indicative* chain (bid/ask, sizes, last trade, day volume, Alpaca's Black-Scholes IV + greeks) for
  SPY, QQQ, IWM, TLT + 14 large names, next 2 monthly expiries (DTE ≥ 14), strikes ±20% of the IEX spot →
  paper-reports `data/forward/options/<date>.csv.gz` (live test: 2,560 rows, ~100 KB, 17 s; OPRA = 403, not
  signed/paid). New monitor step "Options archive" holds slot4's pair as `ALPACA_DATA_*` (only that step; the
  keyless archive step stays keyless; one account per job kept); fail-soft, 100 s cap. Tests extended
  (`test_security`, `test_slots`, `test_forward_archive`). Release verification covers the monitor.yml change.
  Earliest G10 test ≈ 2028-11 (24 months, weak prior).
- 2026-11-18: **Orphan score branches** (`research/ai-scores-2026-11-13` pushed, no PR): the routine logs aren't
  kept, so the exact failure is unknown; the gap is structural: PR creation was a single unretried last step, and
  nothing downstream looked at branches (only PRs). Fix: (1) `merge-scores` now opens a PR for a `research/<kind>-<date>`
  branch ≤ 30 days old that has no PR in any state and whose file isn't on main, only after the same `check`
  (score-only diff + validator), then merges it through the normal path, re-checked; a closed PR is never reopened;
  (2) `ai_analyst.md` / `fed_reader.md` step 6: always run after a push, retry 3× (idempotent), report "PR not
  opened". No routine update needed: all three score routines read their instructions from origin/main at run time
  (checked 2026-11-18).

- 2026-11-18: **B1 deployment row recorded** (`research/deployments.csv` `B1-paper-1`, release sha 9bd8a4d, BIL cash) with
  its quarterly review bands. Stress block-length check (`reports/stress/spy_voltarget_block63/_block126.md`): B1's p99
  drawdowns barely move vs 21-session blocks (63d −19.5%, 252d −29.5%, 756d −38.6…−40.0%), but the real 2000–02 fall
  (−44.9%) is beyond every bootstrap p99, so the 3-year band uses the real episode (−45%). Bands are review triggers
  for a probable bug, never an automatic pause (CLAUDE.md §4). Nothing in trading reads the file.
- 2026-11-18: **Mac chores**: `chmod 700 ~/alpha-bot/logs ~/alpha-bot-fallback` (security review #6); `.venv` re-synced to
  the hash lock (`pip_install.sh dev`, 32 pins, `pip check` clean; re-run after any lock change). Pinned-SHA rule stays
  enforced by `tests/test_security.py`.
- 2026-11-18: **Collared orders verified on paper** (paper-reports, 11-02..11-18, 7 trading slots, 686 submitted legs):
  (1) Alpaca accepts both: 393 OPG limits (`new`) and 19 fractional pre-market `day` limits (`accepted`), 0 rejected,
  so no `opg_whole` switch; (2) paper fills OPG limits rarely (11 of 390, the known no-auction artifact; the post-open
  pass fills the rest: 254 of 281) and no fill ever breached its limit (0 of 299); (3) 0 `collar_unfilled` rows, as
  expected with no open gap beyond the collar. G6 session count starts at the first collared fill, 2026-11-02.
- 2026-11-18: **slot5 survives a 3× fund closure** (UPRO/TMF/TYD are grandfathered, no replacement possible): verified
  the growth book moves a closed fund's leg to 1× through its underlying (no weight on the dead fund, still fully
  invested, no borrowing, history unchanged); the engine freezes the stale symbol, which then carries 0 target weight,
  so no frozen-weight abort. Test `test_core_growth_falls_back_to_1x_when_a_3x_fund_stops_trading`.
- 2026-11-18: **Top-100 AI ledgers can't stall on a delisting**: `max_missing: 5` on all five top-100 virtual entries
  (benchmark, tilt, h3, q5, q1; same value on both v1 books, so the comparison is unchanged; plumbing, no rule change).
  The strategies already skip names without a close; new test covers a dead name in both books.
- 2026-11-19: **LH long-history near-miss family** (prereg `research/prereg/long-history-near-misses.md`, run by
  `scripts/long_history_near_misses.py`, tests `tests/test_long_history_near_misses.py`; 21 trials + 2 reruns, N 708 → 729):
  C3 growth-trend 1961–92 ❌ (10.4% vs 10.7%, DD −27% vs −46%); GP top quintile 1963–89 ❌ (+1.9 pp, SPA 0.11, DD deeper);
  TM-B vol-scaled momentum winners 1927–89 ✅ all bars (14.8% vs 9.8%), grade B, caveats → Backlog candidate. Holdout untouched.
- 2026-11-18: **G5 forward-data archive** (`data/forward_archive.py`, `tests/test_forward_archive.py`; fail-soft keyless
  monitor step after borrow fees, ~75 KB/day on paper-reports `data/forward/`): FINRA CNMS short volume (revisions kept),
  EDGAR Form 144 index, SPDR ETF shares outstanding; iShares skipped (HTML gate), Alpaca options skipped (keys = Jeff
  item) → [forward-data-archive](research/topics/forward-data-archive.md). No trials. monitor.yml changed: one release
  verification due with the next batch.
- 2026-11-18: **Backlog condensed**: 38 lower-priority open items moved verbatim to [docs/BACKLOG_LATER.md](docs/BACKLOG_LATER.md)
  (live list, not history); dropped the done FWD-FED-1 setup item (routine live, fed-score PRs merging). ISSUES.md ≈ 29.5k.
- 2026-11-18: **ISSUES.md self-prunes** (Jeff: "it should be self pruning"): `scripts/prune_issues.py` via
  `.githooks/pre-commit` (re-run `./scripts/setup.sh` on older clones); restored the `[full]`/`[h11]` link targets lost in
  24660260. Backlog condensing (≈ 14k chars) next, after the two running research branches merge.
- 2026-11-18: **G3 gate-power study** (synthetic, not a trial; `scripts/gate_power.py`, `tests/test_gate_power.py`) →
  [gate_power_2026-11](research/results/gate_power_2026-11.md): SPA power at +1 pp/yr, TE 4% = 27% DEV / 53% 30y / 90% 96y;
  speed limit = ≈ 0.35 pp × turnover minimum edge; DD ≤ SPY a coin flip at β 1. Rule in Decisions. Rolled the 11-13/11-15 Done
  lines to [Nov 2026][h11].

[h10]: ./docs/history/done-2026-10.md
[h11]: ./docs/history/done-2026-11.md
[d10]: ./docs/history/done-2026-10.md#decisions-full-text
[d11]: ./docs/history/done-2026-11.md#decisions-full-text
[o11]: ./docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
[d10i]: ./docs/history/done-2026-10.md#decision-index-removed-from-issuesmd-2026-11-03
