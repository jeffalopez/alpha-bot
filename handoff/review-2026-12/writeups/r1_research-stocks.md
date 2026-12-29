# Stock-picking evidence: does anything long-only still pay after costs? (round 1, reviewer `research-stocks`, Dec 29 2026)

**Short answer.** The project's stance is right: assume about zero extra return from long-only stock picking in large US
names. Fresh papers agree. But some of the reasons it gives are wrong. I checked 15 key claims at the source: 9 hold,
6 are wrong or say more than the paper does. One of the six is the stated reason for a decision (the overnight one).
None changes an order. I propose 4 tests, not 6: nothing else was both new here and testable with free data.

How to read this: "read" = the paper's own text or tables, fetched and questioned through a page reader, not page by page
by eye. "Abstract" = abstract or journal page only. pp/yr = percentage points a year. bp = 0.01%. t = estimate divided by
its error; 2 is the usual bar. SEC, SSRN and some publishers block readers here, so gaps are marked.
No backtest was run. I used no 2023+ data to design anything; two outside results that cover 2023+ are marked **[holdout seen]**.

## A. The 15 claims checked

### Wrong or overstated (6)

**1. "Overnight drift ... about vanished since 2021 (its authors)"** (P1 for the claim; no order affected; confidence high)
- Where: `RESEARCH.md` conclusion 13 and the slot4 row; `intraday-literature.md:4,15`; `news-shocks.md:119`; and the
  2026-11-18 decision in `results-intraday.md:211` not to re-propose the QQQ overnight rule "since cheaper fills can't rescue it".
- What the authors say: the **2-3 a.m. New York hour** in index futures went from about 3.7%/yr (1998-2020) to about zero
  (2021-25). They write that it "appears to have faded". The post gives **no close-to-open return for 2021-25** at all.
- The labs and R2I-1 / R2I-2 trade the **whole** close-to-open gap, a different thing.
- The project's own table disagrees with the claim (`results-intraday.md`, per-year returns, after 1 bp a side):

  | Rule | 2019 | 2020 | 2021 | 2022 |
  |---|---|---|---|---|
  | R2I-1 SPY, every night | +9.0 | +5.2 | **+11.8** | -17.5 |
  | R2I-2 QQQ, after a late sell-off | -4.7 | +25.0 | **+12.2** | **+4.7** |

- An outside tally (blog, grade C, **[holdout seen]**) has SPY nights at +7.6%/yr for 2020-26, against +5.8% for days.
  The NightShares fund lost 7.6% annualised at night from Jun 2022 to Aug 2023. So: noisy, not shown to be gone.
- The verdict "nothing graduates" still stands: 3.5 bp a night cannot pay 2-5 bp of cost. Only the reason is wrong.
- Fix: say "the 2-3 a.m. part has faded; whether the full close-to-open gap has is unknown, and slots 4 and 7 measure it".
  Restate the 11-18 decision on costs and the near-zero deflated Sharpe, which are enough.

**2. "All in the short leg. Assume about 0 long-only", graded A** (P2; confidence high)
- Where: conclusion 9; `sweep_2026-11.md` ("explains our failures better than bad luck").
- The paper (Muravyev-Pearson-Pollet, conference version read; final version abstract only) does say this. But its
  returns are **equal-weighted and measured against stocks matched on size, value and momentum**, Jul 2006-Dec 2020. It
  cannot say what a long-only book earns against SPY: size, value and momentum gains are removed before the test.
- An opposing paper is missing from the repo: Blitz-Baltussen-van Vliet (FAJ 2020, read). For value, momentum,
  profitability, investment and low risk, 1963-2018, the **long** sides hold the premium: Sharpe 1.10 against 0.69 for the
  short sides, and in large caps 0.72 against 0.36. This is gross and with market risk hedged out.
- Best evidence for "about 0" is the project's own check: long sides after publication, near zero after 2005.
- Fix: keep the planning number, grade it **B**, cite both papers and the own check. Idea 3 below would settle it.

**3. "Most themes replicate globally, except seasonality, leverage and size"** (P2; confidence high)
- Where: `strategy-evidence.md:70`; `sweep_2026-11.md:54`; `gap-analysis-2026-11.md:48` ("fails global replication [A]").
- Jensen-Kelly-Pedersen (working paper read) report those three exceptions for **US** factors. In the text I could read,
  the world figure (84.9%) is for all factors together, with no split by theme.
- It is used as grade-A evidence against calendar ideas. It should not carry that weight. Those ideas failed on their own tests.

**4. End-of-day reversal: wrong signal, old numbers** (P2; confidence high)
- Where: `intraday-literature.md:67`, "stocks that fell **from the open to 15:30**".
- The current paper (read) uses **prior close to 15:00** and skips 15:00-15:30. Sample now 1993-2024: 3.55 bp a day (t 11),
  largest stocks 3.2 bp. It has not decayed. It comes entirely from the **losers bouncing**, so it is a long-side effect.
- Anyone rebuilding it from our note would build the wrong thing. It is still too small to trade alone.

**5. Insider buying "about 40 bp/month" (REStat 2003)** (P2; confidence high)
- Where: `strategy-evidence.md:23`. 40 bp is from the 1999 NBER draft. The published 2003 paper says **more than 6%/yr**
  (above 50 bp/month).
- More important: that paper measures what **insiders themselves** earn from the day after they trade, not what a reader of
  the filing earns. It is not evidence for copying them.
- New: Ozlen-Batumoglu (SSRN 5966834, abstract), Russell 2000: 70-80% of the gain is gone by the next trading day, before
  the filing. A 2025 Finance Research Letters paper (abstract): returns turn negative once trade size is capped. That fits X3's zero result.

**6. Two papers quoted on one side only** (P2; confidence high)
- *Avramov-Cheng-Metzker* is cited to dismiss machine learning. The same abstract says the signals **stay profitable on
  the long side and in recent years**. The repo leaves that out (`strategy-evidence.md`, "Don't bother").
- *Cederburg et al.*: "0.42 vs 0.46" is for a **mix** of the managed and plain market. Slot1's B1 scales directly. For that
  the same paper shows **0.51 vs 0.42**, not significant (p 0.30). "Not reliable" stays right, but quote the matching number.

### Hold up (9)

| Claim | At the source | Note |
|---|---|---|
| McLean-Pontiff: -26% out of sample, -58% after publication | Yes (abstract) | A 2026 update (arXiv 2605.23905, 210 signals to 2024) gets -27% and **-47%**. "Plan on half" stands. |
| Chen-Velikov: 4 bp/month average, 10 best, 20 combined | Yes (journal page) | These are **long-short**, so "realistic ceiling" is generous for long-only. One of the repo's two DOIs is wrong (`strategy-evidence.md:305`; right one ends 0874). |
| Hou-Xue-Zhang: 65% and 82% of 452 fail | Yes (abstract) | |
| Smart-beta funds: +2.77%/yr before launch, -0.44% after | Yes (read) | After-launch figure is t 1.74, so "no edge", not "proven loss". |
| Novy-Marx-Medhat: profitability 30, then 60 bp/month, called unsustainable | Yes (31 and 60, read) | Long-short; no costs or long-only split in the part I read. |
| Cohen-Malloy-Pomorski: 82 bp/month opportunistic, 0 routine | Yes (abstract) | 1986-2007. |
| S&P 500 add effect gone (below 1%) | Yes | The repo mixes draft and journal numbers (7.6 / 7.4; deletions -0.6 / about 0.1). Harmless. |
| Post-earnings drift gone in large caps since 2006 (Martineau) | Yes (abstract) | See B for newer, mixed evidence. |
| Low-turnover reversal in the top 500: -2 bp/month, t -0.19 (Medhat-Schmeling) | Yes (read) | |

## B. Signal by signal: what is left for a small long-only account

"Likely today" is **my judgement** of extra return against SPY after costs, from the evidence cited. It is not a measured number.

| Signal | For | Against | Likely today | Size, trading, Alpaca |
|---|---|---|---|---|
| Quality / profitability, large caps | Strongest record; best years were 2007-23; combining it with value works in the 500 largest (Novy-Marx 2013) | Long side small: about 1%/yr gross, market hedged; authors call the pace unsustainable; A1 failed | 0 to +0.5 pp/yr | Easy, low turnover |
| Small/mid multi-signal | SM-1 beat its own-size index | Loses to SPY; factor ETFs with the bigger tilts did **worse** than the rest, 2010-19 (Broman-Moneta draft) | -1 to +1 | 37 bp a side modelled, about 1.5 pp/yr drag |
| Small-cap value | Long side carries it; +6 pp/yr over the market Oct 2020-Mar 2026 (Swedroe, start date is a low point) **[holdout seen]** | t 1.45 after 1993; can lag for 10+ years | 0 to +1 on the small-value part | One ETF (AVUV, DFSV); no edge from doing it ourselves |
| Insider buying | Real for insiders | Mostly gone before the filing; microcaps drive the rest | about 0 | Free Form 4 data, but too slow |
| Post-earnings drift | 2025 papers find it again with microcaps in; a blog finds +2.0 pp top-minus-bottom over 60 days in large caps, 2023-26, halving since **[holdout seen]** | Without microcaps t falls to 1.43 (Subrahmanyam 2025); our own best group +0.8%, t 1.8 | 0 to +0.5 | High turnover eats it |
| Momentum (stock, industry, factor) | Long history; no clear size limit | Funds earn nothing from it after costs (Patton-Weller 2020); all our versions failed | about 0, big swings | 4-15 turns a year |
| Overnight | See A1 | 2-5 bp cost against 3.5 bp gain | below 0 | Needs live auctions; paper has none |
| End-of-day reversal | Not decayed | 3-4 bp | below 0 alone | Only useful for *timing* orders we place anyway |
| Index changes | Waiting 3-12 months to trade changes adds up to 23 bp/yr (Arnott 2023) | Front-running is dead; dropped stocks only match small value | 0 to +0.2 | Only matters if we hold 500 stocks |
| Short interest / borrow-fee veto | Two papers agree the bad returns sit in costly-to-borrow names | Few such names in the top 500 | about 0 large; 0 to +0.5 small | Archive running since Nov 3. The SEC proposed on Dec 17 that FINRA publish short positions twice a month; not final |
| Option signals | | At least two thirds of the effect is the borrow fee in disguise (JFE 2025) | about 0 beyond the fee veto | No free history |
| Machine learning | Long side survives in two studies | Esakia 2026: +0.27%/month after costs, t 2.2, but against an **equal-weight** index, not SPY, and long-only gains are "modest"; large stocks t 1.2 in a real-time test (JFE 2025) | -0.5 to +1 | About 50% turnover a month even when cost-aware |

**Meaning for the slots.** Slots 3 and 6 are fairly labelled as learning tests. Nothing here supports promoting them.

## C. Four tests worth registering

Power = chance of passing if the edge is real. "80% power" below uses a one-sided 5% test: years = 6.18 / (edge / tracking error)^2.
Tracking errors marked * are my guesses; measure them before registering.

**1. Buy at the close, not the open (execution, not a strategy). Do this first.**
- *Why it should exist:* small investors rush into yesterday's big movers at the open and push the price up; it falls back
  during the day. Berkman et al. (JFQA 2012, read), 3,000 largest stocks, 1996-2008: heavily watched stocks +0.13% overnight,
  then -0.13% by the close; quiet ones +/-0.03%.
- *New here?* Yes. No test of open against close for stock orders in the repo. The delay test (`core-lag1`) was ETFs only.
- *Rule:* top 1,000 names, 2016-22, daily bars. Each day sort by yesterday's squared return into thirds. Measure
  open-to-close return minus the equal-weight average, for the top third. Pass: -5 bp or worse, t at or below -2.5,
  negative in 5 of 7 years. Then: single-stock **buys** wait for the closing auction; sells stay at the open. ETFs excluded.
- *Expected size:* half the old gap, about 5 bp per dollar bought. That is **5-20 bp/yr** for A1 or SM-1. Small, but nearly free.
- *Sample:* with 60 bp daily noise*, 890 days. 2016-22 has about 1,760, enough to see 3.6 bp.
- *How you might fool yourself:* the old numbers use the mid-quote after 9:30, not the auction price. Closing auctions cost
  something too. The signal goes 6.5 hours stale. Paper trading cannot check it, because paper has no auctions.

**2. Small value, keeping only profitable companies.**
- *Why:* cheap stocks are often cheap for good reason. Requiring profits removes the traps. AVUV and DFSV do this; the
  SCV-1 test did not (its own write-up says so).
- *Evidence:* Fama-French 2015 (table read), 1963-2013, small cheap stocks: least profitable quarter 0.93%/month, most
  profitable 1.63%. The more profitable half beats the average of the four groups by about 2.8 pp/yr, gross.
- *Rule:* SCV-1 unchanged (25%, December), but the sleeve holds only the profitable half. Compare with SCV-1 itself, not just
  SPY. Second arm, same family: large cheap **and** profitable stocks.
- *Data:* Ken French's free US 2x4x4 file is confirmed. The clean test is the four overseas regions, 1990-2015. I could
  **not** confirm that file exists there. Check first; without it there is no unseen data and the idea drops.
- *Expected size:* 1.4 pp/yr on the sleeve after halving, so **about +0.35 pp/yr** on the whole book.
- *Sample:* tracking error 5%* means 79 years for one region at 1.4 pp. Four regions over 25 years act like about 54 years*
  (correlation 0.3), so power is about **66%**, or 99% at the full 2.8 pp.
- *How you might fool yourself:* the US table has now been seen. It is still a small-company bet that can lag for a decade.

**3. The average buy side of every published signal.** A test of conclusion 9, not a strategy.
- *Why:* it decides between the two papers in A2, and so whether slots 3 and 6 deserve a place at all.
- *New here?* Partly. Round 1 tested 7 signals and 3 mixes, not all 200 or so. No picking of winners is possible.
- *Rule:* Open Source Asset Pricing files, already cached. Every signal, buy side only, companies above the smallest fifth,
  only months after publication, equal weight across signals, 1995-2022. Subtract each signal's turnover x a fixed cost.
  Compare with the market **and** with a same-size basket. One number, one interval.
- *Decision:* if the top of the 90% interval is below +1.4 pp/yr, stop building stock composites. That is the least SM-1
  needs to clear the project's own cost rule at 4 turns a year (0.35 x 4).
- *Sample:* tracking error 3%*. 28 years can see 1.4 pp/yr; a 1 pp edge would need 56 years.
- *How you might fool yourself:* 2000-02 may supply all of it; equal weighting is a small-company bet, hence the second
  benchmark; seven of these signals' buy sides have been seen already.

**4. The index without the heavy share issuers (low priority).**
- *Why:* companies sell stock when it is dear. An index fund must buy it. Sammon-Shim (read only through two summaries):
  updating share counts yearly instead of quarterly adds about 25 bp/yr, from -2 to +51 by decade.
- *New here?* As a cap-weighted "leave out" rule, yes. Net issuance itself has been tested several times and mostly failed.
- *Rule:* top 500 by size; leave out the fifth with the largest 12-month share growth; also freeze share counts for a year.
  Reuse the lottery-veto code. Count it in that family.
- *Expected size:* **+0.2 to +0.45 pp/yr** after halving.
- *Sample:* the seen 1963-2015 result (-3.6%/yr, t -4.2) implies 0.58 a year of edge per unit of risk; halved, that needs
  **74 years**. On 2016-22 alone power is about 19%. A pass or a fail would mean little.
- *How you might fool yourself:* the long history is already seen, so it cannot count as proof. Share counts are weak for
  companies with several share classes. Run only if real money will hold single stocks.

**Looked at and dropped:** stocks dropped from an index (the sponsor's own study only matches the Russell 2000 Value; follow the fund NIXT for free if curious);
year-end tax-loss losers (one event a year, no good recent study found); small-cap insider buying; a second try at
post-earnings drift; machine-learned long-only books (E1 failed, and the new evidence is against the wrong index).

## D. Checked and sound, no need to repeat
Borrow-fee veto kept forward-only; machine-learning and LLM ideas kept forward-only; smart-beta backtests rejected; style-fund
factor momentum still queued (its source numbers, 1 and 53 bp, are right); the power study (`gate_power_2026-11.md`) uses the same formula as I do.

## E. Not checked
Final Journal of Finance text of Muravyev et al.; Sammon-Shim itself; the Russell figures in the index paper; DeMiguel et al. 2020;
Novy-Marx-Velikov on trading buffers; who among insiders is best informed. Broman-Moneta is a 2022 draft.

## Sources
[Muravyev-Pearson-Pollet](https://conference.nber.org/conf_papers/f184100/f184100.pdf) · [options version, JFE 2025](https://ideas.repec.org/a/eee/jfinec/v172y2025ics0304405x25001618.html) ·
[Blitz et al. 2020](https://repub.eur.nl/pub/130144/Repub_130144_O-A.pdf) · [Chen-Velikov](https://www.cambridge.org/core/journals/journal-of-financial-and-quantitative-analysis/article/zeroing-in-on-the-expected-returns-of-anomalies/945133D5A3ECEEAF466AEE91551FD225) ·
[McLean-Pontiff](https://academicnewsletter.sufe.edu.cn/info/359722) · [decay update 2026](https://arxiv.org/pdf/2605.23905) · [Hou-Xue-Zhang](https://ideas.repec.org/a/oup/rfinst/v33y2020i5p2019-2133..html) ·
[Jensen-Kelly-Pedersen](https://nber.org/system/files/working_papers/w28432/w28432.pdf) · [Smart Beta Mirage](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/35CA1CEA091A485DDA960BB2D9930BC9/S0022109023000674a.pdf/smart_beta_mirage.pdf) ·
[Novy-Marx-Medhat](https://afajof.org/management/viewp.php?n=155428) · [Novy-Marx 2013 draft](https://www.nber.org/system/files/working_papers/w15940/w15940.pdf) · [Fama-French 2015](https://r.jordan.im/download/investing/fama2015.pdf) ·
[NY Fed overnight 2026](https://libertystreeteconomics.newyorkfed.org/2026/07/the-disappearing-overnight-drift/) · [NY Fed SR917](https://www.newyorkfed.org/medialibrary/media/research/staff_reports/sr917.pdf) · [overnight tally (blog)](https://quanterlab.com/research/the-overnight-gain-is-real-no-trade-keeps-it-the-rule-that-chases-it-buys-wrecks) ·
[Baltussen-Da-Soebhag](https://academicweb.nd.edu/~zda/EOD.pdf) · [Berkman et al. 2012](https://kuscholarworks.ku.edu/bitstream/1808/10965/1/Koch_Paying%20Attention.pdf) ·
[Jeng et al. 2003](https://econpapers.repec.org/RePEc:tpr:restat:v:85:y:2003:i:2:p:453-471) · [1999 draft](https://www.nber.org/papers/w6913) · [Cohen et al. 2012](https://www.nber.org/papers/w16454) · [Ozlen-Batumoglu](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=5966834) · [insider filings, FRL 2025](https://ideas.repec.org/a/eee/finlet/v72y2025ics1544612324015435.html) · [microcap insiders](https://arxiv.org/html/2602.06198) ·
[Martineau](https://ideas.repec.org/a/now/jnlcfr/104.00000122.html) · [drift debate](https://anderson-review.ucla.edu/is-post-earnings-announcement-drift-a-thing-again/) · [drift 2023-26 (blog)](https://guptagaurav.info/articles/earnings-drift) · [Medhat-Schmeling](https://openaccess.city.ac.uk/id/eprint/31278/1/MS_short_term_mom_v27.pdf) ·
[Avramov et al.](https://cris.huji.ac.il/en/publications/machine-learning-vs-economic-restrictions-evidence-from-stock-ret/) · [Esakia 2026](https://wp.lancs.ac.uk/fofi2026/files/2026/03/FoFI-2026-012-Mikheil-Esakia.pdf) · [real-time ML, JFE 2025](https://www.lehigh.edu/~xuy219/research/JFE_2025.pdf) · [Cederburg et al.](https://www.lehigh.edu/~xuy219/research/COWY.pdf) ·
[Patton-Weller](https://econpapers.repec.org/RePEc:eee:jfinec:v:137:y:2020:i:2:p:515-549) · [Ehsani-Linnainmaa](https://www.nber.org/papers/w25551) · [Israel-Moskowitz](https://econpapers.repec.org/RePEc:eee:jfinec:v:108:y:2013:i:2:p:275-301) · [Broman-Moneta](https://www.carloalberto.org/wp-content/uploads/2022/11/Anomaly-Tilts-by-Factor-Funds-NOV2022-1.pdf) ·
[Greenwood-Sammon](https://ideas.repec.org/a/bla/jfinan/v80y2025i2p657-698.html) · [Arnott et al. 2023](https://rpc.cfainstitute.org/research/financial-analysts-journal/2023/earning-alpha-by-avoiding-the-index-rebalancing-crowd) · [Sammon-Shim summary](https://alphaarchitect.com/cost-of-index-rebalancing/) · [index deletions](https://www.advisorperspectives.com/commentaries/2024/08/13/nixed-upside-getting-dumped) ·
[small value since 2020](https://larryswedroe.substack.com/p/the-curious-case-of-dead-factors) · [SEC short-position proposal](https://www.federalregister.gov/documents/2026/12/17/2026-25756/short-position-and-short-activity-reporting) · [Ken French library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html)
