# r3lab: hostile referee report on round 2's three lab tests (Dec 29 2026)

Scripts: `r3lab_scripts/` (`own.py` = my trend overlay, written from the prereg text before I opened r2lab's code; `checks*.py`; `trunc.py`).
No 2023+ row was loaded. 2023+ fund numbers below are the funds' own published figures. All my runs are attacks on r2lab's numbers, not new candidates.

## Answer
- **The arithmetic is right. I found no look-ahead and no number in r2lab.md that is wrong enough to change its verdict.** My independent overlay gives +1.91 pp/yr
  against their +1.95, and the same +0.41 since June 2012.
- **The gold worry is real in general but they handled it.** The extra month's lag removes it fully. With no gold at all the gap is still +1.57.
- **What is overstated is the way forward, not the past:** a live "70% S&P 500 + 30% RSST" is worth about **+0.3 pp/yr before tax (range -0.2 to +0.8)**, not +0.5 to +1.1,
  and the real fund has so far been **behind** the S&P with a much deeper fall.
- **Allow one row, strike four.** Allow: 70/30 S&P+RSST as an *information-only* row, starting from the day it is written down. Strike: paid duration, steady 2x (and 2.5x), the home-made
  3-market overlay, and index-minus-heavy-issuers.

## 1. Re-implementation (trend overlay TO, 1965-2022, after costs)
| Version | Gap vs equity, pp/yr | Since 2012-06 | Max fall (equity -50.8) |
|---|---|---|---|
| r2lab | +1.95 | +0.41 | -46.6 |
| **Mine, same rule** | **+1.91** | **+0.41** | -46.9 |
| Mine, their bond formula | +1.94 | | |
| Gold signal with **no** extra lag (the mistake to fear) | +2.05 | +0.41 | |
| Gold signal **two** extra months late | +1.97 | +0.41 | |
| Gold only from real month-end GLD prices (2009+) | +1.51 [0.4, 2.6] | +0.41 | -43.5 |
| **No gold at all** | **+1.57 [0.5, 2.6]** | **+1.08** | -43.3 |
| No gold, signal a month late, costs doubled | +0.66 | +1.40 | |

Brackets: 95% range, 24-month blocks. Monthly active returns correlate 0.998 with theirs. The one large gap (May 1990, 1.8 pp) is a bond signal within a hair of zero
that flips on a 4 bp difference in bond pricing; January 2008 differs because I splice GLD differently.

By decade, pp/yr:
| | 1965-69 | 70s | 80s | 90s | 00s | 10s | 2020-22 |
|---|---|---|---|---|---|---|---|
| As registered | +0.37 | +2.42 | +1.95 | +2.71 | +2.38 | +0.63 | +2.62 |
| No gold | +0.37 | +1.63 | +1.43 | +1.78 | +2.18 | +0.94 | +2.96 |

**How much fake profit do monthly averages create?** On pure random-walk gold (16% volatility, 4,000 simulated histories), the 12-month rule "earns" **+2.1 pp/yr** per 1x of
notional if averages are treated as month-end prices (a 1-month rule: +9.0). With one extra month's lag: **0.0**. At this overlay's gold size (0.12 of the account) the mistake would have been
worth about 0.26 pp/yr. The real difference between lagged and unlagged is 0.14.

## 2. Each charge, and how it came out
| Charge | Result |
|---|---|
| Look-ahead anywhere | **None.** I scrambled every input after 1979, 1997 and 2011 in *their* code: PD, TO, TO-B, TO-X and S2 returns before the cut changed by exactly 0 |
| Volatility scaling uses future data | No (same test) |
| Bond returns from yields | Convexity is in. Roll-down is left out, which *hurts* them: adding 0.5 pp/yr moves TO by +0.07. Dropping the bond formula's shortcut: -0.03 |
| Overlay financing | Fair. 0.8%/yr on long **and** short notional |
| Costs of the 1960s-80s | 5 bp a side is generous. With Hurst-Ooi-Pedersen's own cost table (34/6/58 bp before 1993): TO **+1.80**, TO-B **+1.02**. Survives |
| CRSP as SPY before 1993 | Small stocks make the CRSP signal slightly stale-price-friendly (month-to-month correlation 0.07 vs 0.02). Using the S&P 500 price index plus an even dividend: +1.90. Not a driver |
| Starting in 1965 | Not cherry-picked: starts from 1966 to 2005 give +1.4 to +2.5. But **2009: +0.85, 2012: +0.54**. The fade is by date, not by start choice |
| 12-month block bootstrap | Fine. t = 3.2 plain, 3.1 and 3.3 allowing for 12 and 36 months of correlation |
| Family p 0.007 | Right for 8 runs and, as they say, the wrong family. Neighbouring look-backs: 3 months +0.8, 6 +1.0, 9 +2.0, **12 +1.9**, 15 +1.6, 18 +1.6, 24 +0.75. So 12 sits on the lucky side of a real plateau |
| One lucky year | 1997 alone (+21 pp, mostly a full short in gold) is worth 0.26 of the +1.91. Without 1997 and 1979: +1.43 |
| Is it timing? | A rule that only knows each market's *average* return so far earns +0.89, always-long +0.50. So about half the gap is "own bonds and stocks", half timing. Huang-Li-Wang-Zhou (JFE 2020) made this same objection to the published rule |
| Paid duration | My separate build: +0.84 (theirs +0.88), always-on +0.55, since 2012-06 -0.58. Agrees |
| Steady 2x | Only tested for look-ahead (clean). **I did not rebuild it** |

**Was the prereg written first?** The file times say so: rules 08:41:03-05, lock file 08:41:05, new data files 08:41:46, engine 08:42:50, first results 08:43:12. But it is a self-made hash in a folder
the author can edit, with no commit or outside timestamp, and only two minutes separate rules and results. So: *consistent with the claim, not proof of it*. The prereg openly says the broad history was known.

## 3. Real findings (none P0 or P1; none touches trading)
**F1 (P2, high confidence). One bar could almost never be passed, and it is the only bar TO failed.** The rule "worst rolling 3 years no worse than -2.5 pp/yr" ignores tracking error of 4.1 pp and
58 years of tries. Simulated: with a *true* edge of 2 pp/yr the overlay meets it 9-10% of the time; with 1 pp, 1%. So "TO is not a LEAD (1 miss)" says nothing about TO. It fell to a badly set bar.
The right reason not to promote it is the post-2012 record. For 4 pp of tracking error a sensible bar would be about -5.

**F2 (P2, high). The other bars are fair but weak both ways.** Chance of passing the return, fall, best-years and start-date bars (late-signal and cost bars not simulated):
| True edge | Paid duration | Trend overlay |
|---|---|---|
| 0 | 3% | 6% |
| 0.5 pp | 33% | 23% |
| 1 pp | 84% | 53% |

Three ideas give roughly a 1-in-10 chance of a false LEAD. "Paid duration passes every registered bar" should carry that number, plus the fact that these years were already known.

**F3 (P2, high). A result missing from the write-up.** `run_output.txt` shows TO **loses 0.26 pp/yr to the same-risk mix since June 2012**. r2lab.md quotes only +0.41 against plain equity for that window.
The same-risk number is the fairer one, since it is the one that charges for extra risk.

**F4 (P2, high). The proposed "free" forward row would count days already seen.** r2lab says to compute 70/30 "from those rows". `fwd0_rsst` began 2026-10-30, and 38 sessions are already visible
(RSST -0.8%, SPY -1.7%). Any registered row must start at the first close *after* it is written down.

**F5 (P2, medium). The forward guess of +0.5 to +1.1 pp/yr is for a 3-market paper rule, not a fund.** See next section.

## 4. What 70% S&P 500 + 30% RSST is realistically worth
**The fund's own record** (net asset value; annualized since 2023-09-05):
| To | RSST | S&P 500 | Gap | 30% of the gap |
|---|---|---|---|---|
| 2026-01-31 (SEC annual report) | 18.66 | 21.39 | -2.73 | -0.8 |
| 2026-09-30 (Q3 commentary) | 21.37 | 20.48 | +0.89 | +0.3 |
| **2026-11-30 (fund page)** | **16.78** | **17.89** | **-1.11** | **-0.3** |

- The sign flipped twice in ten months. The record is noise in both directions, so nobody should quote it as evidence.
- **Tracking its target is good:** to Sept 30 RSST beat "S&P + SG Trend - T-bills" by 0.39 pp/yr after its fee. But the target itself paid little: SG Trend made 5.36% against 4.61% on T-bills.
- **"About SPY's risk" is not what the fund showed:** the repo's own evidence map has RSST's worst fall at -30.8% against SPY's -18.8%. A 70/30 mix could then fall roughly 3-4 points deeper than SPY
  (if the lows coincide), beyond this review's own 1-point limit.

**Forward estimate** [my arithmetic]. SG Trend made 4.9%/yr at 13.4% volatility from 2000 to May 2025 (Meketa); T-bills made about 1.9%. That is a Sharpe near 0.3, against 0.62 net for 2000-13 in the Hurst-Ooi-Pedersen backtest.
| Item, pp/yr on the whole account | Next 25 years like the last | Half as good | Like the fund's first 3 years |
|---|---|---|---|
| 30% x trend's return over T-bills | +0.9 to +1.15 | +0.5 | +0.2 |
| 30% x 0.99% fee | -0.30 | -0.30 | -0.30 |
| Volatility drag, trading (0.15% spread) | -0.1 | -0.1 | -0.1 |
| **Before tax** | **+0.5 to +0.8** | **+0.1 to +0.2** | **-0.2** |

- **Tax:** none in an IRA. In a taxable account roughly -0.05 to -0.3 pp/yr. The futures sit partly in a Cayman subsidiary whose income the fund must count as its own (prospectus); the $0.32 paid in Dec 2025 was about 1% of the price.
  A strong trend year means a large, mostly ordinary-income payout. I could not find the December 2026 amount.
- **Closure risk: low.** $566M in assets (12-24). Of about 150 active ETFs that closed in 2025, only six had more than $50M (Morningstar).
- **Manager risk is the bigger one:** SG Trend members differ by about 26 points between best and worst in an average year (Meketa).
- **A forward test cannot settle it.** At 0.5 pp/yr and 4 pp tracking error, 80% power takes about 400 years.

## 5. Does long multi-country evidence back "SPY's risk, a bit more return"?
- **Trend: the direction yes, the size no.** Hurst-Ooi-Pedersen (67 markets, 1880-2013): positive net Sharpe in every decade, near-zero correlation with US stocks (0.00; by decade -0.30 to +0.33), net Sharpe 0.77. But it is a backtest by a firm that sells
  the strategy, with futures that did not exist, and live funds since 2000 delivered under half of that. The authors themselves test a halved Sharpe of 0.4: a 20% slice then **left the return of a 60/40 mix unchanged** and only cut risk.
  (That slice replaced assets rather than being stacked on top.) Huang et al. find little evidence market by market.
- **Bonds on top: undermined.** Jorda-Schularick-Taylor (16 countries, 1870-2015): bonds beat bills by 1.5 pp/yr on average, but by 3.8 after 1980. Backing that out, the premium **before 1980 was about +0.7 across countries and about -0.5 in the US**
  [my arithmetic from their Table 4, simple averages]. After 0.5% financing nothing is left. An always-on bond stack is mostly a post-1980 story, which agrees with PD-A's -1.9 in 1965-81.
- Jorda et al. publish **annual** returns, so they can test always-on stacks, not the monthly gate or the monthly trend rule.
- Neither source supports a claim about *stock-like* falls: trend helped in slow bears, not fast crashes.

## 6. Verdict on the whole review's ideas
| Idea | Ruling |
|---|---|
| **70% S&P 500 + 30% RSST, monthly** | **Allow as an information-only virtual row** (no paper slot, no pass/fail on return). Register: start at the next close after writing; no reading of the return gap as proof, ever. Read instead what *can* be learned in 2-3 years: does RSST keep up with SPY + (trend funds - bills); is its fall within 5 points of SPY's; what does it pay out in tax |
| OL-1, 99-share rule (round 1) | **The only idea here with real power** (about 20 events, not centuries). Allow the zero-money log. I have not checked its source numbers. It is income of $0-1,500 a year, not a SPY-beater |
| Buy at the close, not the open (round 1) | Worth running as a one-off historical test on 2016-22. Not a forward test: paper trading has no auctions |
| Profitable small value; average of all published signals | Only as historical tests if the files are found. No row |
| Leverage hurdle (D4) | No row. Untested, and it can't be judged in Jeff's lifetime |
| **Paid duration** | **Strike.** -0.58 since 2012, gate not shown to beat always-on, and long history says the bond premium wasn't there before 1980 |
| **Steady 2x and 2.5x core** | **Strike as a SPY-beater.** Failed its own rule; 2008 carries it |
| **Home-made 3-market overlay** | **Strike.** Can't be held at this account size, and it needs shorting |
| **Index without heavy share issuers** | **Strike.** Its author says 74 years and "a pass or a fail would mean little" |

## 7. Checked and sound (don't repeat)
Data splice at 1993-01/02; T-bill splice at 2018-12; dividends in SPY; 24-month volatility window; confidence ranges; post-2012 number; forward-power formula; PD numbers.
**Not checked:** a rebuild of steady 2x; the quality of the hosted copies of the gold and yield files beyond r2lab's own cross-checks; the final December 2026 RSST payout; pre-1980 bond returns by country from the raw dataset.

## Sources
[RSST fund page](https://www.returnstackedetfs.com/rsst-return-stacked-us-stocks-managed-futures/) · [Q3 2026 commentary](https://www.returnstackedetfs.com/wp-content/uploads/pdf/Return-Stacked-Q3-2026-Commentary.pdf) ·
[SEC annual report, Jan 31 2026](https://www.sec.gov/Archives/edgar/data/1924868/000199937126008023/returnstacker-ncsr_013126.htm) · [prospectus, May 2024](https://www.sec.gov/Archives/edgar/data/1924868/000199937124006820/rsbt-485bpos_053024.htm) ·
[Hurst-Ooi-Pedersen, 1880-2013 version](https://www.TrendFollowing.com/whitepaper/Century_Evidence_Trend_Following.pdf) · [Jorda et al., FRBSF WP 2017-25](https://www.frbsf.org/wp-content/uploads/wp2017-25.pdf) ·
[Huang et al., JFE 2020](https://econpapers.repec.org/RePEc:eee:jfinec:v:135:y:2020:i:3:p:774-794) · [Meketa, trend following 2025](https://meketa.com/wp-content/uploads/2025/12/MEKETA_Trend-Following.pdf) ·
[Morningstar, ETF closures 2025](https://www.morningstar.com/business/insights/blog/active-etf-launches-and-liquidations-2025). Web pages were read through a summarizing fetch tool; the RSST figures were cross-checked between three of them.
