# Architecture detail moved 2026-11-13 (archived from ARCHITECTURE.md)

> Moved verbatim from `ARCHITECTURE.md` (Data flows → Actions minute budget, Local fallback) to bring it back under the 40,000-char hard
> cap (CLAUDE.md §2). It describes the code as of 2026-11-13; `ops/fallback.py` docstrings are authoritative.

### Dispatch first

Dispatch first (2026-11-02, GitHub schedules late or missing): launchd `dispatch` ─► `plan()` as of the phase's deadline
─► missing job, no GitHub run queued (< 10 min) or running, not dispatched today (`<home>/dispatches.json`, and no
non-practice dispatch run since the cron: `github_runs_gate`, shared with `ops/cloud_dispatch.py`) ─►
`POST .../actions/workflows/<wf>/dispatches` (ref main; execute=true, ref=last-green; essential). Windows:
`fallback.dispatch_window`. Double runs: the slot lease serializes them (`ops/lease.py`); order ids stay deterministic.

### Gates

Gates (`ops/precheck.py`, 2026-11-03): a keyless `gate` job (1 min) in front of paper-trade's 13:50 retry and every
daylab trigger but 12:50 reads paper-reports; gated jobs run unless it says `false` (fail open). monitor's
`selftest` is its gate (non-session skip; pytest reused from last-green's release run). Practice dispatches are
budget class `manual` (run name `(practice run)`). Model: ISSUES.md "Actions minute budget".

### Lab entry venue

(Moved 2026-11-15 to keep ARCHITECTURE.md under its 40,000-char cap; unchanged text.)

Entry venue (2026-11-03, `config/paper_slots.yml` slot4/slot7 `paper_close_style: day_limit_late`): Alpaca paper has
no closing auction, so on paper the decision run (15:00–15:44 data cap, unchanged) records decision + sizing and
`DayLab._late_entries` sends ONE marketable `day` limit per sleeve (last IEX bar × 1.005, cash re-checked) in
[close − 10, close − 3) under the CLS leg's client id; crons 19:52/20:52 UTC, gate `precheck.LAB_LATE_TRIGGERS`,
Mac phase `close`. A lot bought today is plan `hold`. `measure` compares it with the official close (`venue`).
