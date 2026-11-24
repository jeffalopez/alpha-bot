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

- 2026-11-18: **Ops round 4** (Claude): the stock-slot prewarm is dispatched at night by the cloud dispatcher's
  release start (no cron; never in [06:00, 12:00) ET); slot5's fund-closure watch runs in monitor.yml on Fridays (LOG
  alerts; a malformed record never breaks health.json); release verification + self-test use pytest-xdist when the release's dev lock has it; the
  `research_rerun` optional job stays off for good (reruns are interactive work on the Mac, CLAUDE.md §7).
- 2026-11-19: **Jeff's go-live terms** (chat): (1) **first live size $1,000**, in the IRA, more added step by step as
  the live record proves out (Claude writes the steps in advance, tied to live-vs-paper record length, not to a good
  month); (2) **risk policy = the goal** (beat SPY with falls no deeper than SPY's), no separate tolerance; (3)
  **leverage only on proof**: a book must first win unlevered with real money, then leverage is added in steps; (4)
  **no new paid tools without proof** (E3 Claude filing reader declined); (5) **GitHub Pro deferred**: at $1k it would
  cost ~4.8%/yr, so go live on GO_LIVE Part C Option B (free) with the Mac as backup; buy Pro (~$4/mo) once live
  capital passes ~$10k. Also closed: `no_shorting` account setting (pre-trade validation already blocks shorts) and the
  optional deploy key / data-only account (not needed). Follow-up (Claude): at $1k the engine's $25 minimum trade
  makes the multi-fund books skip top-ups (B1 is unaffected); study a lower floor for small accounts.

- 2026-11-19: **Jeff: "if it makes the bot better please implement; I shouldn't have to approve upgrades each time."**
  Standing approval for improvements, including one-time `BUDGET_OVERRIDE=force_release` release runs that keep the
  month under the 2,000-minute cap. Still Jeff's: real money / live, new paid spend, live-account settings.

- 2026-11-18: **No point-in-time CIK→ticker source beyond today's cascade; not built** (Claude). SEC submissions JSON
  carries only *current* `tickers`/`exchanges`; `formerNames` are dated names, not tickers, and matching them to
  Alpaca asset names would be fuzzy with unknown precision. The PIT tier that exists (Form 3/4/5 issuer trading
  symbols by filing date) is already `map_ticker`'s second step. Unmapped 13D subjects are mostly non-Section-16 or
  unlisted issuers (of 737 with cached submissions, 468 show no exchange today). E-13D's DEV study is closed (never
  re-tested), and the forward test maps at the look with the same cascade, reporting the current-map-only share.

- 2026-11-18: **Stock-research data defaults + GP/SUE verdict** (Claude, FP1). New preregs on Alpaca stock panels use
  the `v2` survivorship build and the EDGAR end-reason delisting haircut (`universe_tag: v2, delisting: edgar`; 55% for
  8-K 1.03 bankruptcies, Shumway-Warther); code defaults stay v1 / uniform 30% so every logged row reproduces. GP and
  SUE are not buggy (EW-vs-VW comparison; like with like 0.70–0.79 / 0.48), so GP stays as registered (slot3 inputs
  unchanged). Per-class share counts (XBRL instances) not built: total via the weighted-average fallback.
  [results](research/results/fundamentals_panel_fix_2026-11.md), [defaults](research/topics/survivorship-universe.md#research-defaults-delisting-haircut-by-end-reason-mlp-units-share-counts-2026-11-18)

- 2026-11-18: **Forward exam A4 / §8.4: day-0 bootstrap fills are outside the A4 window** (independent ruling,
  blind to results: [ruling](research/audit/2026-11_forward_exam_ruling_A4_day0.md)). §5 measures A over
  "sessions 1–126" (§4: sessions after day 0), so A4 and the slot9 control-void A4 judge only fills inside the
  window, identically for every slot; day-0 fills are reported next to A4, A5 still judges them. An A4 window with
  no fill is NOT_TESTED (a buy-and-hold control is "not evaluable", not void; §8.4 voids only on a FAIL). No
  rule, bound or spec changed. Evaluator + tests updated; replaces the 2026-11-18 §8.4 backlog item.

- 2026-11-18: **Actions minutes, round 3: merge per-slot jobs only where no slot waits on another's clock** (Claude).
  monitor.yml's 9 slot/lab jobs and release.yml's 9 dry-run jobs are now steps of one job each, keys step-scoped
  (each step holds one account's pair; its own worktree, temp dir, cache, push; `!cancelled()`); paper-trade and the
  labs stay one job per slot (OPG / close windows: a slow or hung slot must never delay another's orders).

- 2026-11-18: **DSR variance rule + stress-band rule + prereg-required logging** (Claude, gap G9). DSR: N = whole
  registry; V = the candidate's class only (daily-bar vs intraday/auction rows; monthly/IC rows never), per-family V
  rejected (too lenient); no past verdict flips. Stress bands: 63-session blocks, band = worse of p99 and the deepest
  real episode. `log_trial` refuses trial rows without a committed prereg (exempt: rerun/walk_forward/stress/
  methodology). [rules](research/topics/validation-methods.md), [README rule 12](research/README.md)

- 2026-11-18: **Jeff pre-approves improvements** ("yes to all future ideas that would improve the bot"; also yes to the
  G10 options archive using the read-only paper data key). Claude no longer asks about engineering/research choices or
  paper/data-only keys; still asks for real money, new spending, live-account settings (CLAUDE.md §3/§4). No scheduled
  improvement session (Jeff: "I'm here now to keep you going"; created then removed the same evening): Claude keeps
  working through open items within the conversation instead of stopping after each reply.

- 2026-11-18: **Standing order (Jeff): keep improving the bot at a professional level until a book beats SPY, then keep
  going to widen the gap.** Never "done": each session with no direct ask picks the top item from the improvement
  queue (gap analysis G5+, long-history reruns of near-misses, implementation-change track), under §6 rules unchanged.

- 2026-11-18: **Execution robustness batch: decisions** (Claude; `tests/test_execution_robustness.py`). (1) Account
  pin fails CLOSED: a pinned slot halts (`account_identity`) / the lab refuses when the broker omits `account_number`;
  all 9 slots are pinned, so a correct slot can't be stopped. (2) Corrupt engine state / virtual ledger: restore stays
  MANUAL, fail closed: typed `StateUnreadable` before any order, file kept, restore hint in the error (writes are
  atomic, so a bad file = a bad merge/edit; the state holds what was submitted, a held slot beats a guess). (3) Sector cap: LOG-only
  `sector_concentration` check (> 40% of target weight in one SIC 2-digit group), never blocks: the stock slots are
  forward tests of strategies backtested without a cap, and SIC 73 is already 32/36/21% of slot2/3/6's latest
  targets (none flagged; ETF slots have no SIC); a real-money cap belongs in the go-live risk policy. (4) Live-inputs
  split-price cache: not built: the result cache already serves every run after a month's first and the stock slots
  are `reconcile_only` off rebalance days, so it saves ~1 min per slot per month, while cached back-adjusted closes
  can't detect a retroactive Alpaca corporate-action fix. (5) slot6 rate: a 100-order rebalance makes 117 calls
  (one list call verifies), peak 117/min vs the pacer's 170 and Alpaca's 200: pacer unchanged.
- 2026-11-18: **Merger arb closed as a T-bill substitute: hold-to-close X-MA-H ❌ FAIL; no paper step** (Claude). Same
  deal list and entry band as X-MA, each deal held once to cash-out / 8-K 1.02 break / 365-day stop, 10% each, rest
  BIL, per-name range costs: DEV 0.37%/yr vs BIL 0.89% (PSR 0.44, max DD −13%, turnover 9.9× vs X-MA's 16×); three
  breaks (ROG, AKRX, PACB) erase ~156 closed deals' gains. Deals + SPY: 6.2% vs SPY 11.6% (DD −17.7% vs −33.8%);
  family SPA vs SPY p 1.00. 10 rows, N 751 → 761 ([results](research/results/merger_arb_hold.md)).

- 2026-11-19: **TM-B investable momentum: ❌ FAIL, closed as a return claim; no paper step** (Claude). TMB-I (VW top
  decile 12-1 of the point-in-time top 1000, caps from SEC filings, same 20%-vol brake) tracks French `Hi PRIOR` (corr
  0.95 / 0.85 market-relative) but on DEV 2017-08 → 2022 made 6.7% vs SPY 10.4% (SPA 0.39, 1 of 6 bars; point estimate
  negative, so not "underpowered"). Unscaled variant (13.9%, DD deeper than SPY) is not a candidate: picking it now
  would be tuning. ([results](research/results/tmb-investable.md))

- 2026-11-19: **ETF flow reversal (EFR-1) closed for sector SPDRs** (Claude). One pre-registered run: 50% SPY + 50% in
  the 3 sector SPDRs with the largest 1-month share outflows (SSGA shares, lag 1 session), pooled 2006–22: −0.78 pp/yr
  vs SPY, SPA p 0.73, IC ≈ 0, DEV −2.45 pp; not "underpowered" (negative estimate). No slot/config/gate change
  ([results](research/results/etf-flow-reversal.md)).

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

- PAUSED: no new research modules until the May 2027 forward exam (Jeff 2026-11-19); saves daily Claude usage. Remove this line to resume.

- 2026-11-02: first engineer run (PR #1, rerun-r3-1-spy-carver) was blocked by a queue test that rejected an empty queue;
  test fixed on main, the routine resumes the branch on its next run.
- To stop the daily research routine, add a line here that starts with `- PAUSED:` and a reason
  (`- PAUSED: ai-analyst` / `- PAUSED: fed-reader` stop only that routine; each keeps one `- ai-analyst:` /
  `- fed-reader:` line here).

- ai-analyst: 2026-11-24 scored 3 filings (1 earnings releases), 190 rows on file; research/ai-scores-2026-11-24

- ai-analyst-next400: 2026-11-24 scored 5 filings (5 earnings releases), 424 rows on file; research/ai-scores-next400-2026-11-24

- fed-reader: 2026-11-18 scored 1 documents (minutes), 4 rows on file; research/fed-scores-2026-11-18

- 2026-11-04 research/fomc-cycle: FAIL (FOMC even weeks: gross Sharpe replicates 1994–2015 but ~50 switches/yr cost 0.69 Sharpe; DEV gross 0.24 vs SPY 0.67), PR #5; merge or drop: main session

## 📋 Backlog

### Forward exam and go-live

- [ ] **Weekly maintenance review: slot checkpoints.** Run `PYTHONPATH=src .venv/bin/python scripts/slot_checkpoints.py`
  (read-only); copy each slot's "verdict if today" into the weekly review. Act only on a checkpoint verdict, at the next
  month-end rebalance (prereg §7), logged in Decisions. First: 2027-02-03.
- [ ] **2026-12-01: slot2 → flagship SB-3** (`superbot_growth`, gold_share 0.2, scv AVUV, BIL; collar 5% as slot5) if
  `sb3_superbot`'s virtual record and slot5's 3× fills look sound. Test prep ✅ 2026-11-18 (stock-slot tests now
  use slot3/6 or read the stock set from config; with the switched config only the 4 guards below fail). Checklist,
  all landed and released (`last-green`) before the 12-01 12:50 UTC run, i.e. merged by ~11-30 evening:
  1. Decide on 11-30 from `sb3_superbot` (state/virtual on paper-reports; no data errors, turnover sane) and slot5's
     3× fills (A5 explanations); log it in Decisions. Not sound → nothing below; slot2 stays stmom.
  2. `config/paper_slots.yml` slot2: `role: flagship`, `strategy: superbot_growth`, `params: {cash_symbol: BIL,
     gold_share: 0.2, scv_symbol: AVUV}`, `symbols:` = sb3_superbot's 13, `lookback: 1400`, `order_policy: collar`,
     `collar_pct: 0.05`; delete `fundamentals`, `off_rebalance`, `order_style`, `cost_log`; keep account/keys/since.
  3. Same commit, the 4 guards: `test_slots` plan (slot2 row) + `ROLE_WORDS["flagship"]` in monitor/combined.py;
     paper-trade.yml `prewarm` matrix drops slot2 (test_prewarm_job...); monitor.yml `slots` job drops slot2's live
     cache restore (test_monitor_slots_job...); `scripts/build_expected_bands.py` for slot2's new strategy
     (test_committed_bands_cover_every_slot_with_provenance).
  4. Local dry run (`scripts/local_dryrun_all.sh`, slot2's own keys): the plan sells all ~77 stmom names and buys the
     13 ETFs within the bootstrap turnover limit, no unknown-position halt (first run: baseline = broker positions).
  5. After the 12-01 open: slot2's fills, post-open buys from the sells' cash, monitor health; forward exam unchanged.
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
  `slotN YYYY-MM-DD`) to [forward_exam_explanations](docs/history/forward_exam_explanations.md); all 14 through
  2026-11-17 are written there (slot1 1, slot8 2, slot5 11).
- [ ] **Forward exam: prereg ambiguities for the auditor** (2026-11-18 check against §5–§8, no new ones found): the
  evaluator's `AMBIGUITIES` list (19 readings, each the stricter or most literal; printed by `status` and in every
  verdict) is the full list. The auditor must confirm or reject each before the verdict; none may be re-read after a
  forward result is seen. Top ones: ≥ 3 executed rebalances applied to all candidates (§8.1 names B1); A2 read at the
  window end; A4 fails a fill without an official open; A5/A6 "explained" = order id / `slotN date` in ISSUES.md or
  docs/history; B4 day-0 close may be the peak.
- [ ] Review the shadow-test tracking error after ~20 paper sessions. It must be small and
      explained before any live proposal (CLAUDE.md §4).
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

## 🔎 Needs Claude review (weekly maintenance 2026-11-20; code not changed unattended)

(none open)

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

[h10]: ./docs/history/done-2026-10.md
[h11]: ./docs/history/done-2026-11.md
[d10]: ./docs/history/done-2026-10.md#decisions-full-text
[d11]: ./docs/history/done-2026-11.md#decisions-full-text
[o11]: ./docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
[d10i]: ./docs/history/done-2026-10.md#decision-index-removed-from-issuesmd-2026-11-03
