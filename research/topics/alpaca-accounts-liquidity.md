# Alpaca account mode (no cash accounts, account-config fields) and the 2026-10 liquidity snapshot

*Last reviewed:* 2026-11-18 · *Re-verify by:* 2027-01-31 (Alpaca support/API pages); liquidity: re-probe at every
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

## Sources

- Alpaca support, "Cash accounts" (2026-11-01): https://alpaca.markets/support/alpaca-cash-accounts
- Alpaca API reference, account configurations (2026-11-01): https://docs.alpaca.markets/reference/patchaccountconfig-1
- Playbook and simulations: `research/results/2026-11_scaling_playbook.md`, `reports/live_readiness/scaling_playbook.md`
