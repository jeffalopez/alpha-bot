# Backlog: later (lower priority, still open)

> Moved out of ISSUES.md on 2026-11-18 so the file read every session stays short. These items are live, not history:
> pull one back into ISSUES.md → Backlog when it becomes the next thing to do, and delete it here when done.
> Closed 2026-11-18 (FP1, research/results/fundamentals_panel_fix_2026-11.md): fundamentals cache rebuild, survivorship
> follow-ups, share counts, GP/SUE check. Closed 2026-11-18 (ops round 4, ISSUES.md Done): budget first measured
> week (profile measured), planner vs research share (planner subtracts research minutes), research rerun job (stays
> off: reruns are Mac work, CLAUDE.md §7); "after the minutes cut" check moved to ISSUES.md Backlog (from 11-25).
> follow-ups, share counts, GP/SUE check. Closed 2026-11-18: merger arb hold-to-close (X-MA-H ❌,
> research/results/merger_arb_hold.md).
> `[full][o11]` links point to `docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd`.

### Forward exam and go-live

- [ ] **Scaling-playbook follow-ups (2026-11-01, `research/results/2026-11_scaling_playbook.md` §7):**
      (a) verify on paper that pending sells don't count as buying power at multiplier 1 (the slot7 borrowing-cap
      test); (b) `day` limit instead of OPG for thin legs (EFO, TYD) before R7-1 could trade real money (a GO_LIVE
      Part B precondition since 2026-11-18); (c) G5 vs the no-borrow mode (B1 TE ≈ 45 bps under the clip fix, above
      G5's 30). ((d) ✅ 2026-11-18: research/topics/alpaca-accounts-liquidity.md.)
- [ ] **Execution vehicle** (`research/results/execution_vehicles_2026-11.md`): engine map ✅ (Done). At go-live
      (GO_LIVE Part G): re-measure spreads, `--vehicles-preview` live dry run (G7), the live slot's `vehicles:`. [full][o11]
- [ ] Risk policy at go-live: a blocking sector cap (today only a LOG-only `sector_concentration` check, decided
      2026-11-18 in ISSUES.md Decisions); backtest it with point-in-time SIC first.

### Audit follow-ups (2026-11 audits; no config changed)

None open (the last one, own-research audit (e) `validation spa --window`, done 2026-11-18).

### Ops, monitoring and workflows

- [ ] **23/5 bar check after 2026-12-06 (scout 2026-11-29, research/topics/intraday-literature.md):** automated
      2026-11-30 as the monitor's `daily_bar_23x5` LOG check (`monitor/bar_guard.py`, every session from 12-07;
      first-sessions verification in ISSUES.md). It compares the daily open with the trade-tape open, not the 1-min
      09:30 open (minute bars include `T` prints; that reference was up to 13 bp off pre-launch). Not automated: the
      close (Alpaca's daily close also skips `T`; a close check needs the 16:00 trade tape, ~10x the trades) and
      volume (Form T night trades are meant to add to it). Revisit only if the open check ever fires.
- [ ] **Paper vs live follow-ups** (`monitor/paper_adjust.py`, 2026-11-02): (1) confirm on the first pay dates that
  paper credits nothing (`/v2/account/activities?activity_types=DIV`: AWK slot2 pay 12-01, BIL slots 1/8 ≈ 12-04) and
  that the ledgers accrued them; (2) ✅ decided 11-03 (Done log, `execution/corpactions.py`); left: on the first real
  split/merger of a held name, check the engine report's `corporate_actions` block against paper_adjust's ledger; (3) at go-live
  the live shadow test (G3) must add dividends/fees to the simulator side, since live receives/pays them.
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
- [ ] Insider signals on a paper slot: the daily job should call
      `form4_live.load_insider_trades_live(as_of=today)` pre-open (D's index is posted about 10 pm ET on D), keep
      `lag_days=1`, and alert if the latest cached index day is more than 1 business day old.

### Research process and harness

- [ ] Fill `sharpe_excess` for the 161 registry rows without saved returns (older stock/intraday trials, monthly osap/deephist rows) only if a decision needs them: it takes deterministic `rerun`s, not new trials. (2026-11-01: the 171 rows *with* saved returns were backfilled; provenance in `research/trials_corrections.csv`.)
- [ ] **Pro process upgrade still open** (research/topics/practitioner-lessons.md → professional quant funds):
      marginal-contribution admission for new sleeves. (Prereg enforced by `log_trial`: done 2026-11-18.)

### Data quality (full text: [open items][o11])

- [ ] Event harness gap left: every FTS document per 10-K (the going-concern search keeps one per filing). (Closed
      2026-11-18: delisting haircut in CARs, opt-in `events.abnormal_paths(delist_haircut=)`; PIT CIK→ticker decided
      not buildable from free data, ISSUES.md → Decisions 2026-11-18.)
- [ ] **Form 10-S (SEC optional semiannual reporting, proposed 2026-05, not adopted; scout 2026-11-22):** if a final
      rule passes, add `10-S`/`10-S/A` to the hard-coded periodic-form sets, handle 6-month facts in TTM math, flag
      opt-in names (FWD-AI-1/2 scoring too). Check status by 2027-02-28 → `research/topics/sec-edgar-data.md`.

### Exploration ideas (each needs its own prereg; none urgent; full text: [open items][o11])

- [ ] Follow-ups: a forward-only daily CEF NAV archive; X-MM confirmation only with a clean OOS window.
- [ ] **E-13D forward look on or after 2029-04-01** ([prereg](../research/prereg/e13d_forward.md), committed
      2026-11-18; events 2027-01 → 2028-12). Before it: a fresh audit, and a harness path that admits only that window
      (2023–2026 stay locked). Never re-test on DEV.
- [ ] E2 (ChronoBERT Lazy Prices 2.0; research/topics/ai-ml-prediction.md → Frontier AI/ML); Lazy Prices phase 2
      (10-Qs, 10-K/A) as a new prereg.
- [ ] Stock selection: an 8-K-timed SUE (forward data only); share-class duplicates can both be held. (GP coverage:
      checked 2026-11-18, 71% of non-financials, financials excluded by design; `gp_sue_diagnostics.gp_fixed` adds 2 pts.)
- [ ] SCV-1 follow-up (grade B): international check done 2026-11-01 (SCV-INTL ❌ narrow FAIL, pooled t 1.96;
      [scv_intl](research/results/scv_intl.md)); only forward paper data remain unseen. Equity-leg tilt choice, not a slot.

[o11]: ./history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
