# alpha-bot dashboard

_Updated Fri 13 Nov, 4:48 pm ET. Paper money only: no real money is at risk._

## Today (Fri 13 Nov)

_One line per account: what it did, what it holds now, how it moved, anything unusual, and its health._

- ⚠️ **Main: S&P 500 + risk dial**: No trades needed today. Holds SPY 79%, T-bills 20%, cash 1%. Today -0.6% (control -0.7%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot1/2026-11-13.md)
- ⚠️ **Recent-winner big stocks**: No trades needed today. Holds 76 positions; biggest TSLA 5%, MDT 5%, ACN 5%, cash 4%. Today -0.1% (control -0.7%). Health: ⚠️ More idle cash than the strategy intends; the bot is fixing it. [Today's report](reports/slot2/2026-11-13.md)
- ⚠️ **Quality big companies**: No trades needed today. Holds 50 positions; biggest TTD 3%, TPR 2%, BBY 2%, cash 3%. Today +0.2% (control -0.7%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot3/2026-11-13.md)
- ✅ **Day-trade lab 4**: Sold 64 shares of QQQ and some SPY at this morning's open (-$169 on the overnight hold); bought 62 shares of QQQ and some SPY at the close, to sell at the next open. Holds overnight: QQQ 42%, SPY 21%, cash 37%. Today -0.2% (control -0.7%). Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 3 orders didn't fill (or hasn't yet). Sold later than planned this morning (kept out of the cost study). Health: all good. [Today's report](reports/slot4/2026-11-13-pm.md)
- ⚠️ **Growth mix, 3x funds**: No trades needed today. Holds 5 positions; biggest SPY 60%, UPRO 17%, commodities 10%, cash 1%. Today -0.8% (control -0.7%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot5/2026-11-13.md)
- ⚠️ **Small and mid-size firms**: No trades needed today. Holds 99 positions; biggest PGNY 1%, GRDN 1%, RHLD 1%, cash 3%. Today -0.1% (control -0.7%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot6/2026-11-13.md)
- ✅ **Day-trade lab 7**: Sold 264 shares of long Treasuries (TLT) and some IWM at this morning's open (-$183 on the overnight hold); bought 341 shares of long Treasuries (TLT) and some IWM at the close, to sell at the next open. Holds overnight: long Treasuries 27%, IWM 27%, cash 46%. Today -0.2% (control -0.7%). Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 2 orders didn't fill (or hasn't yet). Sold later than planned this morning (kept out of the cost study). Health: all good. [Today's report](reports/slot7/2026-11-13-pm.md)
- ⚠️ **Balanced fund mix**: No trades needed today. Holds 4 positions; biggest SPY 47%, T-bills 39%, EFA 7%, cash 1%. Today -0.3% (control -0.7%). Health: ⚠️ Fill prices are worse than the backtest assumes; the bot is fixing it. [Today's report](reports/slot8/2026-11-13.md)
- ✅ **Control: plain S&P 500**: No trades needed today. Holds SPY 98%, cash 2%. Today -0.7%. Health: all good. [Today's report](reports/slot9/2026-11-13.md)

### What we learned today

- Day-trade labs: their 5 fills came in on average 0.6 basis points (0.01%) worse than the official auction price.
- Overnight round trips closed today: 5. Paper results were 35.9 bp below what the official auction prices alone would give (this gap is what the labs measure).
- Best day vs the control: Quality big companies (+0.94%); weakest: Growth mix, 3x funds (-0.14%). One day is noise; the weekly review looks at trends.

## 6 of 9 need attention ⚠️ (the bot is fixing it)

Nothing for you to do: each problem below already has an automatic fix running.

| | Account | Since start | vs S&P 500 |
|:-:|:--|--:|--:|
| ⚠️ | Main: S&P 500 + risk dial | -0.4% | -0.6% |
| ⚠️ | Recent-winner big stocks | -0.2% | -0.4% |
| ⚠️ | Quality big companies | -1.5% | -1.7% |
| ✅ | Day-trade lab 4 | +0.9% | — |
| ⚠️ | Growth mix, 3x funds | -4.1% | -4.3% |
| ⚠️ | Small and mid-size firms | +0.8% | +0.7% |
| ✅ | Day-trade lab 7 | -0.3% | — |
| ⚠️ | Balanced fund mix | -0.7% | -0.9% |
| ✅ | Control: plain S&P 500 | -0.3% | -0.4% |

_"vs S&P 500" is the account's return minus the S&P 500's over the same days. Blue line = the account, gray = the control account._

## The accounts

### ⚠️ Main: S&P 500 + risk dial (paper account 1)

![Trend for Main: S&P 500 + risk dial](dashboard/slot1.svg)

**Testing:** Holds the S&P 500 but moves part of the money to cash when markets get jumpy, aiming to fall less in a crash.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -0.4% |
| Paper broker's own figure | -0.4% |
| S&P 500, same days (with dividends) | +0.2% |
| vs control account | -0.1% |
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
| Since start (Fri 30 Oct) | -0.2% |
| Paper broker's own figure | -0.3% |
| S&P 500, same days (with dividends) | +0.2% |
| vs control account | +0.2% |
| Worst drop | -4.0% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** More idle cash than the strategy intends (+1 more): noted only; trading carries on.

**Paper vs a real account:** Includes $388 of dividends the paper broker didn't pay; 161 of 165 auction orders expired on paper (no real auction).

**Order fills:** 13 orders filled on average 48.9 cents per $100 worse than the official open price — above our 5-cent target; 26 fill(s) more than 25 cents off need a written explanation.

### ⚠️ Quality big companies (paper account 3)

![Trend for Quality big companies](dashboard/slot3.svg)

**Testing:** Holds the 50 most profitable, financially solid large US companies, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -1.5% |
| Paper broker's own figure | -1.6% |
| S&P 500, same days (with dividends) | +0.2% |
| vs control account | -1.2% |
| Worst drop | -5.0% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $272 of dividends the paper broker didn't pay; 60 of 60 auction orders expired on paper (no real auction).

**Order fills:** 2 orders filled on average 97.1 cents per $100 worse than the official open price — above our 5-cent target; 16 fill(s) more than 25 cents off need a written explanation.

### ✅ Day-trade lab 4 (paper account 4)

![Trend for Day-trade lab 4](dashboard/slot4.svg)

**Testing:** Buys QQQ, SPY at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | +0.9% |
| Paper broker's own figure | +0.9% |
| S&P 500, same days (with dividends) | — |
| vs control account | +0.4% |
| Worst drop | -1.1% |
| Status | ✅ healthy |

**Note:** +0.9% over 9 trading days.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $7.32 of fees a real account would pay; 14 of 14 auction orders expired on paper (no real auction).

### ⚠️ Growth mix, 3x funds (paper account 5)

![Trend for Growth mix, 3x funds](dashboard/slot5.svg)

**Testing:** The balanced fund mix below, turned up with 3x leveraged funds to aim for more growth at a set level of risk.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -4.1% |
| Paper broker's own figure | -4.1% |
| S&P 500, same days (with dividends) | +0.2% |
| vs control account | -3.8% |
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
| Since start (Fri 30 Oct) | +0.8% |
| Paper broker's own figure | +0.8% |
| S&P 500, same days (with dividends) | +0.2% |
| vs control account | +1.3% |
| Worst drop | -3.1% |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Fill prices are worse than the backtest assumes: noted only; trading carries on.

**Paper vs a real account:** Includes $234 of dividends the paper broker didn't pay; minus $0.06 of fees a real account would pay; 116 of 122 auction orders expired on paper (no real auction).

**Order fills:** 12 orders filled on average 57.5 cents per $100 worse than the official open price — above our 5-cent target; 39 fill(s) more than 25 cents off need a written explanation.

### ✅ Day-trade lab 7 (paper account 7)

![Trend for Day-trade lab 7](dashboard/slot7.svg)

**Testing:** Buys IWM, SPY, TLT at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | -0.3% |
| Paper broker's own figure | -0.2% |
| S&P 500, same days (with dividends) | — |
| vs control account | -0.7% |
| Worst drop | -1.1% |
| Status | ✅ healthy |

**Note:** -0.3% over 9 trading days.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; minus $8.58 of fees a real account would pay; 19 of 20 auction orders expired on paper (no real auction).

### ⚠️ Balanced fund mix (paper account 8)

![Trend for Balanced fund mix](dashboard/slot8.svg)

**Testing:** Spreads money across stocks, bonds, gold and commodities, each sized by how risky it is.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | -0.7% |
| Paper broker's own figure | -0.7% |
| S&P 500, same days (with dividends) | +0.2% |
| vs control account | -0.3% |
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
| Since start (Fri 30 Oct) | -0.3% |
| Paper broker's own figure | -0.3% |
| S&P 500, same days (with dividends) | +0.2% |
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

From the weekly review of Fri 6 Nov:

- **Question:** does monthly short-term momentum on large caps add anything after real fills (learning only; SB-3
- **Forward:** −1.79% vs SPY −3.01%, vs control **+2.46%**; max DD −3.50%. Sharpe n/a.
- **Range:** band −4.6%…+4.9%, week at ~p25: **inside**. Conditional: beta ≈ 1 book with ~4% cash, so +2.5% vs control
- **Cash drag alert (LOG, 5 days, cash 4.1% vs 1%):** diagnosed. 1.4 pp is **KVUE**: chosen at the 10-30 decision, but
- **Fill realism:** 161 of 165 auction orders expired (paper); fills came from the post-open pass. 26 fills > 25 bps

[Full review](https://github.com/jeffalopez/alpha-bot/blob/main/research/reviews/weekly_2026-11-06.md)

## GitHub Actions minutes

**1,396 of 2,000 (70%)** free minutes used this month.

On course for about **1,988** by month-end. Budget: 🔴 very tight: only trading and monitoring run.

28 non-essential job run(s) were skipped to stay free; trading and monitoring never are.

## Code version

Trading runs code version **184181e**, tested 0 day(s) ago (only versions that passed every check trade).
2 versions were used over the last few days (a newer tested version arrived).
Latest automatic code check (2026-11-13): passed (or had nothing new to check).

## Coming up

- **Mon 16 Nov, 8:50 am ET**: trading accounts send their orders for the market open.
- **Mon 16 Nov, 3:20 pm ET**: day-trade labs decide their overnight buys.
- **Mon 16 Nov, 4:30 pm ET**: daily health check (refreshes this page).
- **Fri 20 Nov**: weekly report.
- **Sun 15 Nov**: weekly research check.
- **Tue 1 Dec**: monthly rebalance for the stock-picking accounts.

_Market holidays are skipped automatically._

## More detail

- [Latest weekly report](reports/weekly/2026-11-13.md) (Fri 13 Nov)
- [health.json](health.json): the machine-readable version of this page
