# ARCHITECTURE.md rows shortened on 2026-11-29 (full text)

> Verbatim copies of rows before they were shortened in ARCHITECTURE.md (size cap, slot2 → SB-3 push).
> Not maintained: `scripts/` and ARCHITECTURE.md are current.

| Group | Scripts |
|---|---|
| Explorations ⚗️ | `scripts/intraday_trials.py`, `scripts/intraday_round2.py`, `scripts/run_e1_lgbm.py`, `scripts/explore_events.py`, `scripts/explore_friday_8k.py`, `scripts/explore_pead_8k.py`, `scripts/explore_13f.py`, `scripts/explore_wiki.py`, `scripts/explore_cef_merger_macro.py`, `scripts/explore_freakonomics_r1.py`, `scripts/explore_geo_leadlag.py`, `scripts/explore_smallmid.py`, `scripts/explore_lowvol_top500.py`, `scripts/explore_sector_rs.py`, `scripts/explore_netiss_smallmid.py`, `scripts/c1_factor_etf.py`, `scripts/explore_d8_diversifier_trend.py`, `scripts/explore_tlt_month_end.py`, `scripts/explore_congress.py` (CG-1), `scripts/p7_return_stacking.py`, `scripts/explore_scv1_smallvalue_tilt.py` (SCV-1), `scripts/scv_intl.py` (SCV-INTL), `scripts/explore_roni_method.py` (RONI-1), `scripts/explore_theme_mom.py` (TM-1), `scripts/explore_eap_8k.py` (EAP-1), `scripts/explore_comment_letters.py` (CL-1), `scripts/explore_news_veto.py` (NS-2), `scripts/superbot_2026_11.py` (SB super-bot family), `scripts/long_history_near_misses.py` (LH), `scripts/tmb_investable.py` (TMB-I), `scripts/rq_lottery_veto.py` (LOT-1), `scripts/etf_flow_reversal.py` (EFR-1), `scripts/merger_arb_hold.py` (X-MA-H) |

## Rows shortened in the repo-tooling tables

| Path | Responsibility |
|---|---|
| `config/paper_slots.yml` | Slots 1–9 (strategy, params, account, key variables, order policy; optional `vehicles` map, unused on paper; slot2 = flagship SB-3 `superbot_growth` (Decision 2026-11-29, trades from the first verified release with it; was stmom): an ETF slot, out of the stock-slot prewarm/cache lists) and virtual tests (FWD-AI-1 top-100 pair from 2026-10-30; FWD-AI-2 next-400 pair + top-100 diagnostics and the FWD-BENCH trio `bench_*`, all from 2026-11-30). |
| `scripts/research_dispatch.py` | Cloud research engineer's helper (stdlib): local prereg/branch checks; `sandbox-run` (default venue: the runner in the routine's own session, scrubbed env + empty HOME, commits the publish job's files; exit 6 = no data, fall back); budget pre-check, dispatch + poll research-run.yml, artifact, draft PR; exit 75 = try tomorrow. |
| `scripts/local_dryrun_all.sh` → `scripts/local_dryrun.py` | Mac practice run (CLAUDE.md §7): every workflow job as a dry run with `ops/fallback.py`'s commands, one slot's keys per child, CI env, `.env` off, scratch `paper-reports` archive + COW cache; `--ref last-green` via `git worktree`. |
| `scripts/prune_issues.py` | Self-pruning ISSUES.md, run by `.githooks/pre-commit` whenever ISSUES.md is committed: `[x]` items, Done > 7 d, Decisions > 30 d, then oldest first to 31k chars → the month's `docs/history/` file. |
| `ops/routines/ai_analyst.md` | FWD-AI-1 daily scoring routine (prompt, settings); frozen rubric v1.0 in `ops/routines/ai_analyst_rubric.md`. `ops/routines/ai_analyst_next400.md`: the FWD-AI-2 next-400 routine (same procedure and rubric, scope overrides only). |
