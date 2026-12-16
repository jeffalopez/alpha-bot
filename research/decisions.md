# Decision journal

Big calls made for this bot, each written down **before** the outcome is known, then graded when its review date
arrives. Why it exists (Jeff, 2026-12-15): to learn from mistakes and from wins, we judge the *process* (was it the
right call with what we knew?) apart from the *outcome* (did it pay?). A good process can lose for a while, and a bad one
can win by luck. Only a process grade changes how we decide.

**Rules**
- Add an entry for a strategy/slot switch, a sizing or risk change, a forward-exam ruling, an infra change that can stop
  trading, or any call made against a gate. Skip routine fixes.
- Write the expected outcome as something checkable, with a horizon: a number band, or "X before Y". "It should help"
  isn't checkable.
- The weekly review grades every entry whose review date has passed. **Outcome**: as expected / better / worse.
  **Process**: sound / flawed, with the reason. A *flawed* grade adds a lesson to the list at the bottom. Noise-sized
  outcomes are graded "too early" and get a new review date. Don't call them wins or losses.
- Never rewrite an entry's expectation after the fact. Add a dated ✎ note instead.

| # | Date | Decision | Alternatives rejected | Expected (checkable) | Review on | Outcome | Process |
|---|---|---|---|---|---|---|---|
| D1 | 2026-11-29 | slot2 → SB-3 `superbot_growth` (stmom retired) | keep stmom; wait for the May forward exam | Tracks its virtual twin `sb3_superbot` within ~1 pp after the switch cost; drawdowns no deeper than SPY's on the same days; no execution surprises | 2027-03-01 | 12-15 interim: account −2.5% vs SPY −7.7% (same report window). Too early to grade: it fell less, but two weeks is noise | Sound so far: the switch met the 11-02 written conditions, and the switch-cost overshoot (≈0.5 pp) was predicted and logged |
| D2 | 2026-11-08 | Trading runs started by our own dispatchers (cloud helpers + Mac), GitHub cron demoted to backup | rely on GitHub cron | Every trading day gets a morning run before 09:25 ET | 2027-01-04 | **Worse**: missed 2026-12-11 (a late GitHub cron's 01:12 ET no-op was read as "already ran") | Flawed: no end-to-end check that "a run happened" means "a run *traded in the window*". Lesson L1 |
| D3 | 2026-12-06 | Keep the forward exam as designed (no separate exam for SB-3, no $1k live pilot yet) | add an SB-3 exam; start a tiny live pilot | Verdict on 2027-05-06 at the earliest, read by the pre-registered rules only | 2027-05-06 | | |

## Lessons (from *flawed* process grades)

- **L1 (D2, 2026-12-15):** evidence that a job "ran" must prove it did its job in the window that matters. A record
  that only says "it started" isn't enough. Applied: `ops/fallback.paper_ran` ignores out-of-window no-ops. A missed
  morning now has to show up in the weekly review's per-day run table, not just in a monitor alert.
