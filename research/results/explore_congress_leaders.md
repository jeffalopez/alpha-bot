# CG-1 `congress_leaders`: House leaders' disclosed stock purchases (EXPLORATION, DEV only) — ❌ FAIL

Run once on 2026-11-01 (commit d848342) from the frozen spec `research/prereg/explore_congress_leaders.md`
(+ Amendment A, made before any return). Code: `scripts/explore_congress.py`, `src/alpha_bot/data/congress.py`.
Registry: 7 rows in `research/trials.csv` (strategies `congress_leaders`, `congress_all_members`,
`congress_leaders_car`). Registry N after the run: 393. Holdout (2023+) not touched.

**Verdict: FAIL on 8 of 9 bars.** Disclosed purchases by House leaders, bought the morning after the filing,
did not beat SPY: net CAR₁₂₆ +0.18 % (t 0.26), portfolio excess-of-T-bill Sharpe 0.57 vs SPY 0.63, 3-factor
alpha +0.8 %/yr (t 0.39). All-member purchases are ≈ 0, as the literature says. Grade of the "leaders' trades
predict returns *after disclosure*" claim for our use: **C, not supported** on 2016–2022 House data.

## Data and coverage (step 1)
Sources (free, official, no login): House Clerk bulk index `disclosures-clerk.house.gov/public_disc/
financial-pdfs/<Y>FD.zip` and PTR PDFs `.../ptr-pdfs/<Y>/<DocID>.pdf`; GPO Congressional Directory on govinfo
(`www.govinfo.gov/content/pkg/CDIR-…/html/…`, package list via `api.govinfo.gov` with the public DEMO_KEY).
Hosts for a cloud allow-list: `disclosures-clerk.house.gov`, `www.govinfo.gov`, `api.govinfo.gov`.
Download: 4,066 PDFs at ≤ ~1 request/s, 0 failures; cached in `~/alpha-bot/data/cache/congress/`.

| Filing year | PTRs listed | e-filed (parsed) | e-filed with ≥ 1 ticker row | scanned (not parsed) | tx rows in e-filed | with ticker |
|---|---|---|---|---|---|---|
| 2015 | 690 | 390 | 313 | 300 | 3,873 | 2,978 |
| 2016 | 777 | 450 | 363 | 327 | 3,861 | 2,807 |
| 2017 | 803 | 506 | 402 | 297 | 3,740 | 2,838 |
| 2018 | 832 | 533 | 410 | 299 | 4,174 | 3,181 |
| 2019 | 691 | 520 | 412 | 171 | 5,139 | 4,270 |
| 2020 | 735 | 597 | 482 | 138 | 6,752 | 6,035 |
| 2021 | 683 | 565 | 465 | 118 | 5,467 | 4,896 |
| 2022 | 621 | 505 | 375 | 116 | 3,602 | 3,105 |

- **Gaps, honestly:** the 2012–2014 zips list no PTRs (no pre-2016 window; Alpaca stock bars also start 2016).
  Scanned paper PTRs (≈ 40 % of filings in 2015–18, ≈ 17 % by 2020–22) are images and are skipped; we don't know
  how many trades they hold. 240 of 311 PTR filers ever filed electronically. Rows without a ticker (bonds, UITs,
  private funds; ≈ 20 %) can't be traded. **Senate eFD skipped**: access requires accepting, in-session, "I
  understand the prohibitions on obtaining and use of financial disclosure reports"; an agent shouldn't accept a
  legal attestation for the owner.
- **Legal flag:** 5 U.S.C. app. § 105(c) (printed on both chambers' sites) makes it unlawful to obtain or use a
  report "for any commercial purpose, other than by news and communications media". This study is non-commercial
  research on paper; any live use would need a legal answer first (ISSUES.md).
- Purchase events (member, ticker, filing date), DEV filings 2016–2022: 10,550; mapped to an Alpaca instrument 8,661 (8,414
  by ticker, 247 via EDGAR ticker → CIK history for renames, e.g. FB → META); in the point-in-time top 1,000 from
  the 2016-03-31 decision: **6,913, of which 784 by leaders**. Unmapped are mostly ETFs (VEA, SPY, IWF), ADRs/OTC
  (BABA, GSK, NSRGY) and MLPs (ET, PAA), which the stock universe excludes.
- Disclosure lag (filing − trade): median 28 days, p90 137 days, 17 % later than the 45-day legal limit.
- **Leadership roster** (179 rows, `research/results/explore_congress_leaders_roster.csv`): Speaker, floor
  leaders, whips, Assistant Democratic Leader, and the chair + ranking member of every standing committee, 114th–117th
  Congress, one CDIR snapshot per Congress. Only **11 leaders** traded stocks in the parsed PTRs; 6 of them make
  95 % of leader events (Foxx 167, Conaway 144, L. Smith 120, Yarmuth 116, Sessions 104, Lofgren 91, Pelosi 32).
  Hoyer, Clyburn, McCarthy, Scalise, Ryan: no parsed stock purchases.

## Event study: net CAR vs SPY [d+1, d+h], 10 bps round trip, t clustered by entry month
| Group | n (h=126) | CAR₅ | CAR₂₀ | CAR₆₀ | **CAR₁₂₆** (t) | CAR₁₅₈ | CAR₂₅₂ (t) |
|---|---|---|---|---|---|---|---|
| Leaders (primary) | 761 | −0.27 % | −0.32 % | −0.34 % | **+0.18 % (0.26)** | +1.11 % | +0.24 % (0.23) |
| All members | 6,444 | −0.22 % | −0.10 % | +0.12 % | +0.08 % (0.18) | +0.76 % | +0.53 % (0.52) |
| Non-leaders | 5,683 | −0.21 % | −0.07 % | +0.18 % | +0.07 % (0.13) | +0.71 % | +0.57 % (0.50) |
| Committee chairs/ranking only | 731 | −0.24 % | −0.30 % | −0.44 % | −0.09 % (−0.13) | +0.89 % | −0.20 % (−0.19) |
| Party leaders (Pelosi only, post-hoc) | 30 | −0.87 % | −0.61 % | +2.08 % | +6.60 % (1.78) | +6.45 % | +14.6 % (2.99, n 21, 14 months) |

- Leaders − non-leaders CAR₁₂₆: +0.11 % (t 0.14). Entry 2 sessions later: leaders +0.55 % (t 0.83).
- Leaders' CAR₁₂₆ by year: 2016 −0.2 %, 2017 +1.6 %, 2018 +0.3 %, 2019 −1.2 %, 2020 −2.0 %, 2021 −1.6 %,
  2022 +6.2 %. No stable sign.
- The Pelosi row is **not a pre-registered test**: 30 events in 15 months, mostly mega-cap tech (AAPL, MSFT, GOOGL,
  AMZN) whose 2019–21 run is exactly the NANC "it's beta/tech" story; the CAR is vs SPY, not tech-adjusted. It's
  the kind of subgroup that looks good by chance; don't act on it.

## Portfolio (EW over names a leader bought in the last H sessions, else SPY; from the 2016-03-31 close to 2022-12-30)
| Config | Sharpe xT-bill | SPY | CAGR | SPY | MaxDD | SPY | Beta | Turnover/yr | Avg names | PSR(excess) | 3-factor α/yr (t) | b_smb | b_tech |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Leaders H126 @5 bps/side** | **0.571** | 0.625 | 10.4 % | 11.7 % | −35.7 % | −33.8 % | 0.93 | 6.7 | 43 | 0.30 | +0.8 % (0.39) | +0.16 | −0.13 |
| Leaders H95 | 0.530 | 0.625 | 9.7 % | 11.7 % | −36.2 % | −33.8 % | 0.92 | 8.5 | 35 | 0.24 | +0.2 % (0.07) | +0.16 | −0.14 |
| Leaders H158 | 0.637 | 0.625 | 11.8 % | 11.7 % | −35.6 % | −33.8 % | 0.93 | 5.6 | 51 | 0.50 | +1.9 % (1.12) | +0.16 | −0.14 |
| Leaders H126 @10 bps/side | 0.553 | 0.625 | 10.1 % | 11.7 % | −35.7 % | −33.8 % | 0.93 | 6.7 | 43 | 0.26 | +0.4 % (0.22) | | |
| All members H126 | 0.514 | 0.625 | 9.7 % | 11.7 % | −38.1 % | −33.8 % | 1.00 | 3.3 | 260 | 0.20 | −0.2 % (−0.12) | +0.32 | −0.10 |
| Leaders H126, entry +2 sessions | 0.601 | 0.625 | 11.1 % | 11.7 % | −36.2 % | −33.8 % | 0.93 | 6.7 | 43 | 0.40 | +1.3 % (0.65) | | |

The portfolio was in SPY only 0.3 % of days, so it is effectively a ~43-name EW basket of leaders' recent buys:
small-cap tilt (b_smb +0.16), *under*weight tech (b_tech −0.13), unlike NANC. Per year vs SPY (H126): 2016 −3.1 pp,
2017 +0.7, 2018 +0.8, 2019 +2.6, 2020 −11.0, 2021 −13.6, 2022 +11.0.

## Bars (prereg §7)
| Bar | Result |
|---|---|
| 1. Leaders CAR₁₂₆ > 0, t ≥ 2 | ❌ +0.18 %, t 0.26 |
| 2. Leaders − non-leaders > 0 | ✅ +0.11 % (t 0.14; meaningless in size) |
| 3. PSR(excess) ≥ 0.80 | ❌ 0.30 |
| 4. DSR > 0.95 (N = 393) | ❌ 0.02 |
| 5. SPA p ≤ 0.10 (H95/126/158) | ❌ p(SPA_c) = 1.00 |
| 6. Speed limit (excess, 10 bps) | ❌ pre-cost excess Sharpe −0.14 (absolute basis passes) |
| 7. Sharpe xT-bill > SPY at 20 bps rt | ❌ 0.553 vs 0.625 |
| 8. 3-factor α > 0, t ≥ 2 | ❌ +0.8 %/yr, t 0.39 |
| 9. Plateau PSR ≥ 0.70 | ❌ 0.24 / 0.50 |

## Limitations
House only (no Senate); scanned PTRs missing; one Directory snapshot per Congress (mid-Congress changes such as
Cummings → Maloney at Oversight in 2019 are missed); filer ↔ leader matched by name + state; filing date = the
date the PTR was submitted, publication may be a day or more later (the +2-session sensitivity is no better);
owner type (spouse, managed accounts such as Conaway's) not filtered; amounts not weighted; 11 leaders, 6 of them
≈ 95 % of events, so this is close to a test of six people's brokers. Pre-2016 and the holdout were not looked at.

## What it means for the bot
Nothing to deploy. Copying leaders' disclosed trades with the 2016–22 public data didn't beat SPY after the
lag, which fits Eggers-Hainmueller / Chen-Sacerdote (members uninformed) and the NANC-is-beta reading. Wei-Zhou's
"leaders outperform" result (measured at trade time, matched peers) doesn't survive as a copy-after-disclosure
signal here. Not worth a confirmation pre-registration; the Pelosi subgroup is post-hoc and tiny.
