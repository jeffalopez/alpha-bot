# r5ai: wrong documents fed to the AI-reading forward tests: proof, rules, fix (Dec 29 2026)

**Bottom line.** Both bugs are real and now proven against the real filings. Fix: `ai_fetch_fixes.patch` (origin/main 07195b90; 2 source
files, 2 test files, 1 fixture). No change to prompts, rubric, scoring, preregs or past rows. No trading slot is touched.
**Land it by Fri Jan 8 2027** (after the Jan 4 rebalance is fine). Hard limits: earnings, before the Jan 15 03:30 UTC run (JPM, C, MS, WFC
report Thu Jan 14; a few next-400 names may be a day or two earlier); Fed, before Jan 27 22:30 UTC.
**One live check is still needed** (section 5): SEC and the Fed can't be reached from this machine.

## 1. Proof

**Earnings.** `python r5ai_repro.py` runs the repo's own function on the real file names of 19 filings (names, types and sizes from each filing's
SEC index page, read through a page reader).
- **13 rows came from the wrong exhibit, all reproduced:** C, MS, COP, STT, PNC, USB, CFG, TRV, SYF, CCI, FCNCA, CINF, IRM. The old code picks
  exactly the kind of file each row's rationale describes (Citigroup: EX-99.3, the list of registered securities, because `c-2026...` sorts before `c-ex99d1.htm`).
- **4 rows came from the 8-K cover page:** ZM, A, J, HPE. PR #29 says so: `index.json` gave 404 for these four.
- **2 of round 1's 19 are not this bug:** EOG (11-05) and DTE (the DTE Gas 8-K of 11-06). Their only exhibit *is* the EX-99.1 that was read. EOG's
  release is 1.5 MB, so the length cap may be what left only tables.
- So **17 of 487, not 19** (3.5%). It is a floor: rows don't store the file name, so a wrong exhibit that read like a release would not show.
- Causes, `src/alpha_bot/data/edgar_filings.py` on main: (a) `choose_document` wants type "EX-99.1", but `index.json` gives icon names
  ("text.gif"), so that branch never fires; (b) names like `...exx991.htm`, `a991pressrelease`, `exhibit9913q26` miss the patterns, and the fallback
  is "largest other file", usually the supplement; (c) `fetch_packet` swallows a failed listing and reads the 8-K itself.
- The better source was there all along: `<accession>-index.htm` has a real Type column. Stored copies for ZM and J date from 5 and 25 minutes after
  acceptance, about 8 hours before the run that got 404 from `index.json`.

**Fed.** `fed_docs.fetch_packet` accepts any PDF of 50+ words (`doc_repro.py`: 1,509 words accepted). Row `press_conference-20261209`: "the text is the
opening statement only"; PR #44: "preliminary transcript, opening statement only". The PDF at that address is now the full 18 pages with
reporters' questions, and **still marked PRELIMINARY**, so that word can't be the test. It has the row's one slot for good (first valid row counts).

## 2. What each prereg allows

| Test | Exact words | Verdict |
|---|---|---|
| FWD-AI-1 §8 | "Prompt/plumbing fixes that don't change what the model is asked (fetching, parsing, caps) are not versions." | Allowed |
| FWD-FED-1 §8 | "Fetching/parsing fixes that don't change what the model is asked are not versions." | Allowed |
| FWD-AI-2 (`_v2`) | **It has no such clause of its own.** | Allowed, see below |

**V2 settled.** V2 is governed by v1 §8. Its header says "This file is its §8 "v2" (a universe/scope change)", and §6.1 sets its bar "by v1 §8". §4.2: the
routine "follows v1's routine prompt with scope overrides only". And the fix restores V2's own frozen text rather than bending it: §2 "each earnings release (8-K
Item 2.02, EX-99.1)"; v1 §1 says "exhibit 99.1", Fed §4.1 "the Chair's transcript". The supplements and the opening statement were the departures.
There is precedent: 682a0b96 (GE 10-Q parser, Nov 30) went in as a parsing fix without a new version.

**What must be logged.** No prereg asks for a log of plumbing fixes. They do require: model id per row (unchanged), rows never edited ("a committed row is
never edited"), and that amendments were possible only before the first decision, so **do not edit the prereg files**. The repo's normal ISSUES.md line is
enough. I suggest it also names the 18 affected rows, so the verdict readouts can show the result with and without them (information only).

## 3. The fix

**Earnings**
- Read the type from `<accession>-index.htm`. If that page fails or has no 8-K row, use `index.json`, and then only a name that clearly says 99.1.
- **If the right document can't be identified: no packet.** The filing goes to `errors`, prints "NOT WRITTEN, retried next run: ...", gets no row, and
  is listed again every run for the 45-day window.
- The 8-K itself is read only when the listing shows it has no EX-99 exhibit. That is a real case: EOG on Oct 8 gave its update in the 8-K's own text.
- Failures no longer use up the 40-filing cap, so retries can't crowd out new filings (at most 40 failures are tried).
- The chosen file name is now printed and saved in the run's `index.json`. The row format is unchanged.

**Fed**
- A press conference counts as posted once it has at least 3 different speakers (Chair, moderator, reporter) **or** 4,000 words. Otherwise it is
  `not_posted_yet`, with the reason under `incomplete` and printed. Two signs, so a short unscheduled conference or a new label style isn't blocked.
- The routine's calendar gate runs Jan 27, 28, 29 and Feb 1, all inside the prereg's 3 business days, then Mondays. If the transcript is later than that, the
  event is still scored on its statement.

**Tests.** `ruff check .` clean; 192 pass (edgar_filings, fed_reader, ai_scores, ai_tilt, merge_scores, check_docs, architecture_doc). The full suite was not run.
Against the old source, 16 of the changed or new tests fail. Changed because they encoded the bug, each with the reason in the file:
`test_choose_document_fallbacks` (expected the largest file, and the cover page with no listing),
`test_fetch_packet_without_index_uses_primary...` (expected the cover page), and the Fed fake PDF (one speaker, 80 words, accepted as a transcript).

## 4. Reach
- **No trading slot.** Nothing in `src/` or `scripts/` imports either module; only the routines run them. The rows feed virtual ledgers:
  `ai_tilt_top100`, `_h3`, `ai_q5/q1_top100`, `ai_tilt_next400`, `fed_dial_b1`.
- **The routines read `main`, not the release checkout** ("working copy = a fresh clone of `main`"). So the fix works from the first run after merge, with no
  release step. The release checkout matters only for the finished rows, which the virtual job reads.
- Past rows stay. The bad ones fade by the 91-day half-life and are outweighed once the January releases are scored.

## 5. Before relying on it: one live check
The page parser is tested on markup I rebuilt from the page's published layout, not on raw bytes. If SEC's markup differs, the code falls back to
`index.json` and refuses to guess: safe, but many filings would wait. On a machine with SEC access (writes nothing to the repo, sends no orders):
```
printf 'ticker,cik\nPNC,713676\nCOP,1163165\nC,831001\nTRV,86312\nEOG,821189\n' > /tmp/u.csv
PYTHONPATH=src python -m alpha_bot.data.edgar_filings --universe /tmp/u.csv --since 2026-10-08 --until 2026-11-05 --kinds earnings_release --out /tmp/pk
PYTHONPATH=src python -m alpha_bot.data.fed_docs --since 2026-10-28 --out /tmp/fed
```
Expect `q32026financialhighlightsa.htm`, `cop-20261105x8kexx991.htm`, `c-ex99d1.htm`, `a991pressrelease93026.htm`, `eog-20261008.htm`, `exh99-1110526.htm`, no errors
and no `index.json: ` fallback warnings; and both press conferences (Oct 28, Dec 9) written, none "NOT WRITTEN".

## 6. Draft ISSUES.md lines (not applied)
- `2026-12-__: **AI-reading tests: wrong documents fixed (fetch only; FWD-AI-1 §8, V2 through it, FWD-FED-1 §8: not a new version).** Earnings 8-Ks now take the EX-99.1 by its real type
  from the filing's -index.htm page; if it can't be identified, no packet, logged under errors and retried next run (was: largest file or the 8-K cover page). A Fed press-conference PDF without its Q&A
  counts as not posted yet. Prompt, rubric, scoring, bars and past rows unchanged; no trading slot reads this.`
- `Known affected rows, kept (append-only); show verdict results with and without them, information only: wrong exhibit C, MS, COP (top-100), STT, PNC, USB, CFG, TRV, SYF, CCI, FCNCA, CINF, IRM
  (next-400); cover page ZM, A, J, HPE (next-400); opening statement only press_conference-20261209.`

## 7. Left alone, worth knowing
- An all-failed run ends as "no new filings" with no PR; the skips then show only in that run's own output. Saving them to the repo would mean a prompt change.
- A release whose EX-99.1 is a PDF or has only an EX-99.2 is retried until the window ends and never scored. None of the 19 looked at is like that.
- The 1,000-2,000 and 6,000-9,000 word figures are estimates; I couldn't count the PDFs. The rule doesn't depend on them: speakers decide first.

Sources: [COP](https://www.sec.gov/Archives/edgar/data/1163165/000116316526000043/0001163165-26-000043-index.htm) · [C](https://www.sec.gov/Archives/edgar/data/831001/000110465926115323/0001104659-26-115323-index.htm) ·
[ZM](https://www.sec.gov/Archives/edgar/data/1585521/000158552126000170/0001585521-26-000170-index.htm) (the others follow the same pattern) · [Fed Dec 9](https://www.federalreserve.gov/mediacenter/files/FOMCpresconf20261209.pdf) ·
[JPM date](https://www.jpmorganchase.com/ir/news/2026/jpmc-to-host-fourth-quarter-and-full-year-2026-earnings-call) · [C, MS, WFC dates](https://fourweekmba.com/ai-earnings-dates-2027-21-big-companies-have-confirmed-theirs/) (secondary)
