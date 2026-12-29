# Broker, Alpaca facts and live readiness

> **Last reviewed:** 2026-11-02 (auction cutoffs, calendar; GitHub schedule reliability; paper CLS + late `day` orders; paper vs live differences) · **Re-verify by:** 2027-01-31 (fees, paper limits, data plans, PDT, GitHub features); 2027-04-30 (order types)
> **Grade summary:** A for facts verified on Alpaca/FINRA/SEC docs plus read-only probes; B/C flagged inline
> **Related slots:** all slots (execution); GO_LIVE gate G8 reads these dates
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Broker choice", "Alpaca paper trading", "Alpaca order types", "Alpaca market data plans", "Pattern Day Trader (PDT) rule status" and "Live readiness".

## Broker choice: Alpaca vs IBKR vs Tradier

**Researched:** 2026-10-31 · **Re-verify by:** 2027-01-31 · **Decision:** Alpaca (see ISSUES.md)

- **Alpaca:** an API-first broker with commission-free US stocks and ETFs. Paper trading is
  free and uses the same API as live; you switch by changing the API keys and endpoint.
  The official Python SDK is `alpaca-py`. The free tier allows about 200 API calls per
  minute. Paper accounts do **not** simulate dividends, which matters when comparing
  against SPY total return.
- **Interactive Brokers:** the broadest API, covering 150+ markets (stocks, options,
  futures, FX). The downside is that it needs the TWS desktop app or IB Gateway running
  for its session-based authentication, which is clunkier for a bot.
- **Tradier:** focused on options, with a subscription model (about $10/month for API
  access, $0.35 per options contract). Pricing varies by source.
- **Conclusion:** Alpaca is the best fit for a Python bot that starts with paper trading.
  IBKR is the upgrade path if we ever need futures, FX, or international markets. The
  broker sits behind the `Broker` interface, so switching later is contained.
- **Caveat:** many "best broker" rankings earn affiliate fees, so we relied on official
  docs where possible.
- **Trading API rate limit (re-checked 2026-11-01, re-verify by 2027-05-01):** **200 requests/min per account**,
  shared by every trading endpoint (orders, account, positions, lookups); a paid data plan doesn't raise it
  (staff, forum 2024-05-02). Read-only probe from the Mac with slot6's paper keys: `X-RateLimit-Limit: 200` on
  `/v2/account`, `/v2/positions`, `/v2/orders`, by-client-id; **`/v2/clock` has its own 1000** bucket;
  `X-RateLimit-Reset` ≈ now + 1 s (refills continuously); a 404 by-client-id lookup didn't decrement `Remaining`;
  no `Retry-After`. Latency ~85 ms warm (first call 350 ms, TLS). Over the limit: HTTP 429 (code 42910000). The
  current docs' rate-limit page covers only the Broker API (back off with jitter until `X-RateLimit-Reset`).
  *Implication:* `AlpacaBroker` paces to ≤ 170/rolling minute and backs off with jitter; a 100-order OPG run is
  ~117 requests (11 clock, 100 POST, 2 list) and ~35 s at 150-400 ms/call (ISSUES.md Done, 2026-11-02).
- **Audit 2026-11-01:** Alpaca's 200 calls/min is **A** (rate-limit header on the trading API). No
  dividends in paper is **B**. The IBKR and Tradier details are **C** (rankings only). They don't drive
  any code, so no recheck was needed.

Sources: [Alpaca paper trading docs](https://docs.alpaca.markets/us/docs/paper-trading) ·
[Alpaca rate limits (Broker API)](https://docs.alpaca.markets/docs/rate-limits) ·
[forum: 429 when creating orders (staff, 2024-05-02)](https://forum.alpaca.markets/t/429-rate-limit-exceeded-when-creating-orders/14120) ·
[deprecated v2 docs: 200/min per key](https://alpaca.markets/deprecated/docs/api-documentation/api-v2) ·
[Alpaca Trading API](https://docs.alpaca.markets/us/docs/trading-api) ·
[alpaca-py](https://alpaca.markets/sdks/python/trading.html) ·
[broker-insight comparison](https://broker-insight.com/blog/best-brokers-for-algorithmic-trading) ·
[BrokerChooser algo brokers](https://brokerchooser.com/best-brokers/best-brokers-for-algo-trading) ·
[algodataindex](https://algodataindex.com/best/best-broker-api-for-algo-trading/)

## Alpaca paper trading: keys and simulation limits

**Researched:** 2026-10-31 · **Re-verify by:** 2027-01-31

- Paper and live accounts have **separate API keys**, and every new paper account needs
  its own keys. The paper endpoint is `https://paper-api.alpaca.markets`;
  `alpaca-py`'s `paper=True` sets it for you.
- **How fills differ from reality:** orders fill only when marketable. About 10% of fills
  are randomly partial. Paper does **not** model market impact, latency slippage, queue
  position, price improvement, regulatory fees, or **dividends**. Paper-only accounts
  get IEX data only. *Implication:* our own backtester must add slippage and fees, and
  we compare paper results against SPY *price* return, or we add dividends back
  ourselves.
- To reset, create a new paper account from the account-number menu, or delete one under
  Account Settings.
- **Limit: 3 paper accounts per login** (plus 1 live), per an Alpaca staff forum answer.
  There's no official help page for it, so check in the dashboard. Separate logins could get more,
  and Alpaca staff say that's allowed. Initially we kept to 3 slots; on 2026-11-01 Jeff added
  slots 4–6 and 7–9 under a second and third login. (Researched 2026-10-31. Sources: [forum: 3 paper + 1 live](https://forum.alpaca.markets/t/live-trading-accounts/11141),
  [forum: more accounts request](https://forum.alpaca.markets/t/feature-request-more-paper-trading-accounts/18125))
- **Audit 2026-11-01** (A = docs + probe, B = docs, C = forum/unverified): keys, fill rules, partials,
  no dividends or fees, IEX-only: **B** (no dividends **A** for the docs, re-fetched 2026-11-02; full list: "Paper vs live" below). Account limit: **C**. Probe (**A**): `shorting_enabled` true and
  config `no_shorting` false, so only our own validation blocks a short. **Paper OPG (C, Alpaca staff,
  2024):** there's no auction. It fills like a market order at the opening *quote* (buy at ask, sell at bid),
  random partials apply, and the rest is **canceled 30 s after the open**. Expect shadow-test noise and
  partial legs. ([forum](https://forum.alpaca.markets/t/recently-seeing-partial-fills-on-market-opg-order-s-p500-stocks/13906))
- **Paper OPG LIMIT fill rate, first execute day (A, read-only probe 2026-11-02 ~10:45 ET, `/v2/orders` of every
  slot + the day's IEX daily bar; SIP isn't available same-day on the free plan, so "open" = IEX open).** The
  forum claim above is wrong for **limit**-on-open orders: of **238 OPG limit buys** (collar ±2%, slot5 ±5%,
  around Friday's close) only **9 filled (3.8%)**; **229 expired (96.2%)**, 6 of them after a partial fill.
  Of the 223 that expired with nothing filled, **199 (89%) had the day's open INSIDE their limit** (a real
  auction would have filled them), 23 outside, 1 without an IEX bar. They expired 09:30–09:33 ET.
  By slot (filled / expired; zero-fill expired with open inside the limit): slot1 1/1 (1), slot2 3/73 (64 of 70),
  slot3 0/50 (46 of 50), slot5 0/5 (4 of 4 with a bar), slot6 5/95 (79 of 92), slot8 0/4 (4), slot9 0/1 (1).
  The post-open `day` limits (`-bp`, collared around the prior close, sent ~09:45 ET) did fill: slot1 2/2,
  slot5 5/5, slot8 4/4, slot9 1/1, slot3 39/50 and slot6 69/94 by 10:45 ET (the rest still open: price above
  the limit). Labs (slot4/7) sent no OPG orders (no positions before Monday's close); their first OPG exit is
  Tue 11-03 (market-on-open, not a limit; unverified whether paper expires those too).
  *Implication:* on paper, an OPG limit leg is effectively a coin that comes up "expired" ~96% of the time; the
  engine's post-open pass (`execution/postopen.py`, generalized 2026-11-03) now completes EVERY unfilled leg the
  same morning with collared `day` limits (sells first, never borrow, never chase a gap beyond the original
  collar), and the day lab's 09:45 repair sells an expired OPG exit at market (`opg_unfilled_exit`, info). This is
  a **paper-execution artifact, not a strategy result**: the simulators keep modeling a real auction (fill at the
  official open when inside the limit), so paper-vs-simulator tracking error now includes ~15 minutes of
  post-open drift on most legs; read GO_LIVE G3 and the forward exam with that in mind. A live account has a
  real auction (re-verify fill rate on the first live day). Re-verify by 2027-01-31.

- **Paper CLS (closing "auction") and late `day` orders (researched 2026-11-02 evening: RESEARCH.md had OPG only;
  fresh fetch of Alpaca's docs + forum, plus the labs' own orders) · Re-verify by 2027-01-31:**
  - **Observed (A, read-only `/v2/orders` of slots 4/7, Mon 2026-11-02):** the labs' first entries, `market`/TIF `cls`
    sent 15:24 ET: slot4 QQQ 43 sh **expired, 0 filled**; slot7 TLT 365 sh **expired, 0 filled**; IWM 106 sh expired
    after **78 filled @ 279.06**. A real closing cross fills market-on-close buys of these ETFs in full.
  - **How paper fills CLS (B: Alpaca staff, forum 2026-06-24 + 2021-05/10):** paper "treats these simply like market
    orders placed at the close", filling "at the current bid [ask for a buy] exactly like any other market order", NOT
    at the official closing price; paper adds random partial fills on purpose and "in the case of an order placed at
    market close, they may expire" (the same user: identical MOC logic filled 100% live, partially + expired ~16:00:02
    on paper). Staff (2021): paper "doesn't simulate MOO and MOC orders", better simulation "on our roadmap".
    Our Monday 0-fill expiries are worse than "random partials"; either way **a paper CLS fill measures Alpaca's
    simulator, not the auction** (same conclusion as paper OPG above).
  - **Paper `day` orders (A for what the docs say):** "all orders submitted in paper trading will be matched against
    the best available current market price (NBBO)"; a buy limit fills once it is ≥ the ask; partials "a random size
    10% of the time" and the rest "re-evaluated for a subsequent fill" while still marketable; quantity is not checked
    against NBBO size. A `day` order is live until the close: "If unfilled after the closing auction, it is
    automatically canceled"; submitted after 16:00 (no extended hours) it queues for the next day. Alpaca states **no
    cutoff for `day` orders before 16:00** (only CLS: "submitted after 3:50pm but before 7:00pm ET will be rejected").
    Whether a 15:52 marketable paper limit fills at once: expected from the NBBO rule (B); first real check Tue 11-03.
  - **Cancelling a CLS order after 15:50 (C for Alpaca, B for exchanges):** Alpaca's docs say nothing. NYSE: no MOC/LOC
    cancel after 15:50 (SEC filings); Nasdaq: no cancel/modify after 15:50 (closing-cross FAQ; an SEC release says
    15:55); forum users report after-hours cancels stuck in `pending_cancel`. So "CLS, then top up with a `day` order
    if it looks unfilled" could buy twice (CLS fill + top-up); rejected.
  - *Implication (implemented 2026-11-03, execution venue only):* on PAPER the labs send the same decision as ONE
    marketable `day` limit per sleeve (last IEX trade × 1.005) in 15:50–15:57 ET under the CLS leg's client id
    (`paper_close_style: day_limit_late`, `execution/daylab.py`); fill_realism compares it with the official close, so
    the "gap" is the honest paper-vs-auction difference (spread + ~8 min drift). Live keeps CLS (a real auction).
    Sources: [Paper trading docs](https://docs.alpaca.markets/docs/paper-trading),
    [Orders at Alpaca](https://docs.alpaca.markets/docs/orders-at-alpaca),
    [forum: paper MOC partial + expired, staff reply 2026-06-24](https://forum.alpaca.markets/t/paper-moc-orders-partially-fill-remainder-expires-same-setup-on-live-works/19155),
    [forum: accurate OPG and CLS prices for paper (staff 2021)](https://forum.alpaca.markets/t/accurate-opg-and-cls-prices-for-paper-trading/3762),
    [forum: cancel after hours stuck pending](https://forum.alpaca.markets/t/cancel-order-after-hours/3674).

Sources: [Alpaca paper trading docs](https://docs.alpaca.markets/us/docs/paper-trading)

## Paper vs live: every difference, and how measurement adjusts (2026-11-02)

**Researched:** 2026-11-02 (fresh fetch of Alpaca's paper-trading page, updatedAt 2026-07-07; forum staff posts;
read-only GETs on all 9 paper accounts: `/v2/account`, `/v2/account/configurations`, `/v2/positions`,
`/v2/account/activities`, `/v2/orders`; Alpaca `/v1/corporate-actions` for the 141 held symbols) · **Re-verify by:**
2027-01-31 (and on the first live day). Grades: A = docs + our own probe, B = official docs, C = forum/unverified.
Impact = bias of RAW paper vs a live account, per year, before any adjustment (our estimates from yields and
turnover; ± ~30%). Implementation: `monitor/paper_adjust.py` (+ telemetry `paper_artifact`).

| # | Difference | Grade | Impact on raw paper (bps/yr) | Measurement handling |
|---|---|---|---|---|
| 1 | **Cash dividends not paid.** Docs verbatim: "Paper trading account does NOT simulate dividends"; staff 2026-07-15: "paper accounts do not implement any corporate actions such as stock splits or dividends"; live credits on the pay date. Probe: `activity_types=DIV` = 0 rows on all 9 accounts (only `FILL`); no account held anything before Mon 11-02, so no ex-date was owed yet (BIL ex 11-02 needed a 10-30 holding). First real check: AWK ex 11-12 (slot2, pay 12-01), BIL ex ≈ 12-01 (slots 1/8) | **A** (docs) / probe pending first pay date | control/SPY ≈ −115; B1 ≈ −170 (BIL leg ≈ 4%/yr); core ≈ −250 to −300 (EFA, DBC, BIL, bonds); growth ≈ −50 to −150; stock slots ≈ −100 to −150; labs: every ex-date night held pays the full dividend live (TLT sleeve ≈ −120 on lab equity) | **Adjusted**: shares held at the prior close × dividend on each ex-date (Yahoo events, frozen at first accrual), added to `ca_adjusted`/`adjusted` equity; raw kept |
| 2 | **Regulatory fees not charged** (docs list "Regulatory fees"; `accrued_fees` 0 and `pending_reg_taf_fees` field present on every account). Live: SEC $20.60/$1M of sales (from 2026-04-04), FINRA TAF $0.000195/sh cap $9.79, **paused 2026-10-01 → 12-31**, ✎ 2026-12-20: 2027–28 stay $0.000195/$9.79 (SR-FINRA-2026-020; $0.000232/$11.61 from 2029, [scout](leverage-costs-taxes.md#weekly-research-scout-2026-12-20-focus-data-broker-regulation-costs)); CAT fee on buys and sells (rate not published by Alpaca: not modeled) | **B** | B1/core/growth/control ≈ +0.3 to +1.5 (turnover 2.5-7×); stock slots ≈ +2 to +5; **labs ≈ +45-50** (≈ 230× equity sold per year) | **Adjusted**: SEC + TAF per sell fill at the fill date's rate, rounded up to the cent per order (Alpaca rounds the day's total: conservative), subtracted in `adjusted` |
| 3 | **Splits not applied** (staff 2026-03-14 "Paper trading currently does not support corporate actions such as stock splits"; 2026-07-15 same; workaround "deleting the account"). Paper keeps the pre-split count at the post-split price. Mergers/delistings not processed either (CPRX left as an inactive position, 2026-07-20) | **C** (forum staff, consistent 2023-2026) | event-driven: a 2:1 split of a 5% position = −250 bps at once; leveraged ETFs (growth) and the stock slots are exposed | **Adjusted + flagged**: owed shares booked at the ex-date and valued at each close (skipped if the broker's share count shows it applied the split); a note says the engine now sees an un-split position. Mergers: **not adjusted** (needs a decision, below) |
| 4 | **No real opening/closing auction.** OPG limit buys 2026-11-02: 229/238 expired (A, above). **CLS market buys 2026-11-02 (A, read-only `/v2/orders` 21:15 UTC):** slot4 QQQ 0/43 expired 16:00:48; slot7 TLT 0/365 expired 16:00:20, IWM 78/106 filled 15:59:55 at 279.06, rest expired 16:02:01 | **A** | not a cost bias but a measurement break: engine legs fill ~15 min after the open (TE noise); lab entries are missed entirely (the night isn't measured) | **Flagged**: telemetry `paper_artifact=paper_auction_expiry`, `paper_auction_expired` and `zero_fill_rate_ex_paper_auction` in the summary; per-slot counts in `reports/paper_adjust/<slot>.json`. The simulators keep the real-auction model. Lab close execution: another work item |
| 5 | **Fill price model.** Docs: matched against the NBBO; no market impact, no information leakage, no latency slippage, no queue position, no price improvement; random partial fill 10% of the time | **B** | paper understates live cost for size and thin names (slot6 small caps, EFO/TYD), overstates it for liquid ETFs (no price improvement); ±1-10 | **Not adjusted** (no defensible model): telemetry already judges fills vs the official SIP open; partials counted (`partial_rate`) |
| 6 | **Market data.** Paper-only accounts get IEX real-time only (docs); SIP only ≥ 15 min old on the free plan | **A** | 0 for daily strategies (decisions on SIP daily bars); the labs' intraday decisions use IEX on paper and would on a free live plan too | none needed; noted in telemetry caveat |
| 7 | **Borrow fees** "Coming Soon" on paper (docs); margin available on both (multiplier 4); live charges margin interest | **B** / probe A | 0: no shorts (`no_shorting` true on every account probed) and the engine never borrows (never-borrow clip) | none needed |
| 8 | **Interest on idle cash.** Paper pays none; live pays only if enrolled in Alpaca's high-yield cash program (3.56%, opt-in; an account setting = Jeff's) | **C** | +0 to +10 (1-3% idle cash) | not adjusted (cash sits in BIL/SGOV by design) |
| 9 | **Extended hours** available on both (docs) | **B** | 0 (we don't trade them; pre-market `day` legs fill at the open) | none |
| 10 | **PDT**: retired 2026-06-04 (FINRA 26-10); Alpaca removed the fields 2026-07-06; paper and live alike | **A** | 0 | none |
| 11 | **Account resets**: paper accounts can't be reset, only deleted/recreated with a chosen balance; a new account = new number and keys | **B** | a recreated account breaks the equity series | ledger restarts with the new series; treat as an implementation restart (forward exam §8.3) |

**Who gets the adjustment.** Every slot, same code path (`build_slot`): the control slot9 too, so "vs control" and
"vs SPY total return" compare like with like (the old raw comparisons implicitly gave BIL/bond holders ~2-4%/yr less
than SPY holders). Raw broker equity, positions and engine state are never altered.

**Forward exam (prereg §4, read verbatim).** The prereg pre-specifies "dividends paper accounts don't receive are
added back to paper equity (Σ held shares × cash dividend on each ex-date) wherever paper is compared with a
total-return series" — the evaluator already did that, so dividend-adjusted paper stays the primary basis for B1
vol, A7, C and the SPY comparison, and A1-A3 stay raw paper vs the dividend-free shadow simulator. Fees and splits are
not in §4: fees are reported as a secondary figure only (`live_fees_usd`, `strategy_return_after_live_fees`), and a
paper split inside the window is a §8.3 broker-plumbing fault (restart), never a rewrite of paper equity
(`AMBIGUITIES`, `forward_exam_2026-11_notes.md`). The prereg file is unchanged.

Sources: [Alpaca paper trading docs](https://docs.alpaca.markets/us/docs/paper-trading) ·
[forum: PED reverse split not handled in paper (staff, 2026-03-14)](https://forum.alpaca.markets/t/ped-reverse-split-not-handled-in-paper-accounts/18569) ·
[forum: corporate actions handling (staff, 2026-07-15)](https://forum.alpaca.markets/t/corporate-actions-handeling/19325) ·
[Alpaca regulatory fees](https://docs.alpaca.markets/us/docs/regulatory-fees) ·
[FINRA TAF pause SR-FINRA-2026-021](https://www.finra.org/sites/default/files/2026-09/SR-FINRA-2026-021.pdf)

## Alpaca order types for the daily run (OPG, fractional, client ids)

**Researched:** 2026-10-31 (fresh search + API probes with paper keys) · **Re-verify by:** 2027-04-30

- **OPG (market-on-open):** TIF `opg` with market or limit orders. Eligible only for the opening
  auction; anything unfilled is canceled after the open. Orders submitted **after 09:28 ET and
  before 19:00 ET are rejected**. Orders submitted after 19:00 queue for the next day's auction.
  Routed to the primary exchange, so the fill may not land exactly at 09:30.
- **Fractional / notional orders support TIF `day` only.** `opg`, `cls`, `gtc`, `ioc`, and `fok` are
  not supported. *Implication:* the engine sends the whole-share part as OPG and any fractional
  remainder as a `day` market order, which queues pre-market and fills at the open (in the
  continuous market, not the auction). The shadow test measures both legs against the official open.
  *Unverified until the first execute run:* that a pre-market fractional `day` order is accepted.
  If it's rejected, the run alerts, repair retries the next day, and `--order-style opg_whole`
  turns the fractional leg off.
- 2026-10-31 (no new search): the paper slots now send both legs as **limit** orders (collar policy:
  OPG limit = limit-on-open for whole shares, `day` limit for the fractional leg). The docs above say
  OPG takes market or limit orders; whether a pre-market fractional `day` *limit* is accepted, and
  how the paper simulator fills a limit-on-open, are unverified until the first execute run.
- `client_order_id`: optional. Orders can be fetched by it (`/orders:by_client_order_id`). The docs
  page didn't state a length limit or the duplicate behavior. From memory (unverified), it's ≤ 128
  chars and duplicates are rejected with HTTP 422 "client_order_id must be unique". The engine
  handles both: it looks the id up before and after errors, and uses ids ≤ 40 chars.
- **Bars API probe:** `end` as a plain date is **inclusive**. A range ending *today* returns
  HTTP 403 on the free SIP plan (recent data), so the live run requests bars through the decision
  date `t` (the previous session).
- alpaca-py 0.44: `Sort` lives in `alpaca.common.enums`, not `alpaca.trading.enums`. With
  `raw_data=True` every call returns dicts, which also avoids the `TXSE` exchange-enum crash in
  `get_all_assets`.
- Paper account probe (2026-10-31): margin multiplier 4 (`buying_power` 4× cash). The engine uses
  `non_marginable_buying_power` and its own cash check, so it never borrows.
- **Audit 2026-11-01** (docs + read-only probes; grades and detail: `research/audit/2026-11_data_broker_ops_audit.md`):
  OPG and CLS cutoffs and auction-only cancellation **B**. Early-close CLS cutoff isn't documented (C); the lab
  skips early closes (2026-11-27 and 12-24, calendar **A**). Fractional orders `day`-only **B**; the test symbols
  are `fractionable` (**A**). A pre-market fractional `day` *limit* is still unverified until 2026-11-02.
  **Missed rule (B):** outside market hours, a second fractional *sell* of the same symbol is rejected if it
  could go short, and any *notional* sell after a sell is rejected. Qty sells summing to at most the
  position are fine, and that's what the engine sends. Never make the fractional leg `notional`.
  `client_order_id` ≤ **128** chars (**B**, API reference). Duplicate-id text is still C, but the adapter
  looks the id up anyway. SIP `end`=today returns 403 even on a Sunday (**A**); the loader clips to now − 16 min.

- **Re-verified 2026-11-02** (fresh fetch + read-only paper probes, lab pre-trade review) · **Re-verify by:** 2027-04-30:
  Alpaca's page still says verbatim "OPG orders submitted after 9:28am but before 7:00pm ET will be rejected" and
  "CLS orders submitted after 3:50pm but before 7:00pm ET will be rejected"; after 19:00 both **queue for the next
  day's auction** (so an auction order must never be sent after 19:00 by mistake; the lab can't: entries only in
  [close − 60, close − 12), OPG only before open − 3). Fractional OPG/CLS unsupported. The page says **nothing on
  cancel/replace limits or half days** (A for what it says; early-close CLS cutoff still C). Exchanges (A/B):
  NYSE closing imbalance period 15:50–16:00 ([NYSE hours](https://www.nyse.com/markets/hours-calendars)); Nasdaq
  MOC/LOC after 15:50 can't be canceled or modified, MOC entry ends 15:55, LOC 15:58
  ([Nasdaq closing-cross FAQ](https://www.nasdaqtrader.com/content/productsservices/Trading/ClosingCrossfaq.pdf));
  on early closes Nasdaq's imbalance feed starts close − 10 (12:50), so 12:50 is the likely half-day cutoff (C). Alpaca's
  15:50 binds; the lab never cancels an auction order. **Calendar (A, `/v2/calendar` probe):** Nov–Dec 2026 sessions
  09:30–16:00 except 11-27 and 12-24 (09:30–13:00); 11-26 and 12-25 closed; matches NYSE's 2026 list. Slot4
  PA3JTDXQT probe: `no_shorting` true, `max_margin_multiplier` 4 (the lab sizes to cash anyway), flat, no open orders.

Sources: [Orders at Alpaca](https://docs.alpaca.markets/docs/orders-at-alpaca),
[Fractional trading](https://docs.alpaca.markets/docs/fractional-trading),
[POST /v2/orders reference](https://docs.alpaca.markets/reference/postorder),
[Working with /orders](https://docs.alpaca.markets/docs/working-with-orders), alpaca-py 0.44
`TimeInForce` docstring.

## Alpaca market data plans (free IEX vs paid SIP)

**Researched:** 2026-10-31 · **Re-verify by:** 2027-01-31

- **Basic (free, the default for paper and live):** real-time data comes from the **IEX
  exchange only**, which is about 2.5% of US equity volume. Limits are 30 websocket
  symbols and 200 historical API calls per minute. Consolidated (SIP) data is available
  only once it's 15+ minutes old; requesting fresher SIP data returns an error, so use
  `feed=iex` for that.
- **Algo Trader Plus ($99/month):** real-time data from all US exchanges, unlimited
  websocket symbols, and 10,000 historical calls per minute.
- **Implication:** free data works for **daily-bar** research and backtests (old SIP bars
  are allowed). Intraday and day-trading strategies need SIP-quality data, because IEX
  prices and volume differ from the consolidated tape. Budget for the paid plan, or
  another vendor, before running intraday strategies.
- **Audit 2026-11-01:** price, limits, and "since 2016" (that's the **SIP** history; daily SIP SPY starts
  2016-01-04) are **A** (docs, plus the `X-Ratelimit-Limit: 200` header and a 403 "subscription does not
  permit querying recent SIP data"). **Correction:** **IEX** daily bars start only **2018-11-01** (**A**).
  IEX share: SPY on 2026-10-30 was 2.47M of 77.9M shares, **3.2%**. The "2.5%" figure is C.

- **Options data (fresh search + live call, 2026-11-18, A):** Basic includes options only on the free
  **`indicative`** feed (trades delayed, quotes modified: not the OPRA NBBO); `feed=opra` returns 403 "OPRA
  agreement is not signed" (OPRA = Algo Trader Plus). The chain endpoint `GET /v1beta1/options/snapshots/<underlying>`
  (filters: type, strike, expiry, ≤ 1,000 contracts a page) returns latest quote/trade, bars and Alpaca's
  Black-Scholes **implied vol + greeks** on the free feed (most contracts; deep ITM often none). Basic options history
  is limited to the latest 15 minutes, so there is no free IV history: hence the daily forward archive
  ([forward-data-archive](forward-data-archive.md) row 3). Re-verify by 2027-05-18.

Sources: [Alpaca market data docs](https://docs.alpaca.markets/us/docs/about-market-data-api) ·
[Alpaca option chain endpoint](https://docs.alpaca.markets/reference/optionchain) ·
[Alpaca historical data guide](https://alpaca.markets/learn/fetch-historical-data) ·
[Massive vs Alpaca](https://massive.com/compare/massive-vs-alpaca) ·
[Alpaca API tutorial 2026](https://www.quantt.co.uk/resources/alpaca-api-tutorial)

## Pattern Day Trader (PDT) rule status

**Researched:** 2026-10-31 · **Audited 2026-11-01 against FINRA/SEC/Alpaca primary documents (grade A)** ·
**Re-verify by:** 2027-01-31

- The SEC approved FINRA's Rule 4210 amendments on **2026-04-14** (Release No. 34-105226, SR-FINRA-2025-017,
  91 FR 20731), effective **2026-06-04** (FINRA Regulatory Notice 26-10; interpretive follow-up Notice 26-11,
  2026-05-19). The day-trading margin provisions are deleted "in their entirety": the **pattern-day-trader label
  (defined by the 4-trades-in-5-days count) and the $25,000 minimum are gone.**
- **Replacement:** new Rule 4210(d)(2) "intraday margin deficit": checked after trades that reduce the excess over
  maintenance margin (once-a-day calculation allowed), to be met promptly and within 15 business days; repeat
  failures can bring a 90-day restriction. Maintenance margin is unchanged. Our no-borrow account (margin type, multiplier 1; ✎ 2026-11-18: was "a cash account", Alpaca has none → [alpaca-accounts-liquidity](alpaca-accounts-liquidity.md)) never borrows.
- **Transition:** brokers that need more time may phase in over 18 months, ending **2027-10-20** (exact date,
  Notice 26-10; Audit 2026-11: was "roughly Oct 2027"), and can keep stricter house rules.
- **Alpaca:** switched live accounts on 2026-06-04 (no PDT label, no $25k minimum; margin accounts need $2,000 for
  4× intraday buying power). The account fields `daytrade_count`, `daytrading_buying_power`, `pattern_day_trader`
  and the configs `dtbp_check`, `pdt_check` were deprecated 2026-06-03 and **removed 2026-07-06** (US changelog).
  A grep of `src/`/`scripts/` finds no reads of them.
- **Implication:** regulation no longer blocks day trading in small accounts. Our day-trade labs are cash-account,
  one-round-trip-a-night auction trades, so neither the old nor the new rule binds them.

Sources: [FINRA Notice 26-10](https://www.finra.org/rules-guidance/notices/26-10) ·
[FINRA Notice 26-11](https://www.finra.org/rules-guidance/notices/26-11) ·
[Alpaca: FINRA retires the PDT rule](https://alpaca.markets/blog/finra-retires-the-pdt-rule-introducing-alpacas-new-intraday-margin-framework/) ·
[Alpaca changelog 2026-06-03](https://docs.alpaca.markets/us/changelog/2026-06-03-pdt-651df23) ·
[Alpaca changelog 2026-07-06](https://docs.alpaca.markets/us/changelog/2026-07-06-pdt-db49dba)

## Live readiness: small accounts, protective orders, GitHub live-key isolation

**Researched:** 2026-10-31 (fresh search + our own simulations) · **Re-verify by:** 2027-01-31 (fees,
GitHub plan features)

**Regulatory fees (sales only).** SEC Section 31: $20.60 per $1M of sale proceeds (FY2026 rate). FINRA
TAF 2026: **$0.000195/share, capped at $9.79 per trade** (up from $0.000166 / $8.30 in 2024–25; ~~scheduled
to rise to $0.000232 / $11.61 in 2027~~ ✎ 2026-12-29: held through 2028, $0.000232 / $11.61 from 2029, SR-FINRA-2026-020). Alpaca passes both through on sells, charges CAT on equity buys and
sells, and **rounds fees up to the cent** (its example: a $0.00083 fee becomes $0.01); the docs don't say
whether rounding is per order or per day, so we model per order (conservative). Rates sit in Alpaca's
brokerage fee schedule, not its docs page.

**GitHub Actions environments on a private repo** (this repo is private on GitHub Free). From GitHub's
deployment-environments reference:
- Free: environment secrets, deployment-branch restrictions, required reviewers, wait timers and
  custom protection rules are **public repos only**.
- Pro / Team: environment secrets and deployment-branch restrictions work on private repos;
  **required reviewers and wait timers are still public-only** (private repos need Enterprise). Up to 6
  reviewers, one approval is enough; "prevent self-review" exists.
- GitHub Pro is about $4/month (third-party sources; GitHub's pricing page not checked directly).
- *Implication:* a "manual approval environment" isn't available to us without Enterprise or a public
  repo, and a per-run approval would break the no-human-in-the-loop rule anyway. Design in
  `docs/GO_LIVE.md` Part C: arm once (four locks), environment secrets + main-only branch on Pro
  (Jeff's $4/mo decision), free fallback with repo secrets plus a test that only `live-trade.yml` may
  reference `ALPACA_LIVE_*`.

**Audit 2026-11-01** (primary pages re-read): SEC $20.60/$1M from **2026-04-04** (it was $0.00 before
that), and FINRA TAF 2026/2027: **B**. Alpaca's fee page says fees accrue intraday, are **charged at the end
of the day per trading day**, and the *total* is rounded up. So per-order rounding is conservative, as
modeled. GitHub environment rules: **B** (verbatim). Pro's price is still C ($4 isn't on github.com/pricing).
**Team** is listed at $4/user/month and also unlocks private-repo environment secrets. The plans page lists
Actions compute as dollars: Free **$12/month** (= 2,000 min at Linux 2-core $0.006/min), Pro $18 (= 3,000 min).
With no payment method, usage is **blocked** once that's used up (**B**).
The small-account and collar numbers are our own simulations (internal, not re-run).

**Small-account simulation** (`backtest/small_account.py`, `scripts/live_readiness_study.py`, DEV
2016–2022, cash traded through BIL; full tables in `reports/live_readiness/`):
- Fees are negligible: B1 0.35–1.2 bps/yr ($2.56 over 7 years at $2k, $9.43 at $25k); blend ≤ 3.3 bps/yr.
- Drag vs the research backtest (5 bps) is about **15 bps/yr for B1, 7 for `spy_carver`, 9.5–14 for
  `b1_trend_blend`, nearly independent of size**; tracking error 12–19 bps. For B1 about 8 bps is the
  engine's 1% cash buffer and about 7 bps is sizing at the prior close and filling at the open.
- Size matters only through whole shares and the $25 minimum: whole-shares-only B1 at $2k drags 69 bps
  with ≈ 100 bps tracking error (5.6% idle cash), at $10k 28 bps / 27 bps. The blend skips 217 sub-$25
  trades at $2k, 70 at $5k, 1 at $10k.
- *Implication:* first live size **$5k** if Alpaca accepts the fractional `day` leg, **$10k** if not.

**Protective order policy** (`execution/orders_policy.py`): collared limit orders around the prior close
(OPG limit for whole shares, `day` limit for the fractional leg, retry next run).
- SPY open vs prior close (1993-02 → 2022, 7,535 sessions): gap > 1% on 8.7% of sessions, > 2% on 1.8%,
  > 3% on 0.46%, > 5% on 0.15%.
- B1 fill-day flash crash at the open (recovers by the close): market orders lose 2.4–3.2% of equity
  (−20%) or 1.2–1.6% (−10%); any collar from 1% to 5% cuts that to ≈ 0 (saved +2.4% to +3.8%). A
  persistent gap: the collar only delays the trade (saved −0.1% to +0.5%).
- Normal days, B1 1993–2022: unfilled-leg days 8.9% / 1.8% / 0.7% / 0.4% of order days at 1/2/3/5%
  collars; CAGR effect vs market within noise (a handful of gap days, TE 8–85 bps).
- **Selected 2%** by a rule fixed before the run (tightest collar with B1 normal-day cost ≤ 2 bps/yr and
  ≤ 5% missed days). Caveat: `spy_carver` missed a leg on 6.9% of DEV order days at 2%; re-check for any
  challenger.

Sources: [SEC fee rate advisory 2026](https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2) ·
[FINRA fee adjustment schedule](https://www.finra.org/rules-guidance/rule-filings/sr-finra-2024-019/fee-adjustment-schedule) ·
[FINRA Information Notice 2026-03-17](https://www.finra.org/rules-guidance/notices/information-notice-20260317) ·
[Alpaca regulatory fees](https://docs.alpaca.markets/us/docs/regulatory-fees) ·
[GitHub: deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) ·
[GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions) ·
[GitHub plans](https://docs.github.com/en/get-started/learning-about-github/githubs-plans) ·
[GitHub Pro price (third-party)](https://creditforstartups.com/resources/github-pro-pricing)

## GitHub Actions scheduled runs: reliability (2026-11-02)

**Researched:** 2026-11-02 (fresh search + read-only Actions API on our repo) · **Re-verify by:** 2027-02-01
**Grade:** A for what our repo's API shows; A for GitHub's documented caveats; C for the cause (not confirmed by GitHub)

**What happened on the first trading day (Mon 2026-11-02; API `actions/runs?event=schedule`, read at 17:24 UTC).**
All six workflows `state: active` (none `disabled_inactivity` / `disabled_manually`; the repo is private, created
2026-10-31 22:07 UTC). Only **two** schedule runs existed in the repo's whole history, both very late:
paper-trade's prewarm `30 5 ...` arrived at **13:42 UTC (+8 h 12 min)** and release `15 7 * * 1-5` at **17:02 UTC
(+9 h 47 min)**. No run at all (yet) for paper-trade `50 12`, `50 13`, `45 14`, daylab `50 12`/`15 13`/`50 13`/
`45 14`, i.e. 4-5 h overdue at the time of the check. Meanwhile ~45 `workflow_dispatch` runs (10-31 → 11-02) and
every `push` run started within about a minute. The Mac fallback placed every trade (09:12 ET) and the post-open
pass (10:16 ET). githubstatus.com history: no incident on 11-01 or 11-02; the last Actions incident was 10-30
("delays affecting Actions workflows, Pages deployments, and webhook events"), resolved. The last pushes touching
`.github/workflows/` before the 12:50 UTC cron were at ~07:47 UTC (no push between 07:47 and 17:12 UTC), so "a
push re-registers the schedule just before it fires" doesn't explain the missing 12:50-14:45 runs. Anthropic cloud
routines were late the same day (a run_once for 15:20 UTC had no session by 16:14).

**What GitHub documents (A, docs.github.com "Events that trigger workflows" → schedule).** "The `schedule` event can
be delayed during periods of high loads of GitHub Actions workflow runs. High load times include the start of every
hour. If the load is sufficiently high enough, some queued jobs may be dropped." Schedules run only from the default
branch's latest commit; public repos' schedules are disabled after 60 days without activity (not our case: private,
active). There is no delivery guarantee or SLA for schedules. `workflow_dispatch` via REST (`POST
/repos/{owner}/{repo}/actions/workflows/{id}/dispatches`, body `ref` + up to 25 `inputs`; classic tokens need `repo`)
answers 200 with the run id (204 on older API versions); unknown inputs are rejected.

**Community reports (C, anecdotal).** github.com/orgs/community discussions #201472 (Jul-Aug 2026, private repo:
schedules "often delayed by 5 to 7 hours", one day missing entirely, dispatch always worked; GitHub's status page
reported ~3 h average schedule delay on one of those days; read in full), #203473 / #206028 / #208729 / #210059 (search
summaries only, unverified: schedule never
fires while dispatch works, no staff root cause). The standard workaround is an external scheduler calling the
dispatch API (dev.to ksivamuthu; upptime 2021: schedules are "not recommended ... for production tasks that require
execution guarantee").

**Best evidence for the cause (C).** Not a configuration error (active, default branch, valid crons, the prewarm and
release crons did eventually fire). It looks like GitHub's scheduler delivering this repo's schedule events with a
lag of 8-10 h (and possibly dropping some), consistent with the documented high-load behaviour and the community
reports, and possibly worse for a repo whose schedules are brand new (first weekday after creation; unverified).
If the lag holds, the 12:50-14:45 UTC crons may still arrive in the evening: harmless (the paper engine no-ops
outside [06:00, 09:25) ET, the lab's repair outside [open, open + 120), a late 12:50 lab run inside 15:00-15:48 ET
would make that day's regular entry decision once), but each bills its minutes.

**What it means for the bot.** Never depend on GitHub's cron alone for an order deadline. Since 2026-11-02 the Mac
fallback first *dispatches* the missing workflow 15 min after its cron (`ops/fallback.py` "dispatch first"; launchd
`com.alphabot.fallback.dispatch`), so GitHub's runners do the work, and runs it locally only if that left no record
by the deadline. Re-check: whether schedules start arriving on time once the repo is older (compare `created_at`
with the cron for a week: `gh api 'repos/jeffalopez/alpha-bot/actions/runs?event=schedule'`); if they don't, open a
GitHub Support ticket with the run list.

Sources: [GitHub docs: schedule event](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) ·
[GitHub REST: create a workflow dispatch event](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event) ·
[githubstatus.com history](https://www.githubstatus.com/history) ·
[community #201472](https://github.com/orgs/community/discussions/201472) ·
[community #203473](https://github.com/orgs/community/discussions/203473) ·
[community #206028](https://github.com/orgs/community/discussions/206028) ·
[dev.to: scheduled workflow limitations](https://dev.to/ksivamuthu/github-actions-scheduled-workflows-understanding-the-limitations-and-possible-solutions-5hm5) ·
[upptime: schedule not working](https://upptime.js.org/blog/2021/01/22/github-actions-schedule-not-working/)
