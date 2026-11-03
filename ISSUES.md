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

- 2026-11-02 (✅ resolved 11-03): the launchd `dispatch` agent ran the clone's old code ("invalid choice: 'dispatch'") the first day a release added it. `ops/fallback.py` `self_update`: `dispatch`, `status` and any unknown subcommand now update the clone to last-green (`_update_code`, as `run` does) and re-exec BEFORE parsing; fail safe (dry run, busy lock, error: carry on). Tests: tests/test_fallback_dispatch.py.
- 2026-11-03: **Day labs enter via a late `day` limit on PAPER, not CLS** (`paper_close_style: day_limit_late`,
  slots 4/7; default `cls` = live). Execution-venue change only: no sleeve, signal, threshold or sizing rule changed
  (quarterly prereg rule respected); the decision is still capped at 15:44 ET on data at that time. Why: Alpaca paper
  has no closing auction (Monday's CLS buys expired), so a CLS lab measured nothing. Not a CLS + top-up: a CLS order
  can't be canceled after 15:50, so both could fill. fill_realism now reads as the paper gap vs the official close.
- 2026-11-03: Done: **kill-switch flatten and `raise_cash` sells now get a sell-only post-open pass** (never a buy; paper expires their OPG sells). Flatten sells everything still held at its 5% collar (a gap past it gets a limit floored at 2× the collar, never market; past that it is skipped and the next flatten re-plans); raise_cash sells exactly the rest of its planned cure. Kill switch `halt` stops any pass, `flatten` allows only these sells; a flatten pass stands down once the switch is cleared. Tests: tests/test_postopen_sell_only.py.
- 2026-11-03: **The post-open pass now completes EVERY unfilled leg, not only the clipped buys.** Mon 11-02 probe
  (A): 229 of 238 paper OPG limits expired unfilled (89% with the open inside the limit), so slot2 sat ~96% cash
  and each repair's OPG would expire again. The pass is due whenever the morning sent legs; after settlement it
  sends sells (`-sp`) first, waits ≤ 30 s, then buys (`-bp`) from cash incl. filled sells only. Limit = slot
  collar around the current quote mid / last trade, never worse than the original collar vs the prior close;
  beyond it the leg is skipped with its reason (no gap chasing). Simulators unchanged (real-auction model) so
  paper tracking error shows the paper artifact; [exam notes](research/prereg/forward_exam_2026-11_notes.md): no clock restart (exam slots were fully invested
  on day 0). Kill-switch flatten / raise_cash: sells only (entry above).
- 2026-11-02: **Release promote fix**: run 41406964520 (dispatch, f94ab8d) passed every check but promote was SKIPPED. The cause was `success()`, which is false when the push-only `workflows` job is skipped (tonight's minutes cut), so no dispatch or schedule run could ever promote. Promote now gates on `!cancelled() && !failure()` plus the explicit per-job results; regression test in tests/test_release.py. Also: AI analyst routine created (trig_01Kdb7s6T9MKEpzzLDhHFV9u, 03:30 UTC Tue–Sat, PR-only); weekly maintenance step 5b merges score-only PRs.
- 2026-11-02: slot2 stays stmom_top500_long for now; SB-3 tracked as virtual from day 1; switch slot2 → flagship SB-3 at the 2026-12-01 rebalance if its forward record and execution look sound (virtual tracks an ETF book closely; slot5 already measures 3× ETF fills; a cutover-night slot change was judged not worth the risk). Flagship rule: [superbot_2026-11](research/results/superbot_2026-11.md#flagship-rule-decided-2026-11-02).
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
- 2026-10-31: **Foundational decisions** (scope US stocks/ETFs, research tracks and rounds 1-2, hosting, B1 as DEV candidate, OPG execution design, hands-off, medium risk, Python, Alpaca, Claude picks strategies, one engine, paper first): one-line index in [done-2026-10][d10i], full text [full][d10]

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
- **Local fallback runner** ✅ installed; traded Mon 11-02 (09:12 ET) when no GitHub cron fired. **Dispatch-first
  agent pending install** (main session, once this is on `main` AND promoted to `last-green`, before Tue 12:20 UTC):
  `cd ~/alpha-bot && ./scripts/install_fallback.sh` (re-run: loads `com.alphabot.fallback.dispatch` too), then
  `PYTHONPATH=src .venv/bin/python -m alpha_bot.ops.fallback dispatch --dry-run --as-of 2026-11-03T08:06` and check
  `~/alpha-bot/logs/fallback.log` Tue ~08:06 ET for `dispatched (HTTP 2xx)`. Watch for a week whether schedules
  arrive on time (`gh api 'repos/jeffalopez/alpha-bot/actions/runs?event=schedule'`); if not, a GitHub Support ticket.
- **Day-trade labs (slot4, slot7)** start 2026-11-02. Review the fill-realism log after ~20 sessions: if paper fills
  differ from the auction prints by more than the 1 bp the research assumed, record it in
  research/topics/intraday-literature.md (Intraday round 2 → paper fills).

### Research inbox (the research engineer adds one line per result; the main session removes it on merge/drop)

- 2026-11-02: first engineer run (PR #1, rerun-r3-1-spy-carver) was blocked by a queue test that rejected an empty queue;
  test fixed on main, the routine resumes the branch on its next run.
- To stop the daily research routine, add a line here that starts with `- PAUSED:` and a reason
  (`- PAUSED: ai-analyst` stops only the AI-analyst routine; it keeps one `- ai-analyst:` line here).

## 📋 Backlog

### Forward exam and go-live

- [ ] **2026-12-01: slot2 → flagship SB-3** (`superbot_growth`, gold_share 0.2, scv AVUV, BIL; collar 5% as slot5) if
  `sb3_superbot`'s virtual record and slot5's 3× fills look sound. Re-point slot2-as-stock-slot tests to slot3/6:
  test_rehearsal_monday/_week/_scenarios, test_fallback, test_slots, test_local_dryrun, prewarm slot2
  (paper-trade.yml, test_budget, test_research_budget_safety); then a local dry run of slot2.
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
- [ ] Diversifying sleeve: multi-asset trend (GTAA-5), on DEV *and* pre-2016.
- [ ] Stock selection: an 8-K-timed SUE (forward data only); GP coverage ~57%; share-class duplicates can both be held.
- [ ] SCV-1 follow-up (grade B): international check done 2026-11-01 (SCV-INTL ❌ narrow FAIL, pooled t 1.96;
      [scv_intl](research/results/scv_intl.md)); only forward paper data remain unseen. Equity-leg tilt choice, not a slot.

## 🐛 Known Bugs

- [x] **Post-open buys pay the ask of wide IEX quotes** (close review 2026-11-02; 41 fills > 25 bps vs the IEX mid,
      [table](docs/history/done-2026-11.md#2026-11-02-close-review-post-open-fill-explanations-forward-exam-a5-rule)).
      Fixed 2026-11-02 (spread guard, `live.spread_guard`): a fresh IEX quote wider than 50 bps (half-spread = the A5
      25 bps bar; 37 of the 41 were wider, mean +235 bps) caps a normal pass's buy at last trade × 1.0025 (sell ×
      0.9975), still inside the collar; no fresh trade → old limit. Flatten/raise_cash unguarded. Unfilled → repair.
      Telemetry `price_ref`. Pre-open legs don't use quotes. Watch: post-open unfilled rate by `price_ref`.
- [ ] **EW top-500 comparator vs the 0.002 band** (2026-11-02, ni-quarterly): at 1/500 weights `run_dev`'s default
      band skips entries/exits just below it; `ew_universe_v2` on the top 500 reads CAGR 8.3% (0.0005 band: 10.4%;
      v2 universe +0.1 pp the other way). Fix: pass a smaller band for whole-universe EW comparators.
- [ ] **Runner DEEPHIST `sharpe_tbill` uses 1954+ only** (2026-11-02): `runner._deep` cash = DTB3 (from 1954-02), NaN
      months dropped. Fix: French RF before 1954. Hit r31-oos (FAIL anyway) and Halloween (report only).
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

- 2026-11-02 (close review): **Dashboard "Today" counts the post-open pass**, paper-expiry wording, "—" before day 1,
  budget names jobs really skipped → [first_day_2026-11-02_close](research/reviews/first_day_2026-11-02_close.md).
- 2026-11-02: **NI-Q `ni-quarterly` run on the Mac** (queue seed entry, was blocked on the local DEV fundamentals
  panel): ❌ FAIL, beats EW top-500 but not SPY (Sharpe 0.60 vs 0.68, SPA p 0.75), corr with A1 0.89, nothing for
  slot3/slot6 → [ni-quarterly](research/results/ni-quarterly.md). No config change.
- 2026-11-03: **Engine handles corporate actions on held symbols** (`execution/corpactions.py`, tests/test_corporate_actions.py):
  split ex-date → symbol frozen for the day; paper books split shares owed; dead names frozen, never abort the slot;
  asset rejections skip only that symbol; monitor/reconciliation accept feed-explained moves. Fail safe. Detail:
  [done-2026-11](docs/history/done-2026-11.md#2026-11-03-corporate-actions-on-held-symbols). Independent review fixes: ex-date
  symbol keeps the broker's mark; >3 known freezes count toward the frozen-weight abort again; split lookup 60 s cap.
- 2026-11-02: **Paper vs live: every difference measured** (audit + `monitor/paper_adjust.py`). Graded list in
  [broker-alpaca-live](research/topics/broker-alpaca-live.md#paper-vs-live-every-difference-and-how-measurement-adjusts-2026-11-02):
  no dividends (A; raw paper ≈ −115 bps/yr SPY … −300 core), no SEC/TAF fees (B; +0.3-5, labs ≈ +45), no splits or
  mergers (C, forum staff), no real OPG/CLS auction (A: CLS market buys 11-02 QQQ 0/43, TLT 0/365, IWM 78/106), NBBO
  fills (B); borrow/margin/PDT/extended hours/IEX: no effect on us. Every slot (control and labs too) now gets
  `reports/paper_adjust/<slot>.json`: raw, `ca_adjusted` (+ dividends + split shares owed), `adjusted` (− live fees);
  combined/bands/dashboard compare adjusted vs adjusted (control) and vs SPY total return, raw kept; dashboard line
  "includes $X of dividends the paper broker didn't pay"; telemetry `paper_artifact=paper_auction_expiry`; monitor
  snapshots close positions. Forward exam: prereg §4 already prescribes dividend-adjusted paper (kept primary, as
  written); fees reported secondary only, a paper split = §8.3 fault (AMBIGUITIES; prereg unchanged, notes file
  updated). monitor.yml: combined step env `ALPHA_BOT_PAPER_ADJUST=1` (older releases ignore it), pushes `reports/paper_adjust`.
  Tests: tests/test_paper_adjust.py (22, offline). No order, strategy or engine-state change.
- 2026-11-03: **Day labs: paper late day-limit entries** (`paper_close_style: day_limit_late`, slots 4 and 7).
  Mon 11-02 the labs' first CLS buys (sent 15:24 ET) expired on paper: QQQ 0/43, TLT 0/365, IWM 78/106 (Alpaca
  staff: paper fills CLS like a market order at the close, partials random, rest expires). On paper the same
  decision (cap 15:44) and sizing now go out as ONE marketable `day` limit per sleeve (last IEX trade × 1.005) in
  15:50–15:57 ET, same client id as the CLS leg (no second order possible); fill_realism measures it vs the official
  close (`venue` day_limit_late). New 19:52/20:52 UTC crons + gate; Mac fallback phase `close` (15:53) and dispatch
  15:46–15:49 (re-run `install_fallback.sh`). A lot bought today is held, never sold the same afternoon. Live
  default stays CLS. Tests: tests/test_daylab_close_style.py (33; incl. slot7's real Monday state: 78 IWM sold).

[h10]: ./docs/history/done-2026-10.md
[h11]: ./docs/history/done-2026-11.md
[d10]: ./docs/history/done-2026-10.md#decisions-full-text
[d11]: ./docs/history/done-2026-11.md#decisions-full-text
[o11]: ./docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
[d10i]: ./docs/history/done-2026-10.md#decision-index-removed-from-issuesmd-2026-11-03
