# Forward-data archive (gap G5): sources, schedule, storage

*Last reviewed:* 2026-11-18 (options row added same day) · *Re-verify by:* 2027-05-18 (URLs, file formats, terms) · *Grade summary:* source facts
A (read on the publishers' own pages / live files 2026-11-18); the ideas' edges stay as graded in their own topic files ·
*Related slots:* none (nothing here trades; no trials registered).

Why: ideas blocked only because free *history* doesn't exist can be tested on never-seen data later if we save the
free *daily snapshots* now, stamped with when we saw them ([gap-analysis-2026-11 → G5](gap-analysis-2026-11.md)).
Research source: fresh search 2026-11-18 (RESEARCH.md had only the sweep's one-line notes); live fetches of each file.

## Sources

| # | Source | Module / output (paper-reports `data/forward/…`) | Status | Facts (2026-11-18) |
|---|---|---|---|---|
| 0 | IBKR stock-loan file (borrow fees) | `data/borrow_fees.py` → `borrow_fees/<asof>.csv.gz` | running since 2026-11-03 | see the module docstring |
| 1 | FINRA Reg SHO daily short-sale volume, Consolidated NMS (`CNMSshvol<YYYYMMDD>.txt`, cdn.finra.org) | `data/forward_archive.py` `finra` → `finra_shvol/<date>.csv.gz` (+ `<date>.rev-<stamp>.csv.gz`) | **added** | Posted by 18:00 ET on the trade date; FINRA sometimes re-posts an "Updated" file later (both listed). Consolidated history back to 2018-08-01 stays on the CDN. ~12,300 rows/day; we keep total volume ≥ 100k shares (~4,900 rows, ~60 KB gz). The last 4 weekdays are re-checked each run, so an Updated file is saved beside the first copy (point-in-time). No file-specific terms on the page; public download, no login. |
| 2 | ETF shares outstanding: State Street NAV-history workbooks (`ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-<t>.xlsx`) | `etf` → `etf_shares/<fetch date>.csv.gz` | **added** (SPDR funds only) | Daily NAV, **shares outstanding** and total net assets, **full history** (SPY ~5,900 rows). robots.txt allows the path. We keep the last 10 rows per fund per fetch day (restatements become visible): SPY, BIL, the 11 Select Sector SPDRs; ~3 KB/day. ✎ This corrects sweep_2026-11 #12 ("no free history"): SPDR funds do have one. |
| 2b | iShares (IVV, EFA, IEF, TLT, IWM …) holdings CSV | — | **skipped** | The `.ajax?fileType=csv` URL returns an HTML consent page to a script; no reliable free machine-readable endpoint without a browser session. |
| 2c | Invesco (QQQ), Vanguard, others | — | **skipped** | Not checked for a stable free file; add per issuer only if a test needs it. |
| 3 | Alpaca indicative options snapshots (`data.alpaca.markets/v1beta1/options/snapshots/<u>?feed=indicative`) | `options` → `options/<fetch date>.csv.gz` (own monitor step) | **added 2026-11-18** (Jeff approved the key) | Free on the Basic plan (docs + live call with slot4's paper key, 2026-11-18): bid/ask + sizes + exchanges, last trade, daily/minute bars, and Alpaca-computed Black-Scholes **implied vol and greeks** (delta, gamma, theta, vega, rho). `feed=opra` → HTTP 403 "OPRA agreement is not signed" (OPRA = Algo Trader Plus, paid). Indicative = trades delayed, quotes modified (docs; not the NBBO), so use it for IV/skew levels, never as fill prices. Deep ITM contracts often carry no IV/greeks (154 of 2,560). Quotes stamped 21:14 UTC on a 21:30 run (SPY options close 16:15 ET). Limits: 200 calls/min, ≤ 1,000 contracts a page. Scope (fixed): SPY, QQQ, IWM, TLT, AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AVGO, JPM, LLY, XOM, UNH, V, WMT; next 2 monthly (3rd-Friday) expiries with DTE ≥ 14 (Thursday dailies dropped); strikes ±20% of the IEX spot (`/v2/stocks/snapshots`, stored per row). ~2,560 rows, ~100 KB gz, ~17 s, ~40 requests. |
| 4 | SEC EDGAR daily form index (`daily-index/<Y>/QTR<q>/form.<YYYYMMDD>.idx`), Form 144 / 144/A lines | `form144` → `form144/<date>.csv.gz` | **added** | Built nightly from ~22:00 ET (filings after 17:30 ET go to the next day's index), so a run at ~16:30 ET gets the previous business days; ~370 Form 144s/day, ~8 KB gz. Fair access: ≤ 10 req/s, declare a User-Agent (we send ≤ 5 SEC requests per run). The filings (incl. the 10b5-1 adoption-date field) stay on EDGAR permanently with acceptance times, so the archive is the as-of index; per-filing XML can be fetched later. |
| — | CEF NAVs (backlog) | — | not in this round | `data/cef.py` already reads them for research; a forward NAV archive is a later small add. |

Contract (same as borrow fees): one `#` header per file with `source`, `source_date`, `fetched_utc` (UTC), `url`,
`sha256` of the body and `rows`; an existing file is never overwritten; gzip with mtime 0. Generic User-Agent
(`alpha-bot-forward-archive/1.0 …`, no personal email; override with `FORWARD_ARCHIVE_USER_AGENT`), ≤ 4 requests/s,
20 s per request, 90 s per run.

## Schedule, venue, cost, retention

- **Venue:** a fail-soft step in `monitor.yml`'s combined (`daylab`) job, right after the borrow-fee step, committed
  in the same paper-reports push. Chosen over the Mac fallback because the archive is only worth anything if no day is
  missed, the Mac sleeps, and the step costs seconds inside a job that already runs (Actions bills that job per
  minute; the archive usually adds < 15 s, capped at 100 s). It is keyless (the `options` source runs in its own
  next step, "Options archive", which alone holds slot4's paper pair as `ALPACA_DATA_*`), runs `if: always()`,
  `continue-on-error`, `|| true`, and skips on a release without the module: it can never fail or delay the monitor
  or any trading job.
- **Mac fallback (2026-12-22):** GitHub Actions has been billing-blocked since 2026-12-16 and these steps lived only in monitor.yml, so nothing was archived after 2026-12-15. `ops/fallback.py` now runs the same steps (`ARCHIVE_STEPS`: same commands, caps, keys and commit paths) in its evening phase, after the monitors are pushed, fail-soft, skipping a day whose file GitHub already wrote. Two differences: `etf` and `options` get `--day <ET session>` (the Mac often finishes after 00:00 UTC; a file named by the next UTC date would block the next session's snapshot; 2026-12-05's Saturday options file is one such), and a catch-up job re-fetches missed FINRA / Form 144 days (`--dates`, sessions in the last 30 days from 2026-11-18, oldest first, ≤ 8 a run). **Permanently lost (snapshot-only sources):** borrow fees and options for 2026-12-16 → the first Mac evening run on this code (at least 12-16, 12-17, 12-18 and 12-21; every later evening until this change is in the Mac's release); the ETF as-of restatement view for 12-16 → 12-21 (SSGA's history itself stays complete). The event log catches itself up (7-session bar lookback, 5-weekday EDGAR index); FINRA and Form 144 are refilled by the catch-up.
- **Cadence:** every weekday monitor run (~21:30 UTC). Missed days self-heal: FINRA re-checks 4 weekdays, EDGAR 5.
  SSGA history is complete anyway; only the as-of restatement view is lost on a missed day.
- **Storage:** ≈ 175 KB/day (FINRA 60, Form 144 8, ETF 3, options ~100) ≈ 45 MB/year on paper-reports, plus borrow fees.
- **Retention:** keep everything (it is the point). Review at 2027-11 if paper-reports checkout time grows; moving
  old years to a release asset or a separate branch is the fallback, never deleting (deletion is a Jeff trigger).

## What each source unblocks, and earliest test date

Earliest dates assume ≥ 12 months of archive for a pre-registered forward test (24 months for weak priors); each test
still needs its own prereg, family count and audit before any look (CLAUDE.md §6).

| Source | Unblocks | Earliest test |
|---|---|---|
| Borrow fees | QUEUE `borrow-fee-veto` (MPP JF 2025, A/B) on the G6 veto-overlay class | 2027-11 (12 mo) |
| FINRA short volume | sweep #5 short-volume-ratio veto (C). History from 2018-08 already exists, so a DEV-window look (2018-08 → 2022-12, 4.4 y, low power) is possible now; the archive adds revision-exact data | now (DEV, low power); clean forward 2027-11 |
| ETF shares outstanding | sweep #12 ETF creation/redemption flow reversal (Brown-Davies-Ringgenberg RF 2021, B) on sector SPDRs | ~~now on SSGA's own history~~ ✎ 2026-11-19: done as EFR-1 (history starts 2006-05-31, not 1998; row dated t is public before the t+1 open): ❌ FAIL on the 9 sector SPDRs 2006–22 → [etf-flow-reversal](etf-flow-reversal.md). The archive still pins as-of restatements; no forward re-test queued |
| Form 144 | sweep #6 retained-shares signal (B−); EDGAR XML only from 2023-04-13 (holdout era) | 2027-11 forward (EDGAR itself is the history; the archive pins as-of timing) |
| Alpaca options | G10 skew veto | 2028-11 (24 months from 2026-11-18; weak prior). No free IV history exists to test on now |

## Ideas that need no archive (decided 2026-11-18)

Three backlog leads asked for a "forward log". Checked against the G5 rule above (archive only what has no free
*history*), none needs a new archive source or code: the record they need is kept permanently, with timestamps, by
its publisher. Decisions (Claude, 2026-11-18; no code, nothing run):

| Lead | Evidence so far | Point-in-time record already kept by | Decision |
|---|---|---|---|
| **E-13D** activist 13D drift without the 13G exclusion | DEV sensitivity row only (+2.4% CAR60, t 2.6, chosen with DEV in view); mostly small/micro caps (536 of 650 events vs IWM); filter precision ≈ 35% | EDGAR: every SC 13D with its acceptance time, forever | **Forward test designed, no archive.** Prereg committed 2026-11-18: [`e13d_forward.md`](../prereg/e13d_forward.md) (spec below, plus the frozen sponsor rule and power). Low value for the bot (small caps, costlier than 10 bps), so not queued for a run |
| **CL-1** comment-letter conversations drift −0.9%/50d | Descriptive DEV line (t −2.3) after the pre-registered test failed (SPA p 0.61); driven by merger/registration/proxy reviews, i.e. the deal news itself | EDGAR: UPLOAD/CORRESP with dissemination dates | **Dropped.** The drift is the confound (deal-related reviews), the tradable large-cap version failed, and the exit overlay lowered both books' Sharpe. EDGAR keeps everything if a new hypothesis ever appears |
| **Tech links** (patent-similarity momentum, Lee-Sun-Wang-Zhang JFE 2019) | 117 bp/mo EW but 69 VW, no post-publication test found; untested here | USPTO PatentsView: free full history | **Not a forward-log idea** (history exists, DEV-testable). Not pursued now: a large loader (assignee → CIK mapping) for a signal likely small in large caps, in the cross-sectional stock family where we plan on half the backtest return (literature audit). Reopen only via a QUEUE entry with a validated draft |

**E-13D forward test (design; frozen and committed 2026-11-18 as `research/prereg/e13d_forward.md`, which governs):** events = initial SC 13D
accepted 2027-01-01 → 2028-12-31 whose Item 4 matches the E-13D activist keywords, **no 13G exclusion**, and with
PE/VC sponsors holding board-nomination rights after an IPO excluded (the precision fix, defined from the filer
name list before any forward return is seen); entry at the next open after acceptance (5-business-day filing rule
since Feb 2024); net CAR60 vs the size-matched ETF at 10 bp/side; bar: mean > 0 with clustered t ≥ 2.0, ≥ 300
events. Look on or after 2029-04-01 (60 sessions after the last event), after the usual audit. Expected n ≈ 350–400
activist 13Ds over two years (DEV pace ≈ 200 a year without the 13G exclusion). A PASS earns only a tradability
study (small caps), never a slot.

## Sources read

- FINRA daily short-sale volume files page (2026-11-18): https://www.finra.org/finra-data/browse-catalog/short-sale-volume-data/daily-short-sale-volume-files
- SEC "Accessing EDGAR data" (fair access, daily index timing, 2026-11-18): https://www.sec.gov/os/accessing-edgar-data
- State Street NAV history workbook (live file, 2026-11-18): https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-spy.xlsx ; robots: https://www.ssga.com/robots.txt
- Alpaca option chain endpoint (2026-11-18): https://docs.alpaca.markets/reference/optionchain ; market data plans: https://docs.alpaca.markets/docs/about-market-data-api
- iShares holdings CSV endpoint (returns HTML to scripts, 2026-11-18); robots: https://www.ishares.com/robots.txt
