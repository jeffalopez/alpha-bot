> ⛔ **RETIRED, NOT CURRENT.** This page is no longer updated: the dashboard was removed on 2026-11-18 (the owner reads only chat). Everything below is a frozen snapshot from the date in its "Updated" line. For the current state read `health.json`, `health/<slot>.json` and `reports/weekly/`.

# alpha-bot dashboard

_Updated Tue 17 Nov, 4:49 pm ET. Paper money only: no real money is at risk._

## Today (Tue 17 Nov)

_One line per account: what it did, what it holds now, how it moved, anything unusual, and its health._

- ⚠️ **Main: S&P 500 + risk dial**: No trades needed today. Holds SPY 79%, T-bills 20%, cash 1%. Today -0.7% (control -0.9%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot1/2026-11-17.md)
- ⚠️ **Recent-winner big stocks**: No trades needed today. Holds 76 positions; biggest TSLA 5%, MDT 5%, ACN 5%, cash 4%. Today -2.1% (control -0.9%). Health: ⚠️ More idle cash than the strategy intends; the bot is fixing it. [Today's report](reports/slot2/2026-11-17.md)
- ⚠️ **Quality big companies**: No trades needed today. Holds 50 positions; biggest TTD 2%, DPZ 2%, CMG 2%, cash 3%. Today -2.1% (control -0.9%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot3/2026-11-17.md)
- ✅ **Day-trade lab 4**: Sold 64 shares of QQQ and some SPY at this morning's open (-$101 on the overnight hold); bought 45 shares of QQQ at the close, to sell at the next open. Holds overnight: QQQ 29%, cash 71%. Today -0.1% (control -0.9%). Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 3 orders didn't fill (or hasn't yet). Sold later than planned this morning (kept out of the cost study). Health: all good. [Today's report](reports/slot4/2026-11-17-pm.md)
- ⚠️ **Growth mix, 3x funds**: Bought 27.49 shares of SPY, some EFA and some commodities; sold 218.06 shares of UPRO and some EFO; 2 of 7 opening orders filled in full; 5 of 5 filled in full after the open. Holds 5 positions; biggest SPY 62%, UPRO 13%, commodities 11%, cash 1%. Today -1.2% (control -0.9%). 1 order only partly filled (the paper broker fills part of some opening orders); the post-open pass placed the rest again after the open. 4 opening orders expired unfilled (the paper broker has no real opening auction); the post-open pass placed them again after the open. Some buys were trimmed to stay within its cash before the open; the rest was bought after the open, still within cash. Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot5/2026-11-17.md)
- ⚠️ **Small and mid-size firms**: No trades needed today. Holds 99 positions; biggest PGNY 1%, GRDN 1%, LSCC 1%, cash 3%. Today -0.9% (control -0.9%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot6/2026-11-17.md)
- ✅ **Day-trade lab 7**: Sold 179 shares of long Treasuries (TLT), some IWM and some SPY at this morning's open (-$38 on the overnight hold); bought 335 shares of long Treasuries (TLT) and some IWM at the close, to sell at the next open. Holds overnight: long Treasuries 27%, IWM 27%, cash 46%. Today -0.0% (control -0.9%). Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 2 orders only partly filled; the lab sells whatever it got at the next open. 1 order didn't fill (or hasn't yet). Sold later than planned this morning (kept out of the cost study). Health: all good. [Today's report](reports/slot7/2026-11-17-pm.md)
- ⚠️ **Balanced fund mix**: Bought 299.01 shares of T-bills (BIL); sold 38.65 shares of SPY; 1 of 3 opening orders filled in full; 2 of 2 filled in full after the open. Holds 4 positions; biggest SPY 44%, T-bills 43%, EFA 7%, cash 1%. Today -0.5% (control -0.9%). 2 opening orders expired unfilled (the paper broker has no real opening auction); the post-open pass placed them again after the open. Some buys were trimmed to stay within its cash before the open; the rest was bought after the open, still within cash. Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot8/2026-11-17.md)
- ✅ **Control: plain S&P 500**: No trades needed today. Holds SPY 98%, cash 2%. Today -0.9%. Health: all good. [Today's report](reports/slot9/2026-11-17.md)

### What we learned today

- Day-trade labs: their 5 fills came in on average 14.1 basis points (0.14%) better than the official auction price.
- Overnight round trips closed today: 6. Paper results were 4.8 bp below what the official auction prices alone would give (this gap is what the labs measure).
- Orders: 3 of 10 filled in full at the open across the trading accounts (1 partly, 6 not at all: paper has no real opening auction); the post-open pass then filled 7 of 7 in full.
- Best day vs the control: Balanced fund mix (+0.39%); weakest: Recent-winner big stocks (-1.21%). One day is noise; the weekly review looks at trends.

## 6 of 9 need attention ⚠️ (the bot is fixing it)

Nothing for you to do: each problem below already has an automatic fix running.

| | Account | Since start | vs S&P 500 |
|:-:|:--|--:|--:|
| ⚠️ | Main: S&P 500 + risk dial | -2.4% | -0.3% |
| ⚠️ | Recent-winner big stocks | -1.6% | +0.5% |
| ⚠️ | Quality big companies | -3.0% | -0.9% |
| ✅ | Day-trade lab 4 | +0.0% | — |
| ⚠️ | Growth mix, 3x funds | -7.2% | -5.2% |
| ⚠️ | Small and mid-size firms | -0.8% | +1.3% |
| ✅ | Day-trade lab 7 | -0.4% | — |
| ⚠️ | Balanced fund mix | -2.1% | -0.1% |
| ✅ | Control: plain S&P 500 | -2.8% | -0.7% |

_"vs S&P 500" is the account's return minus the S&P 500's over the same days. Blue line = the account, gray = the control account._

## The accounts

### ⚠️ Main: S&P 500 + risk dial (paper account 1)

![Trend for Main: S&P 500 + risk dial](dashboard/slot1.svg)

**Testing:** Holds the S&P 500 but moves part of the money to cash when markets get jumpy, aiming to fall less in a crash.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -2.4% |
| Paper broker's own figure | -2.4% |
| S&P 500, same days (with dividends) | -2.1% |
| vs control account | +0.3% |
| Worst drop | -4.2% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $0.35 of fees a real account would pay; 3 of 4 auction orders expired on paper (no real auction).

**Order fills:** 2 orders filled on average 0.5 cents per $100 worse than the official open price — within our 5-cent target.

### ⚠️ Recent-winner big stocks (paper account 2)

![Trend for Recent-winner big stocks](dashboard/slot2.svg)

**Testing:** Buys the large US stocks that rose most last month on heavy trading, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -1.6% |
| Paper broker's own figure | -1.7% |
| S&P 500, same days (with dividends) | -2.1% |
| vs control account | +1.3% |
| Worst drop | -4.0% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** More idle cash than the strategy intends (+1 more): noted only; trading carries on.

**Paper vs a real account:** Includes $593 of dividends the paper broker didn't pay; 161 of 165 auction orders expired on paper (no real auction).

**Order fills:** 13 orders filled on average 48.9 cents per $100 worse than the official open price — above our 5-cent target; 26 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Quality big companies (paper account 3)

![Trend for Quality big companies](dashboard/slot3.svg)

**Testing:** Holds the 50 most profitable, financially solid large US companies, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -3.0% |
| Paper broker's own figure | -3.0% |
| S&P 500, same days (with dividends) | -2.1% |
| vs control account | +0.1% |
| Worst drop | -5.0% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $386 of dividends the paper broker didn't pay; 60 of 60 auction orders expired on paper (no real auction).

**Order fills:** 2 orders filled on average 97.1 cents per $100 worse than the official open price — above our 5-cent target; 16 fill(s) more than 25 cents off need a written explanation.

### ✅ Day-trade lab 4 (paper account 4)

![Trend for Day-trade lab 4](dashboard/slot4.svg)

**Testing:** Buys QQQ, SPY at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | +0.0% |
| Paper broker's own figure | +0.0% |
| S&P 500, same days (with dividends) | — |
| vs control account | +1.7% |
| Worst drop | -1.3% |
| Status | ✅ healthy |

**Note:** +0.0% over 11 trading days.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $9.94 of fees a real account would pay; 20 of 20 auction orders expired on paper (no real auction).

### ⚠️ Growth mix, 3x funds (paper account 5)

![Trend for Growth mix, 3x funds](dashboard/slot5.svg)

**Testing:** The balanced fund mix below, turned up with 3x leveraged funds to aim for more growth at a set level of risk.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -7.2% |
| Paper broker's own figure | -7.2% |
| S&P 500, same days (with dividends) | -2.1% |
| vs control account | -4.4% |
| Worst drop | -8.9% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $9.76 of fees a real account would pay; 19 of 19 auction orders expired on paper (no real auction).

**Order fills:** 7 orders filled on average 2.9 cents per $100 worse than the official open price — within our 5-cent target; 3 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Small and mid-size firms (paper account 6)

![Trend for Small and mid-size firms](dashboard/slot6.svg)

**Testing:** Holds 100 smaller US companies picked by six signals, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -0.8% |
| Paper broker's own figure | -0.8% |
| S&P 500, same days (with dividends) | -2.1% |
| vs control account | +1.9% |
| Worst drop | -3.1% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $315 of dividends the paper broker didn't pay; minus $0.06 of fees a real account would pay; 116 of 122 auction orders expired on paper (no real auction).

**Order fills:** 12 orders filled on average 57.5 cents per $100 worse than the official open price — above our 5-cent target; 39 fill(s) more than 25 cents off need a written explanation.

### ✅ Day-trade lab 7 (paper account 7)

![Trend for Day-trade lab 7](dashboard/slot7.svg)

**Testing:** Buys IWM, SPY, TLT at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | -0.4% |
| Paper broker's own figure | -0.4% |
| S&P 500, same days (with dividends) | — |
| vs control account | +1.3% |
| Worst drop | -1.2% |
| Status | ✅ healthy |

**Note:** -0.4% over 11 trading days.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $10.61 of fees a real account would pay; 24 of 25 auction orders expired on paper (no real auction).

### ⚠️ Balanced fund mix (paper account 8)

![Trend for Balanced fund mix](dashboard/slot8.svg)

**Testing:** Spreads money across stocks, bonds, gold and commodities, each sized by how risky it is.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -2.1% |
| Paper broker's own figure | -2.1% |
| S&P 500, same days (with dividends) | -2.1% |
| vs control account | +0.7% |
| Worst drop | -2.8% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $2.47 of fees a real account would pay; 10 of 10 auction orders expired on paper (no real auction).

**Order fills:** 2 orders filled on average 0.1 cents per $100 worse than the official open price — within our 5-cent target.

### ✅ Control: plain S&P 500 (paper account 9)

![Trend for Control: plain S&P 500](dashboard/slot9.svg)

**Testing:** The measuring stick: just holds the S&P 500 through the same machinery, so every other account can be compared with it.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -2.8% |
| Paper broker's own figure | -2.8% |
| S&P 500, same days (with dividends) | -2.1% |
| vs control account | (is the control) |
| Worst drop | -4.3% |
| Status | ✅ healthy |

**Note:** This is the yardstick; its gap to the S&P 500 is the cost of paper trading itself.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 4 of 4 auction orders expired on paper (no real auction).

**Order fills:** 3 orders filled on average at the official open price — within our 5-cent target.

## Road to real money

No real money moves until every check below passes **and** you give a dated "go". Last checked Sun 1 Nov.

| Check | B1 | Core | Growth |
|:--|:-:|:-:|:-:|
| Passed its paper exam | ⏳ | ⏳ | ⏳ |
| Safety tests all pass | ⏳ | ⏳ | ⏳ |
| 3 months of paper trading match the model | ⏳ | ⏳ | ⏳ |
| 4 clean weekly reports in a row | ⏳ | ⏳ | ⏳ |
| Works at the amount you pick | ⏳ | ⏳ | ⏳ |
| Protective orders used for a month | ⏳ | ⏳ | ⏳ |
| Real-money account set up and locked down | ⏳ | ⏳ | ⏳ |
| Broker facts are up to date | ✅ | ✅ | ✅ |
| Your dated "go" | ⏳ | ⏳ | ⏳ |

- **Main: S&P 500 + risk dial:** 1 of 9 done; earliest possible Thu 6 May 2027.
- **Balanced fund mix:** 1 of 9 done; earliest possible Thu 6 May 2027.
- **Growth mix, 3x funds:** 1 of 9 done; earliest possible Thu 6 May 2027.

_✅ done · ⏳ waiting (on time, on work, or on your decision) · ❌ failing now (the bot is on it)._

## What the bot learned this week

From the weekly review of Fri 13 Nov:

- **Question:** does monthly short-term momentum on large caps add anything after real fills (SB-3 switch candidate
- **Forward (9 d):** −0.26% vs SPY +0.19% (−0.44%), vs control **+0.15%**; max DD −4.05%. Sharpe n/a.
- **Range:** 5-session return p13 (normal); excess −2.42% at p3.7 (outside, LOG). Week 1 it was +2.5% ahead of the
- **Alerts:** `cash_drag` (10 days, cash 4.1% vs 1%) = the frozen KVUE weight (delisted 10-30, 1.4 pp) + whole-share
- **Fill realism:** TE vs simulator 4.5%/yr, gap +0.82% (within ±1%). Modeled cost 25.7 bps vs +48.9 bps real vs

[Full review](https://github.com/jeffalopez/alpha-bot/blob/main/research/reviews/weekly_2026-11-13.md)

## GitHub Actions minutes

**1,533 of 2,000 (77%)** free minutes used this month.

On course for about **1,959** by month-end. Budget: 🔴 very tight: only trading and monitoring run.

30 non-essential job run(s) were skipped to stay free; trading and monitoring never are.

## Code version

Trading runs code version **3f5c276**, tested 2 day(s) ago (only versions that passed every check trade).
Latest automatic code check (2026-11-17): passed (or had nothing new to check).

## Coming up

- **Wed 18 Nov, 8:50 am ET**: trading accounts send their orders for the market open.
- **Wed 18 Nov, 3:20 pm ET**: day-trade labs decide their overnight buys.
- **Wed 18 Nov, 4:30 pm ET**: daily health check (refreshes this page).
- **Fri 20 Nov**: weekly report.
- **Sun 22 Nov**: weekly research check.
- **Tue 1 Dec**: monthly rebalance for the stock-picking accounts.

_Market holidays are skipped automatically._

## More detail

- [Latest weekly report](reports/weekly/2026-11-13.md) (Fri 13 Nov)
- [health.json](health.json): the machine-readable version of this page
