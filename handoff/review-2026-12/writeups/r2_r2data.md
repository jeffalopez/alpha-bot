# r2data: second review of round 1's data, universe, AI and literature findings (Dec 29 2026)

Job: disprove them. I re-ran the round-1 scripts against my own worktree (4f377f84), read the code, checked prior decisions, and
re-read the outside sources. No backtest was run beyond re-running round 1's pre-2023 replication scripts. No orders, no commits.
Files: `docs_corrections.patch` (13 files, no prereg touched), `r2data_split_fix.py`.

**Result: nothing here is a P0. Most findings are real, but several are ranked too high and four specifics are wrong.**

"Reach" = would a fix change a running slot's trades or a frozen test?

## A. Survivor

| # | Verdict | Severity | Reach | Why |
|---|---|---|---|---|
| 1a SpaceX missing | **CONFIRMED**; stated cause **WRONG** | P1 -> P2 | frozen snapshot: note only | see A1 |
| 1b other 10-Q filers missing | CONFIRMED absent; BAM's 10-Qs seen, others not checked | P2 | same | BAM, IMO, ARES, HSY, FWONK, STZ are in neither file |
| 1c wrong share counts | CONFIRMED, **and incomplete: Blackstone** | P2 | same | see A1 |
| 2 spin-off read as buyback | **CONFIRMED**, now stronger | P1 -> P2 for Dec 31 | yes: slots 3, 6 | see A2 |
| 3 TTM mixes bases | CONFIRMED by code and script | P2 | yes: slots 3, 6 | `_ttm_at` takes the latest-filed prior YTD but the old FY |
| 4 takeover targets | CONFIRMED; close date needs updating | P2, no action | rule change | see A3 |
| 5 foreign filers, fund, BDC | CONFIRMED (called `_is_common`) | P2 | yes: universe | HSBC, TTE, DXYZ, OBDC pass; Invesco Ltd, WisdomTree and "Together ..." are dropped |
| 6 buffer replay | CONFIRMED (48.1 of 50; turnover +17%) | P2 | yes | same thing as lookahead F3; count it once |

**A1. Universe files.**
- SpaceX listed on Nasdaq on 2026-06-12. Its Q3 10-Q (filed 10-22) shows 8,246.5M class A + 5,334.5M class B. At the 10-30 close
  (143.89 x (1 - 6.4%), about $134.7) that is $1.83tn, rank 6. So "the 100 largest" is wrong.
- The guessed cause ("shares reported per class, so None") doesn't hold. The same 10-Q reports **one combined** quarterly diluted count,
  12,475M over 92 days, which `shares_outstanding()` accepts as its fallback, if SEC's data carries it untagged by class. So the
  drop came from somewhere else (ticker list, missing company facts, or no Alpaca close). Nobody can tell, because the "dropped"
  log isn't kept. That makes "February will drop it again" unproven, but the fix is the same: save the log and fail when a large
  10-Q filer is dropped.
- **Missed by round 1:** its own `compare_caps.py` output lists BX at 751M shares vs 1,243M in the independent table (common only, without
  the partnership units). At $118.51 that is about $147bn, not $89bn: **Blackstone belongs in the top 100** (cutoff $117bn), not at
  rank 148. SPG, DLR, COIN, MSTR and FOXA are also off by 8-31%. Confidence: medium-high (I confirmed 751.1M common on the 10-Q
  cover, not the unit count). KMB's gap is timing only (its merger closed after 10-30).
- MNST (split-adjusted from 08-11), VMRK (774.8M on the 10-Q) and Visa (1.90bn diluted vs 1.70bn used, 11% not 4%) check out.
- Why P2: no slot trades these files, and tilt and control share the same list. ONC alone is a 2.8% weight error; MNST is 0.24%.

**A2. Net issuance after a spin-off.**
- Round 1 couldn't confirm that Alpaca's prices contain spin-offs, and the repo's own 2026-11 check says most were ignored (9 of 14,
  2016-22). Alpaca's docs now say `all` = split + dividend + **spin-off** (added 2025-10-28). HON, DD and CTVA are all after that.
- HON (1-for-2, 634M -> 317M, 2026-06-29) and DD (1-for-3, 405M -> 135M, 06-24) are confirmed at the company pages. The function
  gives +0.693 for HON and +1.13 for DD. CTVA (77.65 -> 12.56 on 10-01) would read as 6- or 8-for-1: about +1.8 to +2.1.
- **Round 1 is wrong that nothing new arrives before Dec 31 for CTVA**: its September 10-Q (shares dated 11-05) exists, so the false signal may already be live.
- **Simpler fix than round 1's:** `live_inputs.py` fetches `"all"` closes for this ratio; fetch `adjustment="split"` instead. With it, all five
  test cases give the true answer (`r2data_split_fix.py`, synthetic prices, real terms). One word, but it changes slots 3 and 6.
- Why P2 now: scores are ranks, so the error lifts one of slot3's three signals (one of slot6's six) for about three names. HON and DD
  had the wrong value at the Nov 30 rebalance too, and none of the three is held.

**A3. Takeovers.** VRNS had no price bar on 12-28 in Alpaca or Yahoo, and its close was tentatively set for that morning (the November
proxy said first half of 2027). Slot6 still held 202 shares (1.0%) in that morning's report. The next runs should treat it as a
vanished position, as with PCRX. Check that the Dec 29-31 runs log it and don't halt. BRZE: $47.50 cash, closing in Salesforce's fiscal 2028.

## B. Datarisk

| # | Verdict | Severity | Reach | Why |
|---|---|---|---|---|
| 2 frozen symbol never retried | **CONFIRMED** (2 of 3 tests fail here too) | **P1** | yes | see B1 |
| 3 UPRO freeze after a crash | CONFIRMED mechanism; **two details wrong** | P1 -> P2 | yes: slots 2, 5 | see B2 |
| 3b false HALT_SAFE after a crash | CONFIRMED: SPY -15%: moved -32.3%, "explained" -28.5% | P2 | monitor only | |
| 4 turnover guard counts itself | CONFIRMED (175% trade against a 205% limit) | P2 | yes | see B3 |
| 5 one missing bar drops an asset | CONFIRMED in code; no real case found | P1/P2 -> P2 | yes | see B4 |
| 6 weights depend on window start | CONFIRMED on synthetic data (12-13% of dates > 2 pp) | P2, report only | exam slots: leave | the 0.0554 -> 0.0522 DBC step can't be replayed, so its cause is inferred |

**B1.** Best finding of the set. No decision covers it: the 12-01 catch-up only handles a whole missed run. Real record so far: no lost leg. On 12-02
three names were frozen but none was a target; KVUE (1.4%) on 11-03 was a genuine takeover. The fix must exclude dead or unpriced names,
or they would use up the three repair tries.

**B2.** (a) "Only 1987 qualifies" is wrong. The check uses the absolute move, and **SPY rose 14.5% on 2008-10-13**, so a 3x fund would have been
frozen that day too. (b) "Roughly 12 sessions" at 1.4-1.8x didn't reproduce: in the crash-then-slide path the frozen book was cut on the fifth
session; in the flat path it stayed near 1.65x to the end of an 8-session test. Measured cost: about 1.9 pp for slot5, 0.9 pp for slot2, once
in decades. Worth fixing by scaling the limit with the fund's multiple; not before Jan 4.

**B3.** True, but the guard was built to stop order-size bugs, and the test that "a spike still aborts" is honest about that. The trade is
capped at the target either way and reversed the next day. Tightening it without the catch-up fix would block real crash cuts.

**B4.** The repo's cross-check found no missing days for any of these ETFs except EFO and TYD. In the paper record all 37 stale-data freezes
are 11 stocks that stopped having bars and, in the reports, never came back (no ETF among them). A log-only gap check is enough.
**Overstated:** "slot6's live momentum sees fake spin-off losses". Since October 2025 Alpaca's `all` covers spin-offs, so this isn't shown for current events.

## C. AI tests (all virtual ledgers; none reaches an account)

| # | Verdict | Severity | Reach | Why |
|---|---|---|---|---|
| 1 Fed opening statement scored | **CONFIRMED**; the row says so itself | P1 -> P2 | feeds FWD-FED-1; prereg §8 allows fetch fixes | one row of six. Fix before 2027-01-27 |
| 2 wrong 8-K document | CONFIRMED; **"recorded as neutral" overstated** | P1 | feeds FWD-AI-1/2; same rule | see C1 |
| 3 model will change | CONFIRMED as a risk; prereg already covers it | P2 | none | see C2 |
| 4 scores a month old | CONFIRMED (median 31-32 days; 6% and 3% within 7 days) | P2 | design choice | next version only |
| 5 `scored_at` typed by hand | CONFIRMED: one row of 694 (NDSN, 12-16) is 52 s after its commit | P2 | validator only | no harm so far |
| 6 h3 vs control start gap | CONFIRMED: -0.50% in total, -0.04% without 12-01 | P2 | readout only | also ONC: 3.3% / 3.9%, not "the 10% cap" as ISSUES.md says |

**C1.** All 19 rows exist. Of these, **14 are all-zero scores**; COP, CCI, CINF, EOG and IRM carry non-zero scores. Some other supplement-only
filings (PRU, AFL recasts) are the right document. Both code causes reproduce. Fix before the January season: an index failure should write no
packet, and the exhibit should be chosen by its real type.

**C2.** Anthropic's status page lists Opus 5.5 as *Active*, retiring no sooner than 2027-09-22, not "legacy". The prereg says model changes are
recorded per row and results are shown by model id. What is missing is an overlap batch, which is cheap and touches no frozen rule.

## D. Lookahead F2-F3 and the replication

- **F2 CONFIRMED (P2, documents).** Commit times: run published 15:39, split defined 15:45, trend sleeve registered 18:05 (Pacific). The registry shows B1,
  a 200-day filter and Faber's rule on 1993-2015 logged 00:42-00:47 UTC, 18 minutes before that registration. No verdict changes. Erratum in the patch.
  The unguarded `python -m alpha_bot.backtest` default (2016 to today) is also confirmed.
- **F3 CONFIRMED (P2).** B1 0-8 bp a year apart on three seeds, core 19 bp on one. Known difference, no fix.
- **Replication CONFIRMED.** I re-ran both scripts: every number matches the report. The B1 headline row is understated (0.795 vs 0.819) and close-price
  noise of 3-5 bp moves its Sharpe by about 0.01 (one standard deviation). SPY's 2018 return is -4.6%, not -5.0%. P2, no grade changes.
  Its own limit stands: Yahoo-derived data on both sides, and R4-1 / R7-1 are not replicated.

## E. The six literature corrections

| # | Verdict | Note |
|---|---|---|
| 1 Overnight drift | **CONFIRMED, but more one-sided than it should be** | see below |
| 2 "All in the short leg", grade A | CONFIRMED | MPP is equal-weighted and characteristic-matched; Blitz et al. 1.10 vs 0.69, large caps 0.72 vs 0.36. Blitz is hedged too, so neither measures long-only vs SPY |
| 3 Themes "replicate globally" | CONFIRMED | the 10-of-13 result is US; no by-theme world figure in the text read |
| 4 End-of-day reversal signal | CONFIRMED | prior close to 15:00, 3.55 bp (t 11.05), 1993-2024 |
| 5 Insider 40 bp | CONFIRMED | 1999 draft; published > 6%/yr, and it is the insiders' own return. I couldn't check the Ozlen-Batumoglu claim |
| 6a Avramov one-sided | CONFIRMED | |
| 6b Cederburg 0.42 vs 0.46 | **OVERSTATED** | the repo already labels it "market combination"; the direct figure (0.51 vs 0.42, p 0.30) is a useful addition, not a correction |

**Overnight.** The authors' post covers only 2-3 a.m. ET ("appears to have faded") and gives no close-to-open return since 2021. But round 1 calls the two "a
different thing", and that goes too far: in the authors' own 1998-2020 futures data the 2-3 a.m. hour (3.7%/yr) equals the **whole** overnight return
(16:15-9:30: 3.6%/yr). A smaller full gap since 2021 is plausible, just not reported. The patch says both.
McLean-Pontiff follow-up (210 signals to 2024): -27% and -47%, confirmed; "plan on half" stands.

## F. Doc errors from `alloc.md`, checked one by one

| Claim | Verdict |
|---|---|
| D1's "same report window" (F4) | **CONFIRMED.** SPY -7.71% is from 10-30; from 11-27 it is -4.24% vs slot2 -2.43% |
| Core 0.22x needs context (F6) | **CONFIRMED** (US 0.34, 0.43 outside 2000-02/2008). But "never more than about half" vs 0.55 is **not** a contradiction; left alone |
| Risk-parity caution missing (F5) | **CONFIRMED**; added to conclusion 7 |
| Gold section stale | **CONFIRMED**: GLD 495.90 -> 322.87 (-34.9%), before the section was written |
| B1 "DD A" header (F8) | CONFIRMED; header corrected. The prereg line stays as committed |
| TAF 2027 | CONFIRMED in two topic files. `paper_adjust.py` is already right. Still old, outside this patch: the scaling playbook page (line 56) |
| IRA ladder (F9) | CONFIRMED, **date wrong**. The verdict is 2027-05-06, after the April deadline for 2026 money. So $25,000 by deposits alone is **January 2030**, not 2029, unless a 2026 deposit is made in time |

## G. The patch

`docs_corrections.patch`: RESEARCH.md (32,422 -> 32,417 characters; the 11-30 and second 12-13 "What's new" lines dropped to make room, both still in
their topic files), `decisions.md`, 11 topic files. Old wording is struck through with a dated note in topic files; RESEARCH.md uses its short ✎ form.
No prereg touched, no verdict or slot changed; applies cleanly to 4f377f84. `test_check_docs.py` + `test_architecture_doc.py`: 49 pass. A push also needs an ISSUES.md line.

## Not checked
Why SpaceX was dropped; Alpaca's actual HON / DD / CTVA factors; Blackstone's unit count; which exhibit each bank row used. Outside pages were read
through a page extractor, not line by line.

## Sources
[SpaceX 10-Q](https://www.sec.gov/Archives/edgar/data/1181412/000162828026066880/R1.htm) · [SPCX Oct 29](https://www.heygotrade.com/en/news/spacex-spcx-stock-news-october-30-2026/) · [SPCX Oct 30](https://www.heygotrade.com/en/news/spacex-spcx-stock-news-november-2-2026/) (headlines) ·
[HON split](https://honeywell.gcs-web.com/reverse-stock-split) · [DD split](https://www.dupont.com/news/dupont-announces-reverse-stock-split-and-reaffirms-2026-financial-guidance.html) · [CTVA](https://247wallst.com/investing/2026/10/02/corteva-just-split-in-two-heres-what-shareholders-own-now/) ·
[MNST](https://www.sec.gov/Archives/edgar/data/0000865752/000110465926081842/tm2619964d1_ex99-1.htm) · [VMRK 10-Q](https://www.sec.gov/Archives/edgar/data/0000906107/000119312526453735/vmrk-20260930.htm) · [Visa Q3](https://www.sec.gov/Archives/edgar/data/0001403161/000140316126000103/q32026earningsrelease.htm) · [BX 10-Q](https://www.sec.gov/Archives/edgar/data/1393818/000119312526451802/d179995d10q.htm) ·
[Alpaca bars](https://docs.alpaca.markets/us/reference/stockbars.md) · [Alpaca spin-off change](https://docs.alpaca.markets/us/changelog/optionally-adjust-bars-after-spin-offs) · [VRNS proxy](https://www.sec.gov/Archives/edgar/data/0001361113/000121390026120640/ea0310652-03.htm) · [VRNS close](https://www.ad-hoc-news.de/boerse/news/corporate-news/varonis-systems-stock-proofpoint-merger-set-for-dec-28-close/70699278) · [BRZE](https://salesforce.com/news/press-releases/2026/10/20/salesforce-signs-definitive-agreement-to-acquire-braze) ·
[NY Fed post](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/) · [SR917](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf) · [MPP](https://conference.nber.org/conf_papers/f184100/f184100.pdf) · [Blitz et al.](https://repub.eur.nl/pub/130144/Repub_130144_O-A.pdf) · [JKP](https://nber.org/system/files/working_papers/w28432/w28432.pdf) · [EOD reversal](https://academicweb.nd.edu/~zda/EOD.pdf) ·
[Jeng 2003](https://econpapers.repec.org/RePEc:tpr:restat:v:85:y:2003:i:2:p:453-471) · [1999 draft](https://www.nber.org/papers/w6913) · [Avramov](https://cris.huji.ac.il/en/publications/machine-learning-vs-economic-restrictions-evidence-from-stock-ret/) · [Cederburg](https://www.lehigh.edu/~xuy219/research/COWY.pdf) · [decay update](https://arxiv.org/pdf/2605.23905) ·
[Anthropic model status](https://platform.claude.com/docs/en/about-claude/model-deprecations) · [TAF](https://www.finra.org/sites/default/files/2026-09/SR-FINRA-2026-020.pdf) · [IRA limit](https://irs.gov/newsroom/401k-limit-increases-to-25500-for-2027-ira-limit-remains-7500) · [GLD closes](https://finance.yahoo.com/quote/GLD/history/)
