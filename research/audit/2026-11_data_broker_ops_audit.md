# Research audit 2026-11: data, broker and ops notes

**Date:** 2026-11-01 · **Auditor:** Claude (independent audit pass) · **Re-verify by:** 2027-02-28

## Summary in plain English

1. Nothing found blocks Monday's (2026-11-02) first paper orders. The order times, order types and
   data requests the bot uses match Alpaca's own documentation, and the clock and calendar checks agree.
2. Paper trading fills "market-on-open" orders at the first quote and cancels them 30 seconds after the
   open, sometimes after a partial fill. Expect early paper fills to look noisier than the backtest. That's
   the simulator, not a bug.
3. Two research facts were wrong because Alpaca's data has changed: old tickers FB and SIVB now *do* return
   price history. A third: the free IEX feed only goes back to Nov 2018, not 2016. The code already copes.
4. One safety gap is worth fixing soon: the evening monitor's "cancel leftover orders" step would also
   cancel that morning's orders if it were ever run before the open. Only the schedule prevents that today.
5. Ten sections, 73 claims graded: 26 A, 27 B, 12 C, 5 ERR, and 3 internal results that weren't re-run.
   Six corrections in total, no code changes, 5 code follow-ups logged in ISSUES.md.

Grades: **A** = primary docs and an empirical probe agree · **B** = primary docs only · **C** =
forum, blog, secondary source or unverifiable · **ERR** = wrong, corrected in RESEARCH.md.

Probes (all read-only, slot1 paper keys, 2026-11-01 ~14:15 ET): `/v2/account`, `/v2/account/configurations`,
`/v2/clock`, `/v2/calendar` (Nov–Dec 2026), `/v2/assets/{SPY,BIL,QQQ,TQQQ,UPRO,SSO}`,
`/v2/assets?status=inactive`, `/v2/orders` (list), `/v2/stocks/bars` (SIP/IEX, raw/all), latest trade. SEC:
8 requests with the declared UA (daily-index `index.json` + 3 HEADs, companyfacts AAPL, insider data-set
page, `company_tickers.json`, one deliberate no-UA request). No orders were submitted or canceled.

## Risks for Monday 2026-11-02 (first execute runs)

| # | Risk | Likelihood | Effect | What already covers it |
|---|---|---|---|---|
| 1 | The pre-market fractional `day` **limit** leg is rejected | Low (docs allow fractional limits with `day`; assets are `fractionable`) | That leg doesn't trade; the run alerts | Repair retries next run; `order_style: opg_whole` turns it off |
| 2 | Paper OPG **partial fill**, then canceled 30 s after the open | ~10% per order (staff: random) | Leg incomplete; logged as a "collar miss" | Expected positions use `filled_qty` (`live.py:809`), so no false reconciliation halt. Repair retries (≤ 3) |
| 3 | Paper OPG fills at the opening *quote*, not the auction print | Certain on paper | Shadow-test noise of a few cents per share | G3 shadow test; not a live cost |
| 4 | DST ended 2026-11-01 | n/a | Cron 12:50/13:50 UTC = **07:50/08:50 EST**, both inside the `[06:00, 09:25)` window | Engine reads the broker clock in America/New_York; calendar probe: 11-02 open 09:30, close 16:00 |
| 5 | A monitor or fallback run with `write` **before the open** cancels the morning's orders | Very low (scheduled 16:30 ET) | That day's legs are canceled | Nothing in code; ISSUES Needs review #1 |
| 6 | Oversell opens a short (paper `shorting_enabled: true`) | Very low | Short position | Pre-trade validation (no shorts); broker backstop proposed (Needs review #2) |
| 7 | GitHub cron delay pushes the 08:50 run past 09:25 | Low | That run no-ops | 07:50 EST run is the primary in winter; local fallback runner (09:12–09:24) |

The other fact checked in code: limit prices are rounded to 2 decimals (≥ $1) or 4 (< $1)
(`alpaca_broker.py:137-140`), so the sub-penny rule can't reject them whether or not it applies.
`client_order_id`s are ≤ ~60 chars against Alpaca's documented 128.

## Claims by section

### Alpaca paper trading: keys and simulation limits
| Claim | Grade | Note |
|---|---|---|
| Separate paper vs live keys; paper endpoint; new account needs new keys | B | Docs |
| Fills only when marketable; ~10% random partials; quantity not checked vs NBBO | B | Docs |
| No dividends, market impact, latency slippage, or regulatory fees | B | Docs |
| Paper-only accounts get IEX data | B | Docs |
| Create/delete accounts instead of reset; $100k default | B | Docs |
| 3 paper accounts per login | C | Forum only; consistent with 3 logins × 3 slots |
| "slots 4–5 under a second login" | ERR | Now 4–6 (2nd login) and 7–9 (3rd); fixed |
| Margin multiplier 4; shorting enabled; `no_shorting` false; fractional enabled | A | Probe (new) |
| Paper OPG = market at opening quote, canceled 30 s after open, random partials | C | Alpaca staff forum 2024 (new) |

### Alpaca order types (OPG, fractional, client ids)
| Claim | Grade | Note |
|---|---|---|
| OPG rejected 09:28–19:00 ET; after 19:00 queued for next open; unfilled canceled | B | Verbatim docs |
| CLS rejected 15:50–19:00 ET | B | Verbatim docs |
| OPG/CLS cutoffs on early-close days | C | Not documented; the lab skips early closes (`daylab.py:192-207`) |
| 2026 early closes 11-27 and 12-24 (13:00) | A | Calendar probe |
| Fractional/notional: `day` only, market/limit/stop/stop-limit | B | Orders and fractional docs |
| Pre-market fractional `day` limit accepted | C | Unverified until 2026-11-02 |
| Outside-hours fractional sell sequences (notional after sell rejected) | B | **Missing before**; added |
| `client_order_id` ≤ 128 chars | B | API reference (was "from memory") |
| Duplicate id → 422 "must be unique" | C | Not in docs |
| Fetch by client id (`/orders:by_client_order_id`) | B | Docs |
| SIP bars with `end` = today → 403 | A | Probe, even on a Sunday |
| `Sort` in `alpaca.common.enums` (alpaca-py 0.44) | A | Import check |
| TXSE crash in `get_all_assets` | A | 0.44 `AssetExchange` has no TXSE |
| Margin multiplier 4; engine uses `non_marginable_buying_power` | A | Probe + code |

Code assumptions checked: `live.py:154` `window_end=09:25` (< 09:28 ✓); `live.py:649-656` re-checks the
clock before submitting ✓; `daylab.py:134` OPG cutoff open − 3 = 09:27 ✓; `ops/fallback.py:27-30` 09:24 / 15:48
✓; `alpaca_broker.py:130-133` refuses fractional `opg`/`cls` ✓; `rebalance.py:145-201` splits whole OPG plus
fractional `day`, drops < $1 ✓; `fake.py:134` mirrors the whole-share-only rule ✓.

### Alpaca market data plans
| Claim | Grade | Note |
|---|---|---|
| Basic free; IEX real time; 30 ws symbols; 200 hist calls/min | A | Docs + `X-Ratelimit-Limit: 200` |
| SIP only if > 15 min old; error otherwise | A | Docs + 403 "subscription does not permit querying recent SIP data" |
| Algo Trader Plus $99/mo, all exchanges, 10,000/min | B | Docs |
| History "since 2016" | A for SIP / **ERR for IEX** | IEX daily bars start 2018-11-01 |
| IEX ≈ 2.5% of volume | C | SPY 2026-10-30: 3.2% (2.47M / 77.9M) |
| Free data fine for daily bars | A | The daily SIP bar for t is available pre-open |

### Alpaca historical universe data
| Claim | Grade | Note |
|---|---|---|
| SIP history starts 2016-01-04 | A | Probe |
| Delisted tickers have bars (TWTR, FRC, SIVB, CELG…) | A | Probe: TWTR to 2022-10-27, CELG to 2019-11-20 |
| Inactive list ~19.2k, ~2.9k listed; missing TWTR, ATVI, CTXS, SIVB, FRC, ANTM | A | 19,160 / 2,883 |
| One bad symbol fails the batch with 400 | A | `invalid symbol: CA_DELISTED` |
| FB raw returns nothing | **ERR** | FB raw now = Facebook 2016–2022-06 + ProShares ETF; dedup in `universe.py:231-238` handles it |
| Filler zero-volume bars, ticker reuse, bad spin-off adjustments | B (internal) | Our own build findings; not re-run |
| Build stats | internal | Not re-run |

### Survivorship: does Alpaca have delisted stocks?
| Claim | Grade | Note |
|---|---|---|
| Inactive list incomplete (same names) | A | Probe |
| SIVB last bar 2023-03-09 at $106 | A | Probe |
| SIVB raw returns nothing; SIVBQ holds the history | **ERR** | Both return the same 1,808 bars now; `TICKERQ` fallback still harmless |
| EDGAR Form 3/4/5 SUBMISSION ticker-by-date, coverage 98–99% | internal | Our own measurement |
| 8-K item codes 1.03 / 5.01 | B | SEC Form 8-K |
| Banks filing with FDIC/Fed not in EDGAR (FRC, SBNY) | B | Consistent with Section 12(i); not re-probed |

### SEC EDGAR free fundamentals and insider data
| Claim | Grade | Note |
|---|---|---|
| companyfacts URL, 10-digit CIK, no key | A | Probe |
| UA required (403 without); 10 req/s | A | Probe 403 + SEC page |
| Facts carry `accn/form/filed`, one row per filing | A | Fields present |
| `filed` has no time → 1-day lag | B | Code `edgar.py:424-441` lag_days=1 ✓ |
| **After-17:30 submissions dated next business day; Forms 3/4/5 cutoff 22:00** | B | **Added** |
| Daily index posted ~22:00 ET | A | last-modified 02:01 GMT = 22:01 EDT on 3 days |
| Submissions JSON "about the last 1,000" | ERR (minor) | "at least 1 year or 1,000, whichever is more" |
| Insider zip URL move in 2026q2 | A | 2026q1 old path, 2026q2+ new path |
| XOM → CIK 2115436 | A | `company_tickers.json` |
| ACCEPTANCE-DATETIME Eastern vs JSON UTC | B (internal) | Our own check on one filing |
| Bulk ZIPs nightly ~03:00 ET; API < 1 min latency | B | SEC API page (new) |
| Bulk numeric rounding, 10b5-1 flag from ~Apr 2023 | B | Readme; internal check |

### Long price history (pre-2016)
| Claim | Grade | Note |
|---|---|---|
| Yahoo chart API works without a key, SPY from 1993-01-29 | A | 8,497 bars, 136 dividends |
| FRED DTB3 CSV without a key | A | Probe |
| Stooq blocked by a JS challenge | A | Probe |
| Tiingo free limits | C | Third-party |
| Yahoo terms (personal use) | C | Secondary summaries |
| Alpaca BIL reverse split, SPY missed dividends, XLF spin-off | internal/A | Our own cross-validation; fixes in code |
| SIP daily close includes post-close prints | C | Plausible, unconfirmed |

### Live readiness: fees, GitHub, small accounts
| Claim | Grade | Note |
|---|---|---|
| SEC Section 31 $20.60/$1M | B | Effective 2026-04-04 (was $0.00 before) |
| FINRA TAF 2026 $0.000195, cap $9.79; 2027 $0.000232 / $11.61 | B | FINRA schedule |
| Alpaca rounds fees up; per-order vs per-day unknown | B (refined) | Charged EOD per trading day, rounding on the total → per-order modeling is conservative |
| Env secrets on private repos need Pro/Team/Enterprise; reviewers/wait timers public-only on Free/Pro/Team | B | Verbatim |
| GitHub Pro $4/mo | C | Not on github.com/pricing; Team $4/user/mo is (B) |
| Free = $12/mo compute ≈ 2,000 Linux 2-core min; Pro $18 ≈ 3,000 | B | New dollar-based billing |
| No payment method → usage blocked at cap; resets each billing cycle | B | Billing cycle start not confirmed as the 1st (`ops/budget.py` assumes the UTC calendar month) |
| Small-account drag, collar stats | internal | Not re-run |

### Broker choice
| Claim | Grade | Note |
|---|---|---|
| Alpaca ~200 calls/min | A | Header |
| Paper no dividends | B | Docs |
| IBKR / Tradier features and prices | C | Rankings; not decision-critical |

### Reference: "Investing 101" deck
| Claim | Grade | Note |
|---|---|---|
| Six-step method summary | C | Source file no longer at `~/Downloads`; "six steps" listed seven items (fixed) |

## Errors corrected in RESEARCH.md
1. FB raw bars "return nothing" → they return Facebook history plus the new ETF (Alpaca universe section).
2. SIVB raw "returns nothing" → it returns the full history (Survivorship section).
3. History "since 2016" applies to SIP only; IEX starts 2018-11-01 (Market data section).
4. Submissions JSON depth: "≥ 1 year or 1,000 filings" (EDGAR section).
5. Paper slots "4–5" → 4–6 and 7–9 (Paper trading section).
6. Investing 101: "six steps" → six steps plus risk rules.

Additions: the outside-hours fractional sell-sequence rule; the SEC 17:30 / 22:00 dissemination cutoffs; how
paper simulates OPG; paper shorting is enabled; client id ≤ 128 (docs); Alpaca's EOD fee charging; GitHub's
dollar-based Actions allowance.

## Code follow-ups (ISSUES.md → Known Bugs → "Needs review: research audit 2026-11")
1. `monitor/heartbeat.py:104-110`: cancel only after today's close, not whenever `!is_open`.
2. Paper `no_shorting=true` broker backstop (account setting; the main session decides).
3. `execution/live.py:869-884`: separate paper partial fills from real collar misses in the alert.
4. `execution/alpaca_broker.py:150`: unverified duplicate-id text and `and`/`or` precedence (low).
5. Keep the fractional leg qty-based, never `notional`.

## Sources
[Orders at Alpaca](https://docs.alpaca.markets/docs/orders-at-alpaca) ·
[Fractional trading](https://docs.alpaca.markets/docs/fractional-trading) ·
[POST /v2/orders](https://docs.alpaca.markets/reference/postorder) ·
[Paper trading](https://docs.alpaca.markets/docs/paper-trading) ·
[Market data plans](https://docs.alpaca.markets/docs/about-market-data-api) ·
[Regulatory fees](https://docs.alpaca.markets/us/docs/regulatory-fees) ·
[Forum: paper OPG partials, 30 s cancel (staff)](https://forum.alpaca.markets/t/recently-seeing-partial-fills-on-market-opg-order-s-p500-stocks/13906) ·
[SEC: Accessing EDGAR data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) ·
[SEC: EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) ·
[SEC fee advisory 2026-2](https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2) ·
[FINRA TAF schedule](https://www.finra.org/rules-guidance/rule-filings/sr-finra-2024-019/fee-adjustment-schedule) ·
[GitHub environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) ·
[GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) ·
[GitHub plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans)
