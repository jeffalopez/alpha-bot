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

- 2026-11-02: **`research_run` enabled** in `config/budget.yml` (SURPLUS tier only). Essential jobs are decided before the switch or the API is read, and research runs only when its 40-min worst case fits above the reserve; a month walk with the real guard shows identical essential decisions and an intact reserve (`tests/test_research_budget_safety.py`). In a tight month (~230 spare, like November) it runs rarely. The daily cloud research engineer (`ops/routines/research_engineer.md`) is prepared, not created (main session).
- 2026-11-02 01:02 UTC: **First verified release promoted**: `last-green` = 3e8e8f7 (release run 41369707547: tests, workflow check, all 7 slot + 2 lab + virtual/combined dry runs, promote). The paper-trade dry run confirmed `resolver: last-green's copy … source last-green`. From now on every main push reaches trading only via a green release (weekday 07:15 UTC + manual dispatch + workflow-file pushes).
- 2026-11-02: Merged the release pipeline + adversarial-review fixes (C1 budget, H1–H4) and the vehicle map (no paper slot uses one). First release run failed only on a macOS-vs-Linux float-format difference in the vehicle golden test, now compared at 6 significant digits; the real cause was GITHUB_RUN_ID being written into reports on Actions, which the test now clears. The post-open buy leg is held until after the first trading day.
- 2026-11-01 (night): Merged P9 research data fixes (`data/panel_fixes.py`, `dq1` panels are the research default; live path unchanged). SM-1/A1/R2-1 re-run: no verdict changed (ΔSharpe ≤ 0.004). Open: size B1's SPY+BIL late prints before any B1 live proposal.
- 2026-11-01 (night): Merged the go-live gate checker (`scripts/go_live_status.py`, `ops/golive.py`, dashboard 'Road to real money'). Each candidate passes 1/9 gates today, and the earliest all-gates date is 2027-05-06. `reports/golive/status.json` must be refreshed after paper data arrives (backlog). Growth fails G5 at $5k.
- 2026-11-01 (night): Shadow simulator + small-account model apply the live engine's never-borrow budget (`shadow.plan_engine_legs`, the same clip function, parity-tested against LiveEngine). Merged before the first fill, so no forward-exam clock restarts. Consequence: B1's G5 small-account TE is ~45 bps vs the 30 bps bound (core 28–30). A post-open buy leg to remove the one-session rotation lag is being built (ships after Monday via the release pipeline).
- 2026-11-01 (night): Merged day-lab multi-night sleeve support (`tlt_month_end`, per-sleeve lots, CLS exits, missed-exit safety, crash-safe order lookup). Existing sleeves are proven unchanged by a replay golden file. slot7's config is unchanged. The DRAFT prereg switches `o_tlt`→`tlt_month_end` on 2027-02-03 (after 63 sessions).
- 2026-11-01 (night): Merged the forward-exam evaluator (`scripts/forward_exam.py`, `research/forward_exam.py`). It enforces the pre-registered thresholds exactly. `verdict` refuses before the verdict session or without a fresh audit file, and 16 ambiguities are resolved strictly. One real-data `status` run is needed well before 2027-05-05.
- 2026-11-01 (night): Merged P10 thorough-profile fixes. Both research engines refuse shorts, and orders worth less than their commission are skipped. 42 rerun rows reproduce exactly. Fixed the two execution items it found: split-check symmetry (already on main) and `.inf` in slot int fields (lookback, max_retries) now raises SlotConfigError.
- 2026-11-01 (night): **Cutover extended** (Jeff). Changes may roll into main up to 15 min before the 12:50 UTC trade (12:35 UTC), but only if the full pytest (exit code checked) AND a full GitHub dry run of every slot pass first. A merge whose dry run can't finish by 12:35 UTC waits for the next session. Once the `last-green` release pipeline is live, trading uses only verified releases, so later merges are safe by construction.
- 2026-11-01 (night): **Never-borrow + self-healing fixes merged** (pre-flight H1/M3/M4, merge-review MR-1/3/6/7, rehearsal F1/F2/F3, fractional-rejection handling). Buys are budgeted at the limit price within min(buying power, cash) for every slot. Small overdrafts (≤2% of equity) are LOG + a sell-only `raise_cash` run. The self-test DEGRADEs only on the trading-critical test set (`monitor/selftest.py`) and never stays stale. Day 1 entries are trimmed ~1.5% (slot5 ~4.5%) and topped up by Tuesday's repair. Follow-ups: monitor.yml passes failed test ids to `--tests-failed`; the shadow simulator should model the one-day rotation lag.
Newest first, one line each; the full text is behind each [full] link.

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
- 2026-10-31: **SM-1 small/mid-cap composite ❌ FAIL**, nothing to paper as a candidate. [full][d10]
- 2026-10-31: **R5-1 broad trend sleeve ❌ FAIL**; the R3-2 six-ETF sleeve stays. [full][d10]
- 2026-10-31: **R4-1 robustness gates ✅ PASS** → R4-1 could spend holdout look #2. [full][d10]
- 2026-10-31: **Extra robustness gates before holdout look #2** (pre-committed). [full][d10]
- 2026-10-31: **Round 5 (levered core) → NO; margin stays off.** [full][d10]
- 2026-10-31: **`core_portfolio` registered** (`strategies/round4.py::CorePortfolio`). [full][d10]
- 2026-10-31: **Collared orders on the paper slots from 2026-11-02.** [full][d10]
- 2026-10-31: **Freakonomics round 1: X1, X2, X3 all FAIL.** [full][d10]
- 2026-10-31: **B1 holdout look #1: FAIL**; B1 stays on paper, not eligible for real money. [full][d10]
- 2026-10-31: **Account type: regular taxable account for the first live test.** [full][d10]
- 2026-10-31: **Slot assignments** (`config/paper_slots.yml` is the single source of truth). [full][d10]
- 2026-10-31: **Live-readiness design:** `docs/GO_LIVE.md` gates G1–G9; nothing enabled. [full][d10]
- 2026-10-31: **X-CEF shelved, X-MA and X-MM not promoted.** [full][d10]
- 2026-10-31: **Three reusable paper "slots"** per login (Alpaca's cap is 3). [full][d10]
- 2026-10-31: **No notifications to Jeff; the bot self-heals** (Jeff). [full][d10]
- 2026-10-31: **Round 4: C2 `b1_gold` and R4-1 `core_portfolio` PASS their bars.** [full][d10]
- 2026-10-31: **C3 `b1_growth_trend` FAILS its pre-registration.** [full][d10]
- 2026-10-31: **Round 3: R3-1 `spy_carver` and R3-2 `b1_trend_blend` PASS their bars.** [full][d10]
- 2026-10-31: **Validation gates for every new candidate** (SPA, speed limit, PSR/DSR, PBO). [full][d10]
- 2026-10-31: **Return series storage:** daily returns cached by hash; registry stores `returns_hash`. [full][d10]
- 2026-10-31: **Monitoring design:** alert files on `paper-reports`, three tiers, no emails. [full][d10]
- 2026-10-31: **Trial counting for DSR:** every row counts toward N; daily rows feed the variance. [full][d10]
- 2026-10-31: **B1's stated purpose is drawdown control** (expected live Sharpe edge ≈ 0). [full][d10]
- 2026-10-31: **Paper bot runs B1 `spy_voltarget` on SPY+BIL from 2026-11-02.** [full][d10]
- 2026-10-31: **Scope: exchange-traded US stocks and ETFs only** (Jeff). [full][d10]
- 2026-10-31: **Round 2: R2-1 and R2-2 both FAIL.** [full][d10]
- 2026-10-31: **Two research tracks:** exploration and confirmation (pre-registered). [full][d10]
- 2026-10-31: **Stock selection is not round 2's main bet.** [full][d10]
- 2026-10-31: **Round-1 candidate: B1 `spy_voltarget`.** [full][d10]
- 2026-10-31: **Hosting: GitHub Actions** (Jeff); reports on the `paper-reports` branch. [full][d10]
- 2026-10-31: **Final DEV candidate = B1 alone, 100% of capital.** [full][d10]
- 2026-10-31: **Paper execution design:** opening-auction fills (OPG whole + fractional `day` leg). [full][d10]
- 2026-10-31: **Hands-off operation:** no loss-based pauses; automated bug safeguards. [full][d10]
- 2026-10-31: **Risk policy: medium posture** (no leverage, no shorts, ≤ 10% per stock). [full][d10]
- 2026-10-31: **Research campaign launched** with the CLAUDE.md §6 guardrails. [full][d10]
- 2026-10-31: **Python** for the language. [full][d10]
- 2026-10-31: **Alpaca** as the broker (IBKR is the upgrade path). [full][d10]
- 2026-10-31: **Claude chooses the strategies** (Jeff defers). [full][d10]
- 2026-10-31: **All trading styles** on one multi-strategy engine. [full][d10]
- 2026-10-31: **Paper trading only to start** (live off until Jeff approves it here). [full][d10]

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] **Upload the slot 7–9 GitHub secrets** `ALPACA_PAPER{7,8,9}_API_KEY` / `_SECRET_KEY` (as for slots 4–6), if
      not done yet. Without them those jobs no-op cleanly.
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
- [ ] **Two free security clicks (5 minutes, any time; nothing breaks):** repo → Settings → Actions → General:
      (a) allow only your own and selected actions plus GitHub's; (b) workflow permissions = read-only, untick
      "Allow GitHub Actions to create and approve pull requests". Exact choices: [full][o11]
- [ ] **Optional, low priority:** a deploy key that can only touch this repo for the Mac, and a data-only paper
      account (keys `ALPACA_DATA_*`) for price reads that use slot1's trading keys today. [full][o11]
- [ ] **Risk tolerance & eventual live capital** (e.g. "max $X, stop if down Y%").
- [ ] **Account setting (from the data/broker audit, Known Bugs #2):** whether to set `no_shorting=true` on the paper
      accounts as a broker-side backstop. Account settings need Jeff (CLAUDE.md §3).

## 🔨 In Progress

- **Verified-release pipeline** ✅ built (`release.yml`, `ops/release.py`); adversarial review 2026-11-02
  (`reports/preflight/release_pipeline_review.md`) fixed: per-push runs would have spent ~100 min/day (now
  weekday 07:15 UTC pre-market + dispatch + workflow-edit pushes only), rollback hold (only a dispatch promotes
  after a rollback), slot1 override vars in the dry run, resolver never falls back to main's copy once a release
  exists, no cancel-in-progress, `test_rehearsal_week` slept ~6 real min (suite near the 15-min step timeout).
  Open (main session, after merge): make sure the merge push's release run promotes (or `gh workflow run
  release.yml`, or seed by README step 1) BEFORE 12:20 UTC; dispatch one paper-trade dry run to exercise the new
  resolver/checkout steps; then `health.json` → `release`. Review OPEN items: G1 (YAML from main: reusable
  workflows @last-green), M3 (pin deps), M4 (same-day `release_failed` alert), M5 (release budget), M7, M8.
- **Autonomous research runner** ✅ merged (`research/runner.py`, `research-run.yml`); switch on (Decisions
  2026-11-02); helper `scripts/research_dispatch.py`, queue `research/QUEUE.md`. Open: (1) create the routine
  from `ops/routines/research_engineer.md` (main session); (2) merge PASS/FAIL draft PRs from `research/*` after
  review (results never land on `main` by themselves; ISSUES.md inbox lines may conflict: keep main's). Known limits: the
  RESEARCH_ONLY lock covers `AlpacaBroker` (the only order path), but code that called alpaca-py directly would
  bypass it, so result branches still need review before merge. `alpaca_universe` preregs build the top-500
  universe cache cold on the first Actions run (may exceed the 34-minute step); longhist/deephist preregs take
  ~1 minute warm. PBO and cross-sectional IC are not computed by the runner yet.
- **Local fallback runner** ✅ built and dry-run tested; **install pending** (main session, once the code is on
  `main`): `./scripts/install_fallback.sh`, then check `~/alpha-bot/logs/fallback.log` after the first weekday
  morning.
- **Day-trade labs (slot4, slot7)** start 2026-11-02. Review the fill-realism log after ~20 sessions: if paper fills
  differ from the auction prints by more than the 1 bp the research assumed, record it in
  research/topics/intraday-literature.md (Intraday round 2 → paper fills).

### Research inbox (the research engineer adds one line per result; the main session removes it on merge/drop)

- (empty). To stop the daily research routine, add a line here that starts with `- PAUSED:` and a reason.

## 📋 Backlog

### Forward exam and go-live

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
- [ ] **Live mode code path (only after G1, before G7):** hook 8 in `docs/GO_LIVE.md` Part F
      (`--live`, `load_live_settings()` with `ALPACA_LIVE_*` names, `AlpacaLiveBroker`, four-lock check,
      position-value hard cap, cash-account check) plus a test that only `live-trade.yml` may reference
      `ALPACA_LIVE_`. Don't commit `live-trade.yml` before G1–G9. Scaling-playbook scope (GO_LIVE D.4/D.6):
      account-config check instead of "cash account" (multiplier 1, `no_shorting`, `fractional_trading`); clip
      buys so Σ qty × limit ≤ buying power, repair buys the rest; `active_cap ≤ capital_cap` (Claude may lower it).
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
- [ ] **Hash-locked Python dependencies (security review #5, required before live):** `requirements.lock` with
      hashes, rolled out optional.yml → self-test → trading jobs; the Mac venv follows. [full][o11]
- [ ] **Small security chores (review #6, #12):** `chmod 700 ~/alpha-bot/logs ~/alpha-bot-fallback`; update a pinned
      action SHA and its `# vX.Y.Z` comment together (`tests/test_security.py` enforces SHA pins).
- [ ] **Tax follow-ups** (`backtest/tax.py` ✅ built 2026-11-01, C6, `research/results/c6_after_tax.md`; each a proposal):
      - pre-register the trade-changing tax tweaks (wash-safe re-entry, holding-period-aware band, December TLH) only if real
        money goes taxable at scale;
      - a HIFO-capable broker is needed for the lot-method gain (Alpaca is FIFO-only).
- [ ] Risk policy items not built yet: sector cap (SIC codes are now fetched in
      `data/stock_inputs.py`; today's SIC, not point-in-time).

### Audit follow-ups (2026-11 audits; no config changed)

- [ ] **Intraday/alt-data audit** (`research/audit/2026-11_literature_intraday_altdata_audit.md`): the overnight drift
  has been ≈ 0 since 2021 (its authors, NY Fed 2026), so **every slot4/slot7 sleeve grades C as an edge**; they stay
  valid as fill-cost and decay *measurements*. Follow-ups: (1) label lab sleeves "measurement only, grade C" in the
  lab digest, with a pre-stated decay chart; (2) LAB-TME `tlt_month_end` ran 2026-11-01: exploration PASS
  (`research/results/lab_tme_tlt_month_end.md`); still open: the engine change (multi-night lots per sleeve, CLS
  exit), a confirmation prereg testing the auction-cycle alternative, then the slot7 swap at the next quarterly
  lab change; (3) lab cadence: weekly = execution only, monthly = scout and drafts, quarterly = at most one
  pre-registered sleeve change per lab; (4) don't re-propose R2I-2 QQQ on auction costs alone; (5) DatedGPT
  checkpoints are public, so a $0 point-in-time LLM exploration is feasible. slot5's LETF fee table is conservative.
- [ ] **Literature audit** (`research/audit/2026-11_literature_strategy_audit.md`): slot2 STMOM was never tested
  long-only/top-500 and has no OOS replication (learning only, never promote on paper evidence); slot1 B1 with a 1.0
  cap supports drawdown control, not a Sharpe gain (judge it on max DD, worst month, time underwater vs SPY); slot5
  `core_growth` has no live or peer-reviewed evidence (grade C; in G3 track the real-vs-synthetic gap per fund, TMF/TYD
  ≈ 1 pp/yr); stock sleeves: plan on ≈ half the backtest return and ≤ 20 bps/month net for composites.
- [ ] **Needs review (own-research audit 2026-11, no verdict changed):**
  - (a) **R7-1 `core_growth` (slot5) is evidence grade C.** Its PASS used windows seen while designing it.
    Before any live proposal, require its own forward paper record (G3) and a pre-registered forward bar.
    Don't cite the PRE_DEV PASS as validation.
  - (b) **slot1's role label `champion` overstates B1:** it failed holdout look #1 and its Sharpe edge is grade C
    (the drawdown edge is A). Consider renaming the role at the next config touch.
  - (c), (d) ✅ done 2026-11-01 (STMOM v2 rerun; `vol_matched_rf` by default): `research/results/registry_hygiene_2026-11.md`.
  - (e) `validation spa --strategies round1` (CLI default) fails in every mode: the family mixes 1993–2015 and
    DEV windows, so there are no common dates. Low priority; add a `--window` filter when the CLI is next touched.

### Ops, monitoring and workflows

- [ ] **Budget:** check the first measured week in `ops/budget.json` (profile `source: measured`). Slots 8/9 are
  already in `optional.yml`'s intraday matrix.
- [ ] **Budget: planner vs research share:** `plan_surplus` subtracts only `ops/dispatched/` costs from today's
  share, not research minutes already spent. The routine's 23:00 UTC slot (after the 21:30 planner) avoids a same-day
  double share; it could never reach the reserve anyway. Optional fix: subtract research minutes in the planner.
- [ ] **Budget: research rerun job** (`config/budget.yml` `research_rerun`, disabled): needs a runner-side copy of the DEV
  data caches before it can reproduce `research/trials.csv` returns hashes.
- [ ] **Budget option (not done, essential path):** the 13:50 UTC paper trigger re-runs all 5 slot jobs (~5 billed min/day,
  ~110/month) even when 12:50 completed. A one-job gate reading each slot's `last_completed` would cut it to ~1 min, but
  it would gate essential retries, so it stays off unless minutes get tight.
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
- [ ] `config/paper_slots.yml` still lists `b1_gold` under virtual `skipped` as "not implemented", but
  `b1_gold` is registered (`strategies/round4.py::B1Gold`). Decide whether to add it as a virtual
  forward test (needs SPY/GLD/BIL).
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
- [ ] Net issuance / A1 composite IC rises with horizon (t ≈ 2–2.5 at lags 3–6): a quarterly version needs a prereg.
- [ ] Diversifying sleeve: multi-asset trend (GTAA-5), on DEV *and* pre-2016.
- [ ] Stock selection: an 8-K-timed SUE (forward data only); GP coverage ~57%; share-class duplicates can both be held.
- [ ] SCV-1 follow-up (passed exploration, grade B): confirmation only on unseen data, e.g. French international 2×3
      size/value (developed ex-US, 1990–2015) or forward paper; treat as an equity-leg tilt choice, not a new slot.

## 🐛 Known Bugs

- [ ] **Pre-flight review 2026-11-02, open items** (`reports/preflight/2026-11-02_review.md`; critical ones fixed).
      **Claude-main decides:**
      - **H1.** A gap-up collared fill can drive cash negative, and the monitor then sets HALT_SAFE (budget buys
        at the worst-case collar price, or treat small negative cash after collared fills as LOG).
      - **H2.** ✅ fixed 2026-11-01 (14:45 UTC `--phase repair` cron; orders re-read before entries).
      - **M3.** A self-test skipped by the budget guard can't clear its DEGRADE. **M4.** A monitor run before the
        close on a session day opens `missed_run` HALT_SAFE: never dispatch monitor.yml before the close.
        **M5.** GitHub vs fallback push conflict discards the loser's state (orders safe). **M6.** Equity-sanity
        ignores entry timing (false HALT_SAFE possible on a > 3% gap day). Low: account pin fails open without
        `account_number`; a held run isn't retried at 13:50; slot6 near the 200 calls/min rate limit.
      Full text: [full][o11]
- [ ] **Coverage audit 2026-11, open findings** (`reports/quality/coverage_2026-11.md` → Open findings): (1) kill
      switch fail-open ✅ fixed 2026-11-01 (fails closed); (2) `alpaca_broker.get_orders` paging can skip orders
      sharing a boundary timestamp (only above 500 orders per window); (3) the transient-retry loop treats a
      status-less `BrokerError` from the confirming look-up as permanent (safe, less resilient). [full][o11]
- [ ] **Needs review: cross-source data check 2026-11 (Alpaca vs Yahoo)** (`research/results/data_crosscheck_2026-11.md`).
      Live data clean; nothing blocks trading. Research-data defects: (1) Alpaca stock panels ignore most spin-offs,
      some stock-dividend factors are wrong, BHVN/UHAL fake −90% days (97 registry rows affected; SM-1 rows first):
      fix, rebuild panels, re-run A1, R2-1 and SM-1 as `kind="rerun"`; (2) daily closes sometimes late TRF prints
      (B1-family rows, Mar 2020; size before any B1 live proposal); (3) ETF dividend misses (ETF research used
      Yahoo, unaffected). The LOG check `data_crosscheck` catches new cases. Row list: [full][o11]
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

- 2026-11-02: **Daily cloud research engineer prepared**: `research/QUEUE.md` (9 of the evidence map's top 10 already
  run or built; queued: venue-B smoke rerun, MOM-QQQ), `scripts/research_dispatch.py` (+ tests, fake HTTP),
  routine prompt `ops/routines/research_engineer.md`, `research_run` switched on. No workflow dispatched.
- 2026-11-01: **Signal → traded symbol map** (`execution/vehicles.py`, slot `vehicles:`; no paper slot uses it):
  orders/positions/checks/collar/shadow/reports use the fund at its own prices; fallback + rotation handling;
  no map = byte-identical to main (golden). `tests/test_vehicles.py`.
- 2026-11-01: **SCV-1 small-cap value tilt (exploration) ✅ PASS, grade B.** 75% French market + 25% 2×3 SMALL HiBM,
  December rebalance, net 0.25% fee + era costs: +1.22 pp/yr 1926–2015 (t 3.3), 7/9 decades, DD −84.7% vs −83.7%,
  plateau 15/35% pass; post-1993 +0.88 (t 1.45), DEV +0.02 (report only); rebalance tax ≈ 0.25 pp/yr. 7 registry
  rows. Prereg committed first. → `research/results/explore_scv1_smallvalue_tilt.md`. No slot or config changed.
- 2026-11-01: **Docs/gate cleanup** (Jeff-approved). ARCHITECTURE.md 200k → 30k chars, ISSUES.md 198k → 30k; change
  logs, Done items, full decision text and stale/duplicate items moved verbatim to `docs/history/` (100% line
  coverage). Gate: ARCHITECTURE.md only on structural changes; 40k caps (warn 32k) on all four core docs. Tests:
  `tests/test_architecture_doc.py`, `tests/test_check_docs.py`.

[h10]: ./docs/history/done-2026-10.md
[h11]: ./docs/history/done-2026-11.md
[d10]: ./docs/history/done-2026-10.md#decisions-full-text
[d11]: ./docs/history/done-2026-11.md#decisions-full-text
[o11]: ./docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
