# CL-1 SEC comment letters: results (EXPLORATION, DEV only, run once 2026-11-03)

Pre-registration: `research/prereg/explore_comment_letters.md` (committed alone in 90c5ad0; dated pre-result amendment
a3c4914). Code: `data/comment_letters.py`, `strategies/rq_comment_letters.py` (tests `tests/test_comment_letters.py`),
`scripts/explore_comment_letters.py` (`--phase build`: EDGAR only; `--phase study`: one logged run). Output
`~/alpha-bot/data/cache/edgar/events/comment_letters/cl_results_dev.pkl`. Registry: **12 counted rows** (2 event-study,
2 overlay bases, 4 plateau, 4 stress) + 2 `rerun` parents, family `comment_letters`; registry N after the run: 673.
Venue `mac_sandbox`. No 2023+ data touched; no slot or config changed. Literature: [sec-comment-letters](../topics/sec-comment-letters.md).

## Plain-English verdict (for Jeff)
**FAIL.** On big US stocks, a newly public SEC comment letter is followed by a tiny dip on the first day (≈ −0.2%) and
nothing reliable after that on the pre-registered set. Selling such names for 50 days did not help either the equal-weight
top-500 or A1 (`quality_core`); it lowered both slightly. Nothing to build.

## Data (point-in-time, verified)
- EDGAR daily dissemination index 2016-01-01 → 2022-12-31: 1,762 daily files, 11,106 UPLOAD/CORRESP rows for the 1,175
  CIKs mapped to top-500 v2 instruments → **2,743 conversations** with a staff letter (2,654 mapped to an instrument).
- **Dating check:** the UPLOAD SGML header's dissemination stamp equals the daily-index public day for **100%** of
  conversations; the public day is a median **29 days** after the last letter date (p10 28, p90 40), i.e. using the
  letter date would have been a month of look-ahead.
- Classification: reviewed filing = UPLOAD header `PUBLIC REFERENCE ACCESSION NUMBER` → 10-K 1,363, S-4 199, 8-K 69,
  10-Q 41, 20-F 28, S-3 25, proxy forms ≈ 70. **Caveat found in the run:** EDGAR stopped putting that header field on
  UPLOADs from late 2020 (field present for 98% of 2016 conversations, 86% in 2020, **0% in 2021–2022**). Per the
  frozen spec, unresolved conversations are not primary, so the **primary set covers 2016–2020 only** (640 events in the
  top-500 at decision; 600 benchmarked to SPY). Revenue-recognition keyword hits: 21% of periodic conversations
  (Dechow et al.: ≈ 20%).

## (a) Event study: net CAR from the next open after the public day (10 bps round trip, t clustered by month)

| Set | n | CAR1 | CAR5 | CAR20 | **CAR50** | years CAR50 < 0 |
|---|---|---|---|---|---|---|
| **Primary: periodic review** (vs size ETF) | 640 | −0.16% (t −2.73) | −0.02% (−0.16) | −0.13% (−0.37) | **−0.34% (t −0.77)** | 3/5 |
| Revenue recognition (periodic) | 138 | −0.31% (−1.89) | −0.46% (−1.09) | −0.93% (−1.34) | +0.31% (+0.33) | 3/5 |
| All with an UPLOAD (secondary) | 1,238 | −0.23% (−4.52) | −0.33% (−2.37) | −0.69% (−2.20) | −0.93% (−2.26) | 7/7 |
| Non-periodic (registration/merger/proxy + all 2021–22) | 598 | −0.30% (−3.48) | −0.66% (−2.84) | −1.30% (−2.60) | −1.63% (−2.42) | 6/7 |

Primary CAR50 by year: 2016 −1.25%, 2017 −0.64%, 2018 −0.94%, 2019 +2.42%, 2020 +0.61%. Results vs SPY are the same
to ±0.1 pp.

**E1 FAILS** (needed ≤ −1.0% with t ≤ −2 and ≥ 5/7 negative years). The day-1 dip matches the literature's "small
negative return at release". The secondary all-UPLOAD set shows a −0.9% 50-day drift (t −2.3), but it is a
descriptive row, it misses the −1.0% bar, and its strength comes from the non-periodic bucket, which mixes merger
(S-4) and proxy reviews (deal news) with every 2021–22 letter (unclassifiable). It is a lead for a forward test, not
evidence: DEV is now seen.

## (b) Exit/avoid overlay (primary events, 50 sessions; DEV, 5 bps unless stated)

| Run | Sharpe (T-bill excess) | CAGR | Max DD | Turnover | PSR excess vs SPY | Overlay − parent (ann., t) |
|---|---|---|---|---|---|---|
| EW top-500 (parent, rerun) | 0.525 | 10.19% | −37.2% | 1.24 | 0.34 | |
| EW-CL50 | 0.517 | 10.13% | −38.2% | 2.33 | 0.35 | +0.03% (t 0.11) |
| EW-CL38 / CL62 | 0.525 / 0.499 | 10.32% / 9.75% | | | | +0.20% (0.75) / −0.32% (−0.64) |
| A1 `quality_core` (parent, rerun) | 0.547 | 11.44% | −38.9% | 2.01 | 0.55 | |
| A1-CL50 | 0.541 | 11.29% | −38.2% | 2.60 | 0.54 | −0.14% (t −0.35) |
| A1-CL38 / CL62 | 0.530 / 0.548 | 11.00% / 11.45% | | | | −0.39% (−1.17) / +0.01% (0.02) |
| SPY, same days | 0.617–0.620 | 11.6–11.7% | | | | |

60 primary events started while A1 held the name (61 names touched). Stress: A1-CL50 Sharpe 0.535 @10 bps, 0.523
@20 bps (SPY 0.618). Family SPA vs SPY (6 overlay configs, 1,701 common days): **p 0.61**. A1-CL50: DSR 0.05 (N 677),
PSR(excess) 0.54, speed limit (excess basis) FAIL (cost 0.029 vs limit 0.013 SR/yr).

**Bars:** E1 ❌, P1 EW ❌ (Sharpe 0.517 < 0.525), P1 A1 ❌ (0.541 < 0.547), P2 ❌ (only A1-CL62 keeps the sign),
P3 ❌ on every item. **Verdict: FAIL.**

## What it means
- Large-cap comment letters behave like our other EDGAR red flags (E-VETO, E-FRI8K): a short reaction after release,
  no tradable 50-day drift on the pre-registered periodic-review set. The Dechow-Lawrence-Ryans drift (mid-cap,
  2006–2012) does not show up for top-500 names in 2016–2020.
- Don't add a comment-letter exit to A1 or to the red-flag exit idea (`redflag-exit5` in the queue).
- Open lead (not promotable): all-UPLOAD and merger/registration-review letters drift −0.9% to −1.6% over 50 sessions
  on DEV. Testing it needs a new prereg on unseen data (forward log from the registration day). A forward classifier
  must not rely on the header reference field (gone since 2020); use the letter text or the CORRESP's subject line.

## Limitations
Primary set 2016–2020 only (header field missing after 2020: a coverage loss, not look-ahead). Public time assumed
22:00 ET on the public day (conservative: next-open entry). Today's universe CIK chains map issuers (as E-VETO).
Revenue-recognition tag is a keyword proxy. Overlay proceeds sit in cash until the next month-end (sub-band top-ups,
per the amendment). Abnormal returns are 0 after a delisting.
