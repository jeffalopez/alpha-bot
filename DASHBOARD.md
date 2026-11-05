# alpha-bot dashboard

_Updated Wed 4 Nov, 8:38 pm ET. Paper money only: no real money is at risk._

## Today (Wed 4 Nov)

_One line per account: what it did, what it holds now, how it moved, anything unusual, and its health._

- ✅ **Main: S&P 500 + risk dial**: No trades needed today. Holds SPY 96%, T-bills 3%, cash 1%. Today +1.4% (control +1.5%). Health: all good. [Today's report](reports/slot1/2026-11-04.md)
- ⚠️ **Recent-winner big stocks**: Bought 7 different holdings (biggest: 73 shares of SNPS); 0 of 10 opening orders filled in full; 6 of 6 filled in full after the open. Holds 74 positions; biggest ACN 5%, MDT 5%, TSLA 5%, cash 9%. Today +1.6% (control +1.5%). 1 order only partly filled (the paper broker fills part of some opening orders); the post-open pass placed the rest again after the open. 9 opening orders expired unfilled (the paper broker has no real opening auction); the post-open pass placed them again after the open. Finished the trade from Tue 3 Nov (retried what hadn't filled). Health: ⚠️ More idle cash than the strategy intends; the bot is fixing it. [Today's report](reports/slot2/2026-11-04.md)
- ⚠️ **Quality big companies**: No trades needed today. Holds 50 positions; biggest RDDT 2%, DLTR 2%, DECK 2%, cash 3%. Today +2.1% (control +1.5%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot3/2026-11-04.md)
- ⚠️ **Day-trade lab 4**: Sold 43 shares of QQQ at this morning's open (+$587 on the overnight hold); bought 43 shares of QQQ at the close, to sell at the next open. Holds overnight: QQQ 30%, cash 70%. Today +0.6% (control +1.5%). Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 1 order didn't fill (or hasn't yet). Sold later than planned this morning (kept out of the cost study). Health: ⚠️ entry_not_filled; the bot is fixing it. [Today's report](reports/slot4/2026-11-04-pm.md)
- ⚠️ **Growth mix, 3x funds**: No trades needed today. Holds 5 positions; biggest UPRO 58%, SPY 15%, commodities 13%, cash 1%. Today +2.8% (control +1.5%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot5/2026-11-04.md)
- ⚠️ **Small and mid-size firms**: Sent orders, but none filled. Holds 95 positions; biggest SEZL 1%, YOU 1%, YELP 1%, cash 8%. Today +2.0% (control +1.5%). 4 opening orders expired unfilled (the paper broker has no real opening auction); the post-open pass placed them again after the open. 1 post-open order didn't fill in full; retried next trading day. Finished the trade from Tue 3 Nov (retried what hadn't filled). Health: ⚠️ More idle cash than the strategy intends; the bot is fixing it. [Today's report](reports/slot6/2026-11-04.md)
- ⚠️ **Day-trade lab 7**: Sold 106 shares of IWM and some long Treasuries at this morning's open (+$474 on the overnight hold); bought 232 shares of long Treasuries (TLT) and some IWM at the close, to sell at the next open. Holds overnight: long Treasuries 19%, IWM 19%, cash 63%. Today +0.5% (control +1.5%). Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 2 orders didn't fill (or hasn't yet). Sold later than planned this morning (kept out of the cost study). Health: ⚠️ entry_not_filled; the bot is fixing it. [Today's report](reports/slot7/2026-11-04-pm.md)
- ⚠️ **Balanced fund mix**: No trades needed today. Holds 4 positions; biggest SPY 60%, T-bills 27%, EFA 8%, cash 1%. Today +0.9% (control +1.5%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot8/2026-11-04.md)
- ✅ **Control: plain S&P 500**: Bought 0.45 shares of SPY; 1 of 2 orders filled in full. Holds SPY 98%, cash 2%. Today +1.5%. 1 opening order expired unfilled (the paper broker has no real opening auction); retried next trading day. Health: all good. [Today's report](reports/slot9/2026-11-04.md)

### What we learned today

- Day-trade labs: their 3 fills came in on average 6.5 basis points (0.07%) better than the official auction price.
- Overnight round trips closed today: 3. Paper results were 41.4 bp above what the official auction prices alone would give (this gap is what the labs measure).
- Orders: 1 of 16 filled in full at the open across the trading accounts (1 partly, 14 not at all: paper has no real opening auction); the post-open pass then filled 6 of 7 in full.
- Best day vs the control: Growth mix, 3x funds (+1.36%); weakest: Balanced fund mix (-0.55%). One day is noise; the weekly review looks at trends.

## 7 of 9 need attention ⚠️ (the bot is fixing it)

Nothing for you to do: each problem below already has an automatic fix running.

| | Account | Since start | vs S&P 500 |
|:-:|:--|--:|--:|
| ✅ | Main: S&P 500 + risk dial | +0.1% | +0.3% |
| ⚠️ | Recent-winner big stocks | +0.8% | +1.0% |
| ⚠️ | Quality big companies | -1.0% | -0.8% |
| ⚠️ | Day-trade lab 4 | +0.6% | — |
| ⚠️ | Growth mix, 3x funds | -0.6% | -0.4% |
| ⚠️ | Small and mid-size firms | -0.8% | -0.6% |
| ⚠️ | Day-trade lab 7 | +0.6% | — |
| ⚠️ | Balanced fund mix | -0.3% | -0.1% |
| ✅ | Control: plain S&P 500 | -0.1% | +0.1% |

_"vs S&P 500" is the account's return minus the S&P 500's over the same days. Blue line = the account, gray = the control account._

## The accounts

### ✅ Main: S&P 500 + risk dial (paper account 1)

![Trend for Main: S&P 500 + risk dial](dashboard/slot1.svg)

**Testing:** Holds the S&P 500 but moves part of the money to cash when markets get jumpy, aiming to fall less in a crash.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.1% |
| Paper broker's own figure | +0.1% |
| S&P 500, same days (with dividends) | -0.2% |
| vs control account | +0.3% |
| Worst drop | -0.9% |
| Status | ✅ healthy |

**Note:** 0.3% ahead of the S&P 500 after 2 trading days. Too early to mean anything.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 1 of 2 auction orders expired on paper (no real auction).

**Order fills:** 1 orders filled on average 0.5 cents per $100 worse than the official open price — within our 5-cent target.

### ⚠️ Recent-winner big stocks (paper account 2)

![Trend for Recent-winner big stocks](dashboard/slot2.svg)

**Testing:** Buys the large US stocks that rose most last month on heavy trading, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.8% |
| Paper broker's own figure | +0.8% |
| S&P 500, same days (with dividends) | -0.2% |
| vs control account | +1.2% |
| Worst drop | none yet |
| Status | ⚠️ needs attention (being fixed) |

**Note:** More idle cash than the strategy intends (+1 more): noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 154 of 158 auction orders expired on paper (no real auction).

**Order fills:** 12 orders filled on average 48.6 cents per $100 worse than the official open price — above our 5-cent target; 20 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Quality big companies (paper account 3)

![Trend for Quality big companies](dashboard/slot3.svg)

**Testing:** Holds the 50 most profitable, financially solid large US companies, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -1.0% |
| Paper broker's own figure | -1.0% |
| S&P 500, same days (with dividends) | -0.2% |
| vs control account | -0.3% |
| Worst drop | -1.3% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 60 of 60 auction orders expired on paper (no real auction).

**Order fills:** 2 orders filled on average 97.1 cents per $100 worse than the official open price — above our 5-cent target; 16 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Day-trade lab 4 (paper account 4)

![Trend for Day-trade lab 4](dashboard/slot4.svg)

**Testing:** Buys QQQ, SPY at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | +0.6% |
| Paper broker's own figure | +0.6% |
| S&P 500, same days (with dividends) | — |
| vs control account | -0.3% |
| Worst drop | none yet |
| Status | ⚠️ needs attention (being fixed) |

**Note:** entry_not_filled: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $0.62 of fees a real account would pay; 2 of 2 auction orders expired on paper (no real auction).

### ⚠️ Growth mix, 3x funds (paper account 5)

![Trend for Growth mix, 3x funds](dashboard/slot5.svg)

**Testing:** The balanced fund mix below, turned up with 3x leveraged funds to aim for more growth at a set level of risk.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -0.6% |
| Paper broker's own figure | -0.6% |
| S&P 500, same days (with dividends) | -0.2% |
| vs control account | -1.2% |
| Worst drop | -2.5% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 8 of 8 auction orders expired on paper (no real auction).

**Order fills:** 4 orders filled on average 0.5 cents per $100 worse than the official open price — within our 5-cent target; 1 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Small and mid-size firms (paper account 6)

![Trend for Small and mid-size firms](dashboard/slot6.svg)

**Testing:** Holds 100 smaller US companies picked by six signals, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -0.8% |
| Paper broker's own figure | -0.8% |
| S&P 500, same days (with dividends) | -0.2% |
| vs control account | -0.5% |
| Worst drop | -1.5% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** More idle cash than the strategy intends (+2 more): noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 109 of 115 auction orders expired on paper (no real auction).

**Order fills:** 10 orders filled on average 57.3 cents per $100 worse than the official open price — above our 5-cent target; 36 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Day-trade lab 7 (paper account 7)

![Trend for Day-trade lab 7](dashboard/slot7.svg)

**Testing:** Buys IWM, SPY, TLT at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | +0.6% |
| Paper broker's own figure | +0.6% |
| S&P 500, same days (with dividends) | — |
| vs control account | -0.2% |
| Worst drop | none yet |
| Status | ⚠️ needs attention (being fixed) |

**Note:** entry_not_filled: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $1.70 of fees a real account would pay; 5 of 5 auction orders expired on paper (no real auction).

### ⚠️ Balanced fund mix (paper account 8)

![Trend for Balanced fund mix](dashboard/slot8.svg)

**Testing:** Spreads money across stocks, bonds, gold and commodities, each sized by how risky it is.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -0.3% |
| Paper broker's own figure | -0.3% |
| S&P 500, same days (with dividends) | -0.2% |
| vs control account | +0.3% |
| Worst drop | -0.8% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 5 of 5 auction orders expired on paper (no real auction).

**Order fills:** 1 orders filled on average 0.2 cents per $100 worse than the official open price — within our 5-cent target.

### ✅ Control: plain S&P 500 (paper account 9)

![Trend for Control: plain S&P 500](dashboard/slot9.svg)

**Testing:** The measuring stick: just holds the S&P 500 through the same machinery, so every other account can be compared with it.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -0.1% |
| Paper broker's own figure | -0.1% |
| S&P 500, same days (with dividends) | -0.2% |
| vs control account | (is the control) |
| Worst drop | -1.2% |
| Status | ✅ healthy |

**Note:** This is the yardstick; its gap to the S&P 500 is the cost of paper trading itself.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 2 of 2 auction orders expired on paper (no real auction).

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

## GitHub Actions minutes

**950 of 2,000 (48%)** free minutes used this month.

On course for about **2,100** by month-end. Budget: 🔴 very tight: only trading and monitoring run.

9 non-essential job run(s) were skipped to stay free; trading and monitoring never are.

## Code version

Trading runs code version **b6a5a83**, tested 1 day(s) ago (only versions that passed every check trade).
Latest automatic code check (2026-11-04): passed (or had nothing new to check).

## Coming up

- **Thu 5 Nov, 8:50 am ET**: trading accounts send their orders for the market open.
- **Thu 5 Nov, 3:20 pm ET**: day-trade labs decide their overnight buys.
- **Thu 5 Nov, 4:30 pm ET**: daily health check (refreshes this page).
- **Fri 6 Nov**: weekly report.
- **Sun 8 Nov**: weekly research check.
- **Tue 1 Dec**: monthly rebalance for the stock-picking accounts.

_Market holidays are skipped automatically._

## More detail

- [health.json](health.json): the machine-readable version of this page
