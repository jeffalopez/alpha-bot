# Issues & Goals

> The pre-push hook requires this file to be updated on **every** push. Move items between
> sections as they change state, and log completed work under *Done*.

## 🎯 Goals

1. **North star:** beat buy-and-hold SPY on a risk-adjusted (Sharpe), after-cost basis
   over a full paper-trading period.
2. Build a trustworthy backtester first. Bad backtests are how most bots "win" on paper
   and then lose money.
3. Never risk real money before a strategy passes backtest *and* paper trading.

## 📌 Decisions made

- 2026-11-01 (night): Jeff: merge everything before Monday. Merged: security review (least-privilege tokens, SHA-pinned actions, input injection fixed, research-run split), cross-source data check, execution-vehicle study, congressional study.
- 2026-11-01 (evening): **slot9 set to `max_margin_multiplier=1`** after the buying-power clip merged (GitHub dry run: 1 clipped SPY order, status ok). All 7 trading slots had their DEGRADE flags cleared by a passing same-day selftest (1,270 passed on Actions). No kill-switch repo variable is set. Deferred until after Monday's first execute run: the security review, docs/gate cleanup, cross-source monitor check, execution-vehicle study and congressional study merges, so no new workflow changes land before the first trades.
- 2026-11-01: **Pre-Monday fixes merged.** (1) Pre-flight review: paper-trade/monitor/daylab saves never silently drop state; a same-day monitor re-run with passing tests clears the self-test DEGRADE; buying-power clip for `max_margin_multiplier=1`; partial-fill vs collar-miss labels; robust duplicate-id lookup. (2) Coverage fixes: rebalance oversell on full exits, plans aborted as leverage, day-lab double sell, fallback planning for slot7. (3) The kill switch now FAILS CLOSED: any unrecognized value halts.
- 2026-11-01: **CI self-test fixed** (it had set DEGRADE on every trading slot). Band provenance now matches registry rows by returns_hash. The dashboard test fixtures match the validated budget cache and the shared push script. The fallback git-race drills are macOS-only, where the fallback runs.
- 2026-11-01: **No paid data, ever** (Jeff). Ideas that need paid feeds (X/Twitter API, paid news, I/B/E/S) are parked, not proposed. Free official sources only.
- 2026-11-01: **Borrowing cap test** (Jeff approved). slot7 was set to `max_margin_multiplier=1` (buying power = cash). slot9 follows once the buying-power clip fix is merged and dry-run verified (collared buys reserve at the limit price and would be rejected at 1×).
- 2026-11-01: **The evidence ranking of live candidates changed** (R8-BEAR crash test + outcomes study). `core_portfolio` (slot8) is the strongest real-money candidate: crash protection grade A in all 99 bears. B1 (slot1) is downgraded to crash-protection C, though it keeps the 'champion' slot for continuity. Growth (slot5) has no crash protection. The forward exam rules are unchanged (pre-registered).
- 2026-11-01: **NI-SM net-issuance small/mid sleeve, 1970–2015 academic data: exploration PASS, weak after 1993; nothing deployed** (Claude). Prereg `research/prereg/explore_netiss_smallmid.md`, results `research/results/explore_netiss_smallmid.md`, 19 `exploration` rows (N = 316). Ken French ME2+ME3 net repurchasers (VW, micro excluded) net of 75/50/37 bps per side: +3.1%/yr vs market (t 2.6) 1970–2015, Sharpe 0.53 vs 0.39; 1994–2015 +2.3% (t 1.3), Sharpe 0.60 vs 0.48; 2009–15 +0.7%. About half is the small/mid size tilt; the edge after 1993 sits in 2000–04. Break-even ≈ 270 bps/side, so costs aren't the problem; significance is. Decision: the lead stays open only as a future confirmation prereg (point-in-time own build, forward-only paper, bar vs SPY). No DEV or holdout data used.
- 2026-11-01: **C1 factor-ETF sleeve (exploration): "promising" on risk bars, not candidate-grade; no slot, no holdout look.** Prereg `research/prereg/c1_factor_etf.md` (committed before any run); results `research/results/c1_factor_etf.md`. Equal-risk QUAL+USMV+MTUM × B1 vol overlay, DEV xT-bill Sharpe 0.696 vs SPY 0.614, max DD −19.7% vs −33.7%, CAGR 9.7% vs 11.6%; 2013-10→2015 window 0.94 vs 0.73. But vs B1 it is +0.02 Sharpe, same DD, correlation 0.97, so it adds nothing to slot1; PSR 0.22, DSR 0.03, SPA p 1.00 all fail. No single factor ETF beat SPY on DEV. 22 exploration rows + 1 rerun (N = 319). Literature grade C for the factor edge (Smart Beta Mirage [B]).
- 2026-11-01: **R8-BEAR out-of-sample bear-market test of the grade-A crash claim** (prereg `research/prereg/round8_bear_markets_oos.md`, results `research/results/round8_bear_markets_oos.md`, registry rows 453–484). Pass = book DD ≤ 0.70 × market DD in ≥ 75% of bears (US 1929–2015 and 9 countries 2000–2015, with and without 2000–02/2008). **Core: A, it stands** (99/99 bears; median ratio 0.22, p90 0.46). **B1: C** (US median ratio 0.85; it loses less than the market but not by 30%, and was worse in only 2 of 113). **Growth: C** as a crash shield (US median 0.94; worse than the market in 6 of the 7 pre-1993 bears). No slot change: B1 and growth were never deployed as crash shields. Forward-exam "behaves as designed" tolerances (p90 of DD ratio): B1 0.91×, core 0.46×, growth 1.00× the market's drawdown in a ≥ 20% decline. RESEARCH.md grade table still to update after its restructure.
- 2026-11-01: **D8 diversifier-first trend sleeve (exploration): no edge, grade C, no action.** The brief's rule (corr with SPY in SPY's worst-decile months ≤ 0, 1993–2015) kept only SHY and UUP. Long Treasuries, TIPS and gold were dropped (corr +0.18 to +0.88). D8-A (R3-2 sleeve swapped out) FAILED: PRE_DEV xT-bill Sharpe 0.615 vs the core's 0.652. D8-B (added at 40/20/20/20) passed every bar (+0.010 Sharpe, CI [−0.03, +0.05]), but the crash gain is mostly lower risk (vol 5.8% vs 7.9%), and the core held with more T-bills at equal vol nearly matches it. The only real signal is UUP in 2022. 14 trials + 8 reruns logged (N = 311). DBMF/KMLM untested, not to be added live. Details: `research/results/explore_d8_diversifier_trend.md`. No slot/config change.
- 2026-11-01: **Real-money scaling playbook** (`research/results/2026-11_scaling_playbook.md`; tables in
  `reports/live_readiness/scaling_playbook.md`; `scripts/scaling_playbook.py`, `scripts/liquidity_probe.py`
  read-only, no orders; DEV only, not a trial). B1 / R4-1 / R7-1 at $2k → $1M with liquidity-aware costs:
  (1) fees negligible everywhere (≤ 1.2 bps/yr B1); (2) with fractional legs B1 and R4-1 track the same at $10k as
  at $1M, whole-shares-only first passes G5 at **$25k** (not $10k: TE 34–35 under the collar); (3) capacity
  ceilings ≈ $10M B1, ≈ $2.9M R4-1 (DBC), **≈ $25k R7-1** (EFO ≈ $195k/day, spread 19/99 bps, empty opening
  auction; TYD ≈ $490k/day); (4) **Alpaca has no cash accounts** (support page, fresh search) → the no-borrow lock
  is `max_margin_multiplier="1"` + `no_shorting=true`, and the engine must clip pre-open buys to buying power at
  the limit price (as is, B1 at $1M would sit 56% in cash); (5) capital ladder $5k → $25k → $100k → $250k → $1M
  with pre-written promotion (P1–P8, never P&L, Jeff approves each raise) and automatic demotion (D1–D5, Claude
  may lower an `active_cap`, never raise). GO_LIVE Part A (points 1, 4), D and G updated; **Part B untouched**.
  First-test recommendation stays **$5,000** (fractional), the whole-share fallback becomes $25,000 or wait.
- 2026-11-01: **New rule (CLAUDE.md §6): an independent audit comes before any one-time look** (holdout or forward-exam verdict). Lesson from the 2026-10-31 looks, which ran before the audits. Rechecked: neither verdict would have changed (erratum + 2026-11 own-research audit).
- 2026-11-01: **Forward exam ("paper exam") replaces the unpassable holdout gate** (Claude, hands-off; registered
  before the first fills on 2026-11-02). Both holdout looks failed (B1 #1, R4-1 #2), and no more looks are allowed
  for the family, so GO_LIVE G1 as written could never pass. G1 is now "holdout pass OR forward exam pass"
  (`research/prereg/forward_exam_2026-11.md`, numbers from `forward_exam_2026-11_calibration.{py,json}`, PRE_DEV +
  DEV only). G2–G9 are unchanged. Candidates: slot1 B1, slot8 R4-1 core, slot5 R7-1 growth, with slot9 as the
  control. The verdict is single-shot at session 126 (**earliest pass 2027-05-06**, after an independent audit).
  It covers (A) G3 fidelity plus signal fidelity and research-re-run TE, (B) vol/turnover/exposure bands by SPY
  regime and the crash cushion if SPY falls ≥ 10%, and (C) a one-sided no-shortfall test vs the strategy's own
  re-run. Beating SPY is reported only. Fail means demote to virtual, with no re-tuning; a new variant needs a
  new prereg and its own clock. The 12- and 24-month reviews can demote (beta/corr bands etc.).
  `scripts/forward_exam.py` must be built and tested before session 126.
  ⚠️ **Passing makes a strategy eligible only: any real money still needs Jeff's dated approval under G9.**
- 2026-11-01: **Jeff approved a docs/gate cleanup.** (1) ARCHITECTURE.md describes the current structure only.
  Change logs are removed because git history is the changelog. (2) The doc gate requires an ARCHITECTURE.md
  update only on STRUCTURAL changes (new/removed/renamed modules or files under src/, new dependencies in
  pyproject, workflow or config-schema changes), not on every code edit. (3) ISSUES.md keeps only current
  material (goals, decisions, needs-Jeff, in progress, backlog, known bugs). Done items roll into
  `docs/history/done-YYYY-MM.md` monthly. (4) Size caps for ARCHITECTURE.md and ISSUES.md, enforced by the gate
  like CLAUDE.md and RESEARCH.md.
- 2026-11-01: **Jeff approved a hard size cap on RESEARCH.md, like CLAUDE.md's** (enforced by the pre-push
  doc gate). Plan, after the 4 research audits merge: RESEARCH.md becomes a short graded summary
  (≤ 40,000 chars, prune at 32k). Details go to one file per topic under `research/topics/`, and superseded
  material goes to `research/archive/` (git keeps history). The weekly scout keeps it pruned, updating in
  place rather than appending. **Done 2026-11-01** (see Done; layout in `research/README.md`).
- 2026-11-01: **Research quality upgrade** (Jeff: "it's so important that it's strong research"). The cloud
  routines now run on Opus 5.5. The research scout is **weekly** (Sun 15:00 UTC), with a rotating focus
  (day-trade labs, stock selection, risk/allocation, data/broker) and primary-source reading with A/B/C
  grades mandatory. Weekly maintenance now also writes a **per-account review**
  (`research/reviews/weekly_*.md`). **Lab rule changes: at most one sleeve change per lab per QUARTER, after ≥63 sessions, only via a
  committed pre-registration** (tightened after the 2026-11 intraday audit: a week of lab P&L is noise; fill
  quality is learnable in 2–3 months; a 5 bp/night edge needs years). Weekly review covers execution quality only. Four independent audits of all existing
  research are under way (own backtests, strategy literature, intraday/alt-data, data/broker facts).
- 2026-11-01: **Own-research audit (Claude, owner: "if it's not good, redo it").** Report:
  `research/audit/2026-11_own_research_audit.md`; RESEARCH.md → "Research quality standard" + "Audit erratum and
  evidence grades". Decisions: (1) every claim gets an A/B/C grade; "beats SPY" needs A. (2) Comparisons that lever
  a book to SPY's vol finance it at T-bills (`excess_matrix(mode="vol_matched_rf")`); the rf = 0 `vol_matched`
  mode stays only for reproducing old numbers. (3) For an ETF-book DSR use the family N (70 distinct ETF
  timing/allocation configs). The global N (now 297 after dedup) is the conservative upper bound. (4) **No slot
  changes:** no verdict flipped. Grades: B1 drawdown A / Sharpe C; R4-1 drawdown A / Sharpe B−; R7-1 C (PASS on
  seen data, noise-sized margin); SM-1, A1, STMOM C. Paper slots run them as forward tests, which is what they
  are.
- 2026-11-01: **Third Alpaca login added.** Keys are verified and in `.env`. slot7 = PA320QDK4 ($100k):
  second day-trade lab. slot8 = PA3SWK4K4 ($1M): core_portfolio (the G3 shadow test for R4-1).
  slot9 = PA3KSYXFK ($1M): SPY buy-and-hold control. GitHub Actions minutes get a budget guard with
  a hard reserve plus a "use it" surplus tier, and there's a local Mac fallback runner. Jeff keeps the
  Mac awake and plugged in on weekday mornings.
- 2026-11-01: **Local fallback runner on Jeff's Mac** (`ops/fallback.py`, launchd; ARCHITECTURE.md → Local
  fallback data flow). Why: the paper bot's only runner is GitHub Actions, and the free 2,000-minute cap, an
  outage or a cron that never fires would silently skip a trading day. Decisions: (1) **act only on missing
  evidence**: a job runs locally only if `paper-reports` shows no execute trace of GitHub's run for today's
  session after a grace deadline; any trace (even a noop/halt/error) counts as "ran", so the fallback never
  becomes a second retry loop. (2) **Deadlines (ET)**: morning 09:12 (paper slots act until 09:24, before the
  09:28 OPG cutoff; lab exits until 12:00), afternoon 15:40 (lab CLS entries until 15:48; none on early-close
  days), evening **18:00, not 17:30**: GitHub's 21:30 UTC monitor cron is itself 17:30 EDT in summer, so 17:30
  would race it every summer day. (3) **One launchd time all year**: ET and PT change DST on the same dates, so
  Pacific 06:12 / 12:40 / 15:00 (+ a retry each) are the same ET times in PDT and PST; the script decides from
  the ET clock and the Alpaca calendar. (4) **Same code, same command, same keys rule**: a clone of `main`, the
  workflow's exact argv, a child env with only that slot's two key variables and `HOME` pointed at an empty dir
  (the engines' own `~/alpha-bot/.env` loading then finds nothing). (5) **GitHub's record wins** on a git
  conflict (local commit saved as a patch, dropped); duplicate orders are impossible because client ids carry no
  runner component and existing ids are skipped (tested with FakeBroker). (6) Not before a slot's `since`; slots
  without keys in `.env` are skipped. **The Mac must be awake ~06:00–06:30 PT on weekdays** for the trading
  run (12:40 and 15:00 PT for the lab and monitor); asleep = that day is simply missed, as before. No
  `pmset`/`caffeinate`: launchd runs a missed start once on wake and the script refuses if it's too late.
  Limitation: the GitHub repo *variable* `ALPHA_BOT_KILL_SWITCH` isn't readable from the Mac (gh is logged in
  to another account); use the `state/<slot>/KILL_SWITCH` file on `paper-reports` (stops both runners), or
  `ALPHA_BOT_KILL_SWITCH` in `~/alpha-bot/.env` (stops the fallback), or `touch ~/alpha-bot-fallback/DISABLE`.
- 2026-11-01: **Slots 7–9 (third Alpaca login; keys `ALPACA_PAPER{7,8,9}_*` in `.env`)** (Claude, at Jeff's request
  to put the third login's accounts to work). All start 2026-11-02 with the others; account numbers are pinned in
  `config/paper_slots.yml` and checked against the broker before every run.
  - **slot7 PA320QDK4 ($100k) = second day-trade lab (role `daylab`, LAB track: learning data, no trial count,
    never a promotion path).** Same engine and workflow job as slot4 (`execution/daylab.py --slot slot7`; sleeve
    types are now pluggable), different sleeves, each chosen to answer something slot4 can't:
    - `r_spy` **L3 `overnight_after_down_day`** on SPY, 30%: buy CLS when the price at the decision time D is
      ≥ 1.5% below the previous session's official close, sell OPG. Rationale (research/topics/intraday-literature.md → Intraday round 2):
      R2I-2 showed that conditioning the overnight hold on selling doubles its edge (+7.0 / +9.5 bp gross vs +3.5 /
      +4.2 unconditional; Boyarchenko-Larsen-Whelan; Bogousslavsky-Muravyev: closing pressure reverses by the
      open). L3 asks the same question at the daily horizon with a rule slot4 doesn't run, and it fires rarely
      (a large down day), so it is close to free in costs. Never backtested.
    - `o_iwm` / `o_tlt` **L2 `overnight_hold`** on IWM and TLT, 30% each: the every-night baseline on small caps and
      long Treasuries next to slot4's QQQ. R2I-1 measured the night effect only on SPY/QQQ; the tug-of-war
      evidence (Lou-Polk-Skouras) is about equities. Comparing the live overnight drift across asset classes (TLT
      is close to a placebo) tells us whether the effect is an equity risk premium, and gives auction-fill
      samples on two more listings (IWM NYSE Arca, TLT Nasdaq).
    - **Not possible under the cron constraints** (decide intraday, act only via CLS before 15:50 or OPG before
      09:28; GitHub starts jobs 5–20 min late): an **opening-gap fade** needs an entry after the open is seen;
      **intraday momentum** (Gao "last half hour follows the first", round-1 I1/I2) and noise-area breakouts need
      intraday entries/exits; R2I-4 turn-of-month needs a multi-night hold with a CLS exit (the lab never
      carries a lot into a second night). None of these can be a sleeve type.
  - **slot8 PA3SWK4K4 ($1M) = R4-1 `core_portfolio`** (role `challenger_core`; params as the virtual entry,
    lookback 1260, 2% collar). Purpose: the GO_LIVE G3 paper shadow test for R4-1 (≥ 63 sessions of its own real
    fills vs the simulator). The virtual `core_portfolio` entry stays (simulated vs real fills side by side). R4-1
    failed holdout look #2, so slot8 is evidence for a future pre-registration, not a live candidacy.
  - **slot9 PA3KSYXFK ($1M) = buy-and-hold SPY control** (role `control`; the built-in bar strategy
    `buy_and_hold`, run through the same engine, 2% collar and safeguards). It measures pure paper-execution noise.
    The combined digest now shows every paper slot's return **minus slot9's over the same days** ("vs control"),
    and slot9's own return vs SPY's price return (= execution noise) and vs SPY's official total return (adds the
    dividends paper accounts never receive; the engine now records `spy_total_return`).
- 2026-11-01: **Actions minute budget: rule (pre-stated before any guard decision ran; Claude, owner's goal).** The repo is
  private on GitHub Free (2,000 Linux min/month, no payment method → at the cap GitHub blocks every run until the 1st,
  which would stop paper trading). Owner: "use the full allowance, safely"; then "running out must be impossible, and
  every month should end near the cap with unused minutes going to useful work." Rule (`src/alpha_bot/ops/budget.py`):
  - **Used** = this UTC month's billed minutes from the Actions runs/jobs API: per job ceil(duration / 60 s), every
    workflow and attempt; skipped / never-started jobs 0; a job counts in the month it completed.
  - **Essential, never skipped by the guard:** paper-trade `paper` (execute runs), daylab `lab`, monitor `slot` and the
    lab monitor (which now also writes the combined health). **Guarded:** monitor self-test (pytest job + the slots'
    dry-run step), paper-trade `prewarm` and `virtual`, the optional jobs.
  - **Projection** = used + rest of today + remaining weekdays × measured daily cost (scheduled jobs/weekday × average
    billed minutes per class, away from month edges; priors until 3 weekdays are measured) + month-edge extras.
    "Scheduled" projection = that minus minutes already spent on optional jobs.
  - **Reserve (hard floor)** = max(remaining weekdays × measured essential daily cost × 1.3 + 30, essential cost +
    3.3σ of its day-to-day variation + one 30-minute hung job). Non-essential work only spends what is above
    used + reserve (a guarded job runs only if 2,000 − used − reserve ≥ its average cost).
  - **Tiers:** RED if used ≥ 1,940 or used + reserve ≥ 2,000 → only essential jobs. AMBER if the scheduled
    projection > 1,850 or the full projection > 1,950 → self-test Mondays only, prewarm only on the night before a
    month's first two weekdays (the monthly rebalance; covers a holiday on the 1st), virtual every 2nd weekday (the
    ledger catches up; tested). SURPLUS if the scheduled projection < 1,800, the full projection < 1,950 and the
    profile is measured → optional jobs from `config/budget.yml` in priority order, spending at most
    min(1,950 − projection, 2,000 − (3.3σ of the remaining cost + 30) − projection, 2,000 − used − reserve − future
    scheduled non-essential minutes), spread over the remaining weekdays and charged at 1.6× their estimate (their
    timeouts). Else GREEN. Repo variable `BUDGET_OVERRIDE` (surplus|green|amber|red) forces a tier (the reserve still
    binds optional jobs).
  - **Odds** are reported daily as a seeded 20,000-run simulation of the rest of the month under these same rules
    (measured day-to-day CV, floor 10%, prior 25%; 2%/day chance of a 30-minute hung job; optional jobs 0.6–1.6× their
    estimate). Target P(month-end ≥ 2,000) < 0.1%.
  - Why the 1,850 AMBER test uses the *scheduled* projection: the owner's surplus target (≈1,950) would otherwise
    trip AMBER by itself. Why the variance terms beyond the owner's 1.3× reserve: in the simulation a fixed 50-minute
    gap below 1,950 gave P(cap) 1–10%; with them every reachable month tried is < 0.01% (see Done).
  - Skips are logged, never notified: `::notice::`, the job summary, `ops/budget.json` → `health.json` → the digest.
- 2026-11-01: **Slot audit rule (pre-stated before any correlation was computed).** Owner's directive: "make
  sure each slot is earning its keep." Rule: each real paper account must answer a question that a virtual
  (simulated) forward test can't, or that no other slot answers. A slot whose strategy's daily returns
  correlate > 0.90 with another slot's strategy on **both** DEV (2016-01-04 → 2022-12-30) and PRE_DEV
  (common window 2007-02-28 → 2015-12-31, the earliest date every slot strategy exists, since the ETF trend
  sleeve starts in 2007) is redundant. Within a redundant pair, the one with the higher mean correlation to
  the other slots (Pearson, daily, 5 bps rows, averaged over the other slots and both periods) moves to the
  virtual list and its account gets a new job; ties (|Δ| < 0.005) keep the older slot / the champion.
  Applied iteratively: drop one, recompute on the remaining slots, repeat until no pair is redundant. Data:
  saved `returns_hash` series of the frozen-spec rows in `research/trials.csv` (no new backtests, nothing
  after 2022). Scope: slots 1, 2, 3, 6 (slots 4–5 are being built separately).
  **Amendment (2026-11-01, written before any slot5 correlation was computed; the slot1/2/3/6 matrix had
  already been seen):** scope adds slot5 (`core_growth`, levered core). slot4 (day-trade lab, intraday) is
  out of scope: it isn't a daily-return strategy of the same kind and its question (auction fill realism)
  is answered by no other slot. **How blends and variants are judged:** a blend (slot6 = B1 + R3-1 + R3-2
  sleeve) or a levered variant (slot5) gets the same correlation test, then the rule's first sentence
  decides: a flagged slot keeps its account only if it answers a real-account question that no other
  remaining real slot answers. Questions that count: (a) **go-live shadow test**: the strategy is on the
  go-live path (champion, or passed its pre-registered bar) and GO_LIVE G3 needs ≥ 63 sessions of its own
  real paper fills vs the simulator, which a virtual run (the simulator itself) can't provide; (b)
  **instrument fills**: it trades instruments no remaining real slot trades. Strategy performance alone
  never counts (the virtual runner measures it). Disclosure: exemption (a) for slot1 was spelled out after
  seeing the slot1/2/3/6 matrix (the original text only said "ties keep the champion").
  **Amendment 2 (before its numbers were computed):** the audit with slot5 frees slot2's account as well.
  The candidate job for it is R2-1 `stmom_top500_long` (failed its bar; live inputs exist, the virtual
  runner can't run it). It gets slot2 only if its DEV daily returns (identical-spec rerun, `kind="rerun"`;
  no PRE_DEV, since stock strategies have none) correlate ≤ 0.90 with every other real slot's strategy,
  including the new slot3 `quality_core` and slot6 SM-1. Otherwise slot2 stays parked (cash, no strategy)
  until a candidate passes.
- 2026-11-01: **Slot audit result → three accounts get new jobs** (Claude; `scripts/slot_audit.py`, saved
  frozen-spec returns, no new trials). Daily-return correlations, DEV 2016–22 / PRE_DEV 2007-02→2015:

  | | slot1 B1 | slot2 R3-2 blend | slot3 R3-1 Carver | slot5 core_growth | slot6 core |
  |---|---|---|---|---|---|
  | slot1 B1 | 1 | 0.935 / 0.928 | 0.938 / 0.904 | 0.922 / 0.907 | 0.934 / 0.907 |
  | slot2 blend | | 1 | 0.918 / 0.900 | 0.975 / 0.970 | **0.993 / 0.986** |
  | slot3 Carver | | | 1 | 0.938 / 0.918 | 0.950 / 0.946 |
  | slot5 growth | | | | 1 | 0.985 / 0.975 |

  Every pair is > 0.90 on both periods: these are five versions of one bet (SPY-led volatility-targeted
  ETF portfolios). The literal rule alone would leave only slot2. With the pre-stated amendment: slot6
  `core_portfolio` moves first (0.99 with slot2, already a virtual entry); slot2 `b1_trend_blend` moves
  next (slot5 is exempt as a go-live candidate and trades a superset of slot2's ETFs, so slot2's fills
  answer nothing new); then slot3 `spy_carver` (SPY/BIL only, the same instruments as slot1). slot1
  (champion, G3) and slot5 (R7-1 passed, G3; only real leveraged-ETF fills) are both exempt and stay.
  **New jobs** (each is a forward/learning test of a strategy that FAILED its bar, so no live-money
  candidacy without a new pre-registration; the virtual runner can't run any of them, since it has no
  stock universe):
  - **slot6 → SM-1 `smallmid_composite`**: DEV correlation 0.68–0.78 with the ETF slots. It gives real
    small-cap fills vs the modeled cost max(15 bps, 0.10 × 21-day median range), the part of its backtest
    we trust least. Live: monthly rank-501–2000 universe, EDGAR inputs incl. live 13D, `cost_log`.
  - **slot3 → A1 `quality_core`** (max correlation 0.89 with SM-1, 0.84 with B1): real large-cap
    single-stock fills vs the flat 5 bps model.
  - **slot2 → R2-1 `stmom_top500_long`** (amendment 2: max correlation **0.888** with `quality_core`,
    0.86 with B1, 0.83 with SM-1, so it passes ≤ 0.90). Rerun reproduced Sharpe 0.520.
  - Margins: slot2/slot3 (0.888) and slot3/slot6 (0.890) pass by about 0.01. These are DEV-only
    figures (stock strategies have no PRE_DEV). If 6 months of forward returns show > 0.90, apply the
    same rule again.
  - **Execution choices:** whole shares in the opening auction (`opg_whole`: positions are $10–20k,
    rounding is < 0.5% of a position, and it keeps SM-1's ~100-name rebalances well under the 300-order
    cap). The 2% collar comes from a per-leg rule fixed before the run (`scripts/smallmid_collar_study.py`:
    tightest collar in {2,3,5,7,10}% missing ≤ 5% of SM-1's DEV entry/exit legs; 2% → 4.65%, worst
    day 47% (COVID-type gaps), retried by repair). Risk limits fit: 1–5% names under the 10% stock cap,
    gross ≤ 1, frozen-weight abort at 20%.
  - **Running cost in Actions:** monthly trading, reconcile-only on other days (~1–2 min). A nightly
    `prewarm` dry run builds month-end inputs before the rebalance morning. Cache restore/save are split,
    so a cold build (est. 30–60 min for SM-1 on a runner) completes over 2–3 runs. The engine aborts
    and retries if the OPG window closes before submission.
  - **Local read-only dry runs with each slot's own keys (fill 2026-11-02, bootstrap):** slot6 PA3ZM6X06:
    1,500-name band, 1,499 mapped to CIKs, 100 collared whole-share OPG limits (~$9.9k each, turnover 0.99
    vs limit 1.05), modeled cost median 30.6 bps (max 80), 2 universe names frozen (±40% moves); cold
    inputs 1,703 s on this Mac, warm rerun 129 s. slot3 PA3N9OKES: 50 orders, cold 804 s. slot2
    PA3KM8HIF: 77 orders, 30 s on the shared cache. All safeguards otherwise green. The first dry run
    found that SEC answers 403 (not 404) for a missing daily index (the 2026-07-03 holiday), so the 13D
    reader now reads each quarter's listing first.
  - **Known limits:** paper fills are simulated by Alpaca (no real auction or impact), so measured
    costs are a lower bound on live costs. Pre-market IEX quotes for small caps are often stale (the
    quote timestamp is logged). The 13D flag covers only the last 3 month-ends at a cold start. The
    first GitHub runs of slot6 will be slow, and possibly incomplete, until the cache is warm.
- 2026-11-01: **Second Alpaca login added** (jeff.lopez.albert@gmail.com). Keys are verified and in
  `.env`. slot4 = PA3JTDXQT ($100k): day-trade lab. slot5 = PA3TDVDQG ($1M): growth.
  slot6 = PA3ZM6X06 ($1M): `core_portfolio` (R4-1) with real paper fills, from 2026-11-02 (Jeff: no idle accounts). GitHub secrets
  `ALPACA_PAPER{4,5,6}_*` are uploaded by Jeff (a secret-store write needs his hand).
- 2026-11-01: **Run both side by side** (Jeff). Keep the smooth-ride portfolio, and add a
  **growth** version (slot 5) that targets returns above SPY by taking more risk with
  guardrails, implemented with leveraged ETFs, no margin, never a margin call. Add a
  **day-trade lab** (slot 4), a learning track for auction-based intraday strategies that
  measures how realistic paper fills are. Slots 4–5 are new paper accounts under Jeff's
  second email (Alpaca staff say separate logins are allowed). They're wired to no-op
  until `ALPACA_PAPER4_*` / `ALPACA_PAPER5_*` are in `.env` and GitHub secrets.
- 2026-11-01: **Slot4 = day-trade lab, a LEARNING track (not confirmation, never a promotion path)** (Claude,
  at Jeff's request to learn from real intraday paper execution even though every intraday backtest failed).
  `execution/daylab.py`, `.github/workflows/daylab.yml`, role `daylab` in `config/paper_slots.yml` (workflow-only,
  not in the paper-trade/monitor matrices), paper account PA3JTDXQT, keys `ALPACA_PAPER4_*`.
  - **Why auction-only:** GitHub cron starts 5–20 min late, so only orders that don't depend on exact timing are
    reliable: decide intraday, buy with a CLS (market-on-close) order before Alpaca's 15:50 cutoff, sell with an
    OPG (market-on-open) order before 09:28. Flat during the day, never held past the next open, long-only,
    whole shares, no leverage.
  - **Sleeves (fixed fractions):** L1 `overnight_after_late_selloff` (R2I-2, the round-2 near miss) on QQQ 30% and
    SPY 30%; L2 `overnight_hold` (R2I-1 baseline, every night) on QQQ 30%; ≥ 10% cash. The two QQQ sleeves send
    separate orders, so every night yields at least one measured CLS and OPG fill.
  - **R2I-2 adapted to cron lateness:** research = 15:00 → 15:50 SIP return vs the 1/3 quantile of the previous
    252 sessions. Lab = 15:00 → D, where D = the last completed minute at run time, capped at 15:44 (close − 16)
    so the CLS order beats the cutoff; the threshold is recomputed every run from the previous 252 sessions **at
    the same offset from the close**, so "bottom third" keeps its meaning whatever time the job starts. D and the
    window length are recorded with every decision. The window is ≥ 10 minutes (an early run waits until 15:10).
    Feed = IEX for both today and the history (the free plan's SIP is 15 minutes delayed). This variant was
    **not backtested** (no new trial; no DEV re-run was needed to start a learning experiment), so its results
    say nothing about the R2I-2 hypothesis by themselves.
  - **Early-close days:** no entries (the 15:20 run arrives after a 13:00 close; the logic is relative to the
    calendar close, so a manual run with `trade_early_close` would use 12:00–12:48 and the 12:50 CLS cutoff).
  - **Main output = paper fill realism:** every CLS/OPG fill vs the official auction price from the next
    available raw daily SIP bar (`reports/slot4/fill_realism.csv`, `trips.csv`; weekly digest section "Day-trade
    lab"). research/topics/intraday-literature.md says Alpaca paper fills auction orders like market orders; the lab measures by how much.
  - **Safety:** account-number check, reconciliation (mismatch → no entries; exits still sell what's actually
    held, never more), kill switch and monitor `HALT_SAFE` block entries but never exits, a lot still held after
    the open is sold at market and raises `held_past_open` (HALT_SAFE), deterministic slot4 client ids, capital
    cap $100k. Missing slot4 secrets → every lab job no-ops cleanly.
- 2026-11-01: **R7-1 `core_growth` (growth book: the core scaled to 20% vol through leveraged ETFs): ✅ PASS →
  paper slot5 "growth" + the virtual list** (Claude; Jeff asked for a higher-return-than-SPY version to run beside
  the smooth-ride core). Prereg `research/prereg/round7_growth.md` (committed before any run; one dated
  data-integrity amendment before any strategy result); research/topics/results-rounds6-7.md → Round 7.
  - Rule: R4-1 core × L, L = 20% / 63-day vol of the core, gross ≤ 2.5×, leverage via UPRO/EFO/TYD/TMF/UGL (3×/2×
    daily-reset ETFs). **No margin**: weights sum ≤ 1, the account never borrows, max loss = capital. No
    loss-based pauses: the vol target de-levers as vol rises. Margin stays off (unchanged).
  - PRE_DEV 1993–2015 at 10 bps: CAGR 11.1% vs SPY 8.9% (bar +2 pp ✅, by 0.18 pp), excess Sharpe 0.494 vs 0.407 ✅,
    max DD −46.0% vs −55.2% ✅, speed limit ✅ (narrowly), plateau 6/6 ✅. International: CAGR beat buy-and-hold
    6/7, DD 7/7 ✅. 1970–1992 proxy consistent; DEV 12.7% vs 11.6%, DD −29% vs −34% (report).
  - Risk in plain English: SPY-sized swings (20% vol). 1987-style crash ≈ −33% (same as SPY), 2008 ≈ −35% peak to
    trough (SPY −55%), 2022 ≈ −25%, 1-in-100 bad year ≈ −41% (SPY −39%). Worst day −18.8% (1987-10-19).
  - No holdout (motivated after looks #1/#2; the vol/trend family gets no more looks). Forward paper is the test:
    ≥ 3 months before any live proposal. Trials: 19 + 2 `rerun` (N = 346; 297 after the 2026-11-01 audit's
    duplicate-row fix).
- 2026-11-01: **R6-1 `spy_crash_only` (crash-only vol overlay): ❌ FAIL, no variants, not added to the virtual
  list** (prereg `research/prereg/round6_crash_only.md`, committed before the run; research/topics/results-rounds6-7.md → Round 6). Rule: 100% SPY unless 20-day vol > 25% (p95 of 1980–1992 VFINX), then a 20% vol target.
  Motivated by the holdout's calm-bull result, so 2023+ was never evaluated.
  - (a) PRE_DEV 1993–2015 at 10 bps: Sharpe 0.605 / excess 0.435 beat SPY's (0.548 / 0.407) and B1's − 0.05.
    CAGR 8.58% vs SPY 8.94% passed. **Max DD −50.1% vs bar −44.2% failed.** The slow 2000–02 bear (whipsaw,
    43 switches) and the first leg of 2008 sit below the trigger.
  - (b) International: excess and rf = 0 Sharpe beat buy-and-hold in only 2/7 countries (bar 5/7). CAGR within
    1 pp in 5/7.
  - (c) 1970–1992 and (d) DEV, reported: no edge over the market before 1993; on DEV it sits between B1 and
    SPY.
  - Calm-bull cost ≈ 0 as designed (2013 / 2017 / 2021 = SPY), but only about half of B1's crash protection.
    B1 stays the slot-1 champion. Nothing changes in `config/paper_slots.yml`.
  - Trials: 14 + 10 `rerun` (N = 224).
- 2026-11-01: **Harness fix: windows start with a forced decision** (`vector.with_initial_decision`, used by
  `research.run_dev`, `periods.run_predev`, `holdout.run_holdout`).
  - Before the fix, a strategy whose last scheduled decision came before the window sat flat until its next
    in-window decision: no position and no cash yield. This hit change-date schedules (`_SpyTiming`: B1, B2,
    R6-1) and mid-period starts.
  - Found because R6-1's first DEV run was flat 2016-01-04 → 2018-02-12. Corrected rows logged; buggy rows kept.
  - B1's longhist `run_dev` DEV rows were flat 2016-01-04 → 01-07 (Sharpe 0.779 vs correct 0.745). The
    `round3_trials.evaluate()` rows were already correct.
- 2026-10-31: **SM-1 small/mid-cap composite: ❌ FAIL, no variants, nothing goes to paper** (Claude). Six-signal
  composite on dollar-volume ranks 501–2000, top 100 / exit 250, per-name spread costs (max(15 bps, 0.10 × 21-day
  median range), realized 37 bps/side). It beat IWM on excess-of-T-bill Sharpe (0.588 vs 0.416; 0.529 at 2×
  costs) and passed the speed limit, but missed the pre-registered composite IC bar by 0.01 (t_NW 1.99) and is
  below SPY (0.625) with a −47% drawdown, so it doesn't serve the north star even if the IC had passed. Only net
  issuance has a t ≈ 2 IC; insider buys and the 13D flag are ≈ 0 cross-sectionally. A post-hoc equal-weight
  benchmark (0.387) shows the IWM beat isn't just the size/EW tilt. **Next, if anything:** a separately
  pre-registered net-issuance small/mid test on pre-2016 data (OSAP/French) or forward-only; DEV can't be its
  evidence. Lesson recorded: "it works in small caps" mostly means "it beats small caps", and small caps lagged
  SPY over DEV.
- 2026-11-01: **Holdout look #2 (R4-1 core): FAIL** (excess-of-T-bill Sharpe 0.885 vs bar
  0.902; rf = 0 Sharpe and DD passed). **Decision: no further holdout looks for the
  vol-target/trend family** (R3-2 blend, C2, R3-1). They're near-duplicates of what has
  already failed: R3-2's blend is a sub-portfolio of the core, and spending more looks on
  them would be "try until something passes", the overfitting trap the holdout exists to
  prevent. The holdout has now been used twice. **From here, forward paper trading
  (slots 1–3 plus virtual tests) is the arbiter** for this family. Any genuinely new
  hypothesis still needs DEV, PRE_DEV and the gates, and a later holdout look is reported as
  look #3 with a caution that it's no longer pristine.
- 2026-10-31: **R5-1 broad trend sleeve: ❌ FAIL, so the R3-2 six-ETF sleeve stays** (prereg
  `research/prereg/round5_broad_trend.md`; research/topics/results-round5.md → Round 5). 33 ETFs in 9
  groups at equal group risk beat the R3-2 sleeve standalone (PRE_DEV 2008–2015 Sharpe 0.839 vs 0.679
  at 5 bps, 0.800 vs 0.645 at 10; max DD −5.0% vs −9.2%; DEV 0.902 vs 0.748; speed limit OK). But its
  daily correlation with B1 is **0.588 ≥ 0.5** (R3-2: 0.14), because 5 of the 9 groups are equity-like
  and the effective number of independent bets didn't rise (2.83 → 2.68). The secondary B1 blend is
  worse than the R3-2 blend (0.703 vs 0.748) and gives up crisis protection (2008 −7.8% vs −5.3%). No
  re-run, no variants. Nothing changes in R4-1 / R3-2 or the paper slots. A nested-group redesign
  would be a new hypothesis, and PRE_DEV 2008–2015 and DEV can't serve as its evidence.
- 2026-10-31: **R4-1 robustness gates: ✅ PASS → R4-1 may spend holdout look #2** (once the registered
  `core_portfolio` wrapper and parity test exist; see Backlog). Run once, `scripts/robustness_gates.py --log`
  (spec committed 1a0a43a before the run). Report: `reports/robustness/core_portfolio_gates.md`;
  research/topics/backtest-results.md.
  - **G-plateau ✅:** six ±25% neighbors on PRE_DEV 2007-02 → 2015 at 10 bps. Worst Sharpe 0.731 vs center
    0.796 (0.92×, bar 0.8×), worst max DD −12.1% vs −10.4% (1.17×, bar 1.5×). Three of six neighbors beat the
    center.
  - **G-international ✅:** core vs country buy-and-hold, 2000–2022, 10 bps. Sharpe higher in 7/7 countries
    (bar ≥ 4); median max DD −15.0% vs −61.4%. B1 alone won only 3/7.
  - **Excess-of-T-bills amendment** (the coordinator's stricter rule, pre-committed on main): both gates also
    pass with Sharpe in excess of `CASH`. Plateau worst 0.644 vs center 0.717 = 0.90×; international 7/7.
    Disclosure: the excess Sharpes had been computed descriptively before the amendment arrived.
  - The R3-2 blend didn't need the gates, so they weren't run on it.
  - **Trial accounting:** 27 trials (6 `plateau`, 16 `robustness_intl`, 5 `robustness_deephist`) + 1 `rerun`.
    **Plateau rows count toward N** (now 183, registry 204 rows).
  - **Report-only findings that matter for go-live:**
    - On a correlated stock+bond+gold+commodity down day, the core loses ~70% of SPY's loss (median −5.5% vs
      −8%, worst −6.9%). In a 2022-style month it loses −6.4% vs −9.2%, and the rules can't act within the
      month. The live size should make a −7% day and a −8% month tolerable.
    - The 1970–1992 proxy edge over the market (excess Sharpe 0.39 vs 0.28; 1973–74 −9% vs −46%) comes from 1970–74
      (T-bills plus gold in the bear; gold, about half of it, wasn't investable for US persons). After 1975 the core roughly ties the market on
      excess Sharpe, with smaller drawdowns.
- 2026-10-31: **Extra robustness gates before holdout look #2** (pre-committed before any of
  these results exist; stricter only). R4-1 core portfolio spends the holdout only if:
  - **G-plateau:** each free parameter moved ±25% (σ_target 12%/20%; fixed budgets shifted
    ±10 pp between the equity-timing bucket and the trend sleeve; vol window 15/25 days).
    On PRE_DEV 2007-02 → 2015 at 10 bps, every neighbor needs Sharpe ≥ 0.8 × the center
    Sharpe and max DD ≤ 1.5 × the center max DD.
  - **G-international:** the same frozen rules with a developed-country equity ETF in place
    of SPY (EWJ, EWG, EWU, EWC, EWA, EWL, EWQ; ≥6 with data from 2000 to 2022). Core Sharpe
    must beat that country's buy-and-hold in ≥4 of the countries tested, with the median
    max DD smaller.
  - **Report-only, not gates:** a deep-history proxy for 1970–1992 (if feasible), and a
    correlated stock+bond+gold shock stress test.

  **Amendment (2026-11-01, stricter only, added before any gate result was seen):** every
  Sharpe-based gate must ALSO pass using Sharpe measured in excess of T-bills (CASH/DTB3),
  not just the rf = 0 convention. Round 5 showed rf = 0 flatters cash-heavy books. The
  holdout look #2 rule (Sharpe ≥ B1's − 0.10, max DD ≤ B1's) is likewise evaluated on both
  conventions and must pass both.
  If R4-1 fails a gate, the holdout isn't spent on it. The next candidate in sequence
  (R3-2 blend) must pass the same gates.
- 2026-10-31: **Round 5 exploration (levered core) → NO, only partially; margin stays off** (Claude).
  `research/prereg/round5_core_levered.md`, research/topics/results-round5.md → Round 5. Levered to SPY's vol (L ≤ 2) at
  T-bill + 2.6 pp, R4-1 core beat SPY in 1993–2015 (CAGR 10.3% vs 8.9%, Sharpe 0.79 vs 0.55, DD −28.5% vs
  −55%) but not in DEV (10.5% vs 11.6%; Sharpe 0.80 vs 0.67). A synthetic 2× ETF on the SPY leg came
  within 0.1–0.6 pp of margin. No margin calls in 1980–2022. No proposal to Jeff: the result reads as
  "lower risk at about SPY's return", not "beats SPY". Any future levered version would need a new
  confirmation prereg (2× ETF route first) plus Jeff's policy sign-off.
- 2026-10-31: **`core_portfolio` registered** (`strategies/round4.py::CorePortfolio`; frozen R4-1 spec, FDM
  1.131574531594665, cash CASH research / BIL live). Exact parity with `core_portfolio()` on PRE_DEV 1993 /
  2007 and DEV (weights, decision dates, equity; Sharpe 0.8189 primary, 0.8991 DEV, matching Round 4). Added
  to the **virtual** forward list (lookback 1260), not a paper slot: slot 2 goes to it only if holdout
  look #2 passes. Holdout look #2 is now unblocked (run by name: `--strategy core_portfolio --params
  '{"cash_symbol": "BIL"}'`; the panels must include SPY/EFA/IEF/TLT/GLD/DBC/BIL).
- 2026-10-31: **Collared orders on all three paper slots from the first execute session
  (2026-11-02)** (Claude). Policy per slot = the order-policy study's rule fixed before the run (tightest
  collar in {1,2,3,5}% with normal-day cost ≤ 2 bps/yr and ≤ 5% of order days missing a leg;
  `reports/live_readiness/small_account_and_order_policy.md`): **slot1 B1 2%** (1.8% missed, 1993–2022),
  **slot2 `b1_trend_blend` 2%** (2.7% missed, DEV), **slot3 `spy_carver` 5%** (2% misses 6.9% of its DEV
  order days; 3% misses 3.1% but costs +2.4 bps/yr, just over the 2 bps bar; 5% misses 1.0%, −2.6 bps/yr).
  All collars 1–5% give the same protection against a −10%/−20% flash open. Retries 3 (repair path);
  kill-switch flatten at 5%. This starts the GO_LIVE G3/G6 clock ("collared orders on paper ≥ 21
  sessions"). Reversible by editing `order_policy:` in `config/paper_slots.yml`.
- 2026-10-31: **Freakonomics round 1 (exploration, `research/prereg/explore_freakonomics_r1.md`): X1, X2 and
  X3 all FAIL. None becomes a candidate, and none is to be re-run as a variant on DEV.** X1 hidden text peers: the
  1-month IC is +0.025 (t_NW 1.96 < 2), and all of it comes from own-stock reversal, not peers (peer term
  +0.004). The portfolio's excess Sharpe is 0.003 and its speed limit fails. X2 hype veto: the wrong sign
  (flagged names beat others by +1.05%/month, t +0.96, mostly 2020). The veto adds +0.005 Sharpe to A1 (PSR
  0.56). X3 opportunistic insiders: IC ≈ 0 (routine buys are only 5% of the set); the portfolio's PSR(excess) is
  0.58 and its speed limit fails. Reasoning: in a post-2016 top-500 universe these inattention effects
  look arbitraged away. The papers find them mostly in small caps. 14 trials + 3 reruns logged (N = 170).
- 2026-10-31: **B1 holdout look #1: FAIL** (Sharpe 1.344 vs SPY 1.356; DD −16.0% vs
  −18.8%). Per the pre-commitment, B1 is **not eligible for real money**. It keeps running in
  paper slot 1 as the reference strategy, and paper evidence accumulates regardless. Next
  in the sequence: R4-1 core portfolio (holdout look #2, rule: Sharpe ≥ B1's − 0.10 and max
  DD ≤ B1's), after the `core_portfolio` registered wrapper and parity test are built.
- 2026-10-31: **Account type: a regular (taxable) brokerage account for the first live test**
  (Claude's recommendation; Jeff defers). Reasons: the small test needs penalty-free
  access, IRA contribution caps make it awkward, and at $5–10k the tax difference is
  negligible. Tax-aware features (lot ledger, after-tax backtests, tax-loss harvesting)
  are **deferred until scaling**. Before scaling, Jeff should have a one-time CPA or
  fee-only advisor chat about retirement-account rollovers and whether TLH is worth it.
- 2026-10-31: **Slot assignments** (Claude, hands-off; `config/paper_slots.yml` is the single source of
  truth, the workflows' matrix is test-checked against it):
  - **slot1 champion = `spy_voltarget` (B1)**, SPY/BIL, account PA33TQDMN ($100k). Unchanged, so B1's
    paper incubation isn't restarted. Its pre-slot state/reports (`state/paper`, `reports/paper`) are
    copied once into `state/slot1`, `reports/slot1` (nothing deleted). Repo variables
    `PAPER_STRATEGY`/`PAPER_PARAMS`/`PAPER_SYMBOLS` still override slot1 only.
  - **slot2 challenger A = `b1_trend_blend` (R3-2)**, SPY/EFA/IEF/TLT/GLD/DBC + BIL, account PA3KM8HIF
    ($1M), lookback 800 sessions (252-day trend + 252-day blend vol).
  - **slot3 challenger B = `spy_carver` (R3-1)**, SPY/BIL, account PA3N9OKES ($1M), lookback 1000,
    `fdm` frozen at 1.131574531594665 (the pre-registered estimate on VFINX < 1993-01-29; the live
    lookback can't re-estimate it).
  - Live params only bind `cash_symbol: BIL` (research used the `CASH` T-bill index). No strategy logic
    changed. Both challengers are confirmation candidates without a holdout look; paper is a forward
    test, not the holdout, and does not count as a look.
  - **Virtual forward tests from 2026-10-30** (decision close; first simulated fill 2026-11-02 open,
    5 bps): `spy_vixtarget` (R2-2, VIX from FRED VIXCLS) and `etf_trend_sleeve` (R3-2 sleeve alone).
    Skipped: `b1_gold` (not implemented), `stmom_top500_long` and `quality_core` (need the live
    fundamentals provider, not built).
  - Safety: each slot reads only its own two key variables (no fallback), the engine halts if the
    broker's account number isn't the slot's, and client order ids carry the slot
    (`ab-YYYYMMDD-<slot>-<tag>-…`).
- 2026-10-31: **Live-readiness design (Claude; nothing enabled).** `docs/GO_LIVE.md` is the go-live
  checklist and runbook: gates G1–G9 (holdout pass, reliability suite, ≥ 3 months paper with TE ≤ 100 bps
  and cumulative gap within ±0.50% and mean fill slippage ≤ 5 bps, monitor green 4 weeks, small-account sim
  drag ≤ 25 bps/yr and TE ≤ 30 bps at the chosen size, collared orders live on paper ≥ 21 sessions, key
  isolation verified read-only, fresh facts, Jeff's dated approval). **Order policy:** collared limit
  orders at **2%** around the prior close with next-run retry, replacing plain market-on-open (chosen by a
  rule fixed before the run; saves 2.4–3.8% of equity in a fill-day −20% flash crash, no measurable
  normal-day cost; `reports/live_readiness/`). **Key isolation:** arm-once with four locks (no per-run
  approvals: they'd break the hands-off rule, and required reviewers aren't available on private repos
  below Enterprise). **First size recommendation:** $5k (fractional confirmed) or $10k (whole shares).
- 2026-10-31: **Exploration X-CEF / X-MA / X-MM outcomes** (research/topics/results-exploration-stocks.md → Exploration X-CEF / X-MA / X-MM):
  CEF discount rotation is **shelved** (no free point-in-time-complete NAV history; revisit only with
  a paid PIT dataset, which needs Jeff, or after archiving NAVs ourselves for years). Cash merger arb
  is **not a BIL substitute** as specified (costs from 16× turnover eat the spread). The B1 macro
  modifier passed an exploration bar but its signals were selected with hindsight (GWZ 2024 used data
  through 2021); it may only advance through a new CONFIRMATION prereg and ranks behind B1's own
  holdout look, R3-1/R3-2 and C2. Nothing changes in the paper bot.
- 2026-10-31: **Three reusable paper "slots"** (Alpaca's cap is 3 per login):
  - **slot 1 = champion** (B1; the original account PA33TQDMN; `ALPACA_API_KEY`);
  - **slot 2 = challenger A** (`ALPACA_PAPER2_*`);
  - **slot 3 = challenger B** (`ALPACA_PAPER3_*`).

  Strategies rotate through the challenger slots, and the slot→strategy mapping lives in a
  config file, not in account names. Exploration ideas run as virtual shadow portfolios
  (simulated forward, no broker account needed).
- 2026-10-31: **No notifications to Jeff; the bot self-heals** (Jeff). Alerts and weekly
  digests are written as files on `paper-reports` (`alerts/`, `reports/weekly/`,
  `health.json`), with no emails or issues.
  - **Operational self-healing is automatic:** retry, re-sync, auto-resume when checks
    clear, safe pause.
  - **Strategy changes are never automatic.** Improvement runs through a scheduled
    **maintenance agent** (weekly: reads alerts and health, fixes bugs with tests, pushes
    under CLAUDE.md §3) and a **monthly research scout** (queues new pre-registered
    ideas). New strategies still pass the full validation and paper pipeline before
    getting capital.
- 2026-10-31: **Round 4: C2 `b1_gold` and R4-1 `core_portfolio` both PASS their pre-registered bars**
  (`research/prereg/round2_b1_gold.md`, `round4_core_portfolio.md`; research/topics/results-round4.md → Round 4). C2 on
  2005–2015: Sharpe 0.74 vs B1 0.63, max DD −26% vs −35% (5 and 10 bps). R4-1 on 2007-02 → 2015:
  Sharpe 0.819 vs B1 0.587 / R3-1 0.651 / trend sleeve 0.817 (5 bps; 0.796 vs 0.779 at 10), max DD
  −10% vs −35%, speed limit ✅, DEV 0.90 ≥ 0.655. Every candidate is a drawdown reducer, not an
  excess-return claim (SPA vs SPY p = 1.00 on excess; 0.037 vol-matched over the ETF family).
  **Decision (Claude): holdout eligibility and order.** Holdout looks are sequential and each is
  logged as its own look. A later candidate is looked at only if every earlier one *fails* its
  pre-committed holdout rule (a pass stops the queue, so the holdout is never used to pick among
  passers):
  1. **B1 `spy_voltarget`**: first, as pre-committed. Stays the paper champion either way.
  2. **R4-1 `core_portfolio`**: next. It cleared the strictest bar of any candidate (beat *every*
     sleeve, not just B1), had the best registered-window Sharpe/DD of the multi-sleeve options, and
     is the allocator-based structure we'd deploy anyway. Holdout rule (pre-committed in its prereg):
     Sharpe ≥ B1's − 0.10 and max DD ≤ B1's. A pass makes it challenger A (paper slot 2).
  3. **R3-2 `b1_trend_blend`**: only if R4-1 fails. Near-equivalent to R4-1 (equal on DEV, slightly
     better on the unregistered 1980–2022 rehearsal), simpler, but R4-1's margin on the registered
     window ranks it first.
  4. **C2 `b1_gold`**: then. Passed cleanly, but it's a ρ 0.94 B1 variant, its DEV was seen
     informally, and its pre-2016 edge rests on one gold cycle.
  5. **R3-1 `spy_carver`**: last as a standalone (ρ 0.90 with B1, tied B1 on DEV). It's already
     inside R4-1.
  Any holdout pass still needs ≥ 3 months of paper incubation before capital. Not chosen: running
  several holdout looks and keeping the best (that would turn the holdout into a selection set).
- 2026-10-31: **C3 `b1_growth_trend` FAILS its pre-registration** (`research/prereg/round4_growth_trend.md`; research/topics/results-round4.md → Round 4). PRE_DEV passes easily (Sharpe 0.93 vs B1 0.63, max DD −16% vs −45% at 5 and
  10 bps; speed limit ✅), but DEV non-inferiority fails (0.60 vs bar 0.655): the monthly unemployment
  gate exited after the COVID crash and missed the rebound, plus a false exit in early 2019.
  **Decision:** C3 is dropped; no variants or re-runs. R3-1 stays the trend-overlay candidate.
  `data/alfred.py` stays as point-in-time macro infrastructure for future pre-registered ideas.
- 2026-10-31: **Round 3 (ETF sleeves): R3-1 `spy_carver` and R3-2 `b1_trend_blend` both PASS their
  pre-registered bars** (`research/prereg/round3_*.md`; research/topics/results-rounds2-3.md → Round 3). R3-1: PRE_DEV Sharpe
  0.77 vs B1 0.63 and max DD −20% vs −45% at 5 and 10 bps; DEV ties B1 (0.755). R3-2 blend: PRE_DEV
  2007–2015 Sharpe 0.79 vs 0.59, sleeve–B1 correlation 0.17, 2008 −4.9% vs −22.2%; DEV 0.90 vs 0.755.
  **Decision:** both become *holdout-eligible confirmation candidates*, ranked behind B1 (whose
  holdout look comes first). They are drawdown reducers with lower CAGR than B1, not return
  enhancers. The paper bot stays on B1 for now: switching would restart B1's incubation, and
  neither candidate has a holdout look yet. Each holdout look is counted separately. A combined
  R3-1 + sleeve portfolio is untested and would need its own pre-registration.
- 2026-10-31: **Validation gates for every new candidate** (CLAUDE.md §6): Hansen SPA vs SPY
  (excess returns, whole family incl. plateau neighbors, p(SPA_c) ≤ 0.10) and Carver's speed limit
  at 10 bps, on top of PSR/DSR; plus Harvey-Liu BHY haircut > 0, PBO < 0.5 for grids, and monthly IC
  t ≥ 2 for stock signals. Template: `research/prereg/TEMPLATE.md`. **Not applied retroactively to
  B1**, whose holdout rule was pre-committed; its results under the new tools are recorded
  (research/topics/results-round1.md → Validation toolkit): SPA vs SPY p = 1.00 on excess, 0.47 vol-matched; speed limit
  pass (absolute basis); Carver-haircut Sharpe 0.60 < SPY 0.72; DSR 0.00 at N = 64. This confirms B1
  is a drawdown-control sleeve, not an excess-return claim.
- 2026-10-31: **Return series storage:** per-run daily returns go to
  `~/alpha-bot/data/cache/research_returns/<hash>.parquet` (gitignored, like all caches; reproducible by
  re-running the logged spec); the registry row stores `returns_hash`.
- 2026-10-31: **Monitoring design (Claude, hands-off; Jeff: no emails or notifications).**
  - Alerts are files on `paper-reports` (`alerts/`, `health.json`), read by a scheduled
    maintenance agent. No GitHub Issues.
  - Tiers follow research/topics/practitioner-lessons.md → professional quant funds: HALT_SAFE (hold, red), DEGRADE (skip
    rebalance, yellow), LOG (yellow).
  - Self-healing before alerting: retry with backoff, RESYNC after missed or late sessions,
    cancel own leftover orders after the close, and auto-resume when the trigger has been clean
    for N consecutive checks. **N = 2 for HALT_SAFE** (one clean day could be luck; two
    distinguishes a transient from a fix and costs at most ~2 sessions of a monthly-ish B1).
    **N = 1 for DEGRADE and LOG.**
  - A held engine still reconciles and runs every safeguard, so the trigger can clear. Without
    that, a hold would deadlock.
  - Model drift is LOG only; only implementation drift (5-session tracking break > 2%) halts.
  - Self-healing never changes strategies, params, or thresholds. Thresholds:
    ARCHITECTURE.md → Monitoring data flow.
- 2026-10-31: **Trial counting for DSR:** every registry row, including `robustness_*`,
  `exploration*`, and `stress` rows, counts toward **N** (conservative). Only daily-return
  strategy rows (`dev`, `exploration`, `robustness_predev`) feed the **variance of Sharpe**.
  The monthly academic `robustness_osap` rows are excluded from the variance, since their
  per-period Sharpe isn't comparable. **Implemented in `trial_stats()` (2026-10-31).**
  Identical-spec re-runs (e.g. to save return series) are logged as `kind="rerun"` and excluded
  from N, as are `walk_forward` summaries.
- 2026-10-31: **B1's stated purpose is drawdown control.** After Carver's 0.75 haircut,
  its expected live Sharpe edge over SPY is about 0. Its 16% vol target is justified as
  roughly half-Kelly (SPY excess Sharpe about 0.40, haircut to 0.30, giving about 15%).
  Long-only 50-name stock selection is deprioritized (fundamental law). Stock signals are
  now screened by monthly cross-sectional IC first.
- 2026-10-31: **Paper bot runs B1 `spy_voltarget` on SPY+BIL** from Mon 2026-11-02 (repo
  variables `PAPER_STRATEGY`, `PAPER_SYMBOLS`). This starts B1's paper incubation and the
  live shadow test. Paper trading doesn't depend on the holdout. Real money still needs the
  holdout pass, the reliability suite, ≥3 months of clean paper tracking, and Jeff + Claude
  agreeing.
- 2026-10-31: **Scope: exchange-traded US stocks and ETFs only** (Jeff). ETFs such as GLD
  (gold), IEF/BIL (Treasuries), and sector funds are in scope because they trade like
  stocks in the same account. **Crypto, options, and futures are out of scope** for now;
  their research stays logged for later.
- 2026-10-31: **Round 2 confirmation: R2-1 and R2-2 both FAIL their pre-registered bars.**
  Each ran once; see research/topics/results-rounds2-3.md → Round 2.
  - **R2-1 STMOM** (DEV Sharpe 0.52 vs SPY's 0.68, PSR excess 0.41, DSR 0.00 at N = 45; at
    20 bps 0.42 vs 0.68) is rejected.
  - **R2-2 VIX target** (Sharpe 0.66 vs B1's 0.80 on DEV and 0.60 vs 0.63 on 1993–2015; it
    passes only the turnover test) is rejected, so **R2-3 is not registered**.
  - **B1 stays the only candidate.** Per §6, no variant of either is re-tested without a new
    pre-registration.
- 2026-10-31: **Two research tracks** (Jeff wants continuous improvement, including
  offbeat ideas):
  - **Exploration:** cheap and unconventional tests, labeled exploratory, never
    deployable directly.
  - **Confirmation:** pre-registered in `research/prereg/`, must pass DEV + pre-2016 +
    holdout + paper incubation before getting capital.

  Round 2 confirmation candidates: R2-1 STMOM and R2-2 VIX-target.
- 2026-10-31: **Stock selection is not round 2's main bet.** The pre-registered OSAP/French check
  shows the long legs of our signals (and their composites) have had no detectable edge over a
  value-weighted market after publication, and none after 2005. This confirms the DEV result
  for A1–A3. B1 stays the round-1 candidate. Re-weighting or tweaking these same signals
  won't be tried; any stock-selection round 2 needs a new hypothesis with a post-2005
  out-of-sample record. Insider buying couldn't be tested (no OSAP predictor).
- 2026-10-31: **Round-1 candidate: B1 `spy_voltarget`** (SPY at w = min(1, 16%/σ̂₂₀d), the
  rest in BIL, 0.10 band), chosen on DEV evidence only. Its DEV Sharpe was 0.80 vs SPY's
  0.72, max drawdown −20% vs −34%, about 2 points a year less CAGR, and it survives 20 bps.
  The stock sleeves (A1–A3, C1) didn't beat SPY and were rejected for round 1. **The
  holdout is deferred** until (1) the reliability suite finishes, so engine bugs can't
  invalidate the one-shot test, and (2) B1 has been checked on pre-2016 history
  (2000–02 and 2008), logged as `robustness_predev`. The decision rule is set *now*:
  B1 passes the holdout if its Sharpe ≥ SPY's and its max drawdown is smaller, at
  10 bps. Otherwise round 1 fails and nothing is deployed beyond paper.
  **Pre-2016 gate, set before running (2026-10-31):** over PRE_DEV (1993–2015, cash in
  `longhist` CASH), B1 passes if its Sharpe > SPY buy-and-hold's **and** its max drawdown
  is smaller, at 5 bps, and both still hold at 10 bps. If B1 fails this gate, the holdout
  isn't run.
  **Result: ✅ PASSED** (Sharpe 0.63 vs 0.55, max DD −45% vs −55%; holds at 10 bps). Remaining
  gate: the reliability suite.
- 2026-10-31: **Hosting: GitHub Actions** (Jeff). The paper bot runs daily before the
  open on a schedule. Alpaca *paper* keys go in encrypted repo secrets, which Jeff sets
  with one command once the workflow is ready. Daily reports go to the `paper-reports`
  branch.
- 2026-10-31: **Final DEV candidate = B1 `spy_voltarget` alone, 100% of capital** (SPY at
  w = min(1, 16%/σ̂₂₀), rest in BIL, traded only when |Δw| > 0.10). Reasoning, from DEV evidence only
  (research/topics/backtest-results.md):
  - It is the only one of the 6 pre-registered trials with a Sharpe above SPY's (0.80 vs 0.72)
    that survives 20 bps (0.76). It halves the drawdown (−20% vs −34%), and its DSR is 0.949 at
    N = 16.
  - The quality composites (A1–A3) had a lower Sharpe than SPY and negative alpha, and the
    extra signals added nothing.
  - C1 (vol-scaled A) was worse than both.
  - Blending A with B1 would be a new, untested trial, and DEV gives no reason to expect A to
    add value. A blend would have to be pre-registered and counted.
  - σ_target 16% was fixed before any run.
  - Caveat: the excess-over-SPY PSR is only 0.17, so "beats SPY" isn't established. B1 trades
    some CAGR (−2 pts/yr) for lower risk.
- 2026-10-31: **Paper execution design (Claude, hands-off).** It fills at the opening auction:
  the daily run happens before the open, sizes at the prior close, and sends whole-share **OPG**
  orders plus a fractional `day` leg (Alpaca has no fractional OPG). That matches the backtests'
  "decide at close t, fill at open t+1". Safeguard policy:
  - A bad *symbol* (stale, missing, an unexplained >40% move, not tradable) is **frozen**: left
    untraded, with no renormalization.
  - Feed-level or strategy-level problems **abort** the run: SPY data bad, >20% of target weight
    frozen, invalid weights (non-finite, short, >10% stock / >100% ETF, gross >1), turnover above
    max(25%, 1.5× the strategy's own max), or order-sanity failures. The next run retries
    automatically.
  - A reconciliation mismatch **halts** the run. The same mismatch on 3 distinct days
    re-baselines to the broker, with an alert.
  - A partial or rejected rebalance is **repaired** on up to 3 following days.
  - Invalid weights are rejected rather than clamped, because clamped weights would trade
    something the backtest never saw.
- 2026-10-31: **Hands-off operation.** Jeff delegates all strategy, risk, and technical
  decisions to Claude, with no human monitoring. The **daily loss limit and the
  drawdown check-ins are removed.** Safety comes from code correctness plus automated
  *bug* safeguards: input validation, data-integrity checks, broker reconciliation with
  automatic retry, order sanity checks, and a paper-vs-simulator shadow test. Jeff's
  only decisions: real money (go-live and amount) and spending money. **Go-live happens
  only when Jeff and Claude both agree the code is solid**, after the reliability suite
  and the paper shadow test pass. CLAUDE.md §3–4
  were updated at his direction.
- 2026-10-31: **Risk policy: medium posture.** No leverage, no shorts, at most 10% per
  stock (broad ETFs exempt), at most 30% per sector (once sector data exists), and
  portfolio volatility at or below SPY's via automated volatility targeting. *(The daily
  loss limit and drawdown check-ins were superseded by the hands-off decision above.)*
- 2026-10-31: **Research campaign launched**, with the guardrails in CLAUDE.md §6:
  development 2016–2022, holdout 2023–today locked for one final test, point-in-time data
  only, every trial counted.
- 2026-10-31: **Python** for the language.
- 2026-10-31: **Alpaca** as the broker (see research/topics/broker-alpaca-live.md → Broker choice). Jeff asked for
  online research to confirm. Alpaca is the best fit for paper-first Python; IBKR is the
  upgrade path for wider markets.
- 2026-10-31: **Claude chooses the strategies.** Jeff is new to investing and defers to
  Claude, but wants the most capable, best-informed bot possible. Roni's "Investing 101"
  deck is the reference for the long-term strategy (summarized in research/topics/practitioner-lessons.md).
- 2026-10-31: **All trading styles.** The bot is a multi-strategy platform covering
  intraday, swing, and long-term, all on one engine. Each strategy still gets vetted on
  its own (backtest → paper → live).
- 2026-10-31: **Paper trading only to start.** Jeff wants to vet the bot before any real
  money. Live mode stays off until he explicitly approves it here.

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] **Later, only at go-live for the growth book:** it holds 2×/3× daily-reset leveraged ETFs (no margin, no loan,
      but leveraged exposure: in a 1987-style crash it can lose about a third in days, like SPY, and about half in
      the worst one-day case). Whether real money may use leveraged ETFs is your call then; nothing to do now.
- [ ] **Optional spend:** E3, a forward-only Claude filing reader (about $8–10/month, $25 hard cap). It logs only, with no trading for 12–24 months.
- [ ] **Later, after paper trading proves out (see [`docs/GO_LIVE.md`](./docs/GO_LIVE.md) Part A):**
      first live test size (Claude recommends **$5,000**, or $10,000 if Alpaca refuses fractional
      `day` orders; an amount you'd be fine losing, cash only, no margin), account type (taxable vs
      IRA; decides whether tax-loss harvesting is worth building), and consent of anyone who
      co-owns the money. Margin stays off unless the holdout shows a clear net benefit and Jeff opts in.
      Nothing to do now: go-live waits for gates G1–G9.
- [ ] **Spend, only at go-live (now a precondition, not optional): GitHub Pro (about $4/month).** The security
      review (`reports/security/2026-11_review.md` #1) found the free fallback (live keys as ordinary repo
      secrets) unsafe. On a private Free repo every workflow on every branch can read every secret, and agents
      push without review. Nothing to do until go-live. Then, in this order:
      1. github.com → your avatar → Settings → Billing and plans → Plans → upgrade to **Pro**.
      2. Repo → Settings → Rules → Rulesets → **New branch ruleset**: name `protect`, Enforcement **Active**,
         Target branches → Add target → Include by pattern → `main`, again for `paper-reports` (and `live` once it
         exists). Tick **Restrict deletions** and **Block force pushes** only. Leave "Require a pull request" and
         "Require status checks" **off** (they would stop the bot's own pushes). Save.
      3. Repo → Settings → Environments → **New environment** `live` → Deployment branches and tags → **Selected
         branches** → add `live`. Then **Add environment secret** twice: `ALPACA_LIVE_API_KEY`, `ALPACA_LIVE_SECRET_KEY`
         (from the Alpaca **live** dashboard). Never put these in `~/alpha-bot/.env` or anywhere on the Mac.
      4. In the ruleset from step 2, for the `live` branch only, also tick **Require a pull request before merging**
         (1 approval). Claude opens a PR to `live` only when the live code changes, and you click Merge.
      Claude does the rest (live-trade.yml, tests) per docs/GO_LIVE.md Part C.
- [ ] **Two free security clicks (5 minutes, any time; nothing breaks):** repo → Settings → Actions → General.
      (a) *Actions permissions*: choose **Allow jeffalopez, and select non-jeffalopez, actions and reusable
      workflows**, tick **Allow actions created by GitHub**, leave the other boxes unticked, Save.
      (b) *Workflow permissions*: choose **Read repository contents and packages permissions**, untick **Allow
      GitHub Actions to create and approve pull requests**, Save. Every workflow already asks for exactly what it
      needs, so this only protects against a future workflow that forgets to.
- [ ] **Optional, low priority: give the Mac a key that can only touch this repo.** github.com → Settings → SSH
      and GPG keys. If a key named for this Mac is listed there, it can push to all your repos. To narrow it:
      ask Claude to create a new key on the Mac and show you its public half. Add it under repo → Settings →
      Deploy keys → Add deploy key, with **Allow write access** ticked. Then delete the old key from SSH and GPG
      keys, but only if nothing else uses it. Claude switches `~/.ssh/config` to the new key.
- [ ] **Optional, low priority: a data-only paper account.** The virtual forward tests, the fallback's calendar
      check and research runs use slot1's *trading* keys just to read prices (Alpaca has no read-only keys). If
      you create one more paper account (Alpaca dashboard → switch account → new paper account), add its keys as
      repo secrets `ALPACA_DATA_API_KEY` / `ALPACA_DATA_SECRET_KEY` and to `.env` under the same names. Claude
      then points those uses at it.
- [ ] **Set two GitHub Actions secrets** (repo → Settings → Secrets and variables → Actions):
      `ALPACA_API_KEY` and `ALPACA_SECRET_KEY` (the **paper** keys from `.env`). The paper bot
      (`.github/workflows/paper-trade.yml`) runs once they exist and the branch is pushed. Nothing
      else is needed. Optional repo *variables* (not secrets): `PAPER_STRATEGY` (default
      `buy_and_hold`), `PAPER_PARAMS`, `ALPHA_BOT_KILL_SWITCH` (`halt`/`flatten`).
- [ ] **Optional, later: LLM analysis of 10-K filings and earnings calls** (Claude API,
      a paid usage cost). Needed for steps 1–2 of Roni's method. Decide before strategy S1 v2.
- [ ] **Market data budget (not urgent).** Alpaca's free data is enough for daily-bar
      strategies. Intraday strategies would need the $99/month plan or another vendor
      (see RESEARCH.md). *2026-10-31: no intraday strategy passed DEV, so there's no
      need to buy it now.*
- [ ] **Risk tolerance & eventual live capital** (e.g. "max $X, stop if down Y%").

## 🔨 In Progress

- **Autonomous research runner** ✅ built on branch `worktree-agent-adf122d8f8a8c0119` (see Done 2026-11-01). Main
  session, after merging: (1) decide whether to set `research_run.enabled: true` in `config/budget.yml` on `main`
  (the guard reads the switch from the default branch only); (2) point the cloud research agent at the loop in
  README → "How autonomous research works"; (3) merge PASS/FAIL result branches by hand (results land on the
  research branch, never on `main`). Known limits: research-branch code runs on GitHub with the repo's secrets in
  the environment of the runner step only when the prereg uses `alpaca_universe` (slot1 **paper** keys); the
  RESEARCH_ONLY lock covers `AlpacaBroker` (the only order path), but code that called alpaca-py directly would
  bypass it, so result branches still need review before merge. `alpaca_universe` preregs build the top-500
  universe cache cold on the first Actions run (may exceed the 34-minute step); longhist/deephist preregs take
  ~1 minute warm. PBO and cross-sectional IC are not computed by the runner yet.

- **Local fallback runner** ✅ built and dry-run tested; **install pending** (main session, after review and
  after the branch is on `main`: the agents run `main`'s code): `./scripts/install_fallback.sh`. Then check
  `~/alpha-bot/logs/fallback.log` after the first weekday morning.
- **Slots 7–9** ✅ built on branch `worktree-agent-ab23c094cf3095feb` (see Decisions 2026-11-01). Waiting for the main
  session to wire the workflow matrices (paper-trade.yml / monitor.yml: slot8, slot9; daylab.yml + monitor.yml
  `daylab` job: slot7) and then empty `tests/test_slots.py::WORKFLOW_PENDING`; GitHub secrets
  `ALPACA_PAPER{7,8,9}_*` must exist (Jeff's hand, as for slots 4–6). Without them every job no-ops cleanly.

- **Day-trade lab (slot4)** ✅ built (see Decisions 2026-11-01). Starts with the first scheduled run after the
  branch is merged and the repo secrets `ALPACA_PAPER4_API_KEY` / `ALPACA_PAPER4_SECRET_KEY` exist (see Needs
  Jeff). Review the fill-realism log after ~20 sessions: if paper fills differ from the auction prints by more
  than the 1 bp the research assumed, record it in research/topics/intraday-literature.md (Intraday round 2 → paper fills).
- Research campaign: research, the EDGAR data, the harness, and intraday (all failed) are ✅ merged.
  **Running:** strategy library (6 pre-registered trials), the paper-trading engine with the
  GitHub Actions workflow, and the reliability suite (property-based tests).
- Research campaign: research, the EDGAR data, the harness, and the first strategy library (6
  pre-registered trials) are ✅ done. **Next: the holdout run on the final candidate, B1
  `spy_voltarget`** (not run yet, see Decisions), then the reliability suite and paper loop.
- Research campaign: research, the EDGAR data, and the harness are ✅ merged. **Next: the
  strategy library and testing phase** (shortlists in RESEARCH.md).
- Paper engine ✅ built, now **three slots + virtual forward tests** (see Decisions → Slot
  assignments). Stock-selection strategies get their inputs from the live fundamentals provider
  (✅ built, see Done): set `fundamentals: alpha_bot.data.live_inputs:live_fundamentals` (quality
  composites) or `…:live_stmom_inputs` (STMOM) on the slot / virtual entry in
  `config/paper_slots.yml`, or pass `--fundamentals` on the CLI.

## 🗺️ Strategy roadmap (each one goes backtest → paper → live, with Jeff's sign-off at each stage)

- **S1 "Quality Compounder" (long-term, monthly rebalance).** Based on Roni's deck plus
  the evidence. Universe: liquid US stocks. Rank by gross profitability, revenue and
  income growth, and low debt-to-assets. Boost the score on clustered insider buying.
  Buy only names trading above their 200-day average. Scale into positions and cap each
  one with the RiskManager.
- **S2 "Trend Rider" (swing, daily bars).** Time-series momentum and moving-average trend
  following across stocks and ETFs. Fully free data.
- **S3 "Intraday" (day trading). Jeff wants full capability: build it, test it, and deploy
  it only if it passes.** *Round 2 (2026-10-31): the auction-only overnight, month-end, and
  turn-of-month trials, plus a CLS-exit cost re-test, also fail at the §6 floor. Nothing
  graduates (research/topics/results-intraday.md → Intraday round 2).* *Status 2026-10-31: engine built; the Gao and noise-area trials all
  failed after costs (RESEARCH.md). Not deployed. A new hypothesis would need a new
  pre-registration.* Minute-bar engine with realistic intraday costs (≥2 bps per
  side plus close-auction slippage). Test the best-evidenced candidates on 2016–2022
  1-minute SIP bars (free): Gao et al. last-half-hour SPY momentum, the Zarattini
  noise-area filter, and any new candidates as research finds them. Same §6 bar (DSR,
  cost stress). A strategy that passes gets its own capital slice under the allocator.
  Live multi-stock intraday would need the $99/month SIP plan: ask Jeff only if a
  strategy passes.
- **Allocator: ✅ built** (`portfolio/allocator.py`, 2026-10-31). It splits capital across whichever strategies prove themselves. With B1 alone it's a pass-through until a second sleeve is admitted.

## 📋 Backlog

- [ ] **Hash-locked Python dependencies (security review #5, required before live).** Today `pip install -e .`
  installs the newest release of every dependency on every run, inside jobs that hold keys and a push token.
  Plan: `requirements.lock` (linux / py3.12, `--generate-hashes`), then `pip install --require-hashes -r
  requirements.lock && pip install --no-deps -e .`. Roll out to optional.yml first, then monitor `selftest`, then
  the trading jobs after a week of green runs. Refresh the lock weekly in its own commit. The Mac fallback venv
  follows the same lock.
- [ ] **Small security chores (review #6, #12):** `chmod 700 ~/alpha-bot/logs ~/alpha-bot-fallback`. When an action
  needs updating, change the pinned SHA and its `# vX.Y.Z` comment together (`tests/test_security.py` enforces
  SHA pins).

- [ ] **Build `scripts/forward_exam.py` before session 126 (2027-05-05)**: it implements
  `research/prereg/forward_exam_2026-11.md` §5–§8 exactly (research re-run on total-return bars, dividends
  added back to paper, block vol by SPY regime, B4 episodes, one-sided C test). Test it on synthetic data. It may
  not change any number. Then run the independent audit (CLAUDE.md §6) and take the single-shot verdict.

- [ ] **Needs review: research audit 2026-11 (intraday/alt-data/LETF/PDT; no config changed)**, from
  `research/audit/2026-11_literature_intraday_altdata_audit.md`. The authors of the overnight drift (Boyarchenko-Larsen-Whelan, NY Fed
  2026-07-01) report it has been ≈ 0 since 2021, and Lou-Polk-Skouras had been mis-cited, so **every slot4/slot7 sleeve grades C
  as an edge**. They remain valid as fill-cost and decay *measurements*. Follow-ups:
  (1) label lab sleeves "measurement only, grade C" in the lab digest and add a pre-stated decay chart;
  (2) build a multi-night sleeve type with a CLS exit, then run `research/prereg/draft_20261101_tlt_month_end.md` (Hartley-Schwarz
  month-end Treasuries, grade B) as one DEV exploration trial before it replaces slot7 `o_tlt`;
  **→ trial done 2026-11-01 (LAB-TME, `research/results/lab_tme_tlt_month_end.md`): exploration PASS** (DEV +33 bp/trade net,
  t 2.7, 7/7 years; PRE_DEV TLT 2002–15 +35 bp, t 3.5). The `o_tlt` reference lost −5.5 bp/night after costs. Still open: the
  engine change (multi-night lots per sleeve, CLS exit), a confirmation prereg that tests the auction-cycle alternative (the DEV
  effect sits on session T−2, not T), and then the slot7 swap at the next quarterly lab change;
  (3) adopt the audit's lab cadence: weekly = execution only (no rule/threshold/symbol changes, no P&L reading); monthly = scout
  and drafts; quarterly = at most one pre-registered sleeve change per lab;
  (4) don't re-propose R2I-2 QQQ on measured auction costs alone (its prior is now much weaker);
  (5) DatedGPT checkpoints are public, so a $0 point-in-time LLM exploration test is feasible.
  slot5: the LETF fee table in `data/levered.py` is conservative vs the issuers' current fees, so no rerun is needed.
- [ ] **Needs-review (literature audit 2026-11, `research/audit/2026-11_literature_strategy_audit.md`; no config
  change made):**
  - **slot2 `stmom_top500_long`:** Medhat-Schmeling never tested long-only or the top-500 long leg, and the
    0.62%/month net figure is a different (NYSE-median, 3×3) strategy; no out-of-sample replication exists. Keep it as
    learning only; never promote it on the paper's evidence.
  - **slot1 B1 `spy_voltarget`:** with a 1.0 cap, the literature supports drawdown control, not a Sharpe gain
    (Cederburg 2020; Harvey 2018 is uncapped); the "live = 0.75× backtest" haircut was unsourced. Judge B1 on max
    drawdown, worst month and time underwater vs SPY.
  - **slot5 `core_growth`:** vol-drag theory supports the de-levering design, but there is no live or peer-reviewed
    evidence for vol-targeted leveraged-ETF portfolios (grade C). In the G3 shadow test, track the real-vs-synthetic
    gap per fund (TMF and TYD ≈ 1 pp/yr in the data check).
  - **`quality_core` / `smallmid_composite` / any v2 stock sleeve:** plan on ≈ half the backtest return
    (Chen-Lopez-Lira-Zimmermann) and ≤ 20 bps/month net for composites (Chen-Velikov). The low-accruals leg is
    weak in the US since the 2000s (Green-Hand-Soliman).
- [ ] **Needs review (own-research audit 2026-11, no verdict changed):**
  - (a) **R7-1 `core_growth` (slot5) is evidence grade C.** Its PASS used windows seen while designing it.
    Before any live proposal, require its own forward paper record (G3) and a pre-registered forward bar.
    Don't cite the PRE_DEV PASS as validation.
  - (b) **slot1's role label `champion` overstates B1:** it failed holdout look #1 and its Sharpe edge is grade C
    (the drawdown edge is A). Consider renaming the role at the next config touch.
  - (c) **R2-1 STMOM has DEV evidence only on the v1 universe** (no EDGAR dead tickers). Re-run once on v2 as a
    `robustness` row if it is ever considered beyond learning.
  - (d) Scripts that print `vol_matched` SPA (`round4_trials.py`, `robustness_gates.py`, `round5_trials.py`,
    `round6_crash_only.py`, `round7_growth.py`) should add `vol_matched_rf` the next time they're touched.
  - ~~(c) R2-1 STMOM on v2~~ ✅ done 2026-11-01 (one `rerun` row; Sharpe 0.520 → 0.521, same FAILs;
    `research/results/r2-1_stmom_v2_rerun.md`).
  - ~~(d) `vol_matched_rf` in the round scripts~~ ✅ done 2026-11-01 (default via `validation.spa_vol_matched`;
    `research/results/registry_hygiene_2026-11.md`).
  - (e) `validation spa --strategies round1` (CLI default) fails in every mode: the family mixes 1993–2015 and
    DEV windows, so there are no common dates. Low priority; add a `--window` filter when the CLI is next touched.
- [ ] **DRAFT prereg (research scout 2026-11, not registered, not run):** `research/prereg/draft_202611_sector_rs_rotation.md`
  (industry momentum on 9 SPDR sector ETFs; prior: probably fails). Needs a working session to finalize and commit
  as a registration before any trial.
- [ ] **DRAFT prereg (research scout 2026-11, not registered, not run):** `research/prereg/draft_202611_lowvol_top500.md`
  (low-vol top-500 stock sleeve; prior: coin flip; two OPEN points inside). Same: finalize, register, then run.
- [ ] **Budget: after slots 7–9 merge**, add them to `optional.yml`'s intraday matrix (tests/test_budget.py fails until
  they match the trading slots) and check the first measured week in `ops/budget.json` (profile `source: measured`).
- [ ] **Budget: research rerun job** (`config/budget.yml` `research_rerun`, disabled): needs a runner-side copy of the DEV
  data caches before it can reproduce `research/trials.csv` returns hashes.
- [ ] **Budget option (not done, essential path):** the 13:50 UTC paper trigger re-runs all 5 slot jobs (~5 billed min/day,
  ~110/month) even when 12:50 completed. A one-job gate reading each slot's `last_completed` would cut it to ~1 min, but
  it would gate essential retries, so it stays off unless minutes get tight.
- [ ] **Workflows (latent):** `git add -A a b c` aborts entirely if any path is missing; the paper and slot-monitor commit
  steps rely on `alerts/` existing on paper-reports. The new budget steps add paths one at a time.
- [x] ~~**Report excess-of-T-bill Sharpe everywhere**~~ (done 2026-11-01, see Done).
- [ ] Fill `sharpe_excess` for the 161 registry rows without saved returns (older stock/intraday trials, monthly osap/deephist rows) only if a decision needs them: it takes deterministic `rerun`s, not new trials. (2026-11-01: the 171 rows *with* saved returns were backfilled; provenance in `research/trials_corrections.csv`.)
- [x] ~~Registered `core_portfolio` wrapper plus parity test~~ (done 2026-10-31, see Done).
- [ ] **Next:** holdout look #2 for R4-1 `core_portfolio` (pre-committed rule: Sharpe ≥ B1's − 0.10 and max
  DD ≤ B1's). The holdout CLI's default loader is the Alpaca top-500 universe, so check that its panels
  carry SPY/EFA/IEF/TLT/GLD/DBC/BIL, or pass a `loader` that builds exactly those (as B1's look used
  SPY+BIL), with `cash_symbol: BIL`.
- [ ] **Know before R3-2's holdout look:** R3-2's PRE_DEV Sharpe depends on its start date
      (0.817 from 2007-02-28, 0.679 from 2008-01-02, at 5 bps). The first 11 months, gold plus the
      H2-2007 bond rally, are worth about 0.14 of Sharpe. Its registered bars still pass. Future
      ETF preregs should name a start-date robustness check up front, and should report Sharpe in
      excess of T-bills next to the rf = 0 figure. Cash-heavy sleeves look better at rf = 0: R5-1's
      DEV edge over R3-2 shrinks from +0.15 to +0.03 net of T-bills.
- [ ] **Next:** registered `core_portfolio` wrapper plus parity test, then holdout look #2 for R4-1.
- [ ] **Next:** registered `core_portfolio` wrapper plus parity test, then holdout look #2 for R4-1. The robustness
  gates are ✅ PASS (Decisions, 2026-10-31), so the wrapper is the only thing left before the look.
- [ ] **Freakonomics exploration round** (research/topics/freakonomics-edges.md → Freakonomics-style): text-peer lead-lag, hype veto, opportunistic insiders, geographic lead-lag, Friday-8-K veto. One pre-registered trial each.
- [ ] **Freakonomics exploration round 2** (research/topics/freakonomics-edges.md → Freakonomics-style, items 4–5): geographic lead-lag, Friday/after-hours 8-K bad-news veto. One pre-registered trial each. Round 1 (items 1–3: text peers, hype veto, opportunistic insiders) is done and all three failed; don't re-run variants of them on DEV.
- [ ] Exploration follow-ups (new hypotheses, each needs its own prereg; none urgent):
  - **Merger arb, hold-to-close variant:** enter once when the spread is in band, exit only on
    completion or break (spread > cap), to cut X-MA's 16× turnover. Same deal list (`merger_deals.py`).
  - **Daily CEF NAV archive:** a small forward-only job saving Yahoo `X{T}X` NAVs (and the misses) so
    a survivorship-free CEF panel exists in a few years.
  - **X-MM confirmation:** only if a clean OOS window can be argued (holdout once, or forward paper).
- [ ] **Freakonomics exploration round** (research/topics/freakonomics-edges.md → Freakonomics-style): text-peer lead-lag, hype veto, opportunistic insiders, geographic lead-lag, Friday-8-K veto. One pre-registered trial each. Geographic lead-lag (FR-X4) ✅ run 2026-10-31: ❌ FAIL (see Done).
- [ ] **Freakonomics exploration round** (research/topics/freakonomics-edges.md → Freakonomics-style): text-peer lead-lag, hype veto, opportunistic insiders, geographic lead-lag, Friday-8-K veto. One pre-registered trial each. *Friday-8-K item done 2026-10-31 (E-FRI8K): not promising, no veto.*
- [ ] `trial_stats()`: apply the decided variance rule (daily-return rows only), and consider
  excluding intraday rows from the Sharpe variance. Right now DSR ≈ 0 for every strategy because
  intraday Sharpes (down to −2.6) blow up the cross-trial variance (research/topics/results-rounds2-3.md → Round 3).
- [ ] Holdout queue (ISSUES → Decisions, Round 4): B1, then R4-1 `core_portfolio`, then R3-2, C2, R3-1,
  each only if every earlier one fails. B1 failed look #1; R4-1 is now registered by name
  (`core_portfolio`) and runs in the virtual forward tests.
- [ ] `config/paper_slots.yml` still lists `b1_gold` under virtual `skipped` as "not implemented", but
  `b1_gold` is registered (`strategies/round4.py::B1Gold`). Decide whether to add it as a virtual
  forward test (needs SPY/GLD/BIL).
- [x] ~~1987 stress for R3-1 on VFINX~~: done in Round 4 rehearsals (`reports/stress/spy_carver.md`: −22.6%
  vs SPY −32.9%; not clean OOS since the FDM was estimated on 1981–1992).
- [x] ~~Correlation-1-day shock for multi-asset portfolios~~: done in the R4-1 robustness gates.
  `backtest/stress.py` takes per-symbol sizes (`shock_symbols` dict, `CORRELATION_ONE_DAY`, `per_day_sizes`);
  the core loses ~70% of SPY's loss on such a day (`reports/robustness/core_portfolio_gates.md`).
- [ ] Share counts: per-class counts for multi-class filers (V, BRK, GOOG/GOOGL) and 20-F filers
      (TSM, AZN, BP) are missing from companyfacts. Fixing that needs the filing's XBRL instance
      (dimensional facts). It matters for any future value-weighted or turnover signal.
- [ ] **Exploration: EDGAR event harness** plus the 8 unconventional ideas (research/topics/alt-data-behavioral.md → Unconventional). Start with the red-flag veto overlay and activist 13D drift.
- [ ] **Exploration (remaining):** ideas #3–#8 from research/topics/alt-data-behavioral.md → Unconventional (Wikipedia attention, tech links, 13F best ideas, merger arb, congressional leaders, CEF discounts). The EDGAR event harness (`data/events.py`, `backtest/events.py`) is built and reusable.
- [ ] **E-13D follow-up (needs new data, don't re-test on DEV):** activist 13D drift without the 13G exclusion looked real on DEV (+2.4% CAR60, t 2.6) but was only a sensitivity row. Options: a forward/paper log of new 13Ds (also the only way to test the Feb 2024 5-day rule), or a pre-registered spec if it ever becomes a holdout candidate. Improve filter precision first (exclude PE/VC sponsors with nomination rights).
- [ ] Event harness gaps: point-in-time CIK→ticker history for unmapped 13D subjects (36%), a delisting haircut in CARs, and keeping every full-text-search document per 10-K (only the first is checked now).
- [ ] Round 3 follow-ups (each pre-registered): holdout looks for R3-1 and R3-2 after B1's; a
  1987 stress for R3-1 on VFINX (the FDM was estimated on 1981–1992, so this is not clean OOS).
- [ ] **Exploration: EDGAR event harness** plus the 8 unconventional ideas (research/topics/alt-data-behavioral.md → Unconventional). Start with the red-flag veto overlay and activist 13D drift. (#3 Wikipedia attention and #5 13F best ideas done 2026-11-01: ❌.)
- [ ] Exploration E1 (LightGBM ranker vs composite, 1 trial) and E2 (ChronoBERT Lazy Prices 2.0). Specs are in research/topics/ai-ml-prediction.md → Frontier AI/ML.
- [ ] **GP and SUE implementation check** (DEV-only diagnostics, flagged by the OSAP sanity
      check: excess-return corr with the academic legs 0.16 / 0.17 vs ≥ 0.3 expected). Look at
      GP coverage (~57%), financials exclusion, SUE on NI vs EPS and the filing-date lag.
      *(SUE lag/EPS part answered by E-PEAD8K 2026-10-31: diluted EPS dated at the 8-K has a monotone but
      insignificant drift; XBRL EPS needs split adjustment (`data.events.split_factor`).)*
- [ ] `scripts/run_strategy_library.dsr_for` still uses its own (older) counting; switch it to
      `trial_stats()` next time that script is touched.
- [ ] **DSR variance is dominated by the intraday rows** (Sharpe −2.6 … +0.2), so DSR ≈ 0 for any
      daily ETF/stock trial. Revisit whether variance should be per search family (keep N global).
      Needs a written decision before the next DSR-based verdict.
- [ ] Exploration lead from the IC diagnostic: net issuance / A1 composite IC rises with horizon
      (t ≈ 2–2.5 at lags 3–6). A quarterly-horizon version needs a new pre-registration.
- [ ] **Execution vehicle (studied 2026-11-01 → research/results/execution_vehicles_2026-11.md; build before go-live):**
      decision: LIVE money trades SPY→**IVV**, EFA→IEFA, GLD→GLDM, BIL→SGOV (DBC→PDBC only in a taxable account);
      IEF, TLT, UPRO, TMF, UGL unchanged. Paper slots keep their current symbols (continuity); the swap is a
      pre-registered change at go-live (live starts in cash, so no switching sale). ≈ +11 / +10 / +5 bps/yr for
      B1 / core / growth. Needed: (1) an `execution/*` per-account `vehicles:` map (signal symbol → traded symbol;
      size at the traded fund's price, collar on its prior close; tests); (2) GO_LIVE G3/G7 note that live vs paper
      differ by the vehicle gap (≤ 15 bps/yr on the S&P leg); (3) re-measure spreads/auctions at go-live with
      `scripts/execution_vehicle_study.py --parts micro`. The B1 holdout is still evaluated on SPY as pre-registered.
- [ ] **R7-1 live blocker (≥ ≈ $100k): EFO and TYD are too thin** (ADV $0.2M / $0.7M, opening auction on 3 / 20 of
      30 sessions, 15–19 bp spreads; no same-multiple substitute; UST is thinner). Paper fills OPG at the first quote,
      so slot5's paper record will understate this. Any fix (e.g. unlevered IEFA/IEF + lower gross) is a strategy
      change and needs a new pre-registration before R7-1 can be proposed for live money above ~$100k.
- [ ] **Tax-aware backtesting** (`tax/` module: lot ledger, after-tax IRR vs SPY). Measure B1's tax drag. Build only if the account will be taxable.
- [ ] **Pro process upgrades** (research/topics/practitioner-lessons.md → professional quant funds):
- [x] ~~**Tax-aware backtesting**~~ ✅ 2026-11-01 `backtest/tax.py` (C6; see Done). Open follow-ups, each one a proposal:
      - pre-register the trade-changing tax tweaks (wash-safe re-entry, holding-period-aware band, December TLH) only if real
        money goes taxable at scale;
      - a HIFO-capable broker is needed for the lot-method gain (Alpaca is FIFO-only).
- [ ] **Pro process upgrades** (RESEARCH.md → professional quant funds):
      - `research/prereg/<id>.md` required before any trial, enforced by `log_trial`;
      - a plateau test (±25% neighbors);
      - ~~CSCV/PBO and a Harvey-Liu haircut~~ ✅ `backtest/validation.py`;
      - marginal-contribution admission for new sleeves;
      - ~~`research/deployments.csv` (sha, frozen params, kill rules)~~ ✅ 2026-10-31;
      - `monitor/` with HALT-SAFE, DEGRADE, and LOG tiers, a heartbeat, and PSI/KS input
        drift;
      - ~~a portfolio-level allocator (fixed risk budgets blended with Ledoit-Wolf inverse
        volatility, quarterly rebalance)~~ ✅ 2026-10-31 (`portfolio/allocator.py`).
      - `research/deployments.csv` (sha, frozen params, kill rules);
      - ~~`monitor/` with HALT-SAFE, DEGRADE, and LOG tiers, a heartbeat, and PSI/KS input
        drift~~ ✅ done 2026-10-31 (see Done). Follow-up: stock strategies must log their score
        inputs (`report["score_inputs"]`) plus a DEV reference before PSI runs on them;
      - a portfolio-level allocator (fixed risk budgets blended with Ledoit-Wolf inverse
        volatility, quarterly rebalance).
- [ ] Candidate diversifying sleeve: multi-asset trend (GTAA-5), tested on DEV *and* pre-2016.
- [ ] **Collared orders: verify on paper (first execute runs, from 2026-11-02).** Engine wiring is ✅ done
      (see Done). Check in the first reports: (1) Alpaca accepts OPG *limit* orders and pre-market fractional
      `day` *limit* orders (broker_status `accepted`/`new`, not `rejected`); (2) how paper fills a limit-on-open
      (research/topics/intraday-literature.md: paper fills OPG like an ordinary market order at the open; check fill price ≤ limit and
      fill time); (3) `collar_unfilled` rows only on real gap days. If fractional limits are rejected, switch the
      slot to `--order-style opg_whole` (and re-check G5 at $10k). Count G6 sessions from the first collared fill.
- [ ] **Before live (hook 8 scope): collared buys reserve buying power at the limit price.** A ~99%-of-equity
      entry at a 2% collar needs ≈ 101% of cash at the limit (slot1 dry run: $100,980 of limits vs $100,000
      cash). Paper's 4× margin buying power hides this; a cash account would reject the last legs. Options:
      size buys so Σ qty × limit ≤ cash + sells (≈ 2% idle cash on entry days), or send the fractional legs
      after the whole-share fills. Decide before G7.
- [ ] **Live mode code path (only after G1, before G7):** hook 8 in `docs/GO_LIVE.md` Part F
      (`--live`, `load_live_settings()` with `ALPACA_LIVE_*` names, `AlpacaLiveBroker`, four-lock check,
      position-value hard cap, cash-account check) plus a test that only `live-trade.yml` may reference
      `ALPACA_LIVE_`. Don't commit `live-trade.yml` before G1–G9. **Scope added by the scaling playbook
      (2026-11-01, GO_LIVE Part D.4/D.6):** replace the "cash account" check with an account-config check
      (`max_margin_multiplier == "1"`, `no_shorting`, `fractional_trading`); clip buys so Σ qty × limit ≤ buying
      power and let repair buy the rest; `active_cap ≤ capital_cap` in `config/live.json` (Claude may lower it).
- [ ] **Scaling-playbook follow-ups (2026-11-01, `research/results/2026-11_scaling_playbook.md` §7):**
      (a) verify on paper that pending sells don't count as buying power at `max_margin_multiplier="1"` (one paper
      account's setting changes: main session's call, account setting); (b) per-symbol order style (`day` limit
      instead of OPG) for thin legs (EFO, TYD) before R7-1 could trade real money; (c) **G5 vs the no-borrow mode**
      (B1's TE vs research is ≈ 45 bps under the clip fix, above G5's 30): for the Part B owner; (d) RESEARCH.md
      entries to add when it's restructured: Alpaca has no cash accounts (B), account-config fields (B), the
      2026-10 liquidity snapshot (A).
- [ ] Record B1's deployment row (kill rules from `reports/stress/spy_voltarget.md` p99 bands, BIL/SGOV cash)
      in `research/deployments.csv` when B1 goes to paper. Re-run `scripts/stress_rehearsal.py` with the
      deployed cash symbol first.
- [ ] Stress bootstrap sensitivity: 63- and 126-session blocks, or a stationary bootstrap. 21-session blocks
      understate multi-year bears (real 2000–02 B1 −44.9% is past the 5-year p99 of −43%).
- [ ] Lazy Prices data, phase 2 (optional; the 10-K signal failed R4-1, so this would be a *new* pre-registration): 10-Qs (same-quarter prior-year comparison; Part I Item 2 MD&A and Part II
      Item 1A need their own header rules), and 10-K/A handling.
- [ ] Cost stress test on every candidate: rerun at 2× and 4× the base slippage (10 and 20 bps); reject anything that only wins at 5 bps.
- [ ] Risk policy items not built yet: sector cap (SIC codes are now fetched in
      `data/stock_inputs.py`; today's SIC, not point-in-time).
- [ ] Stock-selection follow-ups (each one a new, counted trial): ~~SUE keyed to the 8-K Item 2.02
      date~~ (done 2026-10-31, E-PEAD8K: not promising; an 8-K-timed SUE using press-release EPS from
      the exhibit text would be a new confirmation pre-registration on forward/paper data only); GP coverage is only ~57% of the universe (many firms don't tag COGS/GrossProfit);
      share-class duplicates (GOOG/GOOGL, FOX/FOXA, UA/UAA, LBTYA/K) can both be held.
- [ ] **Pro-level reliability suite**, required before paper trading runs unattended:
      property-based tests (`hypothesis`) for engine and risk invariants (cash ≥ 0, caps
      never broken, no leverage), deterministic replay tests, failure drills (API down,
      partial fills, missing or stale data), and broker reconciliation.
      *Progress 2026-10-31:* ✅ property suite (`tests/property/`) and golden-master replay
      (`tests/replay/`) for the backtest/risk/research/data modules. 🔲 Failure drills and
      broker reconciliation belong to the execution layer and are **owned by the execution
      agent** (`execution/alpaca_broker.py`, `rebalance.py`, `safeguards.py`, `live.py`).
- [ ] Rebuild `data/cache/fundamentals_panel_dev.pkl` (and anything derived from it) after the
      `fundamentals_panel` staleness fix merges: the cached copy has stale values in 3,519 of
      91,449 rows (478 tickers) that `fundamentals_as_of` would have NaN'd.
- [ ] **Paper shadow test:** a daily job compares paper fills and equity with the
      simulator's prediction for the same days, then reports tracking error.
- [ ] Risk policy items not built yet: sector cap (needs SIC codes from EDGAR) and
      volatility targeting (strategy library).
- [ ] **Reliability suite, rest:** property-based tests (`hypothesis`) for engine, rebalance and
      risk invariants (cash ≥ 0, caps never broken, no leverage), and deterministic replay tests.
      Failure drills and reconciliation are done (`tests/test_execution.py`).
- [ ] **Live inputs speed-ups (optional):** the warm monthly run spends ~60 s fetching 3–4 years of
      raw + adjusted closes for split detection; caching those rows per month-end (they're
      immutable) would cut it. A cold build is ~5–15 min, once.
- [ ] **Virtual forward tests, follow-ups:** FRED VIXCLS lags 1-2 sessions, so `spy_vixtarget`'s
      virtual decisions are processed late (still causal: data ≤ t, fill at the open after t). A
      same-day VIX source would be needed before it could ever run on a paper slot. Add `b1_gold`
      (not implemented). `stmom_top500_long` and `quality_core` have live inputs now
      (`data/live_inputs.py`), but `execution/virtual.py` needs an explicit symbol list: it would need the
      monthly top-500 universe and a `fundamentals:` field per virtual entry (or run them on a paper slot).
- [ ] **First execute run check:** confirm Alpaca accepts pre-market fractional `day` orders (now *limit*
      orders on all slots; see "Collared orders: verify on paper" above). If not, switch the workflow to
      `--order-style opg_whole`.
- [ ] **Monitoring follow-ups:**
      - set up the scheduled maintenance agent that reads `health.json` and `alerts/open/`;
      - the monitor can't detect its own missed runs. The maintenance agent should check that
        `health.json` → `day` is ≤ 3 days old;
      - in a public repo GitHub disables cron workflows after 60 days without repo activity. The
        maintenance agent must keep the repo active or re-enable them;
      - the equity "unexplained move" check uses close-to-close returns of end-of-day holdings,
        so on trade days it's approximate (the 3% bound allows for this);
      - after the first week, confirm `runs.log` carries `run=<id>`.
- [ ] Review the shadow-test tracking error after ~20 paper sessions. It must be small and
      explained before any live proposal (CLAUDE.md §4).
- [ ] **Next: S1 Quality Compounder.** The EDGAR adapter is done (`data/edgar.py`). Next are the screen and the backtest on a point-in-time universe.
- [ ] Universe survivorship: find a source of pre-2018 delisted small/mid-cap tickers (e.g. EDGAR
      CIK→ticker history) to close the gap documented in research/topics/survivorship-universe.md → Alpaca historical universe data.
- [ ] Survivorship follow-ups (after `data/delisted.py`):
      - wire `delisted.end_reason()` into `backtest/delisting.py` (owned by the backtest agent) so
        EDGAR bankruptcies get the haircut;
      - decide when research switches its default from the original universe to `load_universe(tag="v2")`;
      - fix `_NOT_COMMON` rejecting MLP "Common Units" (ET is missing after 2018-10);
      - bank-only registrants (FRC, SBNY) and same-ticker bankruptcy emergences (CHK 2021) are still
        invisible (research/topics/survivorship-universe.md → Survivorship).
- [ ] Paper-trading loop against the broker's paper account.
- [ ] Paper-trading loop against the broker's paper account. For any insider signal, its daily job should call
      `form4_live.load_insider_trades_live(as_of=today)` pre-open (D's index is posted about 10 pm ET on D), keep
      `lag_days=1`, and alert if the latest cached index day is more than 1 business day old.
- [ ] Risk manager: caps, daily loss limit, kill switch.

## 🐛 Known Bugs

- [ ] **Needs-review (chaos drills 2026-11-01, `execution/*` not edited by the drill agent):**
      1. **A corrupt day-lab state blinds its monitor.** `execution/daylab.load_lab_state` (`daylab.py:378-384`)
         raises on a truncated/garbage `state/<lab>/daylab.json`, and `run_lab_monitor` (`daylab.py:1054`) calls
         it before anything else, so `daylab monitor` exits 1 and writes **no** `health/<lab>.json`. Trading is
         safe (the lab's `run` also raises before touching the broker: fail closed), but nothing heals and
         `combined` only shows a LOG "monitor_missing" for the lab. Repro: `mkdir -p /tmp/lab/state/slot4 &&
         echo '{"version": 1, "strat' > /tmp/lab/state/slot4/daylab.json && PYTHONPATH=src .venv/bin/python -m
         alpha_bot.execution.daylab monitor --slot slot4 --root /tmp/lab` → `JSONDecodeError`, no health file.
         Suggested: catch it in `run_lab_monitor`, write health with a HALT_SAFE `state_unreadable` finding (and
         the HALT_SAFE flag), like `monitor/run.py` now does with `records_unreadable`.
      2. Same pattern, lower impact: `execution/state.load_state` and `execution/virtual.load_ledger` raise on a
         corrupt file (engine: status `error`, no orders, the run-error streak escalates to HALT_SAFE: correct;
         virtual: per-strategy error). No auto-repair from git history; a maintenance agent has to restore the
         file (`git log -p -- state/<slot>/<strategy>.json` on paper-reports). Decide whether that stays manual.
      Drills that passed on the engine (no change needed): GitHub's late run after a fallback trade places 0
      new orders ("already submitted"); the next day trades with no duplicate client id; calendar API down →
      0 orders; DST-switch days (2026-11-02, 2027-03-15) trade once on the in-window cron and no-op on the
      other; early-close day trades normally; a broker clock past 09:25 ET → 0 orders.
- [ ] **Pre-flight review 2026-11-02, open items** (`reports/preflight/2026-11-02_review.md`; the critical ones
      and follow-ups a/b are fixed, see Done):
      - **H1: FIXED 2026-11-01** (never borrow; see Done).
      - **H2. Lab: winter partial OPG exits.** In EST no lab run happens between the open and 14:20. A paper
        partial OPG exit is held for ~5 h, sold at market (`held_past_open`), and blocks that day's entries
        (`not_flat`, because state isn't refreshed after the sell). Fix:
        - add cron `45 14 * * 1-5` to `daylab.yml` (~2 min/weekday);
        - refresh orders and positions between `exits()` and `entries()`.
      - **M3, M4: FIXED 2026-11-01 in the monitor** (see Done). Still open for the workflow owner: pass the
        failed node ids to the monitor (`--tests-failed`), otherwise every pytest failure stays DEGRADE.
      - **M5. GitHub vs fallback push conflict: the loser's state is discarded.** Orders are safe (ids, M2
        fix). Rare (GitHub ≥ 22 min late).
      - **M6. Equity-sanity "explained" return ignores entry timing.** It uses close-to-close returns, while
        positions bought at the open earned only open-to-close. This could set a false HALT_SAFE on a slot5
        fill day with a > 3% gap.
      - **Low:**
        - the account pin fails open when `account_number` is missing;
        - a held run isn't retried at 13:50;
        - slot6 rebalance traffic is near the 200 calls/min rate limit (429s are retried).
- [ ] **Coverage audit 2026-11 findings in files this audit could not edit** (`execution/live.py`,
      `execution/alpaca_broker.py`; details and fixes in `reports/quality/coverage_2026-11.md` → Open findings):
      1. `live.py:327-332` `kill_switch()`: an unrecognized `ALPHA_BOT_KILL_SWITCH` value (`true`, `1`, `stop`)
         returns None **and** masks a `KILL_SWITCH` file, so the switch fails open. Fix: any other non-empty value
         = `halt`. Test ready: `tests/test_order_path_gaps.py::test_unrecognized_kill_switch_value_fails_closed`
         (xfail until fixed). The day-trade lab uses the same function.
      2. `alpaca_broker.py:173-189` `get_orders` paging uses `until = min(submitted_at)` of a full page: orders
         sharing that boundary timestamp beyond the page can be skipped (reconciliation could miss an unknown
         order), and a page of 500 identical timestamps never advances. Only matters above 500 orders per window.
      3. `alpaca_broker.py:155-166` transient-retry loop: a `BrokerError` from the confirming look-up after a
         network error has no status code, so it is treated as permanent and raised at once instead of retried.
         Safe (the engine looks the id up again), just less resilient.
- [ ] **Needs review: cross-source data check 2026-11 (Alpaca vs Yahoo)** (`research/results/data_crosscheck_2026-11.md`,
      `scripts/data_crosscheck.py`). Live data (last 30 sessions, 195 symbols) is clean; nothing blocks trading. Not
      re-run, no loader changed. Defects found in the Alpaca research data, by impact:
      1. **Alpaca stock panels** (`universe_top500`, `top500v2`, `top2000v2`): adjusted bars ignore most spin-offs (9 of
         14 in Alpaca's own feed: PFE, BDX, IP, O, ZBH, FNF, FBIN, LGND, BAM; plus unlisted MRK, IBM, BGC −38%), some
         stock-dividend factors are wrong (SAN 2020-11-12 +58.5%, CLAR, ZYXI), and two fake ~−90% days survive
         `reconcile_adjusted` because raw agrees (BHVN 2022-10-04 ticker handoff, UHAL 2022-11-10 UHAL.B distribution).
         Book-level effect likely < 5 bp/yr for top-500 books, unknown for SM-1. **Affected registry rows (97; file line
         numbers in `research/trials.csv`, header = line 1):** momentum_12_1 2-4; quality_core/plus/plus_mom (incl. lazy-excl, hype-veto)
         24-26, 126-131, 222-233, 265-266, 366-371, 452; best_A_voltarget 29, 32, 136, 137; devleg_* 59-65; lgbm_ranker /
         ml_feature_composite 90-95; stmom_top500_long 138-140, 445; lazy_prices 196-197; wiki 234-238; E13D/EVETO
         261-264; insider 267-268, 277, 330-331; text peers 360-364; hype veto CAR 365; geo 403-408; 13F 409-413;
         8-K 416, 420-423; **SM-1 smallmid_composite 417, 418, 451, 454 and EW band 419** (highest priority: BHVN/UHAL
         are band names). Fix first (spin_offs/stock_dividends from the feed + a Yahoo-ratio patch, ticker-handoff
         cut), rebuild panels, then re-run A1, R2-1 and SM-1 as `kind="rerun"`.
      2. **Alpaca daily closes are sometimes late off-exchange prints** (TRF/ADF trades reported 16:00–16:08 with
         non-last-sale conditions; EWA 2019-03-06 condition H at +10%; SPY 2020-03-12 255.24 vs official 248.11).
         Affects B1-family rows on SPY+BIL (27-36, 132-135, 141, 185-194, 453): 5 days in Mar 2020 with ±1.8-2.7%
         return errors that cancel within 2 days but enter the 20-day vol. Probably immaterial; size it (swap the
         five closes, `kind="rerun"`) before any B1 live proposal. Fix: prefer the official close when the daily
         close is > 0.5% from the last regular-hours minute.
      3. ETF dividends Alpaca missed or double-applied (DBC +21 bp/yr, TMF −25, SPY −15 already patched in the
         benchmark). The ETF research used Yahoo, so none of its 265 rows is affected.
      The new LOG-tier monitor check `data_crosscheck` (held symbols vs Yahoo after every close) catches new cases.
- [ ] **Needs review: research audit 2026-11 (data/broker/ops), code assumptions vs Alpaca docs**
      (`research/audit/2026-11_data_broker_ops_audit.md`). Nothing blocks the 2026-11-02 runs, and no code was
      changed. Ordered by risk:
      1. `src/alpha_bot/monitor/heartbeat.py:104-110` `cancel_stale_own_orders` cancels **every** open
         own-prefix order whenever `clock.is_open` is false, and `monitor/run.py:150-151` calls it on any
         `write` run. The 16:30 ET schedule is safe. A monitor or fallback run **before the open** (manual
         dispatch, a re-run, a badly delayed job) would cancel that morning's OPG and `day` orders. Fix: cancel
         only when now ≥ today's session close (or the order was submitted before today's open). Add a test.
      2. Paper accounts have `shorting_enabled: true` and account config `no_shorting: false` (probe, slot1).
         Only our pre-trade validation prevents a short (an oversell from a stale position view would open
         one). Setting `no_shorting=true` through `PATCH /v2/account/configurations` is a broker-side
         backstop. It's an account-settings change (CLAUDE.md §3), so the main session decides.
      3. ~~Partial fills counted as collar misses~~: fixed 2026-11-01 (pre-flight review). The rows now carry
         `kind` = `zero_fill` | `partial_fill`; only zero fills count towards the alert.
      4. ~~Duplicate-id detection relies on the 422 text~~: fixed 2026-11-01 (pre-flight review). Every rejection
         now looks the client id up first; the text is only a fallback.
      5. Never change the fractional leg to `notional`. Outside market hours Alpaca rejects a notional sell
         after another sell of the same symbol (orders doc). The qty legs used today are allowed.
- [ ] **Holdout looks #1/#2 may have started flat for a few sessions (unsized).** `holdout.run_holdout` had the
- [x] *(Resolved 2026-11-01: sized by the erratum in research/topics/results-audit-holdouts.md → "Erratum (2026-11-01): holdout looks #1 and #2
      recomputed"; verdicts unchanged, holdout_log.csv untouched. Confirmed by the own-research audit.)*
      **Holdout looks #1/#2 may have started flat for a few sessions (unsized).** `holdout.run_holdout` had the
      no-initial-decision bug fixed 2026-11-01 (see Decisions). B1 (look #1) would have held nothing from
      2023-01-03 until its first exposure change in 2023. The core (look #2) would have held nothing until its
      first sleeve change or month-end decision, which comes by 2023-01-31 at the latest. SPY rose in January
      2023, so any effect biased both looks *against* the candidates. Not sized: sizing it needs 2023 data,
      which the R6-1 task forbade. **Claude-main:** decide whether a corrected recomputation (with the same rules
      and the verdicts unchanged unless they flip) is worth logging as an erratum, not as a new look.
- [ ] **Low priority (no live strategy holds these yet):** Alpaca adjusted bars for **XLF** ignore the
      2016-09-19 XLRE spin-off (a fake −17.8% day; DEV CAGR −282 bp/yr vs Yahoo), and **EWA** has a bad
      2019-03-06 print (+10.0%, then −9.3%). `data/corporate_actions.py` only repairs splits. Fix (a
      spin-off factor from Alpaca's corporate-actions feed, or a Yahoo-ratio patch like
      `benchmark.patch_missing_distributions`) before any Alpaca-based backtest or live path trades
      XLF or EWA. Found by `longhist_checks.py crossval --symbols … --fetch` (research/topics/long-history-data.md → Long price
      history).
      XLF or EWA. Found by `longhist_checks.py crossval --symbols … --fetch` (RESEARCH.md → Long price
      history). *Root-caused 2026-11-01 (`research/results/data_crosscheck_2026-11.md`):* XLF = spin-off ignored
      (no spin-off record in Alpaca's feed) plus 2016 dividends applied 2-4×; EWA = a 16:00:00.58 FINRA TRF print
      at 23.52 with condition H (price variation) taken as the daily close (last regular trade 21.42).
- [ ] **Low priority (noise, not bias):** Alpaca's daily closes differ from the official close on
      volatile days (e.g. SPY 2020-03-12: 255.24 vs 248.11). Note it when an edge vs SPY is under
      ~0.2%/yr. (The cache-overwrite, BIL-split and SPY-dividend bugs were fixed 2026-10-31; see Done.)

## ✅ Done

- 2026-11-01: **Paper-week rehearsal findings fixed** (branch `worktree-agent-a70a54e6bf0755f23` merged:
  `execution/fake.PaperFillModel`, `tests/test_rehearsal_*.py`; every strict xfail there now passes, markers
  removed; the three files are in the self-test's trading-critical set).
  - **H1 (wider: cash-bound days, fills at the ask)** and **F2 (buys funded by same-auction sells)**: both fixed
    by the never-borrow clip below. New buys are budgeted at their LIMIT against cash already in the account
    (which includes only sells that have FILLED) × (1 − 0.5%). **Behaviour change:** on a rotation day the
    buys funded by that morning's sells wait one run (the next run's repair buys them once the sells have
    filled). One-day lag accepted: far cheaper than margin plus a HALT_SAFE. **Follow-up (not done):** the
    shadow simulator (`execution/shadow.py`) and `backtest/small_account.py` should model the same lag
    (`sells_fund_buys=False` already exists in the small-account sim), or paper-vs-sim tracking will show it
    on rotation days. Tests: `test_cash_bound_rebalance_never_overdraws_or_halts`,
    `test_gap_up_bootstrap_never_overdraws_cash_or_halts`, `test_rotation_with_a_partial_sell_never_borrows`.
  - **F3.** A small overdraft (cash between −$1 and −2% of equity) is LOG `cash_overdraft`, not HALT_SAFE. Any
    overdraft makes the engine's next run a sell-only `raise_cash` run (`rebalance.raise_cash_plan`: whole-share
    OPG sells of the largest holdings, sized at price × 0.95, to cash ≥ 0.5% of equity). It runs even under a
    monitor hold and on reconcile-only days. The target trade then resumes as a repair. Only an overdraft
    above 2% is `equity_sanity` HALT_SAFE, and that hold clears by itself once cash is back ≥ 0 (2 clean
    checks). Tests: `test_h1_hold_clears_once_the_engine_can_repair`, `tests/test_bp_clip.py::test_small_overdraft_is_log_and_the_next_run_raises_cash`,
    `::test_large_overdraft_halts_but_the_held_engine_still_raises_cash`.
  - **Pre-market fractional rejection (audit risk #1).** A 4xx rejection of a fractional (`f`) leg no longer
    stops the submit loop. The other legs are still sent, the run is `ok` (with a note), and the slot goes
    whole-shares-only for the rest of that fill day (`state.whole_only`; later fractional legs are deferred).
    No run_error, so no DEGRADE. Tests: `test_premarket_fractional_rejection_keeps_the_whole_share_legs`,
    `..._does_not_escalate_to_a_hold`.
  - **F1, racing runner and clip.** Legs the clip cut or dropped are recorded in `pending.deferred` and are
    never sent later that fill day. A runner that finds this fill day's orders at the broker that its own
    state's pending record doesn't know (a stale checkout or a lost push) submits no new legs: it defers them
    to the next run's repair. So a race can never add an order the other runner's state doesn't know. Tests:
    `test_racing_runner_with_a_bp_clip_submits_no_extra_leg`,
    `tests/test_rehearsal_week.py::test_monday_racing_runner_on_a_stale_state_submits_nothing_new`.
  - **M4**: `test_monitor_before_the_mornings_run_does_not_halt` (fixed above).
- 2026-11-01: **Merge review MR-1 / MR-3 / MR-6 / MR-7 fixed** (`reports/preflight/2026-11-02_merge_review.md`;
  the pinned tests in `tests/test_review_merge_2026_11_01.py` lose their xfail marks and now pass).
  - **MR-1.** `ops/budget.py`: the guard never skips the self-test while any `state/<slot>/DEGRADE` on
    paper-reports lists a `selftest_*` alert, or is unreadable (`GitHub.selftest_holds`, one listing request +
    one per slot; `decide(selftest_hold=)`; on API trouble it runs the self-test). Cost: ~4 min/day only while
    such a hold is open. Together with M3's stale-clear this means a self-test hold can't outlive the fix.
    Test: `tests/test_budget.py::test_selftest_runs_whatever_the_tier_while_a_selftest_hold_is_open`.
  - **MR-3.** `execution/live.py`: zero and partial collar fills count together in
    `state["collar_unfilled_runs"]`; above `collar_miss_alert_after` the engine raises "collared orders not
    fully filled on N consecutive runs" (LOG via `engine_alerts`; the zero-fill "persistent gap" alert is
    unchanged). A repair after a *partial-only* shortfall (`last_target.partial_only`) doesn't use the
    `max_retries` budget; it counts in `last_target.partial_repairs`, capped at `PARTIAL_REPAIR_LIMIT` = 6. When
    repairs are exhausted with the trade still incomplete, one alert says so ("repairs exhausted";
    `last_target.exhausted_alerted`), also on light-run slots. Tests:
    `tests/test_review_merge_2026_11_01.py::test_mr3_persistent_partial_fills_on_a_monthly_slot_raise_an_alert`,
    `::test_mr3_repairs_exhausted_raise_an_alert_once`; `tests/test_execution_collar.py::test_paper_partial_fills_are_not_reported_as_collar_misses`
    updated (no "persistent gap" alert, but the streak alert after 3 runs).
  - **MR-6.** The clip keeps any whole-share quantity whole on every non-fractional leg (not only opg/cls).
    Test: `::test_mr6_clip_keeps_whole_share_day_legs_whole`.
  - **MR-7.** The cost-log quotes are fetched before the final OPG-window clock check, so a slow quote API
    makes the run abort cleanly instead of submitting late. Test: `::test_mr7_cost_log_quotes_are_fetched_before_the_last_clock_check`.
  - **Found on the way (hypothesis, randomized default profile):** `safeguards._is_clean_split` was asymmetric
    (one-sided 0.1% tolerance; 1:12 listed but not 12:1), so `test_prop_execution.py::test_reconcile_is_symmetric_and_halts_iff_mismatch`
    failed on some seeds: a trading-critical self-test failure, i.e. a random DEGRADE of every slot. Now a
    log-distance tolerance on a reciprocal-closed ratio set (12:1 added); a zero/denormal ratio is never a split.
    Test: `::test_reconcile_split_tolerance_is_symmetric_at_the_edge`.
- 2026-11-01: **Pre-flight H1 / M3 / M4 fixed** (`reports/preflight/2026-11-02_review.md`; tests first).
  - **H1, never borrow (decision: Claude-main, sizing).** The buying-power clip now budgets new buy legs at
    their LIMIT against `min(broker order buying power, cash for buys)` × (1 − 0.5%), on every slot and any
    margin multiplier. Cash for buys = account cash (already includes sells that have *filled*) − capital-cap
    offset − what this fill day's open buys at the broker can still spend. Unfilled sells count for nothing: a
    collared sell can miss while the buys fill. A collared buy fills at or below its limit, so cash can't go
    negative on any gap inside the collar, and the monitor's `equity_sanity` HALT_SAFE can't fire from it.
    Clipped legs: fractional first, then whole pro rata; the trade stays incomplete and `repair` buys the rest
    on the next run. **Behaviour change:** every all-in collared buy (Monday's bootstraps, full-cash
    rebalances) is now clipped by ~1.5% of equity (slot5 ~4.5%) and finished by Tuesday's repair; on rotation
    days, buys funded by same-morning sells wait for the next run. Market-policy and partial-cash days are
    unchanged (identical orders). Reason: a small one-day cash drag is cheaper than a 2-session HALT_SAFE and
    any margin use. Tests: `tests/test_bp_clip.py::test_gap_up_inside_the_collar_never_drives_cash_negative`
    (multiplier None/1/4, +1.5% gap, no negative cash, no HALT finding, repair to > 97.5%),
    `::test_without_the_cash_term_multiplier_4_gap_up_borrows` (reproduces H1),
    `::test_cash_term_nets_open_buys_already_at_the_broker`,
    `::test_market_policy_days_are_unchanged_when_the_clip_does_not_bind`,
    `::test_ample_order_buying_power_never_binds_only_cash_does` (replaces the old "no-op at multiplier 4" test,
    which encoded the bug); `tests/test_execution_collar.py` adjusted for the dropped fractional leg.
  - **M4.** `run_monitor` treats a session day as not evaluable before its close (broker calendar close, else
    16:00 ET; clock = `MonitorConfig.now`, else the broker clock, else the wall clock): no heartbeat, no broker
    fill/equity checks, no clean checks counted, `today.pre_close = true`. A morning dispatch can no longer open
    `missed_run` HALT_SAFE or set RESYNC. Tests: `tests/test_monitor.py::test_monitor_before_the_close_never_declares_todays_run_missed`,
    `::test_monitor_after_the_close_still_catches_a_missed_run`.
  - **M3.** (1) Stale self-test: when the self-test was skipped (no `--tests-rc` / `--dryrun-rc`, e.g. the budget
    guard), an open `selftest_tests` / `selftest_dryrun` DEGRADE whose last failing result is ≥ 2 sessions old
    (`SELFTEST_STALE_SESSIONS`) clears, logged as `clear_stale_selftest` in selfheal.log. A stale result can hold
    trading for at most 2 sessions instead of a week (AMBER) or a month (RED); the engine's own pre-trade checks
    still run every day. (2) Scope: only failures in the explicit trading-critical test set
    (`monitor/selftest.py::TRADING_CRITICAL`: tests of execution/, risk/ and core types, data/live*, and the
    monitor's tiers/flags/run) DEGRADE. Other failures (research, dashboard, ops/fallback, budget, backtests) are
    LOG `selftest_tests_other`. A pytest failure with no node ids (crash, timeout, or the workflow not passing
    ids yet) stays DEGRADE, because it can't be shown harmless. A guard test fails if a test file importing a
    trading module is in neither `TRADING_CRITICAL` nor `REVIEWED_NON_CRITICAL`. New CLI flag
    `--tests-failed "<ids>"` or `@pytest.log`. **Workflow follow-up (not done here, workflows are owned elsewhere):**
    monitor.yml's selftest job should output the `FAILED`/`ERROR` ids and pass `--tests-failed`; the budget-guard
    fix from the review (run the self-test while a `selftest_*` alert is open) is done too (MR-1, above). Tests:
    `tests/test_monitor.py::test_selftest_failure_outside_the_trading_path_is_log_not_degrade`,
    `::test_selftest_degrade_clears_when_stale_and_the_selftest_was_skipped`,
    `::test_trading_critical_test_set_is_explicit_and_complete`.
- 2026-11-01: **Coverage audit of the order path + risk-ranked tests** (`reports/quality/coverage_2026-11.md`).
  Line+branch coverage measured per module (combined 80.8% → 82.3%; order path e.g. alpaca_broker 51 → 82%, rebalance 91 → 97%, monitor CLI 0 → 87%); uncovered code ranked by risk
  and the top branches tested: property suites `tests/property/test_prop_{execution,monitor,slots,budget,fallback,
  holdout}.py` (planner never levers/shorts/oversells and always passes its own safeguard, client ids unique per
  (day, slot, strategy, symbol, side, leg), reconciliation symmetric + clean splits, state round-trips, alert tiers
  never downgrade / resolve only after enough evaluated clean days / flags follow alerts, any slot-file edit parses
  safely or raises `SlotConfigError`, essential jobs always run and the guard CLI never fails, fallback runs only
  missing keyed in-window jobs with an allow-listed env, nothing published after DEV survives clipping), plus
  `tests/test_order_path_gaps.py` (stale open orders, 4xx/5xx/429/duplicate submit errors, broker-side rejection,
  pre-submit clock re-check, frozen-weight abort, capital cap, kill-switch file; Alpaca adapter on a fake client) and
  `tests/test_daylab_gaps.py`, `tests/test_monitor_cli.py` (the per-slot monitor CLI, 0% before). Bugs fixed (each with a regression test):
  1. `execution/rebalance.py`: a full exit of a 7+-decimal fractional position rounded its `day` leg **up**
     (1.9609375 → 1 + 0.960938 shares) and `floor(q + 1e-9)` turned 2.999999999 into a 3-share OPG sell: both sell
     more than held, which Alpaca rejects, so the exit never completes. Remainders now truncate; full exits send
     the exact remainder.
  2. `execution/rebalance.py`: buys were budgeted against *planned* sell proceeds, including sub-$1 fractional sell
     remainders the planner then drops, so a fully invested account produced plans `check_orders` aborted as
     leverage (every run, → safeguard-abort streak → HALT_SAFE). Sell legs are now emitted first and buys budgeted
     against them.
  3. `execution/daylab.py`: an exit whose submission raised after the broker accepted it was stored as `error`
     and never looked up again; the 09:15 retry sold the same lot again under a new leg id (double sell; the paper
     accounts allow shorting). `_submit` now confirms by client id after an error and `refresh_orders` re-checks
     `error`/`not_found` orders of the last week.
  4. `ops/fallback.py`: `plan()` covered only the **first** lab slot, so slot7 had no fallback (its lots would be
     held past the open if Actions missed the morning). Every lab slot is planned now.
  5. `execution/slots.py`: malformed values (`collar_pct:` empty, `initial_equity: null`) escaped as `TypeError`;
     `virtual.slippage_bps: .nan` passed the ≥ 5 bps floor; a non-positive `initial_equity` was accepted. All are
     `SlotConfigError` now.
  6. `backtest/research.py` (hardening): `_clip_obj` kept rows of a period-indexed frame whose `filed`/`accepted`
     date is after the DEV end (a Q4-2022 10-K filed in Feb 2023). Such rows are now dropped too. No effect on a
     point-in-time strategy; closes the gap for one that isn't.
  Open (in `execution/live.py` / `alpaca_broker.py`, owned by another agent): see Known Bugs → "Coverage audit
  2026-11 findings".
- 2026-11-01: **CG-1 congressional leaders' disclosed purchases (exploration, DEV 2016–22): ❌ FAIL, 8 of 9 bars.**
  Pre-registered (`research/prereg/explore_congress_leaders.md`, commit 39d4194; Amendment A d848342, both before any
  return), run once; 7 registry rows (N = 393). House only: 4,066 e-filed PTR PDFs parsed (scanned PTRs, ≈ 17–40 %
  of filings by year, not parsed; 2012–14 index has no PTRs); leadership roster (Speaker, leaders, whips, committee
  chairs/ranking) from the GPO Congressional Directory, 114th–117th. Leaders' purchases in the PIT top 1,000, bought
  at the open after the filing date: net CAR₁₂₆ +0.18 % (t 0.26, n 761); all members +0.08 %. Portfolio Sharpe
  (x T-bill) 0.57 vs SPY 0.63, 3-factor alpha +0.8 %/yr (t 0.39). Not worth a confirmation prereg. Results:
  `research/results/explore_congress_leaders.md`; topic `research/topics/alt-data-behavioral.md`. Notes: **Senate
  eFD skipped** (needs an in-session legal attestation an agent shouldn't give); **5 U.S.C. app. § 105(c)** forbids
  using these reports "for any commercial purpose" (news media excepted): if a congressional signal ever came up
  for live money, that's a legal question for Jeff first. Hosts for a cloud allow-list: `disclosures-clerk.house.gov`,
  `www.govinfo.gov`, `api.govinfo.gov`. New: `data/congress.py`, `scripts/explore_congress.py`,
  `tests/test_congress.py`, optional extra `pdf` (pypdf).
- 2026-11-01: **Security review + hardening** (`reports/security/2026-11_review.md`, campaign agent D6). Verified:
  - no Alpaca or FRED key, or key-shaped string, anywhere in the git history (all branches + paper-reports), the
    logs, the fallback dir or the reports (checked against the real `.env` values, names only);
  - `.env` is mode 600;
  - cross-slot key isolation holds in every workflow and in the fallback.

  Fixed:
  - research-run.yml split into a read-only `research` job (no persisted token; keys only for `alpaca_universe`
    preregs; must be dispatched on the research branch) and a push-only `publish` job that runs no branch code;
  - dispatch inputs (`slot`, `weekly`, `phase`, `cost`) and step outputs moved out of `run:` into env vars
    (script injection);
  - per-job least-privilege permissions in every workflow (default `contents: read`);
  - all 38 action references pinned to commit SHAs;
  - `Settings` repr hides keys;
  - `.gitignore` covers key files.

  New `tests/test_security.py` keeps all of this in place. Still open:
  - "whoever can push to `main` gets every key", accepted for paper. For live: GitHub Pro + `live` environment
    on a PR-only `live` branch + no live keys on the Mac (GO_LIVE Part C additions; Needs Jeff);
  - hash-locked dependencies (Backlog).
- 2026-11-01: **Research knowledge base restructured** (Jeff-approved size cap, Decisions 2026-11-01). Docs + gate only:
  no trial, holdout, strategy or slot touched. RESEARCH.md 359,813 → ~22k chars: research quality standard (verbatim),
  25 graded one-line current conclusions with links, evidence per paper slot (9 slots), backtest-results table, open
  questions, Index of topic files with last-reviewed / re-verify-by dates, pruning rules, a max-10-line "What's new".
  All 30 old sections moved **verbatim** into 23 files under `research/topics/` (each ≤ 33k chars, header block: Last
  reviewed, Re-verify by, Grade summary, Related slots). Merged: the two Freakonomics sections, the two survivorship
  sections, strategy evidence + stock-selection + timing review (+ the 2026-11 scout), EDGAR + Lazy Prices data, the six
  broker/Alpaca sections, books + quant funds + Investing 101. "Our backtest results" (~230k) split into nine
  `results-*.md` files by round + a `backtest-results.md` index. Archived (`research/archive/`): the old preamble/Index
  (its repeated "Our backtest results" lines were stale status lines) and the first, snippet-level Nov scout pass
  (from 3a5097f, superseded by the audited version). Coverage check: 100% of the old file's 4,029 non-blank lines are
  in RESEARCH.md/research/ (98.6% byte-identical; the rest differ only by re-pointed link targets). Doc gate:
  `scripts/check_docs.py` fails a push if RESEARCH.md > 40,000 chars or any `research/topics/*.md` > 60,000, and warns
  above 32,000 (`tests/test_check_docs.py`, incl. a link/anchor check over the whole knowledge base). CLAUDE.md §5
  gains a one-line layout rule. `RESEARCH.md → <section>` references in code comments, docs, config and this file now
  name the topic file; frozen records (`research/prereg/`, `research/audit/`) are left as committed and resolve
  through the section map in `research/README.md`. Cloud routines: the weekly scout still reads RESEARCH.md's Index,
  "Research quality standard" and "Our backtest results" (all kept as sections) and now writes its dated entry into
  the relevant topic file plus one "What's new" line.
- 2026-11-01: **Autonomous research runner.** `python -m alpha_bot.research.runner run research/prereg/<file>.md`
  executes a pre-registration's YAML front-matter (schema v1, `src/alpha_bot/research/prereg.py`; template in
  `research/prereg/TEMPLATE.md`) with the existing harness, logs every run (`log_trial`, returns saved, family tag),
  computes the §6 gates (family SPA vs SPY, speed limit at 10 bps, PSR/DSR with the true registry N) and a PASS/FAIL
  per pre-registered bar, and writes `research/results/<id>.{md,json}`. Refuses: uncommitted prereg or code, a prereg
  edited after its first run (`research/prereg_runs.csv`), > 3 free params, any window/date ≥ 2023-01-01, costs
  < 5 bps. Re-runs → `kind="rerun"`. RESEARCH_ONLY lock: `ALPHA_BOT_RESEARCH_ONLY=1` makes `AlpacaBroker`
  submit/cancel raise. Venue B: `.github/workflows/research-run.yml` (budget guard `--job research`: SURPLUS only,
  switch `research_run` in `config/budget.yml`, disabled; results committed to the research branch + artifact).
  **Proof:** `research/prereg/rerun_r6_1_crash_only.md` (R6-1's frozen spec + bars as front-matter, every row
  `rerun`) reproduced all 23 matching registry rows exactly (PRE_DEV 5/10/20 bps, 7 countries, DEV, deep history;
  metrics and saved return series identical, plus B1 comparators), the same SPA (p = 1.00, vol-matched 0.156) and
  the same verdict, FAIL (PRE_DEV drawdown bar; international 2/7 and 2/7 Sharpe wins). Result:
  `research/results/rerun-r6-1-crash-only.md`. Tests: `tests/test_research_runner.py`, `tests/test_budget.py`.
- 2026-11-01: **Phone dashboard for Jeff** (`monitor/dashboard.py`). After each daily monitor run the combined job also writes `DASHBOARD.md` (+ `dashboard/<slot>.svg` sparklines) on `paper-reports`: a top line "All 9 accounts healthy ✅" or "N of 9 need attention (the bot is fixing it)", a short overview table, one two-column table per account (plain-English name, what it tests, return since start, S&P 500 same days, vs control, worst drop, status, one-line note), "What the bot learned this week" (newest `research/reviews/weekly_*.md`), Actions minutes vs the 2,000 free, and what is scheduled next. Decision: one step inside the existing `daylab` monitor job (no extra job, ~0 extra billed minutes); no raw HTML and ≤ 4-column tables so it renders in the GitHub mobile app. README links to it. Tests: `tests/test_dashboard.py` (empty / before start / first day / normal / alerts / budget + review / bands / schedule / workflow). No new dependencies.
- 2026-11-01: **Scout drafts run (both FAIL, explorations, no slot change).** Reviewed, amended (dated Amendment A,
  before any result) and registered as `research/prereg/explore_lowvol_top500.md` (LV-1) and
  `research/prereg/explore_sector_rs_rotation.md` (SRS-1); run once each. **LV-1** (lowest-vol 100 of the PIT
  top-500 v2, DEV 2017–22): xT-bill Sharpe 0.61 vs SPY 0.58, CAGR 10.5% vs 11.2%, max DD −35.7% vs −33.8%,
  IC t 0.7, PSR(excess) 0.38; a beta-0.77 SPY, no crash protection in 2020. **SRS-1** (top 3 of 9 SPDR sectors
  by 6-month return + SPY 10-month filter): DEV xT-bill Sharpe 0.52 vs 0.61, CAGR 7.5% vs 11.6%; PRE_DEV
  2000–15 0.64 vs 0.21 but that edge is the filter sitting in cash in 2001–02/2008 (already in B1/R3-2), not
  sector RS. 21 registry rows. Details: `research/results/lv1_lowvol_top500.md`,
  `research/results/srs1_sector_rs_rotation.md`. Decision: drop both families; don't re-try variants on DEV.
- 2026-11-01: Long-horizon outcome report for Jeff's real-money choice: `research/results/outcomes_2026-11.md` ($10k/$100k/$250k, lump sum and monthly, 5/10/20 years, SPY vs B1 vs core_portfolio vs core_growth; block bootstrap of ≤ 2022 returns, 1970–2022; strategy alpha haircut 50% as the base case, no-haircut case too). Headline (base, $100k, 10 yrs, median): SPY ≈ $274k, B1 ≈ $251k, core ≈ $221k, core_growth ≈ $287k; core almost never falls 30% but beats SPY in only ~27% of decades; core_growth beats SPY in ~62% (only ~50% on 1993–2022 data alone). Report only: no trials logged, no 2023+ data. Code: `backtest/outcomes.py`, `scripts/outcomes_report.py`, `tests/test_outcomes.py`.
- 2026-11-01: **LAB-TME `tlt_month_end` exploration (Hartley-Schwarz month-end Treasuries): PASS on all 7 prereg bars, not
  deployable.** The draft was amended before the run (A1–A11: k = 3 taken from the paper's Table 1, PRE_DEV, a 2019–22
  post-publication bar, a concentration bar, 2.5/5/10 bp costs, a three-way verdict with power stated) and registered as
  `research/prereg/lab_tme_tlt_month_end.md`. DEV: +33 bp/trade net at 2.5 bp/side, t 2.69, xT-bill Sharpe 0.79 with
  T-bills when flat (SPY 0.62), CAGR 5.0%, max DD −8%. Caveats: DSR 0.012, the speed limit fails at 10 bp, the k = 2
  neighbour is weak (+3 bp), and the day shape points partly to Treasury auctions. As a 30% slot7 sleeve: about +120 bp/yr,
  vs about −417 bp/yr for `o_tlt`. Data finding: Yahoo dates VUSTX income on the month's last session, so the standard
  longhist TR booked a month of income on day T. New `longhist.accrued_income_close` fixes this; it matters for any
  within-month study on Vanguard bond-fund proxies. 9 registry rows (N 297 → 306).
- 2026-11-02: **Expected-range bands for the weekly review** (campaign C8). `config/expected_bands.json` + `monitor/bands.py` + `scripts/build_expected_bands.py`: for every slot's frozen strategy, a stationary block bootstrap (mean block 21, 5,000 paths) of its pre-2023 backtest returns paired with SPY gives 5/25/50/75/95 (stored as a 1..99 grid) bands of return, return minus SPY, worst drop, realized vol, turnover and invested share over 5/21/63/126/252 sessions, unconditional and per SPY tercile of the window (so a defensive book lagging a strong rally is judged against rallies). Sources: saved returns of registry rows 209+203 (slot1), 443, 450, 447+448, 452, 431+442, slot9 = their SPY column; turnover/invested share from unlogged identical-spec reruns that reproduced the saved daily returns exactly (max diff 0); labs: per-sleeve overnight auction backtests at 2.5 bps/side, DEV 2016-04 → 2022 (slot7's sleeves were never registered: descriptive). Nothing after 2022-12-30 loaded. **Decisions:** (1) outside 5-95 = LOG-tier `band_outside` notes in `health.json` → `bands.notes` and the digest, which change no tier and open no alert: ~40 numbers a week means a few land outside 5-95 by chance, so they say "look", not "broken"; (2) invested share is left out where its 1st-99th band is narrower than 5 points (slots 2/3/6, the every-night lab sleeves): the live 1% cash buffer + whole-share rounding would put it "outside" every week; (3) live SPY path = the control slot's (slot9) paper equity, the same basis as `vs_control`. The weekly page gains "Is each account behaving normally? (expected ranges)" ("slot5 is at the 30th percentile of what we expected for a rising market over the last 21 sessions: normal"). Rebuild the file when a slot changes strategy (test fails otherwise).
- 2026-11-01: **Registry hygiene (own-research audit follow-ups; no trial, no verdict or config change).** Details:
  `research/results/registry_hygiene_2026-11.md`.
  - `sharpe_excess` was backfilled for the 171 rows with saved returns but a blank cell (121 → 292 of 453 rows).
    Blank cells only, byte-preserving. Provenance is in the new append-only `research/trials_corrections.csv`. The
    120 values already present were recomputed and all match except row 449 (bug B-1). That cell is kept as logged,
    and the corrected 0.5879 is recorded in the sidecar.
  - Vol-matched SPA now finances leverage at T-bills by default (`validation.spa_vol_matched`, `rf="auto"`, CLI
    `--mode vol_matched_rf`). The round scripts report it next to the legacy rf = 0 column.
  - R2-1 STMOM was re-run once on the v2 universe (`kind="rerun"`, N stays 297). Sharpe 0.5197 → 0.5206, excess
    Sharpe 0.4694 → 0.4703, correlation 0.9999. It fails the same PSR and speed-limit bars, so the grade stays C
    (`research/results/r2-1_stmom_v2_rerun.md`).
  - RESEARCH.md is not edited (restructure in progress). On merge, fold these two results files into the STMOM
    entry and the audit erratum.
- 2026-11-01: **C6 after-tax analysis** (`backtest/tax.py`, `scripts/tax_analysis.py`, 22 hand-computed tests; PRE_DEV + DEV only; not a trial). Details: `research/results/c6_after_tax.md`.
  - **What the ledger does:**
    - lot ledger with FIFO, HIFO, LIFO or MINTAX lot selection;
    - wash sales within the bot's own trades and across accounts (an IRA buy disallows the loss for good);
    - qualified vs ordinary distributions, ST/LT carryover;
    - GLD taxed as a collectible (28% cap); DBC and UGL taxed under §1256 (60/40, marked to market at year-end);
    - 2026 federal law + NIIT, plus CA (the default; the state is a parameter).
  - **Results, MFJ $150k in CA, after-tax CAGR (gradual exit) vs SPY:**
    - core_growth: +2.54 → +0.71 pp on PRE_DEV and +1.56 → −0.39 pp on DEV. 76–91% of its gains are short-term
      and its tax drag is 3.2–4.2 pp/yr. **The ranking flips on DEV.**
    - B1: its return-per-risk edge is gone vs SPY held untouched.
    - core_portfolio: still clearly ahead on risk.
  - **Recommendation:** the trading strategies belong in an IRA or Roth at scale. The taxable $5–10k first test is
    still fine (about $100–350/yr), but check the 401(k) S&P 500 wash trap first: −0.86 pp/yr for B1 at $10k on
    PRE_DEV.
- 2026-11-01: **Chaos drills for the infrastructure** (`tests/test_chaos_{push,fallback,budget,monitor}.py`,
  56 drills, all offline: local bare repos, FakeBroker through `LiveEngine.run`, patched urllib). Bugs found and
  fixed (failing drill first):
  - **High: concurrent pushes lost commits.** The 9 inline push loops (5 pushes, fixed `sleep i*5`, no push after
    the last rebase) failed for at least one of 9 simultaneous morning (and evening) jobs in every drill run: that slot's state
    never reached paper-reports (next run: stale state → `unknown_order` halt). Now one tested
    `scripts/push_paper_reports.sh` (12 pushes, jittered capped backoff, push after the last rebase, network
    errors retried, conflict = loud failure, never `--force`), called by every workflow.
  - **High: a missing path voided the whole `git add`.** `git add -A state reports alerts` with no `alerts/` (a
    fresh branch, or no alert ever opened) staged nothing → "nothing to commit" → the paper run's state was
    silently discarded. The script adds each path separately.
  - **High: one fallback conflict dropped every later fallback job.** Each job commit also appended
    `reports/fallback/runs.log`; once GitHub's late run made one job's commit conflict, every later job's commit
    conflicted on runs.log and was dropped too (slot2's state lost because slot1 collided). runs.log now has its
    own last commit.
  - **Medium: the fallback did nothing when GitHub (git too) was down.** `Repo.sync` raised on the failed fetch.
    It now works from the local copy (engines reconcile against the broker), keeps the commits and replays them
    when GitHub is back; a branch never fetched → `git_unavailable`, nothing runs.
  - **Medium: a corrupt `monitor.json` crashed the slot monitor every day, and a corrupt engine state / runs.log
    with bad bytes crashed it too** (no health file, alerts frozen). Now a LOG `records_unreadable` finding; a
    broken monitor.json is kept as `monitor.json.corrupt-<day>` and its HALT_SAFE/DEGRADE alerts are restored
    from the flag files, so recovery can never clear a hold early.
  - **Medium: a corrupt `ops/budget.json` crashed `budget refresh` (the bad file then stayed forever) and made the
    guard fall back to blind GREEN.** `valid_cache()` → full rescan, true tier.
  Drilled and fine as is: fresh repo (no paper-reports) for the workflows, rebase-conflict path, API 403/401 (no
  retry) vs 500/502/429 (3 tries), HTML instead of JSON, month rollover mid-run, a cache from a skewed future
  month, broker clock beats a skewed runner clock, calendar down (monitor: built-in holidays; fallback/engine:
  nothing runs), DST-switch days, early close. Engine follow-ups → Known Bugs "Needs-review (chaos drills)".
- 2026-11-01: Slot-5 (`core_growth`) leveraged-ETF tracking study (`research/results/levered_etf_tracking_2026-11.md`, `scripts/levered_tracking_study.py`). UPRO's real drag equals the sim (1.9%/yr); UGL/EFO cost ≈ 0.5 pp/yr more, TMF 0.7 less; the financing spread rises with rates (≈ 0.5% at 0%, ≈ 1.0% at 4–5%); equity funds lose extra on high-variance days (SSO −6% in 2008-Q4). R7-1 re-runs (8 `robustness` rows): excess-Sharpe and drawdown bars hold under every variant; the CAGR ≥ SPY + 2 pp bar fails under the worst-of costs (10.76% vs 10.94%), with EFO/TYD trading costs, and at the noise p05. Verdict and slot 5 unchanged (grade C). Proposals P1–P5 (drop EFO; keep UPRO over SSO; TYD fallback; measured cost model; UGL futures shortfall) need their own prereg.
- 2026-11-01: **Pre-flight review of the live paper-order path** before the first execute runs. Read-only
  account probes and dry runs only. Report: `reports/preflight/2026-11-02_review.md`. Fixed, tests first:
  - **C2: workflow commit steps voided their whole add.** `git add -A state reports alerts` stages nothing
    if one path is missing, and paper-reports had no `alerts/` before 19:14Z Sunday. So no paper-slot run
    had ever been committed, and `health/slot7.json` was committed only on Fridays. Every add in paper-trade,
    monitor and daylab is now one path at a time. Guard: `test_commit_steps_add_one_path_at_a_time`.
  - **C1 enabler:** a same-day monitor re-run with a passing self-test now clears the self-test DEGRADE
    (`apply_findings(rerun_fresh=)`). Before, the 2026-11-01 failed self-test's DEGRADE on all 7 trading
    slots could only clear on Monday evening, so Monday's first execute runs would all have been held.
  - **Audit follow-ups:** #3 (partial vs zero fill) and #4 (client-id lookup after any rejection).
  - **Buying-power clip for `max_margin_multiplier = 1`** (scaling playbook). At multiplier 1, collared buys
    reserve at their limit, so an all-in plan reserves > 100% of cash and Alpaca rejects the last legs.
    - The engine cuts the not-yet-submitted buy legs to the broker's `buying_power` × (1 − 0.5%): fractional
      legs first, then whole legs pro rata, never increasing an order.
    - It records `report.bp_clipped` (monitor finding: LOG `bp_clipped`) and keeps the trade incomplete, so
      `repair` buys the rest.
    - It is a no-op at multiplier ≥ 2.
    - FakeBroker `margin_multiplier=` reservation model; `--assume-cash-buying-power` emulates multiplier 1
      in dry runs.
    - slot9 dry run: 1,310 → 1,290 SPY, reserve 99.44% of cash.
    - **Claude-main:** set slot9's multiplier only after this is on main.

  **Still to do:** the main session must clear the DEGRADE flags before 12:50 UTC 2026-11-02 (see the
  report's last section).
- 2026-11-01: **Cross-source data validation (Alpaca vs Yahoo).** Audit of 45 ETFs and 150 stocks on DEV, the same 195 symbols over the last 30 sessions, and a whole-panel scan of the research stock panels: `research/results/data_crosscheck_2026-11.md`. Live data clean (0 of 5,850 symbol-days > 0.5%). Root causes for the XLF (ignored spin-off) and EWA (late TRF print) defects, and new ones: most spin-offs unadjusted in the stock panels, bad stock-dividend factors, BHVN/UHAL fake −90% days, ETF dividend misses (DBC, TMF). New `data/crosscheck.py`, `scripts/data_crosscheck.py`, LOG-tier monitor check `monitor/crosscheck.py` (held symbols vs Yahoo after each close, ≤ 20 s, `reports/monitor/<slot>/crosscheck.csv`, weekly digest section), `tests/test_crosscheck.py`. Affected registry rows listed under Known Bugs → "Needs review: cross-source data check 2026-11" (not re-run).
- 2026-11-01: Fixed audit follow-up #1. `heartbeat.cancel_stale_own_orders` now cancels only after today's close (or on a non-session day), so a pre-open manual or delayed monitor run can no longer cancel the morning's OPG orders. Test: `test_never_cancels_pre_open_auction_orders`.

- 2026-11-01: Research audit of the data, broker and ops notes in RESEARCH.md (Alpaca paper trading, order types, data plans, universe, survivorship, EDGAR, long history, live readiness, broker choice, Investing 101). Claims were checked against the primary docs and read-only Alpaca/SEC probes, graded A/B/C, and corrected in place. Report: `research/audit/2026-11_data_broker_ops_audit.md`. Code follow-ups are under Known Bugs → "Needs review: research audit 2026-11".
- 2026-11-01: Literature audit of the intraday, alt-data, macro, Freakonomics/geo, Lazy Prices, leveraged-ETF,
  Nov-scout and PDT entries in RESEARCH.md. About 105 claims were checked against primary sources and about 45
  corrections made in place (marked ✎ with A/B/C grades). The Nov 2026 scout was redone from the papers. Deliverable:
  `research/audit/2026-11_literature_intraday_altdata_audit.md`, plus the draft `research/prereg/draft_20261101_tlt_month_end.md`.
  Docs only.
- 2026-11-01: **Literature audit, strategy/method sections** (docs only). Checked 117 claims in 9 RESEARCH.md
  sections against primary sources: 32 A, 59 B, 26 C. Found and corrected 28 errors in place (each with an
  "Audit 2026-11" note), and added inline [A]/[B]/[C] grades. Top fixes: STMOM net and long-side claims
  misattributed; vol-targeting Sharpe gain overstated; McLean-Pontiff decay 26%/58% (was 35–58%); Carver 0.75×
  unsourced; fundamental-law years ≈ 830 (was 600); DeMiguel 2020 figures; index effect 7.6% → 0.8%; FINRA TAF
  paused Oct–Dec 2026. Report: `research/audit/2026-11_literature_strategy_audit.md`. Review notes are in
  Backlog. No code, config, trials or holdout touched.
- 2026-11-01: **Own-research audit** (`research/audit/2026-11_own_research_audit.md`).
  - Reproducibility: re-ran B1, R4-1, R7-1, SM-1 and A1 from their frozen specs (9 `rerun` rows). All exact (max
    daily difference ≤ 7e-16).
  - Look-ahead: end-to-end truncation checks on the real 1993–2015 panel are exact zeros.
  - Fixed, each with a failing test first:
    - `resolve_rf` used the stock CASH as T-bills (registry row 449 wrong, row 452 corrected);
    - `trial_stats()` double-counted 49 copied rows (N 346 → 297);
    - vol-matched SPA financed leverage at 0% (new `vol_matched_rf`).
  - Added an end-to-end truncation guard test.
  - RESEARCH.md: quality standard, erratum and grades. No verdict or slot changed.
- 2026-11-01: Merged the Actions minute-budget guard (`ops/budget.py`, `config/budget.yml`, `optional.yml`). Its tiers are GREEN, AMBER, RED and SURPLUS, with a reserve floor; essential jobs are never skipped. Updated for 9 slots: lab7 and daylab7 are essential, slot8/slot9 are in the optional intraday matrix, and the prior profile is now paper 14, lab 14 and monitor 9 jobs per weekday.

- 2026-11-01: Wired slots 7–9 into the GitHub workflows (lab7, daylab7, slot8/slot9 matrices). All start 2026-11-02.

- 2026-11-01: **Monthly research scout** (docs only): no RESEARCH.md entry was past its re-verify date; added the 2026-11 scouting entry (anomaly decay, vol targeting, LLM look-ahead, attention, PDT/Alpaca; no Alpaca fee change found) and two DRAFT preregs (see Backlog). No code, trials or holdout touched.
- 2026-11-01: **Local fallback runner** (see Decisions). `src/alpha_bot/ops/fallback.py` (`run` / `status` /
  `setup`), `ops/launchd/*.plist`, `scripts/install_fallback.sh` / `uninstall_fallback.sh`, 29 tests in
  `tests/test_fallback.py` (detection per job, DST/early-close windows, lock, kill switch + HALT_SAFE, zero new
  orders when GitHub ran first (both "state not yet pushed" and "stale state → unknown_order halt"), push retry,
  conflict → GitHub's record wins, interrupted-run recovery, non-session and unknown-calendar no-ops, dry run).
  **Dry run against the real `paper-reports` branch** (read-only at the broker): today (Sun 2026-11-01) → not a
  session, nothing; last session (Fri 10-30, 09:13 ET) → every slot "not started (since 2026-11-02)", virtual
  present; **as of Mon 2026-11-02 09:13 ET** (nothing from GitHub yet) → all 5 paper slots + lab exits
  "missing", run in parallel with only their own keys in 46 s (warm caches seeded from `~/alpha-bot/data/cache/live`):
  slot1 4 orders, slot2 77, slot3 50, slot5 9, slot6 100 (all bootstrap), lab 0 (no lots); virtual present
  (through 10-30). Afternoon/evening detection for Monday: lab entries and all monitors "missing". Nothing
  committed; the clone stayed clean.
- 2026-11-01: Slots 7–9 added. Code: `execution/daylab.py` (pluggable `SLEEVE_TYPES`, L3 `overnight_after_down_day`,
  slot-generic texts), `monitor/combined.py` ("vs control", control tracking, per-lab sections), `execution/live.py`
  (`spy_total_return`). Tests: `tests/test_daylab.py` (slot7 params, per-type option validation, L3 guards, slot7
  afternoon/morning cycle with slot7 ids, weekly text), `tests/test_slots.py` (9 slots, pinned accounts, trading
  1,2,3,5,6,8,9 / lab 4,7, vs-control math, `spy_total_return`). **Local dry runs with only each slot's own keys and
  `.env` loading disabled:** slot9 PA3KSYXFK: status ok, fill 2026-11-02, 2 collared buys (1,310 SPY OPG limit
  770.83 + a 0.009-share `day` leg), no failed checks. slot8 PA3SWK4K4: status ok, 8 collared orders (SPY 787,
  BIL 2,971, EFA 723, DBC 1,411 shares + fractional legs), no failed checks. slot7 PA320QDK4: Sunday run = no
  session, no-op; `--now 2026-10-30T15:25` afternoon: SPY at 753.01 vs 769.36 the day before (−2.13%) →
  `r_spy` buy 39 SPY CLS, `o_iwm` 107 IWM CLS, `o_tlt` 365 TLT CLS (dry run, 4 data requests, 3 s); morning phase
  no-op (nothing held); lab monitor green. slot4 re-checked after the refactor: same decision path (L1 no
  sell-off, L2 43 QQQ CLS).
- 2026-11-01: **Actions minute budget guard** (Claude; rule in Decisions). `ops/budget.py` (stdlib only: it runs on the
  runner's system python3 inside the guarded job before any install, so a skip costs 1 billed minute and no extra job),
  `config/budget.yml`, `.github/workflows/optional.yml` (intraday dry run of every trading slot; weekly thorough tests),
  `tests/test_budget.py` (52 tests) + a virtual gap-tolerance test in `tests/test_slots.py`. **Waste cut for free:**
  virtual runs once a day (the 13:50 run was a no-op billing its start-up), the monitor `combined` job merged into the
  lab monitor job (−1 job/day). **Live read-only run 2026-11-01 18:44 UTC:** 155 min used this month (all
  workflow_dispatch test runs today: prewarm cold EDGAR builds 83, paper 42, monitor 11, virtual 11, selftest 7, lab 1);
  projection 1,045 on prior costs, reserve 931, tier GREEN, P(cap) 0.0000%. **Estimates** (21.7 weekdays + ~60 min of
  month-edge extras; before → after): 6 slots 971 → 917 min/month (essential-only 722); 9 slots (slot7 = second day lab
  like slot4, slot8 `core_portfolio` and slot9 SPY buy-and-hold ETF-only ~2 min/run) 1,362 → 1,308 (essential-only
  1,113). With SURPLUS spending the simulated median month-end is ~1,890 (6 or 9 slots, CV 25%; ~1,835–1,855 at CV
  50%) and P(cap) < 0.01% from every reachable start tried. **Guard overhead:** warm (cache present) 1–3 API requests,
  0.3 s locally; cold (first run, no cache) 21 requests, 9 s. That is ≈ 1/60 of a minute boundary per guarded job, about
  2 billed min/month expected over ~5 guarded jobs a weekday; the daily refresh (full rescan + 1 s simulation) runs
  inside an existing essential job.
- 2026-11-01: Fixed a live-inputs credential bug. Stock slots fetched prices with slot1's key variables, and their GitHub jobs don't hold those (401). Local runs hid it because `.env` holds every key. Verified with a CI-like harness (only the slot's own keys, `.env` loading off): slot2 77 orders, slot3 50, slot6 100, all status ok.

- 2026-11-01: **Slot audit + three stock learning slots** (see Decisions → Slot audit result). Config: slot2
  `stmom_top500_long`, slot3 `quality_core`, slot6 `smallmid_composite`; `b1_trend_blend` and `spy_carver` join
  the virtual list (`core_portfolio` was already there). Code: rank-band live universe, live 13D events
  (`data/live_13d.py`, handles the 2024-12 `SCHEDULE 13D` XML form), `insider_opp` + `live_smallmid_inputs`,
  reconcile-only off-rebalance runs, the submission-window recheck, the per-order cost log
  (`reports/<slot>/costs.csv`) and the weekly "modeled vs real cost" line, nightly `prewarm` job, split
  cache restore/save, and a monitor self-test timeout. The STMOM rerun is logged as `kind="rerun"`.
- 2026-11-01: Merged R7-1 `core_growth`, which PASSED its pre-registered bars. It runs on paper slot5 (PA3TDVDQG, second login) from 2026-11-02, with `since` and `account` set and Jeff's secrets already uploaded. Merged alongside the day-trade lab (slot4) and core_portfolio (slot6), so all 6 paper accounts are now assigned.

- 2026-11-01: Jeff uploaded the GitHub secrets `ALPACA_PAPER{4,5,6}_*`. Merged the day-trade lab (slot4, `daylab.yml`) alongside slot6 (core_portfolio).

- 2026-11-01: **Day-trade lab (slot4) built** (Claude): `execution/daylab.py` (engine + monitor + weekly
  section), `data/daylab_data.py` (IEX late-session minute bars with a month cache; raw daily SIP auction bars),
  `.github/workflows/daylab.yml` (afternoon 19:20/19:36/20:20/20:36 UTC, morning 12:50/13:15/13:50 UTC; the
  engine no-ops outside its windows), a `daylab` job in `monitor.yml`, the "Day-trade lab" section in the combined
  weekly digest, `tests/test_daylab.py` (44 tests: DST and early-close windows, CLS/OPG orders, never past the
  open, reconciliation, residual positions, measurement, monitor flags, missing-secrets no-op, client ids, the
  workflow). Local read-only dry runs with slot4's own keys (`--now 2026-10-30T15:32 / 2026-10-29T15:41`): clock,
  calendar (13:00 close on 2026-11-27 seen), account (flat, $100k), assets, 252 sessions of IEX history on QQQ
  and SPY (28 requests cold, 4 with the month cache), raw SIP daily bars; on both days L1 had no sell-off, L2
  planned 41–43 QQQ CLS (~30%). Nothing was submitted.
- 2026-11-01: **R7-1 `core_growth` built, run once per window, PASS; slot5 + virtual entry added** (Claude).
  `strategies/round7.py`, `data/levered.py` (synthetic daily-reset funds before inception, actual after if they
  track), `scripts/round7_growth.py`, `tests/test_round7.py`; stress report `reports/stress/core_growth.md`; JSON
  `reports/robustness/core_growth_results.json`. Workflows: slot5 in both matrices, skipped when its secrets are
  empty. Engine dry run of slot5 and the virtual runner both OK.
- 2026-10-31: **E-PEAD8K, post-earnings-announcement drift keyed to the 8-K Item 2.02 (exploration, DEV only): ❌ not promising.** Pre-registered in `research/prereg/explore_pead_8k.md` before any result, plus one dated amendment before any result (split basis for pre-8-K EPS). Added additive `earnings_8k` helpers to `data/events.py` (d0 = acceptance session if before 09:30 ET, else next; dedupe; diluted-EPS XBRL parsing; SUE dated at the 8-K with pre-8-K history only), `strategies/explore_pead.py` (`PeadTopQuintile`, EAR, drift CAR), `scripts/explore_pead_8k.py`, and 27 offline tests (`tests/test_explore_pead.py`). 13,768 Item 2.02 8-Ks were timed by their SEC header, with no fallback and 0 disagreements > 1 s. 12,215 top-500 events had a full CAR[d0+2,d0+61]. **EAR top quintile −0.10% (t −0.14, n 2,454): fail.** **SUE top quintile +0.79% (t 1.82): fail**, Q5−Q1 +0.95% (t 1.63). Calendar-time portfolios at 10 bps: EAR −3.4%/yr vs SPY (Sharpe 0.42 vs 0.68). SUE +1.2%/yr vs SPY (t 0.5, Sharpe 0.67, PSR excess 0.68). IC lag-1: EAR +0.003, SUE +0.008 (both t < 1). 4 rows (2 `exploration`, 2 `stress`, returns saved); the registry N is now 324. Two crash fixes happened between runs (empty EPS history; then a per-year table reporting bug after the event-time tables printed). The identical spec was re-run once, with byte-identical event-time output. **Decision:** no EAR or 8-K SUE sleeve. Large-cap PEAD is gone for announcement returns (Martineau 2022 holds on DEV). The surprise-based SUE drift is directionally there but too small to detect in 7 years. Details: research/topics/results-exploration-edgar.md → E-PEAD8K.
- 2026-11-01: **Erratum:** holdout looks #1 and #2 were recomputed with the `with_initial_decision` harness fix (holdout log unchanged, no new look). Verdicts are unchanged (both FAIL) and the numbers moved by ≤ 0.012 Sharpe. See RESEARCH.md.
- 2026-11-01: **Excess-of-T-bill Sharpe reported everywhere** (Claude). New `data/riskfree.py`: daily
  T-bill returns from longhist `CASH` (FRED DTB3) for windows up to 2022, and a recent-rates path for
  live/paper/holdout (FRED API key, then the keyless CSV, then BIL total return). `compute_metrics(rf=)`
  adds `sharpe_excess` and `alpha_excess`; existing fields are unchanged. These flow through `run_dev`,
  `run_predev`, `walk_forward`, `validation.summarize` (`sharpe_excess_tbill`; its old `sharpe_excess`
  key still means excess over SPY), `format_report`, the holdout CLI and log (new columns
  `sharpe_excess`, `bench_sharpe_excess`), the paper report and the weekly digest ("return per unit of
  risk, after counting the interest cash earns"). Registry: new column `sharpe_excess`. The migration
  is byte-preserving (verified: every old line is unchanged except for one appended cell).
  **Backfilled 86 of 223 rows** (all rows with saved returns), with no new rows or trials. research/topics/results-audit-holdouts.md → "Key results restated" covers B1, R3-1, R3-2, R4-1, C2 and SPY on DEV and PRE_DEV, plus holdout look
  #1, recomputed without a new look: B1 0.990 vs SPY 1.045 net of T-bills, versus −0.012 at rf = 0.
  Every in-sample "Sharpe above SPY" claim survives but shrinks: R3-2 / R4-1 on DEV go from +0.23 to
  +0.14, and B1 over 1993–2015 from +0.08 to +0.03. README status reworded to match.
- 2026-11-01: **R6-1 `spy_crash_only`.** Files:
  - Prereg (a654a0d).
  - `strategies/round6.py` (`SpyCrashOnly`, `crash_only_exposure`) and `tests/test_round6.py` (registration,
    regime switch, threshold edge, bounds, no look-ahead, harness regression).
  - `scripts/round6_crash_only.py` (one run, `--log`).
  - Reports: `reports/robustness/spy_crash_only_{results,dev_corrected}.json`, `reports/stress/spy_crash_only.md`.

  Result: FAIL (see Decisions). Harness fix `vector.with_initial_decision`. ruff + pytest green.
- 2026-10-31: **E-FRI8K, bad-news 8-Ks dumped Friday night / holiday eve (exploration, DEV only): ❌ not promising.** Pre-registered in `research/prereg/explore_friday_8k.md` before any result. Added additive helpers to `data/events.py` (`bad_8k` event type, item parsing, 5.02 departure rule, header ACCEPTANCE-DATETIME, an NYSE rule calendar that matches all 1,762 SPY sessions, dump/weekday timing groups), `backtest/events.py` (`window_cars`, `clustered_diff_t`), `scripts/explore_friday_8k.py`, and 21 offline tests (`tests/test_events_friday.py`). 8,323 bad-news 8-Ks were timed by their header. 1,019 top-500 events had returns: 149 dump-negative, 58 weekday-negative. Primary CAR(+1..+15) difference: −1.40%, t −0.95 (bar t ≤ −2). Dump-negative CAR15 −1.0% (t −0.96); only the 5-session CAR is significant (−1.3%, t −2.6, descriptive). A1 overlay: excluding the 18 held names would have cost 0.94 pp over DEV. 1 `exploration` row. **Decision:** no Friday-8-K veto for A1 (B1 holds SPY, so a veto doesn't apply to it). The idea is closed on DEV. A small-cap or forward test would be a new hypothesis. Details: research/topics/results-exploration-edgar.md → E-FRI8K.
- 2026-10-31: **SM-1 small/mid-cap exploration run once** (prereg `research/prereg/explore_smallmid.md`, committed
  first, 894f81b): top-2000 v2 universe build with stored dollar-volume ranks, `backtest/costs.py` (range-based
  per-name cost, Corwin-Schultz check), engine `slippage_panel`, EDGAR `end_reason` in the delisting haircut,
  `strategies/smallmid.py`, `scripts/explore_smallmid.py`, `tests/test_smallmid.py` (12 tests). Result ❌ FAIL
  (IC t_NW 1.99 < 2.0; beats IWM after 1× and 2× costs and passes the speed limit, but its excess Sharpe 0.588 is
  below SPY's 0.625). 2 registry rows + 1 post-hoc `exploration_informal` EW benchmark. research/topics/results-exploration-stocks.md → SM-1.
- 2026-10-31: **`core_portfolio` registered + parity test + virtual forward test.** `CorePortfolio` in
  `strategies/round4.py` (and `R3_1_FDM`); tests in `tests/test_round4.py` (registration, frozen defaults,
  synthetic parity, BIL binding via the live `SignalAdapter`, no look-ahead, real-data parity on PRE_DEV
  1993-01-29 / 2007-02-28 → 2015 and DEV: identical weights, decision dates and equity; nothing logged).
  Virtual dry run (`python -m alpha_bot.execution.virtual --only core_portfolio --dry-run`): bootstrap target
  decided 2026-10-30, fill 2026-11-02: SPY 60.1%, BIL 27.5%, EFA 7.6%, DBC 4.8%. Paper-engine dry run
  (`live --strategy core_portfolio`, scratch state dirs, no orders) status ok, 8 planned orders.
- 2026-10-31: **Round 5 exploration run once** (prereg committed first, 29eae58): `backtest/leverage.py`,
  `scripts/round5_core_levered.py`, `tests/test_leverage.py` (12 tests), `reports/leverage/round5_core_levered.md`.
  11 registry rows (9 trials: 6 `exploration` levered + 1 `exploration` unlevered core on 1993–2015, 2
  `stress` at 10 bps; 2 `rerun`); registry N = 165. Result: NO, only partially (see Decisions).
- 2026-10-31: **Order policy wired into the paper engine** (docs/GO_LIVE.md Part F hooks 1–7). `OrderRequest`
  gains `order_type`/`limit_price` (default market, backward compatible); `AlpacaBroker` sends
  `LimitOrderRequest` (OPG limit-on-open for whole shares, `day` limit for fractional legs); `FakeBroker` fills
  limits with `orders_policy.simulate_fill`; `LiveConfig.order_policy` + CLI `--order-policy collar
  --collar-pct 0.02` + per-slot `order_policy:` in `config/paper_slots.yml`; unfilled collar legs are a known
  zero fill in reconciliation (`collar_unfilled`, no halt), retried by repair with `max_repair_attempts =
  policy.max_retries`, alert only after > 2 consecutive runs; shadow `simulate_equity` prices fills under the
  same policy (sizes at the prior close, retries); kill-switch flatten at a 5% collar, retried every run.
  Fix found by the new tests: a fully missed collared bootstrap would have been aborted on its retry by the
  turnover sanity check (25% floor); an unfinished trade's turnover limit now carries to the run that
  completes it. The monitor's `unfilled_orders` LOG skips expected collar misses. Client order ids unchanged. `tests/test_execution_collar.py` (15 tests); full suite 524
  passed, ruff clean. Dry runs on the three paper accounts (fill 2026-11-02, bootstrap, nothing submitted):
  slot1 SPY 126 + 0.669859 buy limit $770.83 (close $755.72), BIL 35 + 0.693062 buy limit $93.53 (close $91.70);
  slot2 SPY 740 @ $770.83, BIL 3,220 @ $93.53, EFA 800 @ $105.43, DBC 1,563 @ $34.28 (+ fractional legs, same
  limits); slot3 (5%) SPY 1,249 + 0.285566 @ $793.50, BIL 500 + 0.435238 @ $96.28. All safeguards green.
- 2026-10-31: **Round 5: R5-1 `broad_trend_sleeve` + `b1_broad_blend`, run once, ❌ FAIL**
  (correlation with B1 0.588 vs bar < 0.5; the secondary blend bar fails too). Prereg committed first
  (dc88559), with all 33 inceptions verified from Yahoo first bars (every one ≤ 2007-06, none
  dropped; HYG and UUP enter in 2008). Code committed before the run (de9bb41):
  `strategies/round5.py`, `tests/test_round5.py` (9 tests), `scripts/round5_trials.py`,
  `stress_rehearsal.py --set round5`, `longhist_checks.py crossval --symbols/--fetch`, and a
  `make_sleeve()` hook in `round3.B1TrendBlend`. 30 registry rows (12 trials + 18 `rerun`
  comparators), all with saved returns; registry N = 168. Alpaca cross-check of the 22 added ETFs:
  OK except XLF (spin-off) and EWA (bad print), see Known Bugs. Crash rehearsal reports:
  `reports/stress/broad_trend_sleeve.md`, `b1_broad_blend.md`. Data loader unchanged (it already
  loads any Yahoo symbol; 23 new symbols cached).
- 2026-10-31: **R4-1 robustness gates run once** (pre-committed gates 8faa59f; code and run spec 1a0a43a before the run):
  - New code: `strategies/robustness.py` (`core_variant`, `PLATEAU_NEIGHBORS`, `SymbolSwap`, `country_core`) and
    `longhist.country_panels` + `COUNTRY_ETFS` (iShares single-country ETFs from Yahoo, holdout refused).
  - `data/deephist.py`: Ken French monthly/daily market, FRED DGS10 → 10y par-bond returns, datahub.io monthly
    gold, DTB3 cash, CPI. Holdout refused with no override.
  - `backtest/monthly_proxy.py` (monthly B1 / trend sleeve / allocator approximations) and per-symbol
    correlated shocks in `backtest/stress.py`.
  - Scripts: `scripts/robustness_gates.py` and `scripts/robustness_gates_extra.py` (excess-of-T-bills Sharpe and
    the amended verdicts; trend attribution). Tests: `tests/test_robustness_gates.py` (24).
  - Outputs: `reports/robustness/` (report and JSON); 28 registry rows.
  - Verdict: both gates PASS, on rf 0 and on excess-of-T-bills Sharpe (see Decisions).
- 2026-10-31: **Freakonomics exploration round 1** run once on DEV (prereg committed first, with the frozen
  44-phrase lexicon). Item 1 (Business) is now extracted from the cached 10-K text (TEXT_VERSION 6, local
  re-extraction, 95.6% native). New modules: `data/text_peers.py`, `data/hype_text.py`,
  `strategies/freakonomics.py`, `scripts/explore_freakonomics_r1.py`, `tests/test_freakonomics.py`. Insider
  data sets for 2012–2014 were downloaded so the routine flag covers DEV. Results: research/topics/results-exploration-stocks.md → *Freakonomics round 1*. The RESEARCH.md scouting section's body (missing since e0a8fe0) was
  written.
- 2026-10-31: **FR-X4 geographic lead-lag (Parsons-Sabbatucci-Titman 2020) explored once on DEV, ❌ FAIL**
  (`research/prereg/explore_geo_leadlag.md`; research/topics/results-exploration-stocks.md → FR-X4). New free data:
  `data/geo.py` builds point-in-time HQ (business address + SIC from all 7,771 cached-universe 10-K SEC
  headers, 0 errors, ≤ 4 req/s, holdout-guarded) and a Census ZIP → CBSA crosswalk (HUD's needs a token).
  Signal = EW past-month return of ≥ 5 same-metro, different-SIC-2 firms over the v2 top-500 (no top-1000
  build cached → reduced power). Coverage: 60.6% of members have a signal. (a) IC +0.0172, Newey-West t
  1.69 < 2.0 → FAIL; positive in 2018–2022, negative 2016–17. Descriptive Q5 − Q1 +0.67%/month (t 2.2).
  (b) Top quintile Sharpe 0.770 / CAGR 15.1% at 5 bps vs SPY 0.686 / 11.7% and EW universe 0.621 / 11.1%;
  PSR(excess) 0.889, but excess speed limit FAIL (turnover 14×/yr) and +17 pp of the excess is 2020, when
  the book leaned on Bay Area tech (SIC-2 splits tech into 35/36/38/48/73, so "other-industry" peers there
  are mostly tech). **Decision:** not deployable, no confirmation pre-registration from this DEV window;
  only a new hypothesis (wider peer pool, coarser sector exclusion) could revisit it. 6 registry rows
  (`geo_leadlag_ic`, `geo_leadlag_q5q1`, `geo_leadlag` @5/@10, `ew_universe_v2` @5/@10); N = 162.
- 2026-10-31: FRED key also stored as a GitHub secret (Jeff approved).
- 2026-10-31: **Live fundamentals provider** `data/live_inputs.py` (`live_fundamentals`, `live_stmom_inputs`)
  for `--fundamentals`. Same functions as the backtest (`edgar.fundamentals_panel`, `stock_inputs.*`,
  `round2.build_stmom_inputs`), computed point-in-time per month-end row; incremental EDGAR cache in
  `data/cache/live/edgar/` (~51 MB for 500 names: slim quarterly Form 4 sets 25, tidy facts 18, daily Form 4 feed 5, memo 2) refreshed from
  the EDGAR daily index. **Live == backtest on real data:** DEV 2021-06-30, 80 sampled DEV top-500 names,
  73 with the same CIK: all 18 rows × 5 signals identical (5,707 cells, 0 mismatches); the 7 CIK
  differences are delisted/acquired tickers (BXLT, DLPH, MYL, TSS, WBC, ZAYO) and one reused ticker (SN),
  which a live run never sees. Timings (this Mac, heavily loaded): cold 804 s (facts 129 s, SIC 100 s,
  Form 4 sets 99 s, compute 355 s, prices 76 s); warm month-end 94 s with no new filings, 186 s with 400
  re-fetched companies (peak earnings month); same-month re-run is a result-cache hit (whole engine dry run
  24 s). Dry runs on the real paper account (no orders placed, fill 2026-11-02): `quality_core` 50 names /
  100 orders, `stmom_top500_long` 77 names / 151 orders, all safeguards green. Workflow: optional
  `fundamentals:` field per slot in `config/paper_slots.yml` (→ `--fundamentals`), paper job timeout 30 min,
  cache restore prefers the slot's own entry. Additive hooks: `edgar.fundamentals_panel(memo=)`,
  `stock_inputs.sue_events(since=, memo=)`.
  - Insider trades after the last bulk quarter come from `data/form4_live.py`
    (`load_recent_insider_trades`, restricted to the universe's issuers, cache in
    `data/cache/live/edgar/insider_live/`, +5 MB). The first month-end run backfills the quarter-to-date
    (424 s for October 2026 here); every cache-hit run tops up the last 7 days, so later month-ends have
    about one day to fetch. `quality_plus` dry run: 50 names / 100 orders, insider coverage through
    2026-10-30, no warnings. Other sources can still be plugged in (`insider_source=` or
    `ALPHA_BOT_INSIDER_SOURCE=mod:fn`).
- 2026-10-31: **R4-1 Lazy Prices tested, ❌ FAIL on both pre-registered bars** (`research/prereg/round4_lazy_prices.md`; research/topics/results-round4.md → Round 4). (a) The 3-month IC over the v2 top-500 universe is +0.0097 with Newey-West t 1.20 (bar 2.0), and the 1-month IC is +0.0048 (t 0.81). All of it comes from 2017–18. (b) A1 minus the bottom text quintile has Sharpe 0.611 vs 0.593 at 10 bps (ΔSharpe +0.018 < 0.05; PSR(diff) 0.60 < 0.80). Q5−Q1 is +0.02%/month (t 0.1). DSR 0.000 (N = 137), SPA p = 0.755, and the excess-basis speed limit fails. 8 registry rows. **Decision:** the text signal won't enter any candidate, and no DEV variants of it (other measures, sections, or cuts). Harness fix: `clip_to_dev` passes undated identifier lists, and `cross_sectional_ic` gains `horizon=` and a Newey-West t.
- 2026-10-31: FRED API key added to local `.env` and verified (ALFRED UNRATE vintages from 1960). It isn't uploaded to GitHub, since it's only needed locally for research. C3 growth-trend trial launched.
- 2026-10-31: 3 paper slots wired and **verified end-to-end on GitHub Actions** (dry run: slot1 B1, slot2 b1_trend_blend, slot3 spy_carver, plus virtual forward tests). The first live paper orders go in Mon 2026-11-02 pre-open.
- 2026-10-31: **Live-readiness case (no orders, nothing live).**
  - `backtest/small_account.py`: B1, `spy_carver` and `b1_trend_blend` at $2k–$25k on DEV through the
    engine's own planner with real constraints and SEC/TAF fees. Drag vs the research backtest ≈ 15 / 7 /
    10–14 bps/yr, nearly size-independent (half of B1's is the 1% cash buffer); fees ≤ 1.2 bps/yr for B1.
    Whole-shares-only hurts below $10k (B1 at $2k: 69 bps drag, ~100 bps TE).
  - `execution/orders_policy.py` (pure) + order-policy study (`scripts/live_readiness_study.py`): collars cut
    B1's fill-day flash-crash loss from −2.4…−3.2% to ≈ 0; 2% selected (B1 missed a leg on 5 of 271 order
    days in 1993–2022).
  - `docs/GO_LIVE.md` (linked from README). research/topics/broker-alpaca-live.md → Live readiness (fees re-verified: TAF cap $9.79 in
    2026; GitHub environment features by plan). 16 new tests.
- 2026-10-31: **C3 run once** (pre-registered first, commit df7bc01): FRED API key is in `.env` (item
  removed from Needs Jeff). Added `data/alfred.py`, `strategies/round4_macro.py`,
  `scripts/round4_macro_trials.py`, `tests/test_round4_macro.py` (14 offline tests). 12 registry rows (6 C3
  trials + 6 B1 `rerun` comparators, returns saved); registry N = 135. Real-data look-ahead
  truncation check clean. Result: ❌ FAIL (DEV non-inferiority).
- 2026-10-31: **Exploration X-CEF / X-MA / X-MM run once** (prereg `research/prereg/explore_cef_merger_macro.md`
  committed first, 6c49406; research/topics/results-exploration-stocks.md → Exploration X-CEF / X-MA / X-MM). New `data/edgar_search.py`
  (EDGAR master index, full-text search, document text), `data/merger_deals.py`, `data/cef.py`,
  `data/macro_predictors.py`, `data/xlsx.py`, `strategies/explore_special.py`,
  `scripts/explore_cef_merger_macro.py`, `tests/test_explore_special.py`. 19 trials + 1 rerun logged.
  - **X-CEF stopped at its data gate:** free daily CEF NAV (Yahoo `X{T}X`) covers 68.5% of eligible
    DEV fund-months and 0% of funds that died; SEC N-PORT has no NAV per share. Not point-in-time
    complete → no backtest (valid negative finding).
  - **X-MA fails** (353 all-cash > $500M deals from EDGAR FTS; PSR vs BIL 0.73 < 0.80; +0.4%/yr over
    BIL at 5 bps, negative at 10 bps; 16× turnover; crashes 2018-Q4 +1.5%, 2020-03 −1.7%).
  - **X-MM passes its exploration bar but is weak:** B1 × 0.5 when ≥ 3 of 5 GWZ/VRP signals are
    bearish: Sharpe 0.79 vs 0.63 and max DD −30% vs −45% on PRE_DEV, 0.82 vs 0.80 on DEV (CAGR −1%/yr).
    Signal *selection* used GWZ's results through 2021, so neither window is clean OOS.
  - Side finding: `delisted.py`'s table has Alpaca bar symbols only for dead/renamed rows; event studies
    must fill live tickers (`merger_deals.with_active_bar_symbols`) or broken-deal targets vanish.
- 2026-10-31: Global clone hook installed (Jeff approved): `~/.git-templates/hooks/post-checkout` plus `init.templateDir`. It enables `.githooks` on fresh clones of jeffalopez repos, verified on a real clone.
- 2026-10-31: Scheduled cloud routines created (Sonnet 5.5, repo-only, no connectors):
  - **weekly maintenance**: Saturdays 16:00 UTC (8am PT), https://claude.ai/code/routines/trig_01P92hg9GoMk5KUYfRbP6m83;
  - **monthly research scout**: 1st of the month 16:00 UTC, https://claude.ai/code/routines/trig_01Je5omoWkPpK1iCLC7hF2Lv.

  First scout run 2026-11-01. Verify that cloud repo access and push work after it runs.
- 2026-10-31: **Three paper slots + virtual forward tests.** `config/paper_slots.yml`,
  `execution/slots.py` (parsing/validation, per-slot keys with no fallback, slot1-only overrides,
  one-time legacy copy), `live.py --slot` (state/reports per slot, slot-tagged client ids, account
  number check), `execution/virtual.py` (forward ledger via the engine's adapters + the shadow
  simulator), `monitor --slot` (per-slot alerts/health/digest) and `monitor/combined.py` (combined
  `health.json`, weekly digest with a plain-English leaderboard). `paper-trade.yml` = 3-slot matrix
  (fail-fast off, per-slot concurrency, `secrets[matrix.key_env]` passed under the slot's own names)
  + virtual job; `monitor.yml` = selftest → 3-slot matrix → combined; all push with rebase-retry.
  ~650 Actions min/month estimated. `tests/test_slots.py` (33 tests). New dependency `pyyaml`.
  Dry runs against all three real accounts planned bootstrap buys with every safeguard passing.
- 2026-10-31: **Round 4 run once** (R4-1 pre-registered and code committed before running, 6dc2f21):
  `strategies/round4.py` (C2 `b1_gold`, R4-1 `core_portfolio()`), `tests/test_round4.py`,
  `scripts/round4_trials.py`. 21 registry rows (13 trials, 8 `rerun` of round-3 specs reproducing round 3),
  all with saved returns; the registry now has 156 rows (N = 142). Both passed. Post-run look-ahead check
  on real data (truncation at 6 dates in 2005–2015) clean for both. Crash rehearsals for `core_portfolio`,
  `spy_carver` and `b1_trend_blend` (`scripts/stress_rehearsal.py --set round4`, `reports/stress/`; not
  trials). `backtest/stress.py` gained `shock_symbols` (equity-only shocks for multi-asset portfolios).
- 2026-11-01: **Exploration X13F (13F best ideas) and XWIKI (Wikipedia attention): ❌ neither graduates.**
  Pre-registered in `research/prereg/explore_13f_wiki.md` before any data was seen. Built `data/thirteenf.py`
  (SEC 13F data sets 2013q2–2022q4, filing-date PIT, manager filter, best idea = max active weight vs the
  13F-aggregate market weight of q−1, OpenFIGI + price-verified CUSIP mapping), `data/wikiviews.py`
  (Wikidata CIK→article, article + redirect pageviews, abnormal-attention signal excluding day t),
  `backtest/xsection.py` (monthly IC, portfolio evaluation with PSR of excess), two scripts, 13 tests.
  - X13F: 1,144 managers / 9,036 filings with an investable best idea. Best ideas Sharpe 0.55 vs SPY 0.67
    (PSR excess 0.18 at 10 bps), *below* the same managers' non-best holdings (0.65); best-idea-count IC
    −0.001 (t −0.2). GURU did worse (Sharpe 0.41).
  - XWIKI: 90% of instruments mapped. IC +0.015 (t 1.5, continuation sign); top-quintile weekly Sharpe 0.41
    at 10 bps, bottom-quintile 4-week 0.32; PSR excess ≤ 0.31.
  - 10 registry rows (4 exploration, 4 stress, 2 IC with blank Sharpe). One disclosed post-dry-run fix:
    X13F-2 runs with band 0 (the 0.002 band blocked its ~0.05% entries).
  - **Decision (Claude):** drop both as standalone strategies. Wikipedia attention could reappear only as
    one slow feature inside a composite, as a new hypothesis.
  - Data notes (research/topics/alt-data-behavioral.md → Unconventional): Wikimedia pageviews 429 at ~10 req/s; OpenFIGI keyless
    ~125 CUSIPs/min. A free OpenFIGI API key (needs an account, i.e. Jeff) would make 13F remaps 10× faster;
    not needed now.
- 2026-10-31: **Round 3 run once** (pre-registered before running, commit 37dd948):
  `strategies/round3.py`, `tests/test_round3.py`, `scripts/round3_trials.py`. 30 registry rows were
  logged (trials, stress at 10/20 bps, B1 comparators); the registry now has 94. Both trials passed.
  A post-run look-ahead check on real data (truncation at 6 dates in 2000–2015) came back clean.
- 2026-10-31: **Pro validation toolkit** `backtest/validation.py`: Hansen SPA + White RC (stationary
  bootstrap, Politis-White block length), Carver + Harvey-Liu (Bonferroni/Holm/BHY) haircut Sharpe,
  Carver speed limit (+CLI), monthly cross-sectional IC with lag decay (optional
  `SignalStrategy.scores()`), CSCV/PBO, `summarize` (printed by the research CLI). Registry stores
  `returns_hash`; `trial_stats()` implements the counting rule. Re-ran A1–A3/B1/B2/C1 once
  (`kind="rerun"`, identical Sharpes) to save returns and ran everything on the registry
  (`scripts/validation_round1.py`; results in RESEARCH.md). Added `research/prereg/TEMPLATE.md`.
- 2026-10-31: **Unattended monitoring + weekly digest.** Added the `monitor/` package and
  `monitor.yml` (weekdays 21:30 UTC, `contents: write` only).
  - Daily checks: heartbeat/dead-man, safeguard outcomes mapped to tiers, broker fills and
    equity sanity, and drift metrics (fills vs open, tracking vs shadow sim, turnover, cash drag,
    weight drift, B1 vol vs target, exposure KS vs a DEV reference).
  - Self-test: offline pytest plus an engine dry run; a failure sets DEGRADE.
  - Output: HALT_SAFE/DEGRADE/RESYNC flags that the engine obeys (minimal hook in `live.py`:
    status `held`, reason `resume`), alert files, `health.json`, `selfheal.log`, and a Friday
    plain-English digest in `reports/weekly/`.
  - Verified with 19 offline tests and a `--dry-run` against the real paper account (empty,
    not started: green). See the open items below.
- 2026-10-31: **Fixed three data bugs (cache overwrite, Alpaca BIL split, Alpaca SPY dividends).**
  - **Cache overwrite (closed).** `BulkBars` now merges instead of replacing: a request outside the
    cached range downloads only the missing head/tail (7-day overlap) and merges it (union of dates,
    newer bars win, manifest keeps the widest contiguous range). If the overlap disagrees by > 0.02%
    (Alpaca's adjustment base moved), the whole range is re-downloaded. Writes are atomic
    (temp + `os.replace`) under an `flock`, re-reading the file first; `coverage.json` records
    first/last bar, bar count and update time per symbol. Tests: a shorter request never shrinks the
    cache; three concurrent writers keep the union. **Restored coverage** (download only, no 2023+
    statistics computed): `bulk_all` QQQ, IEF, AGG, DBC, EEM, SHY, VNQ were DEV-only (2016-01-01 →
    2022-12-31) and now run 2016-01-04 → 2026-10-30 (2,723 bars, same as SPY); SPY itself had already
    been re-extended by a later request; `bulk_raw` BIL was DEV-only and is now full range.
    Caveat: processes still running the *old* code don't take the lock and can still overwrite.
  - **Alpaca BIL reverse split (closed).** New `data/corporate_actions.py` holds the shared repair;
    `BulkBars` (adjusted reads) and `AlpacaDataSource` (daily bars) apply it, and
    `stock_inputs.repair_unadjusted_splits` is now a wrapper over it. A clean-ratio jump > 40% is
    repaired only when the raw move agrees and there's evidence (Alpaca's corporate-actions feed lists
    the split, which it does for BIL: ex 2017-11-30, 2→1; or the instrument is too quiet to move that
    much). Every repair is logged and kept in `.repairs`; the cache keeps Alpaca's bars as delivered.
    Scan of all 1,252 adjusted symbols: 52 clean-ratio jumps checked, **1 repair (BIL 2017-11-30)**;
    the rest are genuine moves or already-adjusted splits. Repaired BIL DEV CAGR 0.89% vs Yahoo 0.89%
    (was 11.4%).
  - **Alpaca SPY missing dividends (closed).** New `data/benchmark.py`:
    `benchmark_total_return(symbol, start, end)` keeps Alpaca's bars and patches distributions Alpaca
    skipped, using longhist's cached Yahoo dividend calendar (method `alpaca_patched`, the default;
    `method="longhist"` returns Yahoo total return directly). On DEV it patches exactly 2016-03-18
    (0.51%) and 2018-06-15 (0.45%); patched SPY CAGR 11.633% vs Yahoo 11.634% (Alpaca 11.480%).
    `run_dev` and `run_holdout` use it by default (`benchmark_total_return=True`; rows get
    `[bench:spy_tr_patched]` in notes); `run_strategy_library.py` patches SPY as asset and benchmark
    unless `--no-spy-total-return`. **Past registry rows were not re-run or edited**: their DEV SPY
    benchmark is ~15 bp/yr low (research/topics/long-history-data.md → Long price history).
- 2026-10-31: Paper bot verified end-to-end on GitHub Actions (dry run OK). Fixed a secret-upload bug (`--body -` stored a literal "-"). The first live paper orders go in Mon 2026-11-02.
- 2026-10-31: **Portfolio allocator + crash rehearsals.**
  - `portfolio/allocator.py`: fixed risk budgets, Ledoit-Wolf inverse-vol, or a 50/50 blend; quarterly with a
    5% band; optional vol overlay; RiskManager caps applied after aggregating across sleeves; no expected returns.
    `PortfolioStrategy` runs a combined portfolio through the engine.
  - `backtest/stress.py`: historical episodes 1987–2022, synthetic shocks, and block-bootstrap DD/underwater
    bands. `research/deployments.csv` (header) + `portfolio/deployments.py`. 23 tests.
  - **B1 vs SPY, 1980–2022** (not trials, nothing logged): Sharpe 0.72 vs 0.64, max DD −44.9% vs −55.2%. 2008:
    −34.5% vs −54.8%. COVID: −19.1% vs −33.4%. 1987: −25.6% vs −32.9%. 2000–02: −43% vs −47%, recovering
    *later* than SPY. Gaps hit B1 fully. Monte Carlo p99 max DD: −19% per quarter, −29.5% per year, −40% per
    3 years. Tables are in research/topics/results-audit-holdouts.md → Stress rehearsals and `reports/stress/`.
  - **Decision (Claude):** B1's kill rules use these p99 bands at quarterly review only (draft in
    `portfolio/deployments.py`). They get recorded when B1 goes to paper.
- 2026-10-31: **E1 exploration (LightGBM ranker vs equal-weight composite): ❌ no edge.** I pre-registered
  it (`research/prereg/explore_e1_lgbm.md`) before training, then built `ml/` (PIT 25-feature panel, purged
  and embargoed annual walk-forward, 5 seeds × 3 windows, 50% neutralization) and `strategies/ml.py`. Over
  60 test eras (Dec 2017 → Nov 2022) the model's IC was −0.0005 (t −0.03) vs the composite's +0.031 (t 1.19),
  with a paired t of −0.80. At 10 bps the model's Sharpe was 0.32 (beta 1.23, turnover 8.5×), vs 0.39 for the
  composite and 0.52 for SPY. DSR with N = 46 is 0.00. Six registry rows were added (`kind=exploration`).
  **Decision:** no ML stock-selection follow-up on DEV. Gradient boosting doesn't add value over a linear
  composite on our large-cap universe, consistent with the literature. Exploration-track only; nothing goes
  to paper. Dependency: optional `ml` extra (`lightgbm`) plus `brew install libomp` on macOS (installed
  locally, free).
- 2026-10-31: **Round-2 confirmation trials run (both FAIL).**
  - Added `strategies/round2.py` (`stmom_top500_long`, `spy_vixtarget`, `estimate_kappa`, κ
    frozen at **0.7464** from 1990–2015, `share_events` / `build_stmom_inputs`).
  - Added VIX (FRED VIXCLS) to `data/longhist.py`, plus `scripts/run_round2.py` and
    `tests/test_round2.py`.
  - Logged 5 registry rows (R2-1 dev + 2 stress, R2-2 dev + robustness_predev); N = 45.
  - B1's existing DEV and PRE_DEV rows were reused after an unlogged exact reproduction.
  - Input fixes made before any result:
    - multi-class filers had no share count (fallback to weighted-average basic shares);
    - post-split counts were dated before the ex-date (GOOGL 2022);
    - XBRL unit errors.
- 2026-10-31: **EDGAR event harness + exploration studies E-13D and E-VETO (DEV only).** Built `data/events.py` (event table from master index, 13D headers/Item 4, submissions JSON, 8-K docs, full-text search; activist 13D, auditor resignation, CFO exit without successor, NT 10-K/Q, going concern, IPO lockups; refuses anything after 2022), `backtest/events.py` (next-open-after-acceptance entry, CARs vs SPY and size-matched ETF, month-clustered t, veto mask), two scripts and 23 offline tests. Pre-registered in `research/prereg/explore_events.md` before any result. **E-13D: not promising** (primary CAR60 +2.25% vs size ETF, t 1.57 < 2; universe names show nothing; the no-13G-exclusion sensitivity is t 2.6 but can't be promoted). **E-VETO: rejected** (A1 Sharpe 0.590 → 0.572; red-flag names don't underperform after the next open). 6 `exploration` rows logged. Details: research/topics/results-exploration-edgar.md → EDGAR event studies. **Decision:** no veto overlay on A1; 13D stays exploration-only.
- 2026-10-31: Alpaca paper keys stored as encrypted GitHub Actions secrets (`ALPACA_API_KEY`, `ALPACA_SECRET_KEY`).
- 2026-10-31: Doc gate now treats `research/` records as docs (Jeff approved).
- 2026-10-31: **Long pre-2016 history for ETF robustness.** Added `data/longhist.py` (Yahoo chart API + FRED DTB3,
  free and keyless; Stooq is now CAPTCHA-gated and Tiingo needs a key). It computes its own total-return adjustment,
  which matches Yahoo's adjclose to 0.0 bp, repairs misdated distributions, adds a T-bill `CASH` index and optional
  mutual-fund proxies back to 1980, and refuses holdout dates. Also added `backtest/periods.py` (`PRE_DEV` 1993–2015
  and `run_predev`, logged as `robustness_predev`), `scripts/longhist_checks.py`, and offline tests. Cross-checked
  against Alpaca on DEV: 10 of 13 ETFs agree within ±6 bp/yr. SPY is +15 bp (Alpaca misses dividends), DBC is −21 bp,
  and BIL is broken in Alpaca (see Known Bugs). There were 3 sanity trials on PRE_DEV. Faber 10-month SMA: 10.1% CAGR,
  Sharpe 0.81, −20% DD, vs SPY's 8.9%, 0.54, −55%. `trend_sma` 200d: 6.8%, 0.59, −29%. Details are in RESEARCH.md.
  **Decision:** PRE_DEV is a run-once robustness check per finished DEV candidate, never a tuning set.
- 2026-10-31: **Paper execution engine.** It has seven parts:
  - `AlpacaBroker`: paper-only, raw-data, retries, idempotent submits;
  - `plan_rebalance`: band, $25 minimum, 1% cash buffer, fractional/whole shares, OPG + day
    legs, no shorts or leverage;
  - safeguards: data integrity, pre-trade validation, turnover sanity, order sanity,
    reconciliation with automatic retry and re-baseline, deterministic client ids;
  - the shadow test: fill slippage vs the open, and simulator equity with tracking error;
  - a daily `LiveEngine` with CLI (dry-run default, clock/calendar window, rebalance-day logic,
    bootstrap/repair, kill switch, capital cap, markdown + JSON reports);
  - a lightweight live data path (cold top-500 universe build ~60 s, warm ~10 s);
  - the `paper-trade` GitHub workflow (reports on the `paper-reports` branch, ~2 min/run).

  There are 40 offline tests with a `FakeBroker`, including failure drills. A real paper dry run
  of `buy_and_hold` (Sat 2026-10-31) planned 131 SPY market-on-open shares for 2026-11-02. A
  `momentum_12_1` dry run on the live top-500 universe planned 99 orders, with all safeguards
  green. No orders were placed, because it was a weekend and outside the OPG window.
- 2026-10-31: **Pre-2016 signal check (OSAP/French), round 1.** Pre-registered in
  `research/prereg/round1_osap_check.md` before any download. Built `backtest/academic.py`
  (OSAP 2026.10 + Ken French loaders, clipped at 2022-12) and `scripts/osap_check.py`; 6 offline
  tests; added `pyarrow`. 17 registry rows (`kind=robustness_osap`). Post-publication, 1990–2015,
  VW top quintile vs market: **only SUE passes** (+1.3%/yr, t 1.6, not robust to deciles); accruals,
  net issuance, 52-week high, momentum and residual momentum fail; GP inconclusive (24 months).
  COMP-A1 −0.3%/yr, COMP-A2 +0.5% (t 0.6): both fail. Post-2005 every leg is ≈ 0 or negative.
  DEV sanity: our issuance/52w/momentum legs track the academic ones (excess corr 0.45–0.62);
  GP (0.16) and SUE (0.17) don't. Details: research/topics/results-round1.md → Pre-2016 signal check.
- 2026-10-31: **Intraday round 2 (exploration track): auction-only and low-turnover ideas; nothing graduates.**
  - **Research:** Phase A literature review in research/topics/intraday-literature.md → Intraday round 2. Rejected
    without spending a trial: cross-sectional end-of-day reversal (3.4 bp/day in large caps),
    pre-FOMC drift (gone after 2015), gap fades, LETF/gamma flows, and ORB.
  - **Pre-registration:** `research/prereg/round2_intraday.md`, committed before any code or
    result.
  - **Built:**
    - `run_auction`, an OPG/CLS auction-fill simulator that can hold overnight;
    - closing-auction MOC exits for `run_intraday`;
    - 4 auction strategies and `scripts/intraday_round2.py`;
    - 13 new offline tests (look-ahead, hand-computed costs, flat at the end).
  - **Ran 5 trials** (8 base rows, `kind="exploration"`) plus 16 cost-stress rows: 24
    registry rows, N = 59.
  - **Nothing graduates.** Every trial fails the pass bars at the §6 floor of 5 bp per round
    trip:
    - **R2I-1 overnight hold:** Sharpe −0.30 on SPY.
    - **R2I-2 overnight after a late sell-off:** doubles the overnight edge to +7 bp (SPY) and
      +9.5 bp (QQQ) gross, but reaches only 0.27 / 0.46 vs SPY's 0.68.
    - **R2I-3 month-end rebalancing:** 0.22. **R2I-4 turn of month:** 0.33.
    - **R2I-5 noise-area with a CLS exit:** 0.15 on SPY, 0.58 on QQQ (QQQ PSR 0.94).
    - DSR is 0.00 for all.
  - **Decision: S3 stays research-only.** QQQ R2I-2 and R2I-5 beat SPY's Sharpe only at the
    1 bp auction base cost, so they'd be revisited only with *measured* auction costs.
    Alpaca paper can't provide that, because it fills OPG/CLS like market orders.
  - **Side effect, fixed:** the first run's daily loader asked for 2016-01-01, which missed
    the manifest's 2016-01-04 start. BulkBars then rewrote the shared
    `~/alpha-bot/data/cache/bulk_all/{SPY,QQQ}.pkl` with DEV-only copies (they had run to
    2026-10).
    - The loader now asks from 2016-01-04.
    - BulkBars re-downloads automatically when a later range is requested, so nothing is
      lost. I deliberately did not re-download 2023+ myself.
    - IEF's file had already been rewritten DEV-only by another process at 17:32.
- 2026-10-31: **Survivorship gap closed with free SEC data** (`data/delisted.py`). It builds ticker-by-date for
  every Form 3/4/5 issuer 2015–2026 (47 bulk quarters), marks dead tickers against today's SEC map, and classifies
  why each ended from submissions JSON (bankruptcy / merger / deregistration / renamed). It covers ~99% of $1B+
  float issuers. That adds 1,197 candidates; the new `universe_top500v2_2026-10-30.pkl` gains 39 names that were in
  the top 500 at some point (BHI, TWC, SCTY, PNRA, WFT, ENDP...). Later-dead share 2016/17/18: 16.5/16.1/13.9% →
  18.4/17.0/14.1%; 2019+ unchanged. Bigger effect at top 2000: 2016 26→32%, 2017 26→29%. **Decision:** the
  default `load_universe()` is unchanged so running research isn't silently changed. Use `tag="v2"` for new work,
  and always for anything below the top 500. `delisted.end_reason()` exported for the delisting haircut.
- 2026-10-31: **Current-quarter insider data closed: built `data/form4_live.py`.** It discovers Form 4/4-A filings from
  EDGAR's daily master index, fetches each filing's XML, converts it to bulk-format rows, and runs the unchanged
  `edgar.parse_form345`, so the schema and dtypes are identical and `insider_purchases`/`insider_buy_signal` work
  unchanged. The per-day cache is incremental, resumable, and idempotent, and failed fetches are retried.
  `load_insider_trades_live()` combines bulk + feed with edgar's amendment de-dupe and routine flag.
  - Validation on 2026-09-14 → 09-30 against the bulk set: 5,225/5,225 rows reproduced (100%), 0 extra. All
    remaining differences are bulk-side: an arbitrary co-owner order on joint filings, a quoting artifact, and one
    bulk row-mix-up (research/topics/sec-edgar-data.md → SEC EDGAR).
  - Backfill to 2026-10-30: 9,314 filings in 33 min, done. A daily run takes about 1 min (1–5 min on spike days).
  - Decision: the live primary owner on tied joint filings is the first XML owner. It's deterministic, while bulk's
    choice isn't reproducible. No edgar.py edits.
- 2026-10-31: **Lazy Prices signal data built** (`data/filing_text.py`; signal data only, with 0 trials and no returns
  looked at). It holds 7,596 10-Ks (2013–2022) for 889 CIKs of the ever-top-500 universe, with 0 download errors
  and 6,680 year-over-year pairs. Item 1A was extracted for 98.9% of filings and Item 7 for 97.5% (with the
  Exhibit 13 fallback). Universe coverage is 90–92% per year. IDF uses only earlier filings. A hard guard blocks
  2023+ filings. The panel is keyed by acceptance + 1 day and goes stale after 15 months. 18 offline tests.
  Diagnostics are in research/topics/sec-edgar-data.md → Lazy Prices signal data.
- 2026-10-31: **Reliability suite (property + replay) and 12 bug fixes.** Added `tests/property/` (61 property
  invariants; `ci` profile by default, `HYPOTHESIS_PROFILE=thorough` for 3,000 examples), `tests/replay/` (golden
  master on a committed synthetic scenario) and `tests/test_reliability_regressions.py` (one regression per bug; all
  fail on the old code). Thorough run: ~144k generated examples
  (3,000 per light property, 600–1,500 for heavy ones). The first thorough run found bug 12, which the ci profile
  had missed. The final run is green. **Bugs fixed:** (1) engine+vector: commissions left out of buy cash-scaling → cash < 0;
  (2) engine: cash short of fees gave a negative scale ("buys" that sold) and recorded zero-qty buys; (3) engine traded
  a symbol at its stale close on days it had no bar (incl. after delisting); (4) engine+vector: 0/negative/inf price
  prints → NaN equity or trading at 0 (now = missing); (5) vector: a NaN weight cell inherited the previous row's
  target (documented as 0) and a ±inf cell zeroed the rest of the row; (6) `RiskLimits` accepted NaN/negative/inf
  limits, silently disabling caps or forcing shorts; (7) `RiskManager` dropped numpy float32/int64 targets as invalid
  and crashed on huge ints; (8) `scores_to_weights(top_quantile=…)` over-selected (7% of 100 names → 8);
  (9) **holdout leak:** `clip_to_dev` / `Panels.clip` used `.loc[:end]`, which on an unsorted index keeps rows after
  the end label; (10) `fundamentals_panel` skipped the 15-month staleness rule that `fundamentals_as_of` applies;
  (11) float-noise dust orders (each would pay a commission); (12) vector bought names with an open but no close yet
  (or past their last close) → NaN equity. **Impact on past results: none.** Re-ran `momentum_12_1` (top 50, ± trend
  filter) on the cached top-500 universe and the SPY / 6-ETF engine backtests with old vs new code: final equity and
  costs identical to the cent (only the 6-ETF engine trade *count* drops 539 → 267, the zero-qty records of bug 2).
  RESEARCH.md numbers stand; intraday code paths were unchanged. Known, documented limits (not bugs): the vector
  delisting rule knows a name never trades again (cash-out at last close, by design); the reference engine never
  liquidates delisted names; a noise-free *constant* return series gets a meaningless huge Sharpe (std is float
  noise); a commission larger than a sale's proceeds can leave cash slightly negative; if an intraday window starts
  on the panel's first session, that session is the equity base (its P&L isn't in `returns`).
- 2026-10-31: Intraday branch merged. Corrected its trial count from N = 31 to 22 in RESEARCH.md; no verdict changed.
- 2026-10-31: **S3 intraday built and tested; nothing passes.** I built minute SIP data (DEV only, calendar sessions, DST and
  half-days), an intraday backtester (fills at the next bar open, 2 bps/side + 1 bp MOC, no leverage, flat overnight), and the
  Gao and noise-area strategies with offline look-ahead tests (mutation-checked). I ran 6 pre-registered trials (I1/I1b/I2/I2b/
  I3/I3b), stress tests at 4 and 6 bps, and QQQ robustness, for 19 registry rows. Best: noise-area long-only, Sharpe 0.20 vs
  SPY's 0.71, PSR 0.70, DSR 0.00 (N = 31), negative at 4 bps. Gao loses in every year. **Decision: intraday stays
  research-only.** No paper deployment and no SIP plan purchase. Any future version would be long-only. Details are in
  research/topics/results-intraday.md → Intraday.
- 2026-10-31: **Strategy library + 6 pre-registered DEV trials.** It has these parts:
  - `strategies/library.py` (A1–A3 quality composites with a 50/100 buffer, B1–B2 SPY
    vol-target/trend sleeves, C1 vol-scaled A);
  - `data/stock_inputs.py` (point-in-time EDGAR signal panels, CIK resolution via Form 4 issuer
    CIKs, SIC, split-adjusted issuance, SUE, insider buyers);
  - `backtest/delisting.py` (−30% bankruptcy haircut);
  - runner scripts and 23 new tests (look-ahead checks for all six strategies, buffer,
    haircut, vol target).

  Bugs fixed: the GOOGL-type split timing in issuance, XBRL share-unit errors, and BIL's
  unadjusted 2017 reverse split. Results, DSRs, and stress tests are in RESEARCH.md. None
  beats SPY with confidence; B1 is the candidate. Registry now has 16 rows. Holdout not touched.
- 2026-10-31: `data/edgar.py` built: point-in-time SEC fundamentals (by filing date, 1-day lag, TTM/YoY, monthly
  panel) and Form 4 insider trades 2015+ from the bulk data sets (P/S, roles, 10b5-1 and routine flags, cluster-buy
  signal). Offline tests include a no-look-ahead proof. Sanity-run on 10 large caps. Found that the XOM ticker moved to
  a new CIK in 2026 (handled), and that Alpaca has bars for delisted stocks but an incomplete asset list
  (research/topics/survivorship-universe.md → Survivorship).
- 2026-10-31: Fix: agent worktree links committed by mistake were removed, and `.claude/worktrees/` is now gitignored.
- 2026-10-31: **Research harness.** It has five parts:
  - a fast vector engine that matches the bar-by-bar engine exactly on real SPY and 6-ETF data;
  - a `SignalStrategy` interface with `scores_to_weights` and a look-ahead checker;
  - a bulk Alpaca downloader and a survivorship-aware, monthly top-500 liquid universe;
  - DEV-only tooling (hard clip, walk-forward, sweeps, trial registry `research/trials.csv`, PSR/DSR);
  - a flag-gated, logged holdout runner.

  Smoke test results (12-1 momentum) are in research/topics/backtest-results.md.
- 2026-10-31: Backtester built and run on real 2016–2026 data (results in research/topics/backtest-results.md). 14 tests passing.
- 2026-10-31: Alpaca paper keys installed. Connection verified (PA33TQDMN, active, $100k).
- 2026-10-31: Researched strategy evidence, Roni's deck, SEC EDGAR, and Alpaca paper limits (RESEARCH.md).
  Added `scripts/check_connection.py`.
- 2026-10-31: Python skeleton: config (paper default, live double-gated), core types, Strategy/DataSource/Broker
  interfaces, RiskManager, 8 passing tests, ruff clean.
- 2026-10-31: RESEARCH.md created and seeded with broker, market data, and PDT research.
- 2026-10-31: Hooks auto-enable in fresh clones opened with Claude Code (SessionStart hook).
- 2026-10-31: Repo created (private), with README, CLAUDE.md, ARCHITECTURE.md, ISSUES.md,
  and a pre-push doc gate.
