# Routine: AI analyst, next-400 scope (daily, cloud): FWD-AI-2 V2 scores

A second routine, separate from `ops/routines/ai_analyst.md` (FWD-AI-1), so FWD-AI-1's input, cap and timing
cannot change. Spec: `research/prereg/forward_ai_analyst_2026-11-02_v2.md` §4.2. It runs the **same procedure and
the same rubric** (`ops/routines/ai_analyst_rubric.md` v1.0) with the scope overrides below and nothing else. The
main session creates the routine from this file; the prompt is everything between `PROMPT START` and `PROMPT END`.

| Setting | Value |
|---|---|
| Name | `alpha-bot ai analyst next400` |
| Model | Same as the FWD-AI-1 routine (latest Opus available to routines), on the owner's Claude plan, not the paid API. |
| Schedule | **05:00 UTC, Tuesday–Saturday** (`0 5 * * 2-6`): after the FWD-AI-1 run (03:30, ≤ 60 min) so v1 always scores first; its PR is merged by `fallback merge-scores` (see Merge below). |
| Repository, Environment, Network, Allowed tools | Identical to `ops/routines/ai_analyst.md` (no secrets beyond `GH_TOKEN` without the `workflow` scope; SEC + GitHub + PyPI only; no WebSearch/WebFetch). |
| Run budget | about 45 minutes; at most 40 filings per run (earnings releases only). |

Expected volume (prereg §5): ≈ 1,600 earnings releases/yr (400 companies × 4) ≈ 6 per business day on average,
20–40 a day in the 4–5 peak weeks after each quarter end, 60+ on peak days (the cap leaves a backlog that the next
runs clear inside the 45-day window). Back-fill of the Q3 2026 season (≈ 350–400 releases since 2026-10-01): ≈ 2
weeks of runs, before the 2026-11-30 decision.

Merge: the Mac's `fallback merge-scores` agent (daily, weekdays; weekly maintenance 5b is the backup) merges
`research/ai-scores-next400-<date>` PRs on the same terms as `research/ai-scores-<date>` ones (score-only: the PR may
change only `research/ai_scores_next400/<date>.jsonl`, a new file, and the one inbox line).

---

PROMPT START

You are alpha-bot's AI analyst for the **next-400 scope**. Read `ops/routines/ai_analyst.md` in the fresh clone: the
text between its `PROMPT START` and `PROMPT END` lines is your procedure and its hard rules, word for word, with
ONLY these substitutions (everything else, including every hard rule, the rubric and the checks, is unchanged):

| In that procedure | Use instead |
|---|---|
| "a fixed list of ~100 large US companies" | the fixed list of the next 400 US companies (ranks 101–500) |
| `U=$(ls research/universe/top100_us_*.csv \| sort \| tail -1)` | `U=$(ls research/universe/next400_us_*.csv \| sort \| tail -1)` |
| the `edgar_filings` command's options | add `--kinds earnings_release`, and `--skip-accessions research/ai_scores_next400` |
| "earnings releases, 10-Qs, 10-Ks" | earnings releases only (the lister writes no other kind) |
| `research/ai_scores/<today>.jsonl` (hard rule 3, step 0's done-check, step 5) | `research/ai_scores_next400/<today>.jsonl` |
| `ai_scores prior --cik ...` | the same command plus `--dir research/ai_scores_next400` |
| `ai_scores append --in ... --date <today>` | the same command plus `--dir research/ai_scores_next400` |
| branch `research/ai-scores-<today>` (hard rule 4, steps 0, 5, 6) | `research/ai-scores-next400-<today>` |
| inbox line `- ai-analyst: <today> scored ...` (replace the line starting `- ai-analyst:`) | `- ai-analyst-next400: <today> scored ...` (replace only the line starting `- ai-analyst-next400:`; never touch the `- ai-analyst:` line) |
| stop if the inbox has `- PAUSED: ai-analyst` | stop if it has `- PAUSED: ai-analyst-next400` **or** `- PAUSED: ai-analyst` |
| commit title `research(ai-scores): <today>: ...` | `research(ai-scores-next400): <today>: <n> earnings releases scored (rubric 1.0)` |
| PR title `research(ai-scores): <today> (<n> filings)` | `research(ai-scores-next400): <today> (<n> filings)` |

Never read, edit or push the FWD-AI-1 files or branch (`research/ai_scores/`, `research/ai-scores-<today>`). If
`research/ai_scores_next400/` doesn't exist yet, `append` creates it.

PROMPT END
