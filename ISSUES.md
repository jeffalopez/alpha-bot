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

- 2026-12-22: **Go-live is mechanical** (docs/GO_LIVE_PLAN.md, `ops/golive_plan.py`, `go_live_status.py --plan`;
  journal D7), written before any verdict: plain SPY is the real-money default; one unlevered book (B1, then core)
  replaces it only on an exam PASS plus beating SPY after live fees with no deeper fall than the control; $1,000
  start, ladder by proof, leverage only after an unlevered live win; `--propose` refuses anything else. Account
  type (IRA suggested by the after-tax note), the amount and going live stay Jeff's calls. **Monthly "GitHub off"
  drill** (`scripts/resilience_drill.py`, `ops/drill.py`, read-only): launchd agents, Python/xdist, self-test
  speed, calendar cache, plans per phase, gh auth, a dry-run push; the weekly review runs it the first weekend of
  each month (plan §7). First run (offline): all checks that ran passed.

- 2026-12-22: **After-tax measurement** (goal is after tax): `monitor/after_tax.py` (lots from each slot's own fills
  via `backtest/tax.py`, FIFO as Alpaca; short/long-term, wash sales, collectible GLD/IAU, 60/40 DBC; value if
  sold today) with assumed rates in `config/tax_rates.yml` (37/20% + 3.8% NIIT, no state: assumptions, not
  advice); the weekly page gains "after tax" and "vs S&P 500 after tax" columns. 12-21 standings: every gap ≈ 0.6×
  pre-tax (all short-term in a falling market); turnover is the real signal (growth ~8×/yr, labs ~115×, B1/core
  3-4×). **FWD-TLH** forward test (`fwd_tlh_spy` SPY↔SCHX at −5%, 31-day wash rule, vs `fwd_tlh_spy_plain`), prereg
  research/prereg/fwd_tlh_2026-12.md, starts 12-31. Go-live reading in research/topics/after-tax-2026-12.md: an
  IRA first; growth books and labs never in a taxable account.

- 2026-12-22: **New forward test FWD-MF** (`fwd_mf_sb3`, starts 2026-12-31 with FWD-LEAN / FWD-TURN): SB-3 with a 20%
  managed-futures sleeve (DBMF) in its unlevered base, so the same 20% vol target can lever a less correlated base.
  Trend premium grade A (Hurst-Ooi-Pedersen 2017, read in full), diversification B. Prereg
  research/prereg/fwd_mf_2026-12.md (before code); verdict vs `sb3_superbot` at session 504 (t ≥ 1.28 and drawdown
  no deeper), look 1 at 252 can only kill it; power ≤ 30%: "not proven" is the likely outcome. DEV sanity run only
  (2 trial rows, N = 811): its edge there is all 2022, not evidence. 6 other candidates screened and rejected
  (beat-spy-levers §6).

- 2026-12-22: **Repo made public (Jeff)** to end the Actions billing block: public repos' GitHub-hosted minutes are
  free. Checked before: no secret in any commit on any branch (key-shaped strings and the actual key values); Jeff
  accepted that his two email addresses (commit author, SEC/EDGAR user agent) and paper account numbers become
  visible. A release.yml dispatch started normally right after (the gate's block detection resumes dispatching by
  itself). `ops/budget.py` reads `repository.private` from the runs it already lists: public = SURPLUS
  (free minutes), so the optional jobs (weekly thorough tests, intraday check) run; private again = capped rules; Actions logs are public now (secrets are masked; keep it that way).

- 2026-12-22: **Same-morning top-up pass** (largest recurring avoidable cost found, 12-20 attribution). When the
  post-open pass clipped its buys or left its own sells open, its record becomes `topup_due` (open) with
  `topup_after` = start + 15 min (inside the window only); one more pass then BUYS ONLY, toward the same target at
  the same collars, from what the cash then covers, ids `…-bq` (never colliding with `-bp`), ends final (≤ 1 extra
  pass per fill day). Mac starts 10:15 / 10:40 ET; GitHub needs no change. Suite 3,018, thorough properties 214.
  Watch at the ~12-31 rebalance: cash left after the pass (`postopen_funding`, the top-up's `round = 2` record).

- 2026-12-22: **G5 forward archives run on the Mac** (weekly review 12-20): monitor.yml's archive steps (borrow fees,
  FINRA short volume / Form 144 / ETF shares, options with slot4's data key, event log) are now fallback evening
  jobs after the monitors are pushed: same commands, timeouts, keys and commit paths; fail-soft (never in the
  phase's exit code); skipped when GitHub already archived the day. `forward_archive --day` names files by the
  session (a post-midnight-UTC Mac run no longer skips the next day), `--dates` + `archive:backfill` refill FINRA /
  Form 144 (≤ 8 days per run, ≤ 30 days back). **Permanently lost:** borrow fees + options for 12-16..12-18 and
  12-21 (snapshot-only sources); noted in research/topics/forward-data-archive.md.

- 2026-12-21: Mac prewarm also starts at 22:05 PT Sun-Thu (01:05 ET, inside the window) besides 00:20 PT: the
  power log shows the Mac asleep most of the night, and with Actions blocked the 12-31 month-end is the first
  prewarm only the Mac can do. Checked the same night: FWD-LEAN / FWD-TURN ledgers plan correctly (scratch dry
  run, start pulled to 12-01, nothing written), so the 12-31 starts are mechanically ready.

- 2026-12-21: `longhist.Downloader.fred` asks the keyed FRED API first (`riskfree.fetch_fred_api`, key from env or
  `~/alpha-bot/.env`, never logged), then the keyless CSV that Akamai has been refusing (scout 12-20 item b).
  Same vintage either way; injected sessions (tests) and `ALPHA_BOT_FRED_KEYLESS=1` keep the CSV only.

- 2026-12-20: **Live-path safety fixes (before any go-live).** (1) Kill-switch `flatten` needs only the broker: it no
  longer loads the strategy/universe/inputs (`FlattenOnly`); a reconciliation mismatch, a stale or missing bar, or a
  failing hold check is reported (`flatten.not_a_stop`), not a stop; it sells what the BROKER holds, minus shares
  other open sells may still sell (never short), pricing an unpriced name at the broker's mark or (market policy)
  with no price; names it can't sell are listed and alerted. The account-identity check still stops it. (2) The live
  circuit breaker nets deposits / withdrawals / cash journals (`Broker.get_cash_flows`, CSD/CSW/JNLC, read-only)
  out of both comparisons, each flow once; unreadable flows = the old comparison (fail closed). The Alpaca
  activities call is written defensively and unverified against the live API: verify at go-live. Suite 2,995,
  thorough properties 213 green.

- 2026-12-20: `monitor/paper_adjust.py` TAF: 2026 rates ($0.000195, cap $9.79) through 2028; $0.000232/$11.61
  from 2029, then 2030/2031 steps (SR-FINRA-2026-020; scout 12-20 item a, due before 2027-01-02).

- 2026-12-20: **Research round: downside-vol sizing for B1 = FAIL; B1 stays** ([results](research/topics/results-downside-vol-2026-12.md)).
  Wang-Yan (JBF 2021) read in full: grade B; for the market factor in real time the Sharpe gain is +0.02 (p 0.65)
  with ~2× turnover. Pre-registered bar (before code): beat B1 on excess Sharpe, CAGR and drawdown on DEV and on
  1993–2015. DEV 0.720 vs 0.672 (half of it 2020, drawdown 0.08 pp deeper); 1993–2015 0.398 vs 0.433 with a deeper
  drawdown; 25-day neighbour below B1. 9 trials + 6 reruns logged; SPA vs SPY p = 1.0. No second idea met the
  evidence bar (`factor-mom-styles` source unread: stays queued).

- 2026-12-20: **Monitoring and record gaps closed** (review backlog). (1) `monitor/verdict.py`: one LOG finding
  `session_not_traded` per slot and session when no execute run acted in the order window (no run, late only, or
  held by a flag: on the real data it flags 12-11, 12-17, 12-18 on all 7 stock slots and 12-18 on slots 4/7);
  history in `not_traded_recent` / `sessions_not_traded` and first in the weekly page. (2) **`missed_run` is LOG,
  not HALT_SAFE** (my risk-tier call): the hold needed two clean checks, so one missed day cost three; RESYNC still
  makes the next run catch up (decisions.md D6). (3) `monitor/equity_log.py` back-fills a session's missing
  `equity_log` row from the next session's report / monitor file / broker `last_equity` (the number the engine
  would have written; add-only; logged in `monitor.json` + selfheal.log) and reports `equity_log_gap`. The
  12-10 and 11-30 rows return at the next evening monitor: **forward-exam auditor: those rows are back-filled.**
  (4) The Mac's combined job never set `ALPHA_BOT_PAPER_ADJUST=1`, so the adjustment ledgers stopped 12-14; fixed,
  and the weekly page prints each section's through-date. (5) DASHBOARD.md (retired 11-18) gets a RETIRED banner.
  (6) The fallback retries the Alpaca calendar and keeps a 7-day cache; its logs are bounded.

- 2026-12-20: **Post-open buys are sized from a settled account.** Evidence: slot5 11-06 (sells filled in 7 s, buys
  still cut to 80%: the buying-power figure was binding) and slot2 11-30 (sells took up to 304 s against a 30-s wait:
  buys cut to 54%, 43% of the account in cash overnight). Now the pass waits up to 120 s for its sells, then reads
  the account until cash and buying power agree on two reads 3 s apart (≤ 45 s), and records both figures before
  and after (`postopen_funding`), so a cut that remains is known to be a real broker limit. Suite 2,943, thorough
  property run 209 green. Check at the next rebalance (~12-31) whether a same-day second pass is still needed.

- 2026-12-20: **Jeff: no paid GitHub minutes; routines stay on their current models.** The billing block runs until
  the monthly reset; until then the Mac is the only runner (Jeff keeps it plugged in, lid open). The dispatch gate
  resumes GitHub by itself when a run starts normally.

- 2026-12-20: Weekly research scout (focus 3: data/broker/regulation/costs; 7 items, primary sources read): FINRA keeps
  TAF at 2026 rates through 2028 (A) while `paper_adjust.TAF_2027` assumes the 2029 rate from 2027-01-01; CAT 2027-1 and
  Section 31 unchanged in effect (A); Alpaca's own Rule 605 data: S&P 500 market orders ≈ 1–1.6 bp/side live (B: our
  5 bp floor is conservative); no Alpaca API change breaks us (A); fredgraph CSV bot-blocked (B); 10-S still proposed
  (C). No drafts (no return hypotheses). → research/topics/leverage-costs-taxes.md.

- 2026-12-20: The Mac release gate refused a release (2 red tests): the dispatch tick's new `recheck` ran only
  after 17:00 ET, so the tests passed by day and failed by night. Now fail-soft, no second code update, and tested
  with the clock pinned both ways (lesson L7: a time-of-day branch needs a test on each side of it).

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

- ai-analyst: 2026-12-19 scored 1 filings (0 earnings releases), 222 rows on file; research/ai-scores-2026-12-19

- ai-analyst-next400: 2026-12-23 scored 2 filings (2 earnings releases), 466 rows on file; research/ai-scores-next400-2026-12-23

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
  - ~~Buying-power clip leaves cash overnight~~ done 12-20 (settled-account sizing) + 12-22 (top-up pass).
  - ~~Session-not-traded check; equity_log gaps (exam blocker); weekly report dates; DASHBOARD~~ done 12-20
    (Decisions 12-20; the 12-10 / 11-30 rows are back-filled, verified 12-21). Closed 12-22: virtual `core_growth`
    vs the engine sim 55 bp on 11-06→11-09: identical decision AND fill dates and weights (checked both ledgers);
    the gap is the two shadows' bookkeeping of that one weekend (the engine's price-only sim also books the 11-09
    `repair` entry, the virtual pays dividends), one-off (no recurrence since; slot8's twins agree ≤ 1 bp).
  - **Paper has no opening auction** (639 of 661 whole-share OPG orders expired): benchmark paper tracking against
    the ~09:45 price so that artifact stops masking real shortfall.
  - ~~G5 forward archives on Mac-only days~~ done 12-22.
  - Smaller: monthly "GitHub off" rehearsal (L5; the 12-16.. block is a live one); ~~calendar retry~~ done 12-20;
    a dedicated fine-grained token for the fallback (12-16 `gh auth token` hiccup; a credential: Jeff's call).

- [ ] **Actions minutes, next check (from 2026-11-25):** a week of `ops/budget.json` after the round-3/4 cuts (gates
  ~1 min, lab ~17 jobs/day, `::notice::` "Self-test reused", release ~3 min faster with xdist, 13:06 lease claims
  in run logs ≤ ~30 s) and refresh `DEFAULT_PROFILE` from it. 11-18 snapshot: RED (used 1,593, reserve floor).

### Exploration ideas (each needs its own prereg; none urgent; full text: [open items][o11])

- [ ] **G5 archive → earliest tests** ([note](research/topics/forward-data-archive.md)): ~~ETF flow reversal on SPDR
      sectors~~ done 2026-11-19 (EFR-1 ❌); FINRA short-volume veto: DEV 2018-08+
      now (low power), clean forward 2027-11; Form 144 retained-shares and borrow-fee veto: forward from 2027-11.
      Check the archive grows (paper-reports `data/forward/*`) at the 2026-12 monthly roll-over; size review 2027-11.
- [ ] **(2026-12-20 scout) Cost/data fixes, small** ([note](research/topics/leverage-costs-taxes.md#weekly-research-scout-2026-12-20-focus-data-broker-regulation-costs)):
      (a) ~~TAF rates~~ done 12-20; (b) ~~keyed FRED first~~ done 12-21; (c) the equity-log backfill must use portfolio history `start`/`end` +
      `intraday_reporting` (old params removed 2027-05-31); (d) archive Alpaca's monthly Rule 605 summary CSV
      (`APCA*.csv`) as a live-cost reference for the GO_LIVE shadow test.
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
