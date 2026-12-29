# Alpaca account mode (no cash accounts, account-config fields) and the 2026-10 liquidity snapshot

*Last reviewed:* 2026-11-22 (IRA section, weekly scout) · *Re-verify by:* 2027-01-31 (Alpaca support/API pages; IRA facts 2027-02-14); liquidity: re-probe at every
capital-ladder rung (GO_LIVE Part D, P6) and at least quarterly once live · *Grade summary:* account facts B (Alpaca's
own support and API reference pages, fetched 2026-11-01); pending-sell buying power C (forum + docs, untested at
multiplier 1); liquidity A (measured, read-only probe) · *Related slots:* every live candidate (B1 slot1, R4-1 slot8,
R7-1 slot5).

Why this file: scaling-playbook follow-up (d) (`research/results/2026-11_scaling_playbook.md` §7) asked for these
facts in the knowledge base so go-live work finds them without the playbook. Source of every fact: the playbook's §1
(fresh searches and probes of 2026-11-01). Copied 2026-11-18, **not re-searched** (inside the re-verify date).

## Account mode: there are no cash accounts

| Fact | Grade | Source | What it means for the bot |
|---|---|---|---|
| "All accounts are set up as margin accounts." Accounts under $2,000 equity are "limited margin": 1× buying power, may trade on unsettled funds | B | [Alpaca support: cash accounts](https://alpaca.markets/support/alpaca-cash-accounts), 2026-11-01 | "Ask for a cash account" is impossible; the no-borrow lock is an account *setting* plus the engine's own cash check (GO_LIVE Part A.4, D.4) |
| `PATCH /v2/account/configurations`: `max_margin_multiplier` accepts "1", "2", "4"; `no_shorting: true` = long-only; `fractional_trading` on/off | B | [Alpaca API reference](https://docs.alpaca.markets/reference/patchaccountconfig-1), 2026-11-01 | Go-live day: Jeff sets multiplier "1", `no_shorting` true, `fractional_trading` true; the live engine reads them before every run and halts on any other value (hook 8) |
| Paper accounts probed with `shorting_enabled: true`, `no_shorting: false` (slot1); a day-lab account with `no_shorting` true, multiplier 4 | A (probe) | `research/audit/2026-11_data_broker_ops_audit.md` #2; [broker-alpaca-live](broker-alpaca-live.md) | Only pre-trade validation prevents a short on paper; the broker-side backstop is a Jeff item (account setting) |
| Open buy orders reduce buying power at submission; pending sells don't add to it until filled | C | Alpaca forum (staff) + support pages | At multiplier 1, pre-open buys can't use unfilled sells' cash; handled by the never-borrow clip + post-open buy leg (GO_LIVE D.4). Paper verification is scaling follow-up (a) |
| All 15 symbols probed (SPY, VOO, BIL, SGOV, EFA, IEF, TLT, GLD, DBC, UPRO, EFO, TYD, TMF, UGL, EZJ) are `fractionable` | A | `/v2/assets` probe 2026-11-01 | Fractional `day` legs work for every live candidate |

## Liquidity snapshot (Aug–Oct 2026)

Median $ volume per day (Aug–Oct 2026), quoted SIP spreads and the median opening-auction print (5 sample sessions
2026-10-26 → 10-30). Raw data: `reports/live_readiness/liquidity_probe.json` (`scripts/liquidity_probe.py`). Grade A
(measured), but a snapshot: volumes and spreads drift.

| Leg | Median $ volume/day | Spread median / p90 | Median opening print |
|---|---|---|---|
| SPY | $30.7B | 0.3 / 0.4 bps | $90M |
| BIL | $811M | 1.1 / 1.1 bps | $13M |
| EFA / IEF / TLT / GLD | $0.8–3.5B | 0.5–1.2 bps | $3–10M |
| DBC | $22M | 3.0 / 3.0 bps | $382k |
| UPRO / TMF / UGL | $130–276M | 2–3.4 bps | $0.4–1.1M |
| **EFO** (2× EAFE) | **$195k** (p10 $70k) | **18.6 / 99 bps** | **$352** |
| **TYD** (3× 7-10y) | **$488k** (p10 $160k) | **24 / 33 bps** | **$7k** |
| EZJ (2× Japan, intl gate only) | $94k | 18.5 / 148 bps | ≈ $0 |

**Capacity ceilings** (largest position ≤ 5% of ADV and p95 trade ≤ 1% of ADV, every leg): B1 ≈ $10M (BIL), R4-1
≈ $2.9M (DBC), **R7-1 ≈ $25k** (EFO). EFO's opening auction is essentially empty, so an OPG order there trades
against the market maker's quote: the real cost is the spread, not 5 bps. Decision 2026-11-18 (GO_LIVE Part B →
"How each book is judged"): R7-1's live cap is ≤ $25k until a new prereg of a liquid version.

## Alpaca IRA accounts: what an IRA changes for the bot (weekly scout 2026-11-22)

Fresh search, primary Alpaca pages read 2026-11-22 (closes most of gap G2 in
[gap-analysis-2026-11](gap-analysis-2026-11.md#g2-p1--account-type-alpaca-now-offers-iras-to-trading-api-users-new-fact)).
Source type: issuer pages (blog, docs, support, account agreement). Not net-of-costs or OOS questions: facts only.

| Fact | Grade | Source | What it means for the bot |
|---|---|---|---|
| Traditional and Roth IRAs open to **Trading API** users (US tax residents, SSN or ITIN); equities and options through the same API; opened from the web dashboard; deposits and withdrawals in the web portal only, not the API | A (issuer) | Alpaca blog, published 2026-05-13, updated 2026-07-06 | The live engine needs no new broker code path: same `alpaca-py` trading client, a different key pair. Funding is a manual portal step at account opening (a one-time business action, CLAUDE.md §3), not a recurring one |
| The account agreement is a **limited margin** agreement: "under no circumstances will any extension of credit or margin borrowing be made available"; it lets the IRA **buy with unsettled sale proceeds** (avoids Reg T settlement waits); no debit balances, no short selling, no naked options; any short/debit "immediately covered" from other IRA assets | A (issuer) | Supplemental Limited Margin Agreement, v.Sept_2025 (PDF text read) | Matches the never-borrow rule by construction (broker-side backstop for the no-leverage check, beyond `no_shorting`). Sell-then-buy rebalancing in one session works without good-faith violations, so the daily/monthly rebalancers need no T+1 settlement logic |
| Same agreement still says the IRA is subject to the PDT rule ($25k) | C (stale) | same, v.Sept_2025 | Superseded: FINRA retired PDT on 2026-06-04 and the agreement's §13 conforms it to current rules ([PDT entry](broker-alpaca-live.md#pattern-day-trader-pdt-rule-status)). Irrelevant to daily books anyway |
| "IRA accounts can only trade on limited margin and shorting is disabled" | B (support page dated 2024-09) | Alpaca support | Consistent with the agreement |
| Broker-API IRA docs: 1× margin by default, options up to level 2, **no crypto**, ACH contributions tagged by `tax_year`, distributions need a reason (10% federal withholding unless opted out), **"IRA transfers and rollovers [are] not yet supported"**, no API transfers between a taxable account and the IRA; IRA sandbox needs Alpaca support to enable | B (Broker API page; may differ for Trading API) | docs.alpaca.markets/us/docs/ira-accounts-overview | Conflict to resolve before funding: the Trading-API blog says assets move "in or out via ACATS", the Broker-API docs say transfers/rollovers are unsupported, and the agreement names a "Rollover IRA" type. Until resolved, plan the first $1,000 (Jeff's go-live terms 2026-11-19) as a **direct contribution**, which fits under the IRS annual limit |
| Fractional shares, OPG/CLS auction orders, leveraged-ETF eligibility, extended hours **in an IRA** | unverified | not stated on any page read | Still open (G2). Verify on the live IRA before the first trade: `/v2/account` + `/v2/account/configurations` fields and one dry-run `--vehicles-preview` (GO_LIVE Part G). Leveraged-ETF legs (R7-1) are the most likely restriction |
| Paper accounts: no IRA paper mode found; paper rules are the taxable margin account's | B (absence) | blog, docs | Paper shadow results apply to the IRA only through the limited-margin rule above; the IRA's own first weeks at $1,000 are the real check |

✎ **2026-12-29, the contribution limit caps the ladder [A, [IRS IR-2026-136](https://irs.gov/newsroom/401k-limit-increases-to-25500-for-2027-ira-limit-remains-7500)]:**
$7,500 for 2026 and for 2027 ($8,600 from age 50). Roth phase-out 2027: $158–173k single, $250–260k joint. By contributions alone,
under 50 and with later limits near $7,500, a first deposit after the 2027-05-06 verdict (2026's window closes at the April 2027
tax deadline) reaches the $25,000 rung **no earlier than January 2030**, or January 2029 if a 2026 contribution is made in time.
Anything faster needs an existing IRA/401(k) moved in, which is still the open transfer question above. At that pace
$100k takes 13+ years of deposits.

Also checked: Alpaca US changelog 2026-11-12…20 (10 entries: tokenization issuers, tax-ID enums, per-contract
commission on multi-leg options, global-stocks v3 feeds split, queued journals cancelable): **nothing touches our
order types, paper limits, data plan or fees** [A, issuer changelog].

## Sources

- Alpaca support, "Cash accounts" (2026-11-01): https://alpaca.markets/support/alpaca-cash-accounts
- Alpaca API reference, account configurations (2026-11-01): https://docs.alpaca.markets/reference/patchaccountconfig-1
- Playbook and simulations: `research/results/2026-11_scaling_playbook.md`, `reports/live_readiness/scaling_playbook.md`
- Alpaca blog, IRA accounts for Trading API users (read 2026-11-22): https://alpaca.markets/blog/alpaca-introduces-individual-retirement-accounts-for-trading-api-users/
- Alpaca Supplemental Limited Margin Agreement (read 2026-11-22): https://files.alpaca.markets/disclosures/library/SupplementalLimitedMarginAgreement.pdf
- Alpaca docs, IRA accounts overview (Broker API, read 2026-11-22): https://docs.alpaca.markets/us/docs/ira-accounts-overview
- Alpaca support, "Can IRA trade on margin/short?" (read 2026-11-22): https://alpaca.markets/support/can-ira-trade-on-margin-short
- Alpaca US changelog (read 2026-11-22): https://docs.alpaca.markets/us/changelog
