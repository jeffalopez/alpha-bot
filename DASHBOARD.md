# alpha-bot dashboard

_Updated Mon 9 Nov, 4:48 pm ET. Paper money only: no real money is at risk._

## Today (Mon 9 Nov)

_One line per account: what it did, what it holds now, how it moved, anything unusual, and its health._

- ⚠️ **Main: S&P 500 + risk dial**: No trades needed today. Holds SPY 79%, T-bills 20%, cash 1%. Today +1.9% (control +2.4%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot1/2026-11-09.md)
- ⚠️ **Recent-winner big stocks**: No trades needed today. Holds 76 positions; biggest TSLA 5%, ACN 5%, MDT 5%, cash 4%. Today +2.0% (control +2.4%). Health: ⚠️ More idle cash than the strategy intends; the bot is fixing it. [Today's report](reports/slot2/2026-11-09.md)
- ⚠️ **Quality big companies**: No trades needed today. Holds 50 positions; biggest TTD 3%, TPR 2%, BBY 2%, cash 3%. Today +2.7% (control +2.4%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot3/2026-11-09.md)
- ⚠️ **Day-trade lab 4**: Sold 45 shares of QQQ at this morning's open (+$596 on the overnight hold); bought 43 shares of QQQ at the close, to sell at the next open. Holds overnight: QQQ 29%, cash 71%. Today +0.6% (control +2.4%). Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 1 order didn't fill (or hasn't yet). Sold later than planned this morning (kept out of the cost study). Health: ⚠️ entry_not_filled; the bot is fixing it. [Today's report](reports/slot4/2026-11-09-pm.md)
- ⚠️ **Growth mix, 3x funds**: Bought 107.24 shares of SPY and some EFA; 0 of 2 opening orders filled in full; 2 of 2 filled in full after the open. Holds 5 positions; biggest SPY 59%, UPRO 17%, commodities 10%, cash 1%. Today +2.7% (control +2.4%). 2 opening orders expired unfilled (the paper broker has no real opening auction); the post-open pass placed them again after the open. Some buys were trimmed to stay within its cash before the open; the rest was bought after the open, still within cash. Topped up the buys trimmed on Fri 6 Nov to stay within cash. Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot5/2026-11-09.md)
- ⚠️ **Small and mid-size firms**: No trades needed today. Holds 99 positions; biggest RHLD 1%, AUGO 1%, WRBY 1%, cash 3%. Today +2.9% (control +2.4%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot6/2026-11-09.md)
- ⚠️ **Day-trade lab 7**: Sold 71 shares of IWM and some long Treasuries at this morning's open (+$319 on the overnight hold); bought 349 shares of long Treasuries (TLT) and some IWM at the close, to sell at the next open. Holds overnight: long Treasuries 28%, IWM 28%, cash 44%. Today +0.3% (control +2.4%). Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 2 orders didn't fill (or hasn't yet). Sold later than planned this morning (kept out of the cost study). Health: ⚠️ entry_not_filled; the bot is fixing it. [Today's report](reports/slot7/2026-11-09-pm.md)
- ⚠️ **Balanced fund mix**: No trades needed today. Holds 4 positions; biggest SPY 47%, T-bills 39%, EFA 8%, cash 1%. Today +1.3% (control +2.4%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot8/2026-11-09.md)
- ✅ **Control: plain S&P 500**: Bought 0.96 shares of SPY; 1 of 2 orders filled in full. Holds SPY 98%, cash 2%. Today +2.4%. 1 opening order expired unfilled (the paper broker has no real opening auction); retried next trading day. Health: all good. [Today's report](reports/slot9/2026-11-09.md)

### What we learned today

- Day-trade labs: their 3 fills came in on average 3.6 basis points (0.04%) worse than the official auction price.
- Overnight round trips closed today: 3. Paper results were 28.8 bp above what the official auction prices alone would give (this gap is what the labs measure).
- Orders: 1 of 4 filled in full at the open across the trading accounts (3 not at all: paper has no real opening auction); the post-open pass then filled 2 of 2 in full.
- Best day vs the control: Small and mid-size firms (+0.57%); weakest: Balanced fund mix (-1.10%). One day is noise; the weekly review looks at trends.

## 8 of 9 need attention ⚠️ (the bot is fixing it)

Nothing for you to do: each problem below already has an automatic fix running.

| | Account | Since start | vs S&P 500 |
|:-:|:--|--:|--:|
| ⚠️ | Main: S&P 500 + risk dial | -2.3% | +0.4% |
| ⚠️ | Recent-winner big stocks | -1.1% | +1.6% |
| ⚠️ | Quality big companies | -3.0% | -0.3% |
| ⚠️ | Day-trade lab 4 | +1.1% | — |
| ⚠️ | Growth mix, 3x funds | -6.4% | -3.7% |
| ⚠️ | Small and mid-size firms | -1.8% | +0.9% |
| ⚠️ | Day-trade lab 7 | +0.8% | — |
| ⚠️ | Balanced fund mix | -1.8% | +0.9% |
| ✅ | Control: plain S&P 500 | -2.5% | +0.2% |

_"vs S&P 500" is the account's return minus the S&P 500's over the same days. Blue line = the account, gray = the control account._

## The accounts

### ⚠️ Main: S&P 500 + risk dial (paper account 1)

![Trend for Main: S&P 500 + risk dial](dashboard/slot1.svg)

**Testing:** Holds the S&P 500 but moves part of the money to cash when markets get jumpy, aiming to fall less in a crash.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -2.3% |
| Paper broker's own figure | -2.3% |
| S&P 500, same days (with dividends) | -2.7% |
| vs control account | +0.4% |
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
| Since start (Fri 30 Oct) | -1.1% |
| Paper broker's own figure | -1.1% |
| S&P 500, same days (with dividends) | -2.7% |
| vs control account | +1.6% |
| Worst drop | -4.0% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** More idle cash than the strategy intends (+1 more): noted only; trading carries on.

**Paper vs a real account:** Includes $183 of dividends the paper broker didn't pay; 161 of 165 auction orders expired on paper (no real auction).

**Order fills:** 13 orders filled on average 48.9 cents per $100 worse than the official open price — above our 5-cent target; 26 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Quality big companies (paper account 3)

![Trend for Quality big companies](dashboard/slot3.svg)

**Testing:** Holds the 50 most profitable, financially solid large US companies, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -3.0% |
| Paper broker's own figure | -3.0% |
| S&P 500, same days (with dividends) | -2.7% |
| vs control account | -0.2% |
| Worst drop | -5.0% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $39.60 of dividends the paper broker didn't pay; 60 of 60 auction orders expired on paper (no real auction).

**Order fills:** 2 orders filled on average 97.1 cents per $100 worse than the official open price — above our 5-cent target; 16 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Day-trade lab 4 (paper account 4)

![Trend for Day-trade lab 4](dashboard/slot4.svg)

**Testing:** Buys QQQ, SPY at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | +1.1% |
| Paper broker's own figure | +1.1% |
| S&P 500, same days (with dividends) | — |
| vs control account | +2.7% |
| Worst drop | -1.1% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** entry_not_filled: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $3.49 of fees a real account would pay; 7 of 7 auction orders expired on paper (no real auction).

### ⚠️ Growth mix, 3x funds (paper account 5)

![Trend for Growth mix, 3x funds](dashboard/slot5.svg)

**Testing:** The balanced fund mix below, turned up with 3x leveraged funds to aim for more growth at a set level of risk.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -6.4% |
| Paper broker's own figure | -6.4% |
| S&P 500, same days (with dividends) | -2.7% |
| vs control account | -3.9% |
| Worst drop | -8.9% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $9.76 of fees a real account would pay; 15 of 15 auction orders expired on paper (no real auction).

**Order fills:** 7 orders filled on average 2.9 cents per $100 worse than the official open price — within our 5-cent target; 3 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Small and mid-size firms (paper account 6)

![Trend for Small and mid-size firms](dashboard/slot6.svg)

**Testing:** Holds 100 smaller US companies picked by six signals, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -1.8% |
| Paper broker's own figure | -1.9% |
| S&P 500, same days (with dividends) | -2.7% |
| vs control account | +1.1% |
| Worst drop | -3.1% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $72.00 of dividends the paper broker didn't pay; minus $0.06 of fees a real account would pay; 116 of 122 auction orders expired on paper (no real auction).

**Order fills:** 12 orders filled on average 57.5 cents per $100 worse than the official open price — above our 5-cent target; 39 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Day-trade lab 7 (paper account 7)

![Trend for Day-trade lab 7](dashboard/slot7.svg)

**Testing:** Buys IWM, SPY, TLT at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | +0.8% |
| Paper broker's own figure | +0.8% |
| S&P 500, same days (with dividends) | — |
| vs control account | +2.7% |
| Worst drop | -0.2% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** entry_not_filled: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $4.54 of fees a real account would pay; 12 of 12 auction orders expired on paper (no real auction).

### ⚠️ Balanced fund mix (paper account 8)

![Trend for Balanced fund mix](dashboard/slot8.svg)

**Testing:** Spreads money across stocks, bonds, gold and commodities, each sized by how risky it is.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -1.8% |
| Paper broker's own figure | -1.8% |
| S&P 500, same days (with dividends) | -2.7% |
| vs control account | +1.1% |
| Worst drop | -2.8% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $2.47 of fees a real account would pay; 8 of 8 auction orders expired on paper (no real auction).

**Order fills:** 2 orders filled on average 0.1 cents per $100 worse than the official open price — within our 5-cent target.

### ✅ Control: plain S&P 500 (paper account 9)

![Trend for Control: plain S&P 500](dashboard/slot9.svg)

**Testing:** The measuring stick: just holds the S&P 500 through the same machinery, so every other account can be compared with it.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -2.5% |
| Paper broker's own figure | -2.5% |
| S&P 500, same days (with dividends) | -2.7% |
| vs control account | (is the control) |
| Worst drop | -4.3% |
| Status | ✅ healthy |

**Note:** This is the yardstick; its gap to the S&P 500 is the cost of paper trading itself.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 3 of 3 auction orders expired on paper (no real auction).

**Order fills:** 1 orders filled on average 0.1 cents per $100 worse than the official open price — within our 5-cent target.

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

No weekly review yet. The bot writes one each weekend once the accounts have traded for a week.
Latest weekly report: [Fri 6 Nov](reports/weekly/2026-11-06.md).

## GitHub Actions minutes

**1,187 of 2,000 (59%)** free minutes used this month.

On course for about **2,719** by month-end. Budget: 🔴 very tight: only trading and monitoring run.

20 non-essential job run(s) were skipped to stay free; trading and monitoring never are.

## Code version

Trading runs code version **b6a5a83**, tested 6 day(s) ago (only versions that passed every check trade).
Latest automatic code check (2026-11-09): passed (or had nothing new to check).

ℹ️ trading runs a release 5.5 days old while main (7520a2aaa140) has moved on: release.yml has not promoted anything for > 3 days (failing checks? budget?) (the bot handles this; nothing for you to do).

## Coming up

- **Tue 10 Nov, 8:50 am ET**: trading accounts send their orders for the market open.
- **Tue 10 Nov, 3:20 pm ET**: day-trade labs decide their overnight buys.
- **Tue 10 Nov, 4:30 pm ET**: daily health check (refreshes this page).
- **Fri 13 Nov**: weekly report.
- **Sun 15 Nov**: weekly research check.
- **Tue 1 Dec**: monthly rebalance for the stock-picking accounts.

_Market holidays are skipped automatically._

## More detail

- [Latest weekly report](reports/weekly/2026-11-06.md) (Fri 6 Nov)
- [health.json](health.json): the machine-readable version of this page
