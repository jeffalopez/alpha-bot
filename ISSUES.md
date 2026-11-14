# Issues & Goals

> **Current material only.** The pre-push hook requires this file to be updated on **every** push, and caps it at
> 40,000 chars (warns above 32,000). Finished work goes to `docs/history/done-YYYY-MM.md` (by date), not here;
> keep the newest few Done lines below only until the next monthly roll-over. Decisions stay listed here as one
> line each; their full text is archived. History: [Oct 2026][h10] · [Nov 2026][h11].

## 🎯 Goals

1. **North star:** beat buy-and-hold SPY on a risk-adjusted (Sharpe), after-cost basis
   over a full paper-trading period.
2. Build a trustworthy backtester first. Bad backtests are how most bots "win" on paper
   and then lose money.
3. Never risk real money before a strategy passes backtest *and* paper trading.

**Where things stand (2026-11-01):** nine paper accounts start trading Mon 2026-11-02 (slot1 B1 `spy_voltarget`,
slot2 `stmom_top500_long`, slot3 `quality_core`, slot4 + slot7 day-trade labs, slot5 R7-1 `core_growth`, slot6
`smallmid_composite`, slot8 R4-1 `core_portfolio`, slot9 SPY control; `config/paper_slots.yml`). Both holdout looks
failed; the **forward exam** (earliest verdict 2027-05-06) is now the path to go-live gate G1. No real money.

## 📌 Decisions made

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
Newest first, one line each; the full text is behind each [full] link.

- 2026-11-03: **Actions minutes: cut waste, never genuine work** (fail-open gates; no key-holding jobs merged). [full][d11]
- 2026-11-02: **`research_run` enabled** (SURPLUS tier only; essential decisions proven unchanged). [full][d11]
- 2026-11-02 01:02 UTC: **First verified release promoted** (`last-green` = 3e8e8f7, run 41369707547). [full][d11]
- 2026-11-02: **Release pipeline + review fixes and the vehicle map merged**; post-open buy leg held. [full][d11]
- 2026-11-01 (night): **P9 research data fixes merged** (`dq1` panels default); no verdict changed. [full][d11]
- 2026-11-01 (night): **Go-live gate checker merged**; earliest all-gates date 2027-05-06. [full][d11]
- 2026-11-01 (night): **Shadow + small-account models use the never-borrow budget** (B1 G5 TE ~45 bps). [full][d11]
- 2026-11-01 (night): **Day-lab multi-night sleeves merged** (`tlt_month_end`; slot7 unchanged). [full][d11]
- 2026-11-01 (night): **Forward-exam evaluator merged** (pre-registered thresholds, strict). [full][d11]
- 2026-11-01 (night): **P10 thorough-profile fixes merged** (no shorts in research engines). [full][d11]
- 2026-11-01 (night): **Cutover extended** (Jeff): merges until 12:35 UTC only after full tests + dry run. [full][d11]
- 2026-11-01 (night): **Never-borrow + self-healing fixes merged** (buys within min(BP, cash)). [full][d11]
- 2026-11-01 (late): **Verified releases**: trading runs `last-green` (every check passed), never main HEAD. [full][d11]
- 2026-11-02: **Release pipeline adversarial review**: 1 critical (budget burn per push) + 4 high fixed, open
  items ranked in `reports/preflight/release_pipeline_review.md`.
- 2026-11-01 (night): **Day-lab hardening and FWD-0 merged** (post-open repair run, unreadable-state safety). [full][d11]
- 2026-11-01: **Monday cutover plan** (Jeff): last merge 02:30 PT, final dry run by 03:00 PT; revert, don't fix forward. [full][d11]
- 2026-11-01 (night): **Merge everything before Monday** (Jeff): security, cross-check, vehicles, congress. [full][d11]
- 2026-11-01 (evening): **slot9 at `max_margin_multiplier=1`**; all DEGRADE flags cleared by a same-day self-test. [full][d11]
- 2026-11-01: **Pre-Monday fixes merged** (pre-flight review, coverage fixes, kill switch fails closed). [full][d11]
- 2026-11-01: **CI self-test fixed** (it had set DEGRADE on every trading slot). [full][d11]
- 2026-11-01: **No paid data, ever** (Jeff): free official sources only. [full][d11]
- 2026-11-01: **Borrowing cap test** (Jeff): slot7 and then slot9 at `max_margin_multiplier=1`. [full][d11]
- 2026-11-01: **Evidence ranking changed:** `core_portfolio` (slot8) strongest; B1 crash protection C. [full][d11]
- 2026-11-01: **C1 factor-ETF sleeve (exploration):** promising on risk bars, adds nothing to slot1. [full][d11]
- 2026-11-01: **R8-BEAR bear test:** core grade A stands; B1 and growth C as crash shields; no slot change. [full][d11]
- 2026-11-01: **D8 diversifier-first trend sleeve (exploration):** no edge, grade C, no action. [full][d11]
- 2026-11-01: **Real-money scaling playbook:** no-borrow lock, capital ladder $5k → $1M, first test $5,000. [full][d11]
- 2026-11-01: **Docs/gate cleanup** (Jeff) ✅ done: current-only docs, structural ARCHITECTURE rule, caps (CLAUDE.md §2). [full][d11]
- 2026-11-01: **NI-SM net-issuance small/mid (academic data):** exploration PASS, weak after 1993; nothing deployed. [full][d11]
- 2026-11-01: **New rule (CLAUDE.md §6):** an independent audit before any one-time look. [full][d11]
- 2026-11-01: **Forward exam replaces the unpassable holdout gate** for G1 (verdict at session 126, ≥ 2027-05-06). [full][d11]
- 2026-11-01: **Hard size cap on RESEARCH.md** (Jeff): summary ≤ 40k, detail in `research/topics/`. [full][d11]
- 2026-11-01: **Research quality upgrade:** weekly graded scout, weekly reviews, ≤ 1 lab change per quarter. [full][d11]
- 2026-11-01: **Own-research audit:** every claim graded A/B/C ("beats SPY" needs A); no slot changes. [full][d11]
- 2026-11-01: **Third Alpaca login added** (slot7 lab 2, slot8 core_portfolio, slot9 SPY control). [full][d11]
- 2026-11-01: **Local fallback runner on Jeff's Mac:** acts only when GitHub left no trace. [full][d11]
- 2026-11-01: **Slots 7–9 defined** (accounts pinned in `config/paper_slots.yml`). [full][d11]
- 2026-11-01: **Actions minute budget rule:** essential jobs never skipped; surplus to optional jobs. [full][d11]
- 2026-11-01: **Slot audit rule:** each account must answer a question nothing else answers. [full][d11]
- 2026-11-01: **Slot audit result:** slots 2, 3, 6 get new learning jobs; slot1 and slot5 stay. [full][d11]
- 2026-11-01: **Second Alpaca login added** (slot4 lab, slot5 growth, slot6 core). [full][d11]
- 2026-11-01: **Run both side by side** (Jeff): smooth-ride core, growth book, day-trade lab. [full][d11]
- 2026-11-01: **Slot4 = day-trade lab, a LEARNING track** (never a promotion path). [full][d11]
- 2026-11-01: **R7-1 `core_growth` ✅ PASS → paper slot5 + virtual list** (grade C). [full][d11]
- 2026-11-01: **R6-1 `spy_crash_only` ❌ FAIL**, no variants. [full][d11]
- 2026-11-01: **Harness fix: windows start with a forced decision** (`vector.with_initial_decision`). [full][d11]
- 2026-11-01: **Holdout look #2 (R4-1 core): FAIL**; forward paper trading is the arbiter. [full][d11]
- 2026-10-31: **No notifications to Jeff; the bot self-heals** (Jeff). [full][d10]
- 2026-10-31: **Foundational decisions** (scope US stocks/ETFs, research tracks and rounds 1-2, hosting, B1 as DEV candidate, OPG execution design, hands-off, medium risk, Python, Alpaca, Claude picks strategies, one engine, paper first): one-line index in [done-2026-10][d10i], full text [full][d10]
- 2026-10-31: earlier one-line decisions rolled to [done-2026-11](docs/history/done-2026-11.md#decisions-rolled-from-issuesmd-on-2026-11-03).

## 🙋 Needs Jeff (decisions Claude can't make)

- [x] **Slot 7–9 GitHub secrets** (confirmed 2026-11-10): slots 7, 8, 9 each trade and report their own broker equity.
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
- [x] **Two free security clicks** (Jeff, done 2026-11-10; workflows use only GitHub's own pinned actions and open no PRs): repo → Settings → Actions → General:
      (a) allow only your own and selected actions plus GitHub's; (b) workflow permissions = read-only, untick
      "Allow GitHub Actions to create and approve pull requests". Exact choices: [full][o11]
- [ ] **Optional, low priority:** a deploy key that can only touch this repo for the Mac, and a data-only paper
      account (keys `ALPACA_DATA_*`) for price reads that use slot1's trading keys today. [full][o11]
- [x] **Token for the cloud dispatcher** (2026-11-03): Jeff created it; the environment's own GH_TOKEN already dispatches,
      so it is a spare.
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
  classes exist (QUEUE: ns1-mac5-tilt, ns3-shock-freeze, ns2-news-veto, lottery-veto). All four being built + run on branches research/<id>.
  Gap analysis → `research/topics/gap-analysis-2026-11.md`: top items goal/regret profile, IRA on Alpaca, gate power, execution pilot.

### Research inbox (the research engineer adds one line per result; the main session removes it on merge/drop)

- 2026-11-02: first engineer run (PR #1, rerun-r3-1-spy-carver) was blocked by a queue test that rejected an empty queue;
  test fixed on main, the routine resumes the branch on its next run.
- To stop the daily research routine, add a line here that starts with `- PAUSED:` and a reason
  (`- PAUSED: ai-analyst` / `- PAUSED: fed-reader` stop only that routine; each keeps one `- ai-analyst:` /
  `- fed-reader:` line here).

- ai-analyst: 2026-11-11 scored 5 filings (0 earnings releases), 163 rows on file; research/ai-scores-2026-11-11

- ai-analyst-next400: 2026-11-14 scored 40 filings (40 earnings releases), 280 rows on file; research/ai-scores-next400-2026-11-14

- fed-reader: 2026-11-05 scored 3 documents (minutes, statement, press_conference), 3 rows on file; research/fed-scores-2026-11-05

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

- [x] **Weekly report's "ahead/behind the S&P 500" mixed end dates** (found + fixed 2026-11-13, `monitor/digest.py`):
      bot through today's close vs SPY through the last decision date (slot1: "−1.43%" shown, −0.61% same days). The
      sentence now uses the shared days; the table columns still end on different days (footnoted).
- [x] **Budget RED blocked every release; score files never reached the virtual tests** (found 2026-11-10; ✅ forced release run 42964177904 promoted `last-green` = 33d20af, 18 min, all 13 jobs green; then score-only diffs promote daily without a dry run: release.yml `SCORES` + `Score files valid` + `promote_scores`, ~2 min): `last-green`
      is still b6a5a83 (11-04); releases 11-05..11-10 skipped (`red`: 1,209 of 2,000 min used, projected 2,333). So
      `fed_dial_b1` reads no Fed scores and equals `fed_b1_control` (signal +0.39 since 11-06 should give ~95% SPY
      vs 80%), and the 11-30 AI-tilt decisions would see zero scores. Also not live: 0409a89 lease fix, 09:42 post-open
      dispatch. Trading itself is fine on 11-04 code. Jeff 2026-11-10: spend minutes now to verify, and if the month
      runs out the Mac fallback (all phases) trades until 12-01. `BUDGET_OVERRIDE=force_release` forces a dispatched
      release only (budget.py; schedule/push ignore it); set it, dispatch, unset it after the guard step. (This Mac's `gh` default was BrixAppTeam; switched to
      jeffalopez 2026-11-10. The fallback always asked for jeffalopez's token, so it was unaffected.)
- [x] **Lab close entries never went to GitHub** (found + fixed 2026-11-12): `dispatch_since('close')` reached back 15 min
      to 15:31, so the 15:31 afternoon dispatch "covered" close; the Mac's 15:53 local run placed every entry 11-09..11-12
      (no redundancy, last minutes of the window). afternoon/close now count runs from their window start − 1 min.
- [ ] **FWD-FED-1 lost one decision to the release lag** (2026-11-11 check): `fed_dial_b1` decided 11-06 and 11-09 on 11-04
      code (no scores), so it missed the 11-06 move to ~96% SPY (s = +0.39). From 11-10 the scores count; the dial
      (0.87 → 0.85) stays inside B1's 0.10 band around the held 0.80, so equal to control is correct now. Note at verdict.
- [ ] **Flaky thorough-profile property test** (2026-11-03): `tests/property/test_prop_vector.py::test_caps_hold_right_after_each_rebalance`
      found weight 0.050138 vs bound 0.050075 (vector backtest engine, research only; not trading). Check tolerance vs a real cap breach.
- [x] **Monitor tests failed on the real date 2026-11-03** (runs.log uses the wall clock; the sim's lines read as that
      session's late runs). Test-only: the engine clock is pinned in tests/test_monitor.py. Not a production bug.
- [x] **Post-open buys pay the ask of wide IEX quotes** (close review 2026-11-02; 41 fills > 25 bps vs the IEX mid,
      [table](docs/history/done-2026-11.md#2026-11-02-close-review-post-open-fill-explanations-forward-exam-a5-rule)).
      Fixed 2026-11-02 (spread guard, `live.spread_guard`): a fresh IEX quote wider than 50 bps (half-spread = the A5
      25 bps bar; 37 of the 41 were wider, mean +235 bps) caps a normal pass's buy at last trade × 1.0025 (sell ×
      0.9975), still inside the collar; no fresh trade → old limit. Flatten/raise_cash unguarded. Unfilled → repair.
      Telemetry `price_ref`. Pre-open legs don't use quotes. Watch: post-open unfilled rate by `price_ref`.
- [x] **EW-universe 0.002 band; DEEPHIST `sharpe_tbill` 1954+ only** (both fixed 2026-11-02,
      [detail](docs/history/done-2026-11.md#2026-11-02-research-tool-fixes-ew-universe-rebalance-band-deephist-t-bills)):
      `ew_universe_v2` band = 0.25 × 1/N (`resolve_band`); French RF before DTB3 (1954-02). Reruns rows 985–991
      (`rerun`; sidecar `trials_corrections.csv`): **no verdict changes**.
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

- 2026-11-13: weekly maintenance: all 9 slots healthy (LOG alerts only, explained), budget RED (no code cause), review
  [weekly_2026-11-13](research/reviews/weekly_2026-11-13.md); fixed the weekly-report date mix; ARCHITECTURE.md back under 40k.
