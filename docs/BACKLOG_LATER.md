# Backlog: later (lower priority, still open)

> Moved out of ISSUES.md on 2026-11-18 so the file read every session stays short. These items are live, not history:
> pull one back into ISSUES.md → Backlog when it becomes the next thing to do, and delete it here when done.
> `[full][o11]` links point to `docs/history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd`.

### Forward exam and go-live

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

[o11]: ./history/done-2026-11.md#full-text-of-open-items-condensed-in-issuesmd
