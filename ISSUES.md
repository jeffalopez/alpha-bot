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

- 2026-11-18: **Standing order (Jeff): keep improving the bot at a professional level until a book beats SPY, then keep
  going to widen the gap.** Never "done": each session with no direct ask picks the top item from the improvement
  queue (gap analysis G5+, long-history reruns of near-misses, implementation-change track), under §6 rules unchanged.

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
      fail; an amount you'd be fine losing, no borrowing), account type (taxable vs IRA; C6 says the trading
      strategies belong in an IRA at scale), and consent of anyone who co-owns the money. Nothing to do now.
- [ ] **Spend, only at go-live (now a precondition, not optional): GitHub Pro (about $4/month)**, then a `protect`
      ruleset, a `live` environment on a PR-only `live` branch, and live keys never on the Mac (security review
      #1, `docs/GO_LIVE.md` Part C). Nothing to do until go-live; click-by-click steps: [full][o11]
- [ ] **Optional, low priority:** a deploy key that can only touch this repo for the Mac, and a data-only paper
      account (keys `ALPACA_DATA_*`) for price reads that use slot1's trading keys today. [full][o11]
- [ ] **Optional, low priority (G10 options archive):** OK to give the forward-data archive a read-only Alpaca data key
      (one slot's, or the `ALPACA_DATA_*` account above) for a daily SPY + large-name implied-vol/skew snapshot? The
      archive step is keyless today; a key there is a credential change. Free; without it G10 stays blocked.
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
- [ ] **FWD-FED-1 setup (main session, before the 11-18 minutes):** create the `alpha-bot fed reader` routine from
  `ops/routines/fed_reader.md` (22:30 UTC Mon–Fri, Opus, network www.federalreserve.gov only, PR-only). Its
  score PRs merge within one business day via `fallback merge-scores` (prereg P3 latency ≤ 2 bd; weekly 5b backup).
- [ ] **2026-12-01: slot2 → flagship SB-3** (`superbot_growth`, gold_share 0.2, scv AVUV, BIL; collar 5% as slot5) if
  `sb3_superbot`'s virtual record and slot5's 3× fills look sound. Re-point slot2-as-stock-slot tests to slot3/6:
  test_rehearsal_monday/_week/_scenarios, test_fallback, test_slots, test_local_dryrun, prewarm slot2
  (paper-trade.yml, test_budget, test_research_budget_safety); then a local dry run of slot2.
- [ ] **FWD-AI-2 setup (main session, before ~11-10 so V2's Q3 back-fill lands by the 11-30 decision):** create
  the `alpha-bot ai analyst next400` routine from `ops/routines/ai_analyst_next400.md` (05:00 UTC Tue–Sat); merge-scores
  covers `research/ai-scores-next400-*`; extend weekly maintenance 5b (backup) to it too.
  Refresh `next400_us_*.csv` with every `top100_us_*.csv` refresh (`--exclude`, prereg §4.1). Before 2027-06-01:
  a readout script for the IC/IR/SPA bars of both preregs. Risk to fix (plumbing, not a version): v1's two ledgers
  have `max_missing` 0, so a delisted top-100 name would stall them (V2 entries tolerate 8).
- [ ] **Build `scripts/forward_exam.py` before session 126 (2027-05-05)**: it implements
  `research/prereg/forward_exam_2026-11.md` §5–§8 exactly (research re-run on total-return bars, dividends
  added back to paper, block vol by SPY regime, B4 episodes, one-sided C test). Test it on synthetic data. It may
  not change any number. Then run the independent audit (CLAUDE.md §6) and take the single-shot verdict.
- [ ] Review the shadow-test tracking error after ~20 paper sessions. It must be small and
      explained before any live proposal (CLAUDE.md §4).
- [ ] **Collared orders: verify on paper (first execute runs, from 2026-11-02).** Check in the first reports: (1)
      Alpaca accepts OPG *limit* orders and pre-market fractional `day` *limit* orders (broker_status
      `accepted`/`new`, not `rejected`); (2) how paper fills a limit-on-open (check fill price ≤ limit and fill time);
      (3) `collar_unfilled` rows only on real gap days. If fractional limits are rejected, switch the slot to
      `--order-style opg_whole` (and re-check G5 at $10k). Count G6 sessions from the first collared fill.
- [ ] **Live mode code path (only after G1, before G7):** hook 8 in `docs/GO_LIVE.md` Part F (`--live`, live
      settings/broker, four-lock check, hard caps) + scaling-playbook scope (GO_LIVE D.4/D.6). [full][o11]
- [ ] **Scaling-playbook follow-ups (2026-11-01, `research/results/2026-11_scaling_playbook.md` §7):**
      (a) verify on paper that pending sells don't count as buying power at multiplier 1 (the slot7 borrowing-cap
      test); (b) `day` limit instead of OPG for thin legs (EFO, TYD) before R7-1 could trade real money; (c) G5 vs
      the no-borrow mode (B1 TE ≈ 45 bps under the clip fix, above G5's 30); (d) add to RESEARCH.md: no cash
      accounts, account-config fields, the 2026-10 liquidity snapshot.
- [ ] Record B1's deployment row (kill rules from `reports/stress/spy_voltarget.md` p99 bands, BIL/SGOV cash)
      in `research/deployments.csv`. Re-run `scripts/stress_rehearsal.py` with the deployed cash symbol first.
- [ ] **Execution vehicle** (`research/results/execution_vehicles_2026-11.md`): engine map ✅ (Done). At go-live
      (GO_LIVE Part G): re-measure spreads, `--vehicles-preview` live dry run (G7), the live slot's `vehicles:`. [full][o11]
- [ ] **R7-1 live blocker (≥ ≈ $100k): EFO and TYD are too thin**; any fix is a strategy change needing a new
      prereg before R7-1 can be proposed above ~$100k. [full][o11]
- [ ] **Mac venv to the lock (M3 residual):** the fallback runs release code with `~/alpha-bot/.venv`'s packages;
      sync it after a lock change: `PIP=".venv/bin/python -m pip" bash scripts/pip_install.sh dev`.
- [ ] **Small security chores (review #6, #12):** `chmod 700 ~/alpha-bot/logs ~/alpha-bot-fallback`; update a pinned
      action SHA and its `# vX.Y.Z` comment together (`tests/test_security.py` enforces SHA pins).
- [ ] **Tax follow-ups** (`backtest/tax.py` ✅ built 2026-11-01, C6, `research/results/c6_after_tax.md`; each a proposal):
      - pre-register the trade-changing tax tweaks (wash-safe re-entry, holding-period-aware band, December TLH) only if real
        money goes taxable at scale;
      - a HIFO-capable broker is needed for the lot-method gain (Alpaca is FIFO-only).
      - TLH study ✅ 2026-11-02 (`backtest/tlh.py`, `research/results/tlh_2026-11.md`, not a trial): +0.1–0.35 pp/yr on SPY
        (+0.2–0.6 if held to step-up), ≈ $10–60/yr at $5–10k. Decision: not for the first test; at ≥ $50k taxable add an
        IVV ↔ IWB/SCHX swap (different index), whole-position harvests (works at FIFO Alpaca), DRIP off, household wash check.
- [ ] Risk policy items not built yet: sector cap (SIC codes are now fetched in
      `data/stock_inputs.py`; today's SIC, not point-in-time).

### Audit follow-ups (2026-11 audits; no config changed)

- [ ] **Intraday/alt-data audit** (`research/audit/2026-11_literature_intraday_altdata_audit.md`): every lab sleeve
  grades C as an edge (overnight drift ≈ 0 since 2021); 5 follow-ups (lab labels, LAB-TME confirmation prereg,
  lab cadence, no R2I-2 re-proposal, DatedGPT). [full][o11]
- [ ] **Literature audit** (`research/audit/2026-11_literature_strategy_audit.md`): slot2 learning only, judge slot1
  on drawdowns, slot5 grade C, stock sleeves ≈ half the backtest return. [full][o11]
- [ ] **Needs review (own-research audit 2026-11, no verdict changed):** (a) slot5 `core_growth` is grade C:
  own forward record + prereg bar before any live proposal; (b) consider renaming slot1's role `champion`;
  (e) `validation spa --strategies round1` needs a `--window` filter (low). [full][o11]

### Ops, monitoring and workflows

- [ ] **slot5 fund-closure contingency (weekly scout 2026-11-15, [18f-4 entry](research/topics/leverage-costs-taxes.md#weekly-research-scout-2026-11-15-focus-risk--allocation--trend--vol-targeting--leveraged-etfs)):**
  UPRO/TMF/TYD are grandfathered 3× (no new 3× fund can replace one). Check, read-only: does the live data path give NaN
  (not a stale price) for a delisted fund so `growth_weights(available=)` falls back to 1×; add a cheap EDGAR full-text
  check for 497 liquidation supplements naming slot5's five funds to weekly maintenance. No strategy change.
- [ ] **Budget:** check the first measured week in `ops/budget.json` (profile `source: measured`). Slots 8/9 are
  already in `optional.yml`'s intraday matrix.
- [ ] **Budget: planner vs research share:** `plan_surplus` subtracts only `ops/dispatched/` costs from today's
  share, not research minutes already spent. The routine's 23:00 UTC slot (after the 21:30 planner) avoids a same-day
  double share; it could never reach the reserve anyway. Optional fix: subtract research minutes in the planner.
- [ ] **Budget: research rerun job** (`config/budget.yml` `research_rerun`, disabled): needs a runner-side copy of the DEV
  data caches before it can reproduce `research/trials.csv` returns hashes.
- [ ] **Paper vs live follow-ups** (`monitor/paper_adjust.py`, 2026-11-02): (1) confirm on the first pay dates that
  paper credits nothing (`/v2/account/activities?activity_types=DIV`: AWK slot2 pay 12-01, BIL slots 1/8 ≈ 12-04) and
  that the ledgers accrued them; (2) ✅ decided 11-03 (Done log, `execution/corpactions.py`); left: on the first real
  split/merger of a held name, check the engine report's `corporate_actions` block against paper_adjust's ledger; (3) at go-live
  the live shadow test (G3) must add dividends/fees to the simulator side, since live receives/pays them.
- [ ] **Budget: after the minutes cut ships,** check a week of `ops/budget.json` (gates ~1 min, lab ~17 jobs/day,
  `::notice::` "Self-test reused") and refresh `DEFAULT_PROFILE` from measurements.
- [ ] **Monitoring follow-ups:**
      maintenance agent reads `health.json` and `alerts/open/`, checks `health.json` → `day` is ≤ 3 days old (the
      monitor can't see its own missed runs) and keeps crons alive (GitHub disables them after 60 idle days in
      public repos); after the first week, confirm `runs.log` carries `run=<id>`; stock strategies must log
      `report["score_inputs"]` plus a DEV reference before PSI runs on them.
- [ ] **Virtual forward tests, follow-ups:** FRED VIXCLS lags 1-2 sessions, so `spy_vixtarget`'s
      virtual decisions are processed late (still causal: data ≤ t, fill at the open after t). A
      same-day VIX source would be needed before it could ever run on a paper slot. `stmom_top500_long` and `quality_core` have live inputs now
      (`data/live_inputs.py`), but `execution/virtual.py` needs an explicit symbol list: it would need the
      monthly top-500 universe and a `fundamentals:` field per virtual entry (or run them on a paper slot).
- [ ] **Live inputs speed-up (optional):** cache the immutable per-month-end split-detection closes (~60 s/run).
- [ ] Insider signals on a paper slot: the daily job should call
      `form4_live.load_insider_trades_live(as_of=today)` pre-open (D's index is posted about 10 pm ET on D), keep
      `lag_days=1`, and alert if the latest cached index day is more than 1 business day old.

### Research process and harness

- [ ] **DSR variance is dominated by the intraday rows** (Sharpe −2.6 … +0.2), so DSR ≈ 0 for any daily ETF/stock
      trial. `trial_stats()`: apply the decided variance rule (daily-return rows only) and consider per-family
      variance (keep N global). Needs a written decision before the next DSR-based verdict
      (research/topics/results-rounds2-3.md → Round 3).
- [ ] `scripts/run_strategy_library.dsr_for` still uses its own (older) counting; switch it to
      `trial_stats()` next time that script is touched.
- [ ] Fill `sharpe_excess` for the 161 registry rows without saved returns (older stock/intraday trials, monthly osap/deephist rows) only if a decision needs them: it takes deterministic `rerun`s, not new trials. (2026-11-01: the 171 rows *with* saved returns were backfilled; provenance in `research/trials_corrections.csv`.)
- [ ] **Pro process upgrades still open** (research/topics/practitioner-lessons.md → professional quant funds):
      `research/prereg/<id>.md` enforced by `log_trial` for hand-run scripts (the runner already enforces it);
      marginal-contribution admission for new sleeves.
- [ ] Future ETF preregs should name a start-date robustness check up front and report Sharpe in excess of
      T-bills next to rf = 0 (R3-2's PRE_DEV Sharpe was 0.817 from 2007-02-28 vs 0.679 from 2008-01-02; R5-1's DEV
      edge over R3-2 shrank from +0.15 to +0.03 net of T-bills).
- [ ] Stress bootstrap sensitivity: 63- and 126-session blocks, or a stationary bootstrap. 21-session blocks
      understate multi-year bears (real 2000–02 B1 −44.9% is past the 5-year p99 of −43%).
- [ ] Rebuild `data/cache/fundamentals_panel_dev.pkl` (and anything derived from it) after the
      `fundamentals_panel` staleness fix merges: the cached copy has stale values in 3,519 of
      91,449 rows (478 tickers) that `fundamentals_as_of` would have NaN'd.

### Data quality (full text: [open items][o11])

- [ ] Survivorship: wire `delisted.end_reason()` into `backtest/delisting.py`; decide when research defaults to
      `load_universe(tag="v2")`; fix `_NOT_COMMON` rejecting MLP "Common Units"; bank-only registrants and
      same-ticker bankruptcy emergences are still invisible (research/topics/survivorship-universe.md).
- [ ] Share counts missing for multi-class and 20-F filers (needs XBRL instance facts); matters for value-weighted
      or turnover signals.
- [ ] Event harness gaps: PIT CIK→ticker for unmapped 13D subjects (36%), delisting haircut in CARs, every FTS
      document per 10-K.
- [ ] **GP and SUE implementation check** (corr with the academic legs 0.16 / 0.17 vs ≥ 0.3 expected): GP coverage,
      financials exclusion (the SUE lag/EPS part was answered by E-PEAD8K).

### Exploration ideas (each needs its own prereg; none urgent; full text: [open items][o11])

- [ ] **G5 archive → earliest tests** ([note](research/topics/forward-data-archive.md)): ETF flow reversal on SPDR
      sectors is testable **now** on SSGA's free history (new prereg, DEV only); FINRA short-volume veto: DEV 2018-08+
      now (low power), clean forward 2027-11; Form 144 retained-shares and borrow-fee veto: forward from 2027-11.
      Check the archive grows (paper-reports `data/forward/*`) at the 2026-12 monthly roll-over; size review 2027-11.
- [ ] Unconventional ideas left (research/topics/alt-data-behavioral.md): tech links. Congressional leaders done (CG-1 ❌).
- [ ] Follow-ups: merger arb hold-to-close variant (cut X-MA's 16× turnover); a forward-only daily CEF NAV archive;
      X-MM confirmation only with a clean OOS window.
- [ ] E-13D: activist drift without the 13G exclusion (DEV +2.4% CAR60, t 2.6, sensitivity row only): forward log
      of new 13Ds or a prereg; never re-test on DEV.
- [ ] E2 (ChronoBERT Lazy Prices 2.0; research/topics/ai-ml-prediction.md → Frontier AI/ML); Lazy Prices phase 2
      (10-Qs, 10-K/A) as a new prereg.
- [ ] CL-1 lead: all comment-letter conversations drift −0.9%/50d on DEV (t −2.3, descriptive): forward log only.
- [ ] Diversifying sleeve: multi-asset trend (GTAA-5), on DEV *and* pre-2016.
- [ ] Stock selection: an 8-K-timed SUE (forward data only); GP coverage ~57%; share-class duplicates can both be held.
- [ ] **TM-B investable momentum (candidate, grade B, from LH 2026-11-19):** French VW winner decile × 20%-vol brake
      PASSED every bar on 1927–89 (+4.6 pp/yr, t 2.9, DD −74% vs −84%) but lost at period costs, fades after 2008 and
      trailed on 2016–22 (−4.5 pp). Next: a new prereg for an *investable* version (VW momentum decile of the top 1000,
      or MTUM-like), first checked for tracking to French `Hi PRIOR` on DEV, then the normal backtest → paper path.
      No slot/config change until that passes ([results](research/results/long-history-near-misses.md)).
- [ ] SCV-1 follow-up (grade B): international check done 2026-11-01 (SCV-INTL ❌ narrow FAIL, pooled t 1.96;
      [scv_intl](research/results/scv_intl.md)); only forward paper data remain unseen. Equity-leg tilt choice, not a slot.

## 🔎 Needs Claude review (weekly maintenance 2026-11-13; code not changed unattended)

- [ ] **Pre-open sizing mixes two price times** (`execution/live.py` ~L808): `plan_equity` = broker `acct.equity`
      (marked at the extended-hours price) but holdings are valued at the decision close (`prices`). After an up
      evening the weight reads low: slot9 sent ~$14–15k SPY top-ups on 11-04/11-09/11-11 at a real ~98.4% (band 1%
      around 0.99; 11-11: equity 993,273 vs `last_equity` 984,847 = cash + qty × close). Harmless on paper (OPG
      expired, post-open found nothing). Fix idea: plan on cash + Σ qty × prices (or `last_equity`); decide vs
      capital cap, `equity_adj` and shadow parity, then test on all slots.
- [ ] **`research/ai-scores-2026-11-13` has no PR** (3 filings; diff = one new score file + the inbox line; validator
      OK): `merge-scores` and step 5b only act on PRs. Open a PR (or merge) before the 11-30 decision, and find why
      the routine skipped PR creation.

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

- 2026-11-19: **LH long-history near-miss family** (prereg `research/prereg/long-history-near-misses.md`, run by
  `scripts/long_history_near_misses.py`, tests `tests/test_long_history_near_misses.py`; 21 trials + 2 reruns, N 708 → 729):
  C3 growth-trend 1961–92 ❌ (10.4% vs 10.7%, DD −27% vs −46%); GP top quintile 1963–89 ❌ (+1.9 pp, SPA 0.11, DD deeper);
  TM-B vol-scaled momentum winners 1927–89 ✅ all bars (14.8% vs 9.8%), grade B, caveats → Backlog candidate. Holdout untouched.
- 2026-11-18: **G5 forward-data archive** (`data/forward_archive.py`, `tests/test_forward_archive.py`; fail-soft keyless
  monitor step after borrow fees, ~75 KB/day on paper-reports `data/forward/`): FINRA CNMS short volume (revisions kept),
  EDGAR Form 144 index, SPDR ETF shares outstanding; iShares skipped (HTML gate), Alpaca options skipped (keys = Jeff
  item) → [forward-data-archive](research/topics/forward-data-archive.md). No trials. monitor.yml changed: one release
  verification due with the next batch.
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
