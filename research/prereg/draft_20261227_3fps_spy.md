---
# DRAFT, NOT REGISTERED (weekly scout 2026-12-27). The runner would refuse it as is: the strategy class and the
# auction-bar data source below don't exist yet. To register: build the class, confirm the data block against
# src/alpha_bot/research/prereg.py, rename to research/prereg/<id>.md, commit before any run.
schema: 1
id: x3f-spy
kind: exploration
family: x3f
strategy: alpha_bot.strategies.intraday:ExpiryOvernight      # TO BUILD (auction simulator: backtest/intraday.run_auction)
params: {symbol: SPY}
free_params: []                        # none: the event calendar is fixed by the exchange, not estimated
plateau: false                         # no free parameter to perturb (§5)
data: {source: alpaca_daily_sip, symbols: [SPY, QQQ], adjustment: all}   # TO CONFIRM: daily SIP open/close = auction prints
benchmark: SPY
costs: {base_bps: 5, stress_bps: [10], gate_bps: 10}
speed_limit_basis: absolute            # a lab sleeve's absolute-return claim, out of the market ≈ 95% of days (see §7)
windows:
  - DEV
comparators: []
bars:
  - {window: DEV, metric: sharpe_tbill, op: ">", value: 0}
  - {window: DEV, bps: 10, metric: sharpe_tbill, op: ">", value: 0}
  - {window: DEV, metric: spa_p, op: "<=", value: 0.10}
  - {window: DEV, metric: speed_limit_pass, op: "==", value: 1}
---
# DRAFT pre-registration: X3F `x3f-spy`, 3rd-Friday price spike, auction-only lab sleeve (EXPLORATION track)

**Status: DRAFT, 2026-12-27 (weekly research scout).** Not registered, nothing built, no config changed. Source:
[intraday-literature → scout 2026-12-27 item 1](../topics/intraday-literature.md#weekly-research-scout-2026-12-27-focus-day-trading--auctions--fill-realism).

Results seen so far for this idea: **none of ours.** The paper's own sample (S&P 500 2003–2021) covers DEV 2016–2021,
so a DEV result is not out-of-sample evidence for the effect; it tests whether **SPY's auction prints capture it at
our costs**. Only 2022, the holdout (never touched here) and forward data are unseen by the authors.

**Prior, stated now:** the effect is probably real (B), but this sleeve **probably fails Carver's speed limit at
10 bp** (arithmetic in §7). Register it only if a lab sleeve slot opens under the lab cadence rule (one sleeve change
per lab per quarter, committed prereg) and a measurement of the 3FPS through real auctions is wanted; otherwise keep
the §8 execution-timing measurement only, which needs no trial.

## 1. Hypothesis
SPY bought in the closing auction of the session before an a.m.-settled monthly index expiry (normally the 3rd
Thursday) and sold in the next opening auction earns ≈ +10 bp gross per event (paper, post-2011: +11.7 bp, sd 55.8),
positive net of 5 bp/side over DEV 2016–2022, 12 events a year.

## 2. Causal mechanism: who pays us, and why
- Baltussen-Terstegge-Whelan ("The Derivative Payoff Bias", WP 2024): option dealers' "charm" hedging (delta decay
  into the a.m. settlement) buys the index overnight in a thin market, lifting the opening settlement value (SOQ);
  it reverts after the settlement (by ≈ noon). Absent for p.m.-settled expiries and before overnight trading (2003).
- **Who pays:** hedgers forced to trade into a fixed settlement print in an illiquid overnight market, and holders of
  a.m.-settled puts (≈ $3.5 bn/yr transfer in SPX options, per the paper).
- **Why it may persist:** institutional (settlement method fixed by Cboe/CME contract specs; arbitrage needs overnight
  balance-sheet risk on a 12-event/yr trade). **What kills it:** migration of open interest to p.m.-settled/0DTE
  contracts, a settlement-method change, or post-publication arbitrage (press coverage 2023–24). 23/5 trading may
  thicken the overnight market and shrink it.
- No conditioning on post-outcome variables: the expiry calendar is known years ahead.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence |
|---|---|
| Persistent | 2003–2021, positive in almost every year (paper Fig. 4); post-2011 +11.7 bp t 2.34; none pre-2003 |
| Pervasive | S&P 500, NDX (+14 bp), DJIA (≈ +12 bp); US only; no international test |
| Robust | Index SOQ and E-mini futures both show it; one author team only |
| Investable | Net of spreads in futures: 27 → 24 bp (whole long/short round); our long-only overnight leg is ≈ half |
| Intuitive | §2 hedging-pressure story; same family as Bogousslavsky-Muravyev auction pressure reversal |

## 4. Exact spec (frozen at registration)
- **Event day E:** each month's standard (a.m.-settled) SPX expiry: the 3rd Friday; if it is an exchange holiday,
  the preceding trading day (Cboe rule). Entry session = the trading session before E; exit = E's open.
- **Entry:** decide intraday on day E−1 (calendar only), buy SPY with a CLS order before 15:50 ET at
  `fraction` of equity (0.30 in a lab, 1.0 in the backtest), whole shares.
- **Exit:** OPG sell before 09:28 ET on day E. Flat otherwise.
- **Prices:** daily SIP bar (`adjustment=all`): `close` = official closing auction, `open` = opening print (checked
  within 0.2 bp of the first minute's open, R2I). Simulator `backtest/intraday.run_auction`.
- **Free parameters:** none. Secondary family members, decided now and counted as trials: QQQ (NDX also a.m.-settled)
  and SPY quarterly expiries only (Mar/Jun/Sep/Dec). 3 configs → SPA over the family of 3.
- **Costs:** 5 bp/side base (runner floor), stress 10 bp. Reported alongside (information, not a bar): 1.5 bp CLS +
  3 bp OPG (scout 2026-12-27 item 6 planning numbers).

## 5. Plateau test
Not applicable (no free parameter). The two secondary configs are the robustness evidence.

## 6. Primary metric
Sharpe in excess of T-bills of the sleeve (also rf = 0), mean net bp per event with its t-stat, per-year table, hit
rate; SPY buy-and-hold over the same dates next to it. Also: SPY's E-open vs the SPX SOQ basis is not measurable
from free data; report SPY's Thu-close→Fri-open and Fri-open→Fri-close on events vs all other nights instead.

## 7. Pass bars (exploration; all must hold)
- DEV Sharpe (excess of T-bills) > 0 at 5 bp/side and at 10 bp/side.
- Hansen SPA p ≤ 0.10 over the 3-config family (vs SPY, as `validation.spa_registry`).
- Carver speed limit at 10 bp, `basis="absolute"`. **Arithmetic now:** 24 sides/yr; with the paper's post-2011
  numbers the pre-cost Sharpe is ≈ (12 × 11.7) / (55.8 × √12) ≈ 0.73, so the limit allows ≈ ⅓ × 0.75 × 0.73 × 1.93% ≈
  35 bp/yr ≈ **1.5 bp/side**. Expected result at 10 bp: **FAIL**. A pass would itself be a red flag (§3 rule: too
  good → look for look-ahead).
- Power: 84 events, SE ≈ 6.1 bp: even the paper's full +11.7 bp gives t ≈ 1.9 gross; a net t is lower.

## 8. Data windows
- **DEV:** 2016-01-01 → 2022-12-31 only. No PRE_DEV run (inside the paper's sample; adds no independent evidence).
- **Holdout:** never, for this exploration. A pass only permits a confirmation prereg, whose evidence would be forward
  (paper labs can't measure it: no auction on paper; live only).
- **Zero-trade measurement (can be done without registering a trial):** across DEV, the mean SPY/QQQ open→close
  return on a.m.-expiry Fridays vs other Fridays. If negative as the paper says (−15.7 bp), every slot's OPG **buy** of
  an index ETF on those Fridays pays the spike; log it as an execution-timing finding (ISSUES.md backlog).

## 9. Track
Exploration. Never deployable directly. Promotion = a new confirmation prereg + a lab sleeve swap under the cadence rule.

## 10. Trial accounting
Expected registry rows: 3 configs × 2 cost levels = 6 (`exploration` 3 + `stress` 3). The zero-trade measurement in
§8 is descriptive and logs no trial.
