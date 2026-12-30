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

- 2026-12-29: **FWD-ENS forward test** (`fwd_ens_exam`, starts 2026-12-31; Jeff asked about combining strategies,
  testing deferred to me): 1/3 each exam book (B1, core, growth), reset monthly; must beat the best single book and
  SPY (risk-matched t ≥ 1.28 at session 504, no deeper drawdown, audit); look 1 can only kill. Prereg before code
  (research/prereg/fwd_ens_2026-12.md); expectation stated: modest at best (DEV corr with core 0.99), prior < 10%.
  DEV sanity only (not evidence), registry N = 812.

- 2026-12-29: **Review proposals merged (after the close)**: go-live rule D7a ("beats SPY" = a lead larger than luck:
  ≥ ~5 pp at the May verdict with no deeper fall; no-edge proposals ~2% instead of ~50%; plain SPY default), rollback
  hold until a `force=true` release dispatch, clearer monitor/weekly reports (new `postopen_missed`), the AI fetch fix
  (live SEC/Fed check passed 07:45 PT), report fixes. Held on branch `hold/after-jan4` until Jan 4 has run: monitor
  holds, overdraft on a decision morning, same-morning retry (local branch; the doc gate refuses pushing it alone).

- 2026-12-29: **Repo settings (Jeff: "I defer to you on all")**: `main` and `paper-reports` protected against
  force-push and deletion (no PR or status-check requirement: direct and bot pushes unchanged; `last-green` and other
  tags untouched); Actions now require approval for every outside contributor's workflow run.

- 2026-12-29: **Handoff from the independent review (Duet) taken over.** Merged the two fixes Jeff approved there
  (29dff5c7 order-path: skipped buys kept open, missed decision mornings caught up with a capped paper-only allowance,
  new-quarter SEC index gap and partial insider feed no longer stop slots 3/6; d32db42d FWD-TLH swap at the same open,
  Amendment 1): reviewed, suite 3,375 + thorough 216; release after today's close. Before day 0 (my research call):
  FWD-LEAN Amendment 1 (disclosure: likely FAIL on its cap share; stricter bar N4: SB-3 must hold EFO or TYD ≥ 25%
  of sessions or FAIL "not tested"); dated notes that the one-day buying delay stays for LEAN/TURN/MF. Remaining
  proposals (go-live rule, rollback hold, monitor, overdraft, retry-once, AI fetch) reviewed in the next days.

- 2026-12-29: **Lost-trade fixes + FWD-TLH same-open fix** (owner approved 2026-12-29; found by the independent review;
  none had cost a trade on an exam slot). (1) A buy the post-open / top-up pass skips keeps the trade open for repair
  instead of "complete". (2) A failed or missing decision morning on the change-date books (slots 1/2/5/8) is caught up
  next session; this reverses part of the 2026-12-01 decision. (3) A new quarter's SEC index missing in its first 5 days
  (403/404) no longer stops slots 3/6, and a partly failed insider feed is rebuilt, never cached. (4) A catch-up after a
  proven miss gets a capped turnover allowance (off for live). Side effect: a turnover refusal on slots 1/2/5/8 now
  repeats daily (HALT_SAFE on day 3) instead of going quiet. Forward exam: engine bug fix, §8.3 not invoked (dated note in
  its notes file). (5) FWD-TLH: the virtual runner sells and buys a swap at the same open, as its prereg §4 says
  (Amendment 1, before day 0, no bar changed). Rollback: `bash scripts/rollback_release.sh 4f377f84` + repo variable
  `RELEASE_FREEZE=1` (else the nightly dispatcher re-promotes main).

- 2026-12-29: `paper_adjust` cross-check skips a split's ex-date (it read the split value as a missing dividend; found by
  mutation testing before any held name split). Open (P2, before a held name splits; the first needs a dated note in the
  checkpoint prereg, statistic read from 2027-02-03): owed split shares outlive a sold position, and a missing price
  that evening values them at $0 (`paper_adjust.series`).

- 2026-12-29: **Independent review** (owner's request; [summary](research/topics/independent-review-2026-12.md)): no
  look-ahead, B1 replicates, no trading change made. Pushed: measurement only. `paper_adjust` cross-checks its dividends
  against the broker's own records (missed DBC / AVUV, double-counted credits), reported beside the unchanged booked series;
  `after_tax` adds a netted figure beside the pre-registered one; the weekly ranking uses total return for paper rows like
  the virtual ones; research corrections marked ✎. No forward-exam or checkpoint input changes. **For the Jan 1 review:**
  the go-live rule's odds, growth's A1 / A2 ruling, and how the exam treats a
  dividend paper does pay. Its order-path fixes are the first entry above.

- 2026-12-28: **Post-open "cost" was mostly the benchmark** ([note](research/topics/execution-postopen-cost-2026-12.md)):
  the pass's IEX-only quotes are wide on small/mid names while paper fills at the NBBO; re-measured (IEX mid only
  when its spread ≤ 50 bp, else the pass's last trade) slot2/3/6 cost +4.3/+3.8/+5.3 bp per traded dollar ≈ the
  half-spread (was +14.5/+19.3/−11.9). No trading change: a passive-then-escalate limit would save ~0.1-0.2 bp of
  equity per rebalance (noise; untestable on paper); SIP quotes are a paid plan (not proposed). Telemetry only.

- 2026-12-28: **Test isolation fix**: `forward_bench.py`'s main() (like forward_exam's) sets ALPHA_BOT_RESEARCH_ONLY=1
  for its process; its tests leaked it into the shared xdist worker, so 8-9 order-path tests failed depending on
  test order (the Mac release refused to promote: the gate worked). `tests/conftest.py` now restores the flag after
  every test. My 12-28 "9 failures were my unclosed bracket" was wrong: it was this order-dependent leak (L10).

- 2026-12-28: **Measurement upgrades** (no trading change; golden/replay identical). (1) Every fill gets a second
  benchmark, the fill-time reference (official open for auction fills, the pass's quote mid / last trade for
  post-open fills): `execution.csv` `fill_ref_*`; paper fill alerts judge execution vs it, the open stays reported.
  Real data: post-open fills vs fill-time ref slot2 +14.5 bp, slot3 +19.3, slot6 −11.9 (watch). (2) Live fees: the
  broker's FEE activities are read (fail = unknown, never 0) and the live monitor's "fees > 2× model" rule now
  compares them (Alpaca's live FEE row shape to confirm on the first statement). (3) Alpaca's monthly Rule 605
  summary is archived (Mac + monitor.yml, fail-soft, weekly check) with a cost reader for the live shadow test
  (Oct 2026 APCA S&P 500 market orders: 1.47 bp/side).

- 2026-12-28: **FWD-BENCH evaluator built** (`scripts/forward_bench.py`, 11 months early): `status` read-only;
  `look1` refused ≤ 2027-12-01 (KILL t ≤ −2.33 or ENDED only); `verdict` refused ≤ 2028-11-30 and until look 1 is
  logged; both need `--single-shot` + a committed CLEARED audit; constants verified against the committed prereg
  lines; 13 AMBIGUITIES (strictest readings) printed for the auditor. 21 synthetic tests. First real status (17
  sessions): all three members within noise of the same-risk SPY+BIL mix.

- 2026-12-28: **FWD-AI-2 universe pairing automated** (`top100.py --asof` writes top-100 + next-400 together;
  `--check` fails on divergence; next refresh: first weekend of Feb 2027, by hand per prereg v1 §4.1). **Data error
  found:** BeOne Medicines (ONC) valued per ordinary share, not per ADS (13:1): ranked 101 at $547 bn (true ~$42 bn)
  in next400_us_2026-10-30.csv, so `next400_capweight` and both V2 ledgers give it the 10% cap. Fixed for future
  builds (`CLASS_RATIO` 1/13); the existing snapshot/ledgers keep it (prereg amendments closed 11-30): **auditor note
  for the FWD-AI-2 verdict.** 3rd-Friday zero-trade DEV check: overnight leg ~nothing (SPY t 0.2), intraday fall on
  expiry days mostly quarterly + 2020: does not support registering `x3f-spy`; no execution change (a market move,
  not a cost, weak evidence).

- 2026-12-28: **Final live audit → fixes**: a kill switch / flatten can never be stopped by kept holdings (cap or
  pricing); a normal run with kept value ≥ cap fails closed (`kept_holdings_cap`); unheld `keep_positions` entries
  refused; monitor.yml's live job refuses an unverified release source; the play-money approval line must record
  the account holder's consent. GO_LIVE Part H: start EMPTY (no keep_positions), bootstrap timing, holder rules,
  stop order (kill switch → execute dispatch → LIVE_ENABLED=no), required LIVE REHEARSAL evidence line. Suites
  3,232 + thorough 216. **Auditor's verdict after these: sign off for a small play-money account once Jeff approves,
  the owner items are settled and the rehearsal passes.**

- 2026-12-28: **G5 re-run with the live engine's own settings** (`scaling_playbook.py --g5-live`, imports
  `live_rebalance_config` / `live_postopen_config`; old config reproduces the old rows exactly): core_portfolio
  fractional drag / TE = +24.7 / 17.6 bp at $500 (drag AT the 25 bp bar; 13.7 bp is per-order fee rounding),
  +20.3 / 17.5 at $750, +18.0 / 17.5 at $1,000: PASS; combined T4g (G5 + fidelity) PASS at all three. Whole shares
  only FAIL everywhere. Shadow simulator models the live cash policy (`shadow.live_trade_day`, live only; paper
  byte-identical): no systematic live-vs-sim gap, a slippage leak still shows. Suites 3,222 + thorough 216.

- 2026-12-28: **Second live audit → fixes** (verdict before: do not sign off). N1 live refuses a first run on a
  non-empty account unless the holdings are listed in `config/live.json` `keep_positions` (never traded, counted
  toward the cap); N2 monitor.yml's `live` job runs only scheduled / dispatcher runs on `last-green`; N3 the
  small-account check now uses the engine's own `live_rebalance_config` / `live_postopen_config` (test: identical),
  and live invests the collar reserve left after the post-open fills (to the 1% target, `-bq`, same guards):
  core_portfolio PASSES the fidelity bars at $500/$750/$1,000 (entry cash 1.1%, 0.26/0.66 pp vs $1M); N4 emergency
  procedure documented; N5 live practice runs named as such; N6 refuse an empty/unverified ref, approval scans
  limited to Decisions. Suites 3,208 + thorough 216. G5 and the shadow sim: done below; final audit next.

- 2026-12-28: **Live minimum trade scales with the account** (`rebalance.scaled_min_notional`: 0.5% of the capital,
  $1-$25; used by `LiveModeEngine._rebalance_config` and by the small-account check). ✎ 12-28 re-audit: the "PASS at
  $500-$1,000" was WRONG: the check modeled a 1% cash buffer, the live engine uses 2.46%; with it all three FAIL
  narrowly (cash 2.5% > 2.0%, path 1.60 > 1.5 pp). Fix in progress (model the live config; invest the reserve after the open).
  Paper slots unchanged ($25 at $1M). Suites 3,180 + thorough 216 green.

- 2026-12-28: **Independent live-path audit → fixes** (verdict before: do not sign off). Engine: `halt` cancels the
  day's own resting orders until the close (flatten keeps its sells); live never re-baselines an unknown position and
  needs the corporate-actions feed to accept a split; live sends fractional legs only in the post-open pass; live cash
  buffer covers the collar; a data source that can't be built still lets a kill-switch flatten run. Workflow:
  `.github/workflows/live-trade.yml` (inert: main + `LIVE_ENABLED` + `config/live.json` + every lock), runs the
  verified `last-green`; live-reports pushes rebase-and-retry, one concurrency group with monitor.yml's new `live`
  job; dispatchers add live to morning/post-open when armed; lock L5 runs the GO_LIVE_PLAN table (nothing before
  2027-05-06 except an owner-approved `play_money` block, book b1/core/spy, ≤ $5,000). Read-only rehearsal:
  `python -m alpha_bot.execution.live_rehearsal --paper-slot slot8 --cap 1000`. Small-account check first failed at
  $500-$1,000 (the fixed $25 minimum trade left core_portfolio 1-4 pp off target); fixed the same day, below.
  Suites 3,178 + thorough 216 green. Not armed: no config/live.json, no approval line, no keys.

- 2026-12-27: **Live-account monitor built** (GO_LIVE Part H): `monitor/live.py` runs the paper slots' checks on the
  live engine's files plus live-only ones (impossible state or an order outside the plan = HALT_SAFE; caps, breaker,
  deposits, cash drag = LOG); `monitor/live_shadow.py` is the Part G live-vs-simulator comparison with GO_LIVE's bars
  (gap ±0.5% LOG, ±1.0% or TE > 150 bp/yr HALT_SAFE). Weekly page gets a plain-English LIVE section. No live
  account = no-op. 13 tests (fake live account over a month). Suite 3,108.

- 2026-12-27: Closed the Actions-minutes check (moot since the repo went public 12-22; the guard reads visibility).
  Dec 31 readiness: every slot's morning plans cleanly on last-green (dry run for 12-28; a 12-31 dry run correctly
  aborts on stale bars until that session's data exists). GitHub ran every trading phase 12-23..12-26.

- 2026-12-22: **Go-live is mechanical** (docs/GO_LIVE_PLAN.md, `ops/golive_plan.py`, `go_live_status.py --plan`; ([full][d12])

- 2026-12-22: **After-tax measurement** (goal is after tax): `monitor/after_tax.py` (lots from each slot's… ([full][d12])

- 2026-12-22: **New forward test FWD-MF** (`fwd_mf_sb3`, starts 2026-12-31 with FWD-LEAN / FWD-TURN): SB-3… ([full][d12])

- 2026-12-22: **Repo made public (Jeff)** to end the Actions billing block: public repos' GitHub-hosted… ([full][d12])

- 2026-12-22: **Same-morning top-up pass** (largest recurring avoidable cost found, 12-20 attribution). When the ([full][d12])

- 2026-12-22: **G5 forward archives run on the Mac** (weekly review 12-20): monitor.yml's archive steps… ([full][d12])

Newest first, one line each; the full text is behind each [full] link. 2026-11-01 decisions: rolled to [Nov 2026][h11] on 2026-11-14.

## 🙋 Needs Jeff (decisions Claude can't make)

- [ ] **A second account holder's play-money live account (asked 2026-12-27; Jeff 2026-12-28: on hold)**: before switch-on, (1) Alpaca's terms: may Jeff's bot
      trade the account holder's own account by their API key (they ask Alpaca support); (2) their written consent;
      (3) recommended: a 3-session execute rehearsal on a paper account under the account holder's login (new paper key)
      to exercise the post-open cash top-up on a real Alpaca system first; (4) the amount ($750-$1,000 preferred;
      $500 passes G5 with no margin). Checklist: docs/GO_LIVE.md Part H.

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

- ai-analyst-next400: 2026-12-23 scored 2 filings (2 earnings releases), 466 rows on file; research/ai-scores-next400-2026-12-23

- fed-reader: 2026-12-09 scored 2 documents (statement, press_conference), 6 rows on file; research/fed-scores-2026-12-09

## 📋 Backlog

### Forward exam and go-live

- [ ] **Weekly maintenance review: slot checkpoints.** Run `PYTHONPATH=src .venv/bin/python scripts/slot_checkpoints.py`
  (read-only); copy each slot's "verdict if today" into the weekly review. Act only on a checkpoint verdict, at the next
  month-end rebalance (prereg §7), logged in Decisions. First: 2027-02-03.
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
### Ops, monitoring and workflows

- [ ] **After 2027-01-04 (review scheduled Jan 5):** merge branch `hold/after-jan4` (monitor holds f75e902c,
      overdraft 12a42986, same-morning retry 09f72339) after reviewing the Jan 4 session; then the private hardening list.
- [ ] **Jan 1/Feb 3 exam rulings from the 12-29 review (G list):** dividends paper pays, growth A1/A2, owed split
      shares, spin-off fix (slots 3/6), DBC/AVUV dividends in checkpoints, datarisk B1 first — write each ruling before
      results are known.
- [ ] **From the 2026-12-20 reviews** (post-mortem, order-path bug hunt, attribution; evidence in research/decisions.md
      L3-L6 and the 12-20 Decisions):
  - ~~Buying-power clip leaves cash overnight~~ done 12-20 (settled-account sizing) + 12-22 (top-up pass).
  - ~~Session-not-traded check; equity_log gaps (exam blocker); weekly report dates; DASHBOARD~~ done 12-20
    (Decisions 12-20; the 12-10 / 11-30 rows are back-filled, verified 12-21). Closed 12-22: virtual `core_growth`
    vs the engine sim 55 bp on 11-06→11-09: identical decision AND fill dates and weights (checked both ledgers);
    the gap is the two shadows' bookkeeping of that one weekend (the engine's price-only sim also books the 11-09
    `repair` entry, the virtual pays dividends), one-off (no recurrence since; slot8's twins agree ≤ 1 bp).
  - ~~Paper has no opening auction: fill-time benchmark~~ done 12-28.
  - ~~G5 forward archives on Mac-only days~~ done 12-22.
  - Smaller: monthly "GitHub off" rehearsal (L5; the 12-16.. block is a live one); ~~calendar retry~~ done 12-20;
    a dedicated fine-grained token for the fallback (12-16 `gh auth token` hiccup; a credential: Jeff's call).

### Exploration ideas (each needs its own prereg; none urgent; full text: [open items][o11])

- [ ] **G5 archive → earliest tests** ([note](research/topics/forward-data-archive.md)): ~~ETF flow reversal on SPDR
      sectors~~ done 2026-11-19 (EFR-1 ❌); FINRA short-volume veto: DEV 2018-08+
      now (low power), clean forward 2027-11; Form 144 retained-shares and borrow-fee veto: forward from 2027-11.
      Check the archive grows (paper-reports `data/forward/*`) at the 2026-12 monthly roll-over; size review 2027-11.
- [ ] **(2026-12-20 scout) Cost/data fixes, small** ([note](research/topics/leverage-costs-taxes.md#weekly-research-scout-2026-12-20-focus-data-broker-regulation-costs)):
      (a) ~~TAF rates~~ done 12-20; (b) ~~keyed FRED first~~ done 12-21; (c) moot: the 12-20 equity-log back-fill
      reads the engine's own reports, not portfolio history (no caller of that endpoint); (d) ~~Rule 605 archive~~ done 12-28 (was: archive Alpaca's monthly Rule 605 summary CSV
      (`APCA*.csv`) as a live-cost reference for the GO_LIVE shadow test).
- [ ] **(2026-12-27 scout, intraday) 3rd-Friday expiry spike** ([note](research/topics/intraday-literature.md#weekly-research-scout-2026-12-27-focus-day-trading--auctions--fill-realism),
      B, one study): (a) DRAFT lab-sleeve prereg `research/prereg/draft_20261227_3fps_spy.md` (CLS buy before an
      a.m. expiry, OPG sell; prior: fails the 10 bp speed limit; register only if a lab sleeve slot opens under the
      cadence rule); (b) zero-trade DEV check (prereg §8): SPY/QQQ open→close on a.m.-expiry Fridays vs other
      Fridays; if ≈ −15 bp, stop scheduling index-ETF OPG *buys* on those opens (execution timing, no signal change).
- [ ] **(2026-12-27 scout) Live auction TIFs:** Alpaca's order table marks whole-share OPG/CLS "Yes\*" ("contact
      the sales team"). Before funding the live IRA: confirm the account accepts OPG/CLS and test the engine's
      path when an auction TIF is rejected. Cost model: OPG costs more than CLS (BM 2023 large-ETF close deviation
      3.6 bp; GJW 2026 "opening auctions are illiquid"); planning CLS 1.5–2.5 bp, OPG ≈ 2× (B).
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
2026-12-27: regular Sunday weekly review ([review](research/reviews/weekly_2026-12-27.md)): health.json fresh (12-25); 6 LOG alerts, all known class (c) plus a transient fund-watch HTTP 500 (b); the 12-21/22 Mac self-test timeouts held nothing (D4 as designed); no code bug, no threshold loosened, no open score PRs, no journal entry due; PR #64 is stale (its fix is already on main); ruff + pytest (3077) green.
2026-12-27: weekly research scout (focus 0, intraday; 9 items, primary sources read, grades in [intraday-literature](research/topics/intraday-literature.md#weekly-research-scout-2026-12-27-focus-day-trading--auctions--fill-realism)): 3FPS B → 1 draft; 23/5 live A; Alpaca auction TIFs A; auction costs A/B; 2026 overnight studies B; index effect gone A; pre-holiday C; fill months 1–2 measured. No trials, no strategy change.

[h10]: ./docs/history/done-2026-10.md
[h11]: ./docs/history/done-2026-11.md
[d10]: ./docs/history/done-2026-10.md#decisions-full-text
[d11]: ./docs/history/done-2026-11.md#decisions-full-text
[o11]: ./docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
[d10i]: ./docs/history/done-2026-10.md#decision-index-removed-from-issuesmd-2026-11-03
[d12]: ./docs/history/done-2026-12.md
