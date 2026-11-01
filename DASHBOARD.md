# alpha-bot dashboard

_Updated Sun 1 Nov, 3:33 pm ET. Paper money only: no real money is at risk._

## 7 of 9 need attention ⚠️ (the bot is fixing it)

Nothing for you to do: each problem below already has an automatic fix running.

| | Account | Since start | vs S&P 500 |
|:-:|:--|--:|--:|
| ⚠️ | Main: S&P 500 + risk dial | — | — |
| ⚠️ | Recent-winner big stocks | — | — |
| ⚠️ | Quality big companies | — | — |
| ✅ | Day-trade lab 4 | — | — |
| ⚠️ | Growth mix, 3x funds | — | — |
| ⚠️ | Small and mid-size firms | — | — |
| ⏳ | Day-trade lab 7 | — | — |
| ⚠️ | Balanced fund mix | — | — |
| ⚠️ | Control: plain S&P 500 | — | — |

_"vs S&P 500" is the account's return minus the S&P 500's over the same days. Blue line = the account, gray = the control account._

## The accounts

### ⚠️ Main: S&P 500 + risk dial (paper account 1)

**Testing:** Holds the S&P 500 but moves part of the money to cash when markets get jumpy, aiming to fall less in a crash.

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** The offline test suite failed in the monitor's self-test: today's trades are skipped until it clears; the bot retries on its own.

### ⚠️ Recent-winner big stocks (paper account 2)

**Testing:** Buys the large US stocks that rose most last month on heavy trading, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** The offline test suite failed in the monitor's self-test: today's trades are skipped until it clears; the bot retries on its own.

### ⚠️ Quality big companies (paper account 3)

**Testing:** Holds the 50 most profitable, financially solid large US companies, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** The offline test suite failed in the monitor's self-test: today's trades are skipped until it clears; the bot retries on its own.

### ✅ Day-trade lab 4 (paper account 4)

**Testing:** Buys QQQ, SPY at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ✅ healthy |

**Note:** No trading results yet.

### ⚠️ Growth mix, 3x funds (paper account 5)

**Testing:** The balanced fund mix below, turned up with 3x leveraged funds to aim for more growth at a set level of risk.

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** The offline test suite failed in the monitor's self-test: today's trades are skipped until it clears; the bot retries on its own.

### ⚠️ Small and mid-size firms (paper account 6)

**Testing:** Holds 100 smaller US companies picked by six signals, rebalanced monthly (learning test: it missed its research bar).

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** The offline test suite failed in the monitor's self-test: today's trades are skipped until it clears; the bot retries on its own.

### ⏳ Day-trade lab 7 (paper account 7)

**Testing:** Buys IWM, SPY, TLT at the close and sells at the next open, to learn what real overnight trades cost (learning track, never promoted).

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⏳ not started yet |

**Note:** Starts trading Mon 2 Nov.

### ⚠️ Balanced fund mix (paper account 8)

**Testing:** Spreads money across stocks, bonds, gold and commodities, each sized by how risky it is.

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | — |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** The offline test suite failed in the monitor's self-test: today's trades are skipped until it clears; the bot retries on its own.

### ⚠️ Control: plain S&P 500 (paper account 9)

**Testing:** The measuring stick: just holds the S&P 500 through the same machinery, so every other account can be compared with it.

| Measure | Value |
|:--|--:|
| Since start | — |
| S&P 500, same days | — |
| vs control account | (is the control) |
| Worst drop | — |
| Status | ⚠️ needs attention (being fixed) |

**Note:** The offline test suite failed in the monitor's self-test: today's trades are skipped until it clears; the bot retries on its own.

## What the bot learned this week

No weekly review yet. The bot writes one each weekend once the accounts have traded for a week.

## GitHub Actions minutes

**201 of 2,000** free minutes used this month (10%).

On course for about **1,426** by month-end. Budget: 🟢 fine.

## Coming up

- **Mon 2 Nov, 8:50 am ET**: trading accounts send their orders for the market open.
- **Mon 2 Nov, 3:20 pm ET**: day-trade labs decide their overnight buys.
- **Mon 2 Nov, 4:30 pm ET**: daily health check (refreshes this page).
- **Fri 6 Nov**: weekly report.
- **Sun 8 Nov**: weekly research check.
- **Mon 2 Nov**: monthly rebalance for the stock-picking accounts.

_Market holidays are skipped automatically._

## More detail

- [health.json](health.json): the machine-readable version of this page
