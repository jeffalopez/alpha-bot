# SEC comment letters (CORRESP / UPLOAD): literature, release timing, and our test

> **Last reviewed:** 2026-11-02 · **Re-verify by:** 2027-11-01 (SEC release rule: 2027-05-01)
> **Grade summary:** release rule and EDGAR dissemination dating [A, fact]; post-release drift on large caps [C, one
> study, abstract only]; release-day reaction ≈ 0 [B]; our top-500 test CL-1 ❌ FAIL [C]
> **Related slots:** slot3 A1 `quality_core` (avoid filter tested), none deployed
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).

## Literature and facts (2026-11-02)

**Researched:** 2026-11-02 by a research agent · fresh search (nothing on comment letters, CORRESP or UPLOAD in
RESEARCH.md, `research/` or the code). The papers' full texts were mostly not readable in this session (404s,
or PDFs without a text layer), so per the grading rule **abstract-only claims are C**. The SEC rule and the EDGAR
dating facts were checked on sec.gov and on EDGAR files the same day.

**What a comment letter is.** The SEC's Division of Corporation Finance reviews filings (every listed issuer at least
once every 3 years, SOX §408). The staff's letters are EDGAR form **UPLOAD** (a PDF); the company's replies are
**CORRESP**. The whole conversation is made public together after the review closes.

| Claim | Grade | Source (read) |
|---|---|---|
| The staff makes comment letters and company responses public on EDGAR "no sooner than 20 business days after it has completed its review" of a periodic or current report (or after a registration statement goes effective). | **A** (fact) | SEC, [Filing review process](https://www.sec.gov/divisions/corpfin/cffilingreview), read 2026-11-02 |
| Before 2012 the lag was ≥ 45 days after review completion. | C | Only secondary summaries of Dechow et al. (2016) |
| **Dating (look-ahead trap).** EDGAR's quarterly `full-index` and the issuer submissions JSON date an UPLOAD/CORRESP by its **letter / submission date**, months before anyone could read it. The **daily index** (`daily-index/<yyyy>/QTR<q>/master.<yyyymmdd>.idx`, titled "Daily Index of EDGAR Dissemination Feed") lists it on its **public release day**, still with the old "Date Filed". The SGML header agrees (`<SEC-DOCUMENT>… : <release date>` plus a `<PRIVATE-TO-PUBLIC>` tag). Example: Apple's 2015 conversation (UPLOADs dated 2015-03-04, 05-19, 09-09; CORRESPs 04-01, 08-31) is in the 2015-10-05 daily index only, 18 business days after the last letter. | **A** (fact) | EDGAR files fetched 2026-11-02 with the repo's SEC client: `daily-index/2015/QTR4/master.20151005.idx`, `data/320193/0000000000-15-013496.txt`, `full-index/2015/QTR2..4/master.gz` |
| Dechow, Lawrence & Ryans (2016), *The Accounting Review* 91(2): 401–439: 10-K comment letters 2006–2012 (6,728 letters; mean issuer market cap ≈ $4.6B). Insider sales are ≈ 70% above normal in the 5 days before the public release of revenue-recognition letters (≈ 20% of letters), ≈ 3× for heavily shorted firms. **A small negative return at release and a negative drift of 1–5% over the next 50 days**; larger pre-release insider sales go with a stronger drift. Letters are rarely downloaded from EDGAR after release (inattention). | **C** for the drift (one study, in-sample, gross; abstract and summaries only: we could not read whether the drift is unconditional or only in the insider-sale / revenue-recognition subsets). B for the insider-sale pattern (consistent across abstract and two summaries) | [LBS record](https://lbsresearch.london.edu/id/eprint/558) (abstract), [Cooley PubCo summary 2014-09-12](https://cooleypubco.com/2014/09/12/academic-study-shows-increases-in-insider-sales-prior-to-public-release-of-certain-sec-comment-letters/) ("little evidence of a stock price response on the disclosure date"), DOI 10.2308/accr-51232 |
| Average release reaction is economically zero: "average two-day abnormal market reaction 0.0005"; only 0.5% of reviewed firms materially restate during the correspondence. | B (a later paper's reading of Dechow et al. 2016 and Ryans) | Yang (2019), *Real-time comment letters: evidence from China*, PolyU working paper, [MIT-hosted PDF](https://mitsloan.mit.edu/sites/default/files/inline-files/Real-time%20comment%20letters.pdf), p. 1 |
| Ryans (2021), *Review of Accounting Studies* 26: 37–80: letters that predict restatements/write-downs can be picked by text (Naive Bayes) and by EDGAR downloads; disclosure-event CAR[−1,10] (bottom quartile) is useful "in certain settings" only. Uses CAR[−1,10] because of a possibly delayed reaction. | B (full working-paper text read; it is about classification, not a trading return) | [LBS working paper 2019-11-02](https://lbsresearch.london.edu/id/eprint/1268/1/comment_letter_text_20191102.pdf), DOI 10.1007/s11142-020-09565-6 |
| Johnston & Petacchi (2017), *Contemporary Accounting Research* 34(2): 1128–1155: about half of comments are on accounting/disclosure; > 17% lead to an immediate amended filing; **little support that investors read a letter as a sign of poor reporting quality**. | C (abstract) | [RePEc record](https://ideas.repec.org/a/wly/coacre/v34y2017i2p1128-1155.html) |
| Cassell, Dreher & Myers (2013), *The Accounting Review* 88(6): 1875–1908: letters (and more comments) go to less profitable, more complex firms with small auditors and weak governance; a restatement after a letter is more likely for **smaller** firms. | C (abstract) | [SUFE abstract listing](https://academicnewsletter.sufe.edu.cn/info/415783) |
| Gietzmann & Isidro (2013), *J. Business Finance & Accounting* 40: 796–841: institutions (low-turnover ones most) cut holdings after a letter, 2006–08. Holdings, not returns. | C (abstract) | [ISCTE record](https://ciencia.iscte-iul.pt/publications/institutional-investors-reaction-to-sec-concerns-about-ifrs-and-us-gaap-reporting/13001) |
| Cunningham, Johnson, Johnson & Lisic (2020), *CAR* 37(2): after a letter, accrual earnings management falls and real earnings management rises (total unchanged). No returns. | C (abstract) | [RePEc record](https://ideas.repec.org/a/wly/coacre/v37y2020i2p917-944.html) |

**What it means for the bot (prior, before our test).** A tradable effect is *plausible but small* for our
universe: the only return evidence (one study, C) is a 1–5% drift over 50 days in a mid-cap sample (mean $4.6B),
the release-day reaction is ≈ 0, the literature says the serious letters go to smaller, weaker firms, and the
paper was public from 2014, before our DEV window (McLean-Pontiff decay). Our own red-flag tests on the top 500 found
only a 1–5 day reaction (E-VETO, E-FRI8K → [results-exploration-edgar](results-exploration-edgar.md)). The cheapest
test is still worth running because the data are free and point-in-time (the daily index) and the machinery exists:
an avoid filter on EW top-500 and A1, plus an event study of net CAR after the release → prereg
[`research/prereg/explore_comment_letters.md`](../prereg/explore_comment_letters.md).

## Our test (DEV 2016–2022)

**CL-1, run once 2026-11-03 (exploration, DEV, venue `mac_sandbox`) ❌ FAIL** → full tables in
[`research/results/explore_comment_letters.md`](../results/explore_comment_letters.md). 2,743 top-500 conversations
2016–2022, dated by the dissemination day (header stamp = daily index on 100%; public day ≈ 29 days after the last
letter). Pre-registered periodic-review set (640 events, **2016–2020 only**: EDGAR dropped the UPLOAD header's
reference-accession field from late 2020): net CAR from the next open −0.16% on day 1 (t −2.7), **−0.34% over 50
sessions (t −0.8)**; revenue-recognition subset +0.3% (n 138). Exit/avoid overlay (50 sessions) lowered both EW top-500
(Sharpe 0.517 vs 0.525) and A1 (0.541 vs 0.547); family SPA vs SPY p 0.61; DSR 0.05. Descriptive only: all conversations
with a staff letter drift −0.9% over 50 sessions (t −2.3, 7/7 years negative), driven by merger/registration/proxy
reviews (deal news) and unclassified 2021–22 letters — a lead for a forward test, not evidence (DEV now seen).
**Grade C: no tradable large-cap effect.** Like E-VETO / E-FRI8K, the market reacts within a day.
