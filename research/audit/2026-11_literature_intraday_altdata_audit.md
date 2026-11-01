# Literature audit 2026-11: intraday, alt-data, macro, leveraged ETFs, Lazy Prices, Nov scout, PDT

**Date:** 2026-11-01 · **Auditor:** Claude (independent research audit, docs only; no config or code changed)
**Scope (RESEARCH.md sections):** Intraday round 2 · Unconventional and alternative-data edges ·
Freakonomics incentive/linkage edges · Freakonomics geographic lead-lag · Macro, cross-asset, and options ·
Leveraged ETFs for the core's legs · Lazy Prices signal data · Monthly research scout 2026-11 · PDT rule status.
**Method:** for each section, list the load-bearing factual claims and check each against the primary source
(paper PDF/HTML or journal/RePEc/NBER abstract page, NY Fed post, FINRA notice, SEC release, issuer fund page,
exchange and Alpaca docs). Secondary sources (blogs, vendor summaries) were replaced where a primary was found.
**Limits:** some PDF bodies could not be parsed (no PDF text tool in this environment), so a few in-body
numbers are graded from abstracts or issuer summaries and marked as such. Direxion pages refuse scripted
fetches (TMF from page text, TYD unverified).

**Grades:** A = peer-reviewed and replicated or out-of-sample, or a primary regulatory/issuer document ·
B = peer-reviewed or strong working paper, single study, or decayed · C = abstract-only, industry/vendor,
self-published, or unverifiable.

## Plain-English summary (5 lines)

1. The main idea behind both day-trade labs (stocks rise overnight, especially after a late-day sell-off) has, by its own authors' 2026 update, mostly stopped working since 2021.
2. We had also mis-cited one key paper (Lou-Polk-Skouras): it does *not* say the market earns nothing during the day.
3. So the labs are still worth running, but as *measuring tools* (how good are auction fills, is the effect really gone), not as money-makers; every lab sleeve grades C as an edge.
4. One better-supported idea fits the labs' auction style (long Treasuries in the last days of each month); it's drafted, not run, and needs a small engine change.
5. Fund fees, the PDT rule change, and most alt-data facts checked out, with about 44 small corrections now fixed in place.

## Counts

| Section | Claims checked | Errors / corrections | Grade mix after audit |
|---|---|---|---|
| Intraday round 2 | 24 | 13 (incl. 1 material omission: post-2020 decay) | A 9 · B 6 · C 6 (+3 docs facts) |
| Leveraged ETFs | 14 | 5 | A 10 · B 2 · C 1 (+ arithmetic OK) |
| PDT | 7 | 2 (imprecise date; Alpaca status unknown → now known) | A 7 |
| Monthly scout 2026-11 | 18 | 10 | A 6 · B 6 · C 6 |
| Alt-data + macro/options | 26 | 11 (incl. 2 duplicated garbled lines) | A 8 · B 10 · C 8 |
| Freakonomics (both) + geo | 12 | 3 (geo item marked "not tested" though FR-X4 ran) | A 3 · B 8 · C 1 |
| Lazy Prices | 4 | 1 (sections the paper highlights) | B |
| **Total** | **≈ 105** | **≈ 45** | |

## Top corrections (most consequential first)

1. **The overnight drift has decayed (material, intraday item 2).** Boyarchenko-Larsen-Whelan, "The Disappearing Overnight Drift" (NY Fed Liberty Street, 2026-07-01): over 2021–2025 the 2–3 a.m. ET E-mini return that carried > 60% of the 1998–2020 return averaged ≈ 0 (ES, NQ, YM). Closing-imbalance dispersion fell from 6.5% to 2.9% and the imbalance → overnight link is "much narrower". The NightShares overnight ETFs (NSPY/NIWM) closed after 14 months. Our R2I-2 note and the slot4/slot7 rationale omitted this. Read in full. [A as a primary statement by the authors]
2. **BLW's details were wrong.** Sample 1998–2020 (not 2019); the imbalance is *signed futures volume* 15:15–16:15, not a price return (our 15:00 → 15:50 SPY/QQQ return is a proxy); ≈ +17%/yr after sell-offs, not "+20%"; after buying imbalances the reversal is "much more modest", not negative; the effect scales with VIX (≈ 0 at VIX 12).
3. **Lou-Polk-Skouras mis-cited.** The section said "intraday returns are ≈ 0, the premium is earned overnight". The paper is cross-sectional (momentum overnight, other anomalies intraday). At the market level, using an opening VWAP, ≈ 40% of the premium is intraday (0.38 vs 0.55 %/month), and the authors call the "all overnight" result partly an ETF-open artefact. [A]
4. **Auction fills are not costless.** Lachance (JFM 2021): ETF close→open returns are inflated by more than 6%/yr on average by order imbalances and wide overnight spreads. Bogousslavsky-Muravyev (✎ correct citation: "Who trades at the close?", JFM 66, 2023): closing prices deviate from the midquote and revert half soon after the close and fully overnight (single stocks, 2010–2018). So daily-bar overnight returns overstate what CLS→OPG captures, and the R2I 1 bp/side base is optimistic. [A]
5. **No support for TLT/IWM overnight or the −1.5% rule.** No primary paper documents a Treasury overnight drift (Hendershott-Livdan-Rösch, JFE 2020, only shows beta is priced at night). IWM isn't confirmed among Cliff-Cooper-Gulen's 14 ETFs. No study tests "buy the close after a −1.5% SPY day, sell the open".
6. **Nov scout errors.** Bowles-Reed-Ringgenberg predict anomaly signals *before firms release statements*, not "before publication"; arXiv 2603.01298 is not BlackRock (Stanford-affiliated authors) and is simulation-only; **DatedGPT checkpoints are released** (hf.co/datedGPT), making point-in-time LLM tests feasible; Alpaca removed the PDT/DTBP fields on **2026-07-06**, not merely deprecated them (US changelog, not the EU one cited); two changelog claims (v1 trade-events removal, on-chain activity type) weren't found and were dropped; Da-Hua-Hung-Peng's other half (institutional attention predicts *higher* returns) was missing. Anchors added: McLean-Pontiff 2016, Jensen-Kelly-Pedersen 2023, Chen-Velikov 2023, Cederburg et al. 2020.
7. **Alt-data numbers.** Short-seller targets: ≈ −4% to −7% at announcement, −12% to −22% over 3–6 months (not "−11% in 3 days"); SPAC "99.6% median redemption" unverified (typical 75–95%); Best Ideas is ≈ 1–2.5% per *quarter* in the paper (the "2.8–4.5%/yr" was a vendor blog); index effect is "gone" (Greenwood-Sammon JF 2025), not "reversed"; tech-links 117 bp is equal-weighted (VW 69 bp); the two sections' Cboe PUT Sharpe figures disagreed (labelled: Cboe 0.67 vs 0.47 for 1986–2015; the 2007+ numbers are our own calculation); "paper gets Level 3" not in the docs.
8. **Leveraged ETFs.** UPRO 0.88% (not 0.89/0.91); TMF 1.01% gross / 0.90% net (the range mixed them); UGL 0.95% (the 1.19% third-party figure is wrong); UCD was liquidated 2016-08-25 (not "Yahoo: no data"); EZJ 2.46% gross / 1.18% net was missing. `data/levered.FUNDS` uses the *higher* figures, so R7-1's simulation is conservative (≤ 0.24 pp/yr per fund); no rerun needed. Decay arithmetic re-checked (−5.45%).
9. **PDT.** All core facts confirmed on FINRA Notice 26-10 and SEC Release 34-105226; the transition end is exactly **2027-10-20**; Alpaca switched live accounts on 2026-06-04. Weak broker-blog sources replaced.
10. **Freakonomics / geo / Lazy Prices.** Geographic lead-lag was still listed as "Not tested" although FR-X4 ran and failed; DellaVigna-Pollet covers Friday *earnings* announcements, not all 8-Ks; Cheng et al. is Management Science and its blockchain pop reverses within 30 days (fits our X2 "wrong sign"); Lazy Prices' abstract highlights executive-language, litigation and Risk Factors changes (MD&A not named) and reports up to 188 bp/month alpha on 1995–2014 10-K/10-Q, with no post-publication OOS test found.

## Claims checked by section (abridged; full corrections are inline in RESEARCH.md, marked ✎)

### Intraday round 2
| Claim | Verdict | Primary source | Grade |
|---|---|---|---|
| BLW: overnight > half of ES return | OK (1998–2020) | NY Fed SR 917 | A in sample |
| BLW: +20%/yr after bottom-tercile imbalance; negative after top | ERROR → ≈ +17%/yr; "much more modest" reversal | SR 917 | A |
| BLW signal = closing order imbalance | Clarified: signed volume 15:15–16:15 | SR 917 | A |
| BLW effect persists | ERROR by omission → ≈ 0 in 2021–25 | Liberty Street 2026-07-01 | A |
| Lou-Polk-Skouras: market intraday ≈ 0 | ERROR → ≈ 40% intraday with VWAP open | TugOfWar.pdf | A |
| Cliff-Cooper-Gulen 14 ETFs overnight > day | OK (via summaries) | — | B |
| Knuteson | self-published | arXiv | C |
| Kelly-Clark 2011 | journal is J. Asset Mgmt 12(2) | RePEc | C |
| Bondarenko-Muravyev JFQA 2023 (European-open window) | added | RePEc | A |
| Hendershott-Livdan-Rösch JFE 2020 | added | — | A |
| Lachance JFM 2021 ETF overnight inflation > 6%/yr | added | RePEc | A |
| Bogousslavsky-Muravyev citation and reversal | citation fixed, finding OK | JFM 66 (2023) | A |
| Gao-Han-Li-Zhou JFE 2018 | OK, SPY 1993–2013 | JFE | A in sample |
| Baltussen-Da-Lammers-Martens JFE 2021 | OK, no post-2013 peer-reviewed test | JFE | A / C to trade |
| Baltussen-Da-Soebhag 3.78 / 3.41 bp | 3.41 is a 6-factor alpha; paraphrase fixed | EOD.pdf | A |
| Harvey-Mazzoleni-Melone −17 bp next day, $20T | $20T, −17 bp OK; "next day" unconfirmed, resolves ≈ 2 weeks | EDHEC slides 2026 | B |
| Kurov-Wolfe-Gilbert pre-FOMC gone | not re-fetched | — | B |
| Hartley-Schwarz month-end Treasuries | added | Wharton WP 17-19 | B |
| Alpaca OPG 09:28 / CLS 15:50 cutoffs, whole shares | OK | Alpaca orders doc | A |
| Arca MOC to 15:59; Nasdaq MOC 15:55 | OK (Nasdaq from filings/FAQ) | NYSE, Nasdaq | A / B |
| Paper fills OPG/CLS like market orders | forum only; docs silent | Alpaca forum/docs | B |
| SEC fee 0.28 bp | ERROR → 0.21 bp (FY2026 $20.60/M) | SEC advisory 2026-2 | A |
| SIP open/close = auction prints (our check) | internal check, consistent | — | B |
| ORB replication / gap fills | blog-level | — | C |

### Leveraged ETFs, PDT, scout, alt-data, macro, Freakonomics, geo, Lazy Prices
See the inline ✎ notes and [A/B/C] tags in each RESEARCH.md section; the material corrections are listed above.
Primary URLs added: ProShares fund pages (UPRO, SSO, EFO, UGL, UST, UBT, EZJ), Direxion TMF, SEC 424B3 (UCD),
FINRA Notices 26-10/26-11, Alpaca PDT blog and US changelog, BYU (Bowles et al.), RePEc (Tobek-Hronec, Lee et
al., Greenwood-Sammon, Cheng et al.), AEA (Brogaard et al.), DOIs (McLean-Pontiff, Jensen-Kelly-Pedersen,
Chen-Velikov, Cederburg et al., Parsons et al.), NBER (Cohen-Malloy-Pomorski, DellaVigna-Pollet, Lazy Prices),
SEC 13D release, CEPR (Paugam et al.).

## Are the lab sleeves consistent with the best evidence?

| Slot / sleeve | Rule | Evidence today | Grade as an edge | Grade as a lab measurement |
|---|---|---|---|---|
| slot4 `l1_qqq`, `l1_spy` | overnight after late sell-off (15:00 → D return in bottom third) | BLW in sample; decayed 2021+; our signal is a price proxy for a volume signal; DEV edge leaned on 2020 | **C** | B (a live decay monitor; two listings) |
| slot4 `l2_qqq` | every night | failed R2I-1 at the cost floor; LPS mis-cited; Lachance inflation | **C** | **A** (fill-cost meter every night) |
| slot7 `r_spy` | after a ≥ 1.5% down day | no primary test; cousin of the decayed BLW effect | **C** | C (fires rarely, few samples) |
| slot7 `o_iwm` | every night IWM | no small-cap ETF overnight evidence | **C** | B (Arca fill sample) |
| slot7 `o_tlt` | every night TLT | no literature (placebo by design) | **C** | B (placebo + Nasdaq fill sample) |

**Bottom line:** none of the sleeves is a credible profit source today. The labs remain sound as stated: they measure real auction-fill quality against the official prints (`fill_realism.csv`) and whether the overnight drift is still alive. Nothing in the lab should be read as an edge, and the R2I-2 "near miss" note ("worth revisiting with measured auction costs") now has a much weaker prior.

**Proposals (drafts only):**
- **`draft_20261101_tlt_month_end.md`** [B]: TLT bought in the closing auction three sessions before the last trading day of the month (T−3), sold in the closing auction on the last (T) (Hartley-Schwarz index-extension flow). It's the only auction-compatible idea with a documented institutional mechanism and a per-trade edge (≈ 20–40 bp) well above auction costs. It would replace `o_tlt` on slot7, but it needs a multi-night sleeve type with a CLS exit (an engine change) and one DEV exploration trial first.
- **No second sleeve.** The obvious candidates are covered or weak: equity turn-of-month and month-end rebalancing are R2I-3/R2I-4 (already run); a VIX-filtered sell-off sleeve (BLW find ≈ 0 at low VIX) is another branch of the decayed idea [C]; a BLW-faithful signal needs futures signed-volume data we don't have. Proposing a weaker second sleeve just to fill a slot would be noise-chasing.

## Implications for slots 4, 5 and 7

- **slot4:** keep running as a measurement lab (no config change). Treat `l1_*` as a decay monitor for BLW, not as an edge. The digest should state the C grade so nobody reads paper P&L as evidence.
- **slot7:** `r_spy` and `o_iwm` are low-information; `o_tlt` has no literature. When the engine supports multi-night CLS exits, the TLT month-end draft is the evidence-backed replacement for `o_tlt`, after one DEV exploration trial.
- **slot5 (R7-1, leveraged ETFs):** fee errors are on the safe side (simulation fees are higher than the issuers' current net). EFO (≈ $25M) and EZJ (≈ $11M) are thin; TYD's fee is unverified. UCD was liquidated in 2016, so no DBC leg is possible. No rerun needed.

## Research cadence for the day-trade labs (recommendation)

**The arithmetic.** An SPY/QQQ night has a standard deviation of ≈ 60–80 bp against a hoped-for edge of ≈ 3–7 bp. To show a 5 bp mean at t = 2 with σ ≈ 70 bp takes n ≈ (2 × 70 / 5)² ≈ 780 nights, about 3 years of an every-night sleeve and ≈ 9 years of a sleeve that trades a third of nights. **A week of lab P&L (2–5 trades per sleeve) is pure noise.** A rule changed because of it is fitting noise, and each change is an uncounted trial.

What *is* learnable fast is **execution**. Fill-vs-official-auction deviations have σ of a few bp, so a 1 bp bias shows up in ≈ 40–60 fills (2–3 months of an every-night sleeve).

| Cadence | Review | Allowed actions |
|---|---|---|
| **Daily (automated)** | orders placed/filled, missed CLS/OPG cutoffs, late exits, reconciliation, data integrity | fix bugs only |
| **Weekly** | execution quality only: fill vs official open/close per sleeve and listing, partial fills, cron lateness vs the 15:48/09:27 cutoffs | fix execution bugs; **no rule, threshold, symbol or sizing changes; do not look at per-sleeve P&L as evidence** |
| **Monthly** | literature/regulation scout (as the monthly scout), cumulative fill-cost estimate with confidence interval, a pre-stated decay chart (cumulative overnight return vs BLW's in-sample mean) | write or update DRAFT preregs; no live sleeve change |
| **Quarterly** (≥ 63 sessions) | per-sleeve results against pre-stated questions (is measured auction cost ≤ 1 bp/side? is the overnight mean distinguishable from 0?) | at most **one sleeve change per lab per quarter**, only through a committed pre-registration with its hypothesis, and logged in a lab-change counter |
| **Yearly** | re-grade the literature behind every sleeve (as this audit) | retire sleeves whose grade is C as a measurement as well as an edge |

Why: weekly reviews are for catching *breakage* (fast, high signal). Monthly reviews are for *ideas* (new papers, decay news like BLW 2026). Quarterly is the earliest point where even execution statistics are meaningful enough to justify a change. P&L-driven rule changes at any cadence shorter than years would only fit noise.

## Follow-ups filed (ISSUES.md → Backlog, "Needs review: research audit 2026-11")
1. Lab digests: label every lab sleeve "grade C as an edge; measurement only" and add the pre-stated decay chart.
2. Engine: a multi-night sleeve type with a CLS exit, then run the TLT month-end draft as one DEV exploration trial before any slot7 change.
3. Adopt the cadence table above for the lab monitor and the maintenance agent (no weekly rule changes).
4. Lower the prior on the R2I-2 "near miss" revisit; R2I-2 QQQ shouldn't be re-proposed on measured costs alone.
5. DatedGPT checkpoints are public: an E2-style point-in-time LLM test is now feasible at $0 (exploration only).
