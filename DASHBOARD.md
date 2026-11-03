# alpha-bot dashboard

_Updated Mon 2 Nov, 10:03 pm ET. Paper money only: no real money is at risk._

## Today (Mon 2 Nov)

_One line per account: what it did, what it holds now, how it moved, anything unusual, and its health._

- ✅ **Main: S&P 500 + risk dial**: First day: bought 124 shares of SPY; 1 of 2 orders filled in full. Holds SPY 96%, T-bills 3%, cash 1%. Today -0.9% (control -1.2%). 1 order didn't fill because the price opened outside the allowed range; retried next trading day. Some buys were trimmed to stay within its cash before the open; the rest was bought after the open, still within cash. Health: all good. [Today's report](reports/slot1/2026-11-02.md)
- ⚠️ **Recent-winner big stocks**: First day: bought 6 different holdings (biggest: 158 shares of ZTS); 3 of 76 orders filled in full. Holds 6 positions; biggest ZTS 1%, AWK 1%, UTHR 1%, cash 96%. Today +0.1% (control -1.2%). 3 orders only partly filled (the paper broker fills part of some opening orders); the rest is retried next trading day. 70 orders didn't fill because the price opened outside the allowed range; retried next trading day. Health: ⚠️ More idle cash than the strategy intends; the bot is fixing it. [Today's report](reports/slot2/2026-11-02.md)
- ⚠️ **Quality big companies**: Sent orders, but none filled. Holds 40 positions; biggest TPR 2%, DECK 2%, WMT 2%, cash 23%. Today -0.7% (control -1.2%). 50 orders didn't fill because the price opened outside the allowed range; retried next trading day. Some buys were trimmed to stay within its cash; the rest is bought next trading day. Health: ⚠️ Buys were cut to fit the account's buying power; the bot is fixing it. [Today's report](reports/slot3/2026-11-02.md)
- ⚠️ **Day-trade lab 4**: Placed orders to buy at the close, to sell at the next open. Holds only cash. Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 1 order didn't fill (or hasn't yet). Health: ⚠️ entry_not_filled; the bot is fixing it. [Today's report](reports/slot4/2026-11-02-pm.md)
- ⚠️ **Growth mix, 3x funds**: Sent orders, but none filled. Holds 5 positions; biggest UPRO 55%, SPY 15%, commodities 13%, cash 4%. Today -2.5% (control -1.2%). 5 orders didn't fill because the price opened outside the allowed range; retried next trading day. Some buys were trimmed to stay within its cash; the rest is bought next trading day. Health: ⚠️ Buys were cut to fit the account's buying power; the bot is fixing it. [Today's report](reports/slot5/2026-11-02.md)
- ⚠️ **Small and mid-size firms**: First day: bought 8 different holdings (biggest: 405 shares of M); 5 of 100 orders filled in full. Holds 89 positions; biggest LSCC 1%, CGAU 1%, YOU 1%, cash 14%. Today -1.1% (control -1.2%). 3 orders only partly filled (the paper broker fills part of some opening orders); the rest is retried next trading day. 92 orders didn't fill because the price opened outside the allowed range; retried next trading day. Some buys were trimmed to stay within its cash; the rest is bought next trading day. Health: ⚠️ Buys were cut to fit the account's buying power; the bot is fixing it. [Today's report](reports/slot6/2026-11-02.md)
- ⚠️ **Day-trade lab 7**: Bought 78 shares of IWM at the close, to sell at the next open. Holds overnight: IWM 22%, cash 78%. Day-trade lab: it buys at the close and sells the next morning, to learn what overnight trades really cost. 1 order only partly filled; the lab sells whatever it got at the next open. 1 order didn't fill (or hasn't yet). Health: ⚠️ entry_not_filled; the bot is fixing it. [Today's report](reports/slot7/2026-11-02-pm.md)
- ⚠️ **Balanced fund mix**: Sent orders, but none filled. Holds 4 positions; biggest SPY 59%, T-bills 27%, EFA 7%, cash 2%. Today -0.8% (control -1.2%). 4 orders didn't fill because the price opened outside the allowed range; retried next trading day. Some buys were trimmed to stay within its cash; the rest is bought next trading day. Health: ⚠️ Buys were cut to fit the account's buying power; the bot is fixing it. [Today's report](reports/slot8/2026-11-02.md)
- ⚠️ **Control: plain S&P 500**: Sent orders, but none filled. Holds SPY 98%, cash 2%. Today -1.2%. 1 order didn't fill because the price opened outside the allowed range; retried next trading day. Some buys were trimmed to stay within its cash; the rest is bought next trading day. Health: ⚠️ Buys were cut to fit the account's buying power; the bot is fixing it. [Today's report](reports/slot9/2026-11-02.md)

### What we learned today

- First trading day: the accounts bought their starting positions, so today's change is mostly the market plus the cost of getting in. The daily numbers mean more from here on.
- Day-trade labs: their 1 fill came in on average 2.9 basis points (0.03%) better than the official auction price.
- Orders: 9 of 238 filled in full across the trading accounts (6 partly, 223 not at all; retried next trading day). 5 accounts had buys trimmed to stay within cash (topped up next day).
- Best day vs the control: Recent-winner big stocks (+1.31%); weakest: Growth mix, 3x funds (-1.26%). One day is noise; the weekly review looks at trends.

## 8 of 9 need attention ⚠️ (the bot is fixing it)

Nothing for you to do: each problem below already has an automatic fix running.

| | Account | Since start | vs S&P 500 |
|:-:|:--|--:|--:|
| ✅ | Main: S&P 500 + risk dial | +0.0% | +0.0% |
| ⚠️ | Recent-winner big stocks | +0.0% | +0.0% |
| ⚠️ | Quality big companies | +0.0% | +0.0% |
| ⚠️ | Day-trade lab 4 | — | — |
| ⚠️ | Growth mix, 3x funds | +0.0% | +0.0% |
| ⚠️ | Small and mid-size firms | +0.0% | +0.0% |
| ⚠️ | Day-trade lab 7 | — | — |
| ⚠️ | Balanced fund mix | +0.0% | +0.0% |
| ⚠️ | Control: plain S&P 500 | +0.0% | +0.0% |

_"vs S&P 500" is the account's return minus the S&P 500's over the same days. Blue line = the account, gray = the control account._

## The accounts

### ✅ Main: S&P 500 + risk dial (paper account 1)

**Testing:** Holds the S&P 500 but moves part of the money to cash when markets get jumpy, aiming to fall less in a crash.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.0% |
| S&P 500, same days | +0.0% |
| vs control account | — |
| Worst drop | — |
| Status | ✅ healthy |

**Note:** First day: nothing to judge yet.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 1 of 1 auction orders expired on paper (no real auction).

### ⚠️ Recent-winner big stocks (paper account 2)

**Testing:** Buys the large US stocks that rose most last month on heavy trading, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.0% |
| S&P 500, same days | +0.0% |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** More idle cash than the strategy intends: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 70 of 70 auction orders expired on paper (no real auction).

### ⚠️ Quality big companies (paper account 3)

**Testing:** Holds the 50 most profitable, financially solid large US companies, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.0% |
| S&P 500, same days | +0.0% |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Buys were cut to fit the account's buying power (+1 more): noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 50 of 50 auction orders expired on paper (no real auction).

### ⚠️ Day-trade lab 4 (paper account 4)

**Testing:** Buys QQQ, SPY at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** entry_not_filled: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 1 of 1 auction orders expired on paper (no real auction).

### ⚠️ Growth mix, 3x funds (paper account 5)

**Testing:** The balanced fund mix below, turned up with 3x leveraged funds to aim for more growth at a set level of risk.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.0% |
| S&P 500, same days | +0.0% |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Buys were cut to fit the account's buying power (+1 more): noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 5 of 5 auction orders expired on paper (no real auction).

### ⚠️ Small and mid-size firms (paper account 6)

**Testing:** Holds 100 smaller US companies picked by six signals, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.0% |
| S&P 500, same days | +0.0% |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Buys were cut to fit the account's buying power (+1 more): noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 92 of 92 auction orders expired on paper (no real auction).

### ⚠️ Day-trade lab 7 (paper account 7)

**Testing:** Buys IWM, SPY, TLT at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start (Mon 2 Nov) | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** entry_not_filled: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 2 of 2 auction orders expired on paper (no real auction).

### ⚠️ Balanced fund mix (paper account 8)

**Testing:** Spreads money across stocks, bonds, gold and commodities, each sized by how risky it is.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.0% |
| S&P 500, same days | +0.0% |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Buys were cut to fit the account's buying power: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 4 of 4 auction orders expired on paper (no real auction).

### ⚠️ Control: plain S&P 500 (paper account 9)

**Testing:** The measuring stick: just holds the S&P 500 through the same machinery, so every other account can be compared with it.

| Measure | Value |
|:--|--:|
| Since start (Fri 30 Oct) | +0.0% |
| S&P 500, same days | +0.0% |
| vs control account | (is the control) |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** Buys were cut to fit the account's buying power: noted only; trading carries on.

**Paper vs a real account:** Includes $0.00 of dividends the paper broker didn't pay; 1 of 1 auction orders expired on paper (no real auction).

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

**586 of 2,000 (29%)** free minutes used this month.

On course for about **1,477** by month-end. Budget: 🟢 fine.

7 non-essential job run(s) were skipped to stay free; trading and monitoring never are.

## Code version

Trading runs code version **0125808**, tested 0 day(s) ago (only versions that passed every check trade).
2 versions were used over the last few days (a newer tested version arrived).
Latest automatic code check (2026-11-02): passed (or had nothing new to check).

## Coming up

- **Tue 3 Nov, 8:50 am ET**: trading accounts send their orders for the market open.
- **Tue 3 Nov, 3:20 pm ET**: day-trade labs decide their overnight buys.
- **Tue 3 Nov, 4:30 pm ET**: daily health check (refreshes this page).
- **Fri 6 Nov**: weekly report.
- **Sun 8 Nov**: weekly research check.
- **Tue 1 Dec**: monthly rebalance for the stock-picking accounts.

_Market holidays are skipped automatically._

## More detail

- [health.json](health.json): the machine-readable version of this page
