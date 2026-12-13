# Backlog: later (lower priority, still open)

> Live items, not history, moved out of ISSUES.md so the file read every session stays short. Pull one back into
> ISSUES.md → Backlog when it becomes the next thing to do, and delete it here when done. Each item carries the date
> it was raised. Last cleaned 2026-11-30: deduplicated with ISSUES.md, closed items removed (see the end).
> `[full][o11]` links point to `docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd`.

### Forward exam and go-live

- [ ] **(2026-11-01) Scaling-playbook follow-ups** (`research/results/2026-11_scaling_playbook.md` §7):
      (a) verify on paper that pending sells don't count as buying power at multiplier 1 (the slot7 borrowing-cap
      test); (b) `day` limit instead of OPG for thin legs (EFO, TYD) before R7-1 could trade real money (a GO_LIVE
      Part B precondition since 2026-11-18); (c) G5 vs the no-borrow mode (B1 TE ≈ 45 bps under the clip fix, above
      G5's 30). ((d) ✅ 2026-11-18: research/topics/alpaca-accounts-liquidity.md.)
- [ ] **(2026-11-02) Execution vehicle** (`research/results/execution_vehicles_2026-11.md`): engine map ✅. At go-live
      (GO_LIVE Part G): re-measure spreads, `--vehicles-preview` live dry run (G7), the live slot's `vehicles:`. [full][o11]
- [ ] **(2026-11-18) Risk policy at go-live:** a blocking sector cap (today only the LOG-only `sector_concentration`
      check, ISSUES.md → Decisions 2026-11-18); backtest it with point-in-time SIC first.

### Ops, monitoring and workflows

- [ ] **(2026-11-30) 23/5 bar check, what is not automated:** the monitor's `daily_bar_23x5` check
      (`monitor/bar_guard.py`) covers the daily open only. Not checked: the close (Alpaca's daily close also skips `T`;
      a check needs the 16:00 trade tape, ~10x the trades) and volume (night trades are meant to add to it). Revisit
      only if the open check ever fires.
- [ ] **(2026-11-02) Paper vs live follow-ups** (`monitor/paper_adjust.py`): (1) confirm on the first pay dates that
      paper credits nothing (`/v2/account/activities?activity_types=DIV`: AWK slot2 pay 12-01, BIL slots 1/8 ≈ 12-04)
      and that the ledgers accrued them; (2) on the first real split/merger of a held name, check the engine report's
      `corporate_actions` block against paper_adjust's ledger; (3) at go-live the live shadow test (G3) must add
      dividends/fees to the simulator side, since live receives/pays them.
- [ ] **(2026-11-01) Monitoring follow-ups:** the maintenance review reads `health.json` and `alerts/open/` and checks
      `health.json` → `day` is ≤ 3 days old (the monitor can't see its own missed runs); stock strategies must log
      `report["score_inputs"]` plus a DEV reference before PSI runs on them.
- [ ] **(2026-11-01) Virtual forward tests:** FRED VIXCLS lags 1–2 sessions, so `spy_vixtarget`'s virtual decisions are
      processed late (still causal). A same-day VIX source would be needed before it could run on a paper slot.
      `quality_core` has live inputs (`data/live_inputs.py`), but `execution/virtual.py` needs an explicit symbol
      list: a virtual stock book would need the monthly top-500 universe and a `fundamentals:` field per entry.
- [ ] **(2026-10-31) Insider signals on a paper slot:** the daily job should call
      `form4_live.load_insider_trades_live(as_of=today)` pre-open (D's index is posted about 10 pm ET on D), keep
      `lag_days=1`, and alert if the latest cached index day is more than 1 business day old.

### Research process and harness

- [ ] **(2026-11-01)** Fill `sharpe_excess` for the 161 registry rows without saved returns only if a decision needs
      them: deterministic `rerun`s, not new trials (the 171 rows with saved returns were backfilled; provenance in
      `research/trials_corrections.csv`).
- [ ] **(2026-11-01) Pro process upgrade** (research/topics/practitioner-lessons.md → professional quant funds):
      marginal-contribution admission for new sleeves. (Prereg enforced by `log_trial`: done 2026-11-18.)

### Data quality (full text: [open items][o11])

- [ ] **(2026-11-01)** Event harness gap: every FTS document per 10-K (the going-concern search keeps one per filing).
- [ ] **(2026-11-22) Form 10-S** (SEC optional semiannual reporting, proposed 2026-05, not adopted): if a final rule
      passes, add `10-S`/`10-S/A` to the periodic-form sets, handle 6-month facts in TTM math, flag opt-in names
      (FWD-AI-1/2 scoring too). Check status by 2027-02-28 → `research/topics/sec-edgar-data.md`.

### Exploration ideas (each needs its own prereg; none before the May 2027 exam; full text: [open items][o11])

- [ ] **(2026-11-30) Forward twins from the beat-SPY levers pass** (research/topics/beat-spy-levers-2026-11.md; forward-only,
      allowed now per ISSUES.md Decision 2026-11-24): FWD-LEAN **registered 2026-11-30** (`fwd_lean_sb3`,
      [prereg](../research/prereg/fwd_lean_2026-11.md); evaluator due before look 1 ≈ 2028-01). FWD-TURN **registered 2026-11-30** (`fwd_turn_core`,
      [prereg](../research/prereg/fwd_turn_2026-11.md); formula signs verified on the authors' WP Prop. 5; evaluator due before look 1 ≈ 2028-01).
- [ ] **(2026-12-13) FWD-SBG (proposed, not drafted):** freeze Devanathan-Tzikas-Boyd's published SPY/AGG/GLD + cash
      "simple Markowitz" and 50/30/20-VC specs (arXiv 2609.07946, public code) as virtual forward books vs SPY; forward-only
      (allowed per ISSUES.md Decision 2026-11-24), no DEV/holdout tuning; main question is maxDD vs SPY, low power like
      FWD-BENCH → research/topics/leverage-costs-taxes.md → Weekly research scout 2026-12-13.
- [ ] **(2026-10-31)** A forward-only daily CEF NAV archive; X-MM confirmation only with a clean OOS window.
- [ ] **(2026-11-18) E-13D forward look on or after 2029-04-01** ([prereg](../research/prereg/e13d_forward.md);
      events 2027-01 → 2028-12). Before it: a fresh audit, and a harness path that admits only that window
      (2023–2026 stay locked). Never re-test on DEV.
- [ ] **(2026-10-31)** E2 (ChronoBERT Lazy Prices 2.0; research/topics/ai-ml-prediction.md → Frontier AI/ML); Lazy
      Prices phase 2 (10-Qs, 10-K/A) as a new prereg.
- [ ] **(2026-10-31)** Stock selection: an 8-K-timed SUE (forward data only); share-class duplicates can both be held.
- [ ] **(2026-11-01)** SCV-1 follow-up (grade B): only forward paper data remain unseen (SCV-INTL ❌ narrow FAIL,
      [scv_intl](../research/results/scv_intl.md)). Equity-leg tilt choice, not a slot.

### Closed or moved (kept one line each so they aren't re-added)

- 2026-11-18: fundamentals cache rebuild, survivorship follow-ups, share counts, GP/SUE check (FP1); budget first
  measured week, planner vs research share, research rerun job (ops round 4); merger arb hold-to-close (X-MA-H ❌);
  own-research audit (e); delisting haircut in CARs; PIT CIK→ticker (not buildable, Decisions 2026-11-18).
- 2026-11-30: 23/5 bar check → ISSUES.md Backlog (by 2026-12-08, its only copy); `runs.log` carries `run=<id>`
  (verified on paper-reports); cron-idle note dropped (private repo); `stmom_top500_long` virtual input note dropped
  (retired from slot2 on 2026-11-29).

[o11]: ./history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
