# R4-1 `core_portfolio`: robustness gates before holdout look #2

Run once on 2026-10-31 by `scripts/robustness_gates.py --log` (code and run spec committed in 1a0a43a before
the run). The gates were pre-committed in ISSUES.md → Decisions ("Extra robustness gates before holdout look #2",
8faa59f) before any of these results existed. Raw numbers: `core_portfolio_gates_results.json`. Descriptive
add-ons computed after the run from the same series (excess-of-cash Sharpe, trend-sleeve attribution; nothing
new tested, nothing logged): `scripts/robustness_gates_extra.py` → `core_portfolio_gates_extra.json`. No 2023+
data was loaded anywhere.

**Amendment applied (stricter only):** after the run, the coordinator added a pre-committed amendment to
ISSUES.md (written without seeing any gate result). Every Sharpe-based gate must **also** pass with Sharpe in
excess of T-bills (`CASH`, FRED DTB3 daily), and a gate counts as PASS only if both the rf = 0 and the
excess-of-T-bills versions pass. Disclosure: I had already computed the excess Sharpes as a descriptive add-on
before the amendment arrived. The amended bars are the gates' own bars with Sharpe swapped for excess Sharpe;
nothing else changed. The verdicts are computed in `robustness_gates_extra.excess_gates()`.

## Plain-English summary

| Gate | Result | In one line |
|---|---|---|
| **G-plateau** (gate) | ✅ **PASS** (rf 0 ✅ and excess-of-T-bills ✅) | Moving each knob ±25% barely changes the result. The worst neighbor keeps 92% of the center's Sharpe (90% on excess Sharpe; bar 80%), and the worst drawdown is 1.17× the center's (bar 1.5×). Three of six neighbors score *higher* than the registered setting, so it isn't a lucky peak. |
| **G-international** (gate) | ✅ **PASS** (rf 0 ✅ and excess-of-T-bills ✅) | With a foreign country fund in place of SPY, the core beat that country's buy-and-hold on Sharpe in **7 of 7** countries, on both Sharpe definitions (bar: 4). Median max drawdown −15% vs −61% (bar: smaller). |
| Deep history 1970–1992 (report only) | informative | On a rough monthly rebuild, the core matched the market's 11.4% CAGR with about half the volatility, and lost −9% in the 1973–74 bear vs the market's −46%. That edge came almost entirely from 1970–74, when the core sat largely in T-bills and gold. Gold supplied roughly half of the core's 1970–74 return, and Americans couldn't legally own gold until 1975. After 1975 it tied the market on risk-adjusted return, with much smaller drawdowns. |
| Correlated shock (report only) | informative | On a day when stocks, bonds, gold and commodities all fall together, the core loses about **70% as much as SPY** (median −5.5% vs −8%; worst −6.9%). Diversification fails on exactly those days. Only its cash share protects it. |

**Decision: both gates pass, on both Sharpe definitions, so R4-1 may spend holdout look #2.** Its precondition from the backlog still
applies: build the registered `core_portfolio` wrapper and its parity test first. The R3-2 blend didn't need
these gates, so they weren't run on it. Trial accounting: 27 new trials (6 `plateau`, 16 `robustness_intl`,
5 `robustness_deephist`) plus 1 `rerun` (the center). The registry now has 204 rows, N = 183 under
`trial_stats()`. **Plateau rows count toward N.**

What this does and doesn't show: the core is a **robust drawdown reducer**, across nearby settings, other
developed markets, and (roughly) the 1970s–80s. It isn't a return enhancer. CAGR is below buy-and-hold in
Canada, Australia, Switzerland and the US, and below the market in 1975–92. The international pass leans
heavily on the US-listed multi-asset trend sleeve, which is identical in every country test (see the caveats).

---

## G-plateau (gate): ✅ PASS

PRE_DEV primary window 2007-02-28 → 2015-12-31 (R4-1's registered window), **10 bps**, longhist (`extend=True`),
cash = `CASH` T-bills, R3-1 FDM frozen at 1.1316, allocator sleeve simulations at 5 bps (frozen spec). One
parameter moved at a time (`strategies/robustness.PLATEAU_NEIGHBORS`):

- σ_target 12% / 20%, applied to **both** B1 and R3-1.
- Fixed budgets ±10 pp between the 60% equity-timing bucket and the 40% trend sleeve (70/30 and 50/50), with
  B1:R3-1 kept at 2:1.
- Vol window 15 / 25 days, applied to both B1 and R3-1. The trend sleeve's 63-day vol isn't a gate parameter.

Bars: Sharpe (rf 0) ≥ 0.8 × 0.796 = **0.637**; excess-of-T-bills Sharpe ≥ 0.8 × 0.717 = **0.573**
(amendment); |max DD| ≤ 1.5 × 10.4% = **15.6%**.

| Run (10 bps, 2007-02-28 → 2015-12-31) | Sharpe (rf 0) | × center | Excess Sharpe | × center | Max DD | × center | CAGR | Vol | Turnover/yr | 2008 | Sharpe ≥ 0.8× | Excess ≥ 0.8× | DD ≤ 1.5× |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Center (registered core)** | 0.796 | 1.00 | 0.717 | 1.00 | −10.4% | 1.00 | +6.2% | 8.0% | 3.74 | −3.7% |  |  |  |
| σ_target = 12% | 0.731 | 0.92 | 0.644 | 0.90 | −9.6% | 0.93 | +5.2% | 7.3% | 4.50 | −3.0% | ✅ | ✅ | ✅ |
| σ_target = 20% | 0.794 | 1.00 | 0.719 | 1.00 | −12.1% | 1.17 | +6.6% | 8.5% | 3.30 | −4.4% | ✅ | ✅ | ✅ |
| Budgets 70/30 (equity bucket / trend) | 0.774 | 0.97 | 0.699 | 0.98 | −12.0% | 1.15 | +6.4% | 8.5% | 3.66 | −5.3% | ✅ | ✅ | ✅ |
| Budgets 50/50 | 0.819 | 1.03 | 0.735 | 1.03 | −9.3% | 0.90 | +6.1% | 7.6% | 3.82 | −2.1% | ✅ | ✅ | ✅ |
| Vol window = 15 | 0.802 | 1.01 | 0.722 | 1.01 | −10.4% | 1.01 | +6.2% | 7.9% | 4.12 | −4.0% | ✅ | ✅ | ✅ |
| Vol window = 25 | 0.828 | 1.04 | 0.749 | 1.05 | −10.1% | 0.98 | +6.5% | 8.0% | 3.40 | −3.3% | ✅ | ✅ | ✅ |

SPY buy-and-hold over the same window: Sharpe 0.404 (excess 0.375), max DD −55.2%, CAGR 6.6%. Center reproduces
the registered 10-bps row (0.796, −10.4%). Hansen SPA vs SPY over the 7-member plateau family (reported, not a
bar): p = 1.00 on raw excess returns (every member earns less than SPY), p = 0.024 vol-matched (the Sharpe edge
survives the search over the neighbors; the vol-matched version isn't implementable without leverage).

Reading: the response surface is flat. The two largest moves are expected mechanics. σ 12% holds more cash and
trades more, so it has a lower Sharpe; σ 20% and a 70% equity bucket take more equity risk, so they have a
deeper DD. Neither comes close to a bar.

## G-international (gate): ✅ PASS

Frozen core with an iShares single-country ETF in place of SPY in the B1 and R3-1 sleeves (`SymbolSwap`). The trend
sleeve is unchanged (SPY/EFA/IEF/TLT/GLD/DBC), cash = US T-bills. That's a **USD investor's** view: the country
returns include the currency move. Window 2000-01-03 → 2022-12-30 (ETFs launched 1996-03-18, so there are ≥ 3.5
years of warm-up), **10 bps**. All seven primary countries have data, so the spares (EWN, EWD) weren't used.
Comparator: the same ETF bought and held, same window and costs. Both Sharpe definitions are gated: rf = 0 (house
convention, as the gate was defined) and excess of US T-bills (the amendment). T-bills averaged 1.6%/yr here.

| Country (ETF) | Core Sharpe | B&H Sharpe | Core > B&H | Core max DD | B&H max DD | Core CAGR | B&H CAGR | Core vol | B&H vol | Core 2008 | B&H 2008 | B1 alone Sharpe / max DD | Excess Sharpe core / B&H / B1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Japan (EWJ) | 0.445 | 0.146 | ✅ | −13.6% | −58.9% | +3.3% | +0.8% | 8.1% | 21.8% | −1.1% | −27.0% | 0.146 / −47.7% | 0.25 / 0.08 / 0.05 |
| Germany (EWG) | 0.488 | 0.221 | ✅ | −16.2% | −67.6% | +3.9% | +2.4% | 8.5% | 26.3% | −7.1% | −43.5% | 0.192 / −52.4% | 0.30 / 0.16 / 0.10 |
| United Kingdom (EWU) | 0.475 | 0.218 | ✅ | −15.5% | −64.0% | +3.6% | +2.4% | 8.0% | 23.3% | −4.6% | −46.5% | 0.169 / −40.6% | 0.28 / 0.15 / 0.07 |
| Canada (EWC) | 0.698 | 0.374 | ✅ | −18.5% | −60.8% | +5.7% | +6.1% | 8.5% | 23.0% | −3.6% | −44.4% | 0.442 / −38.6% | 0.51 / 0.31 / 0.34 |
| Australia (EWA) | 0.635 | 0.410 | ✅ | −14.4% | −67.0% | +5.3% | +7.7% | 8.8% | 27.2% | −3.3% | −48.0% | 0.417 / −33.6% | 0.46 / 0.35 / 0.32 |
| Switzerland (EWL) | 0.692 | 0.382 | ✅ | −13.7% | −51.6% | +5.4% | +6.0% | 8.1% | 21.1% | −2.0% | −27.2% | 0.433 / −36.8% | 0.50 / 0.31 / 0.33 |
| France (EWQ) | 0.516 | 0.275 | ✅ | −15.0% | −61.4% | +4.1% | +3.8% | 8.5% | 25.8% | −4.2% | −41.6% | 0.219 / −44.7% | 0.33 / 0.21 / 0.12 |
| *United States (SPY), reference only* | *0.773* | *0.407* | | *−12.8%* | *−55.2%* | *+5.8%* | *+6.3%* | *7.6%* | *19.8%* | | | *0.470 / −45.3%* | *0.57 / 0.33 / 0.36* |

**Gate:** Sharpe wins 7/7 at rf 0 and 7/7 on excess-of-T-bills Sharpe (bar ≥ 4 for each). Median max DD −15.0%
(core) vs −61.4% (B&H) (bar: smaller). ✅ on both. The narrowest excess-Sharpe margin was Australia (0.46 vs
0.35). Daily correlation of the core with the country B&H was 0.75–0.81.

For information: **B1 alone** beat buy-and-hold on Sharpe in only **3 of 7** countries (Canada, Australia,
Switzerland; Japan tied at 0.146), and in 2 of 7 on excess-of-cash Sharpe. Its median max DD was −40.6%. Vol
targeting by itself doesn't travel well. The core's international win comes from combining the equity timing with
the multi-asset trend sleeve, not from the vol dial.

## Deep history 1970–1992 (report only)

There are no ETFs before 1993, so this is a **monthly approximation** from free data (`data/deephist.py`,
`backtest/monthly_proxy.py`):

- **Equity:** Ken French market (Mkt-RF + RF). The daily file runs the **actual daily B1 and R3-1 rules**, with
  fills at the next close (a one-day delay).
- **10y Treasury:** FRED DGS10 month-end yields, with a 10-year par bond repriced each month. That's the exact
  form of the modified-duration formula. Check: vs IEF 2002-09 → 2022, monthly correlation 0.990, 2.9% vs 3.5%/yr.
- **Gold:** datahub.io monthly **average** prices. Averaging smooths the data: vs GLD 2005–2022 the monthly
  correlation is 0.59 and vol is 13% vs 17%. To remove the spurious autocorrelation, the trend signal on gold is
  lagged one extra month.
- **Cash:** FRED DTB3 (the same `CASH` index used everywhere). **CPI:** FRED CPIAUCSL, for real returns only.
- **Trend sleeve:** 1/3/6/12-month trend vs cash on equity, bond and gold, with 12-month inverse-vol weights
  (the live sleeve uses 63 days; three monthly observations are too few).
- **Core proxy:** the frozen allocator (40/20/40, ½ fixed + ½ inverse-vol, quarterly, 5% band) on monthly sleeve
  returns, with a 36-month covariance window. Costs: 10 bps on traded notional.

**Read the excess-of-cash Sharpe, not the house rf = 0 Sharpe.** T-bills paid 7.8%/yr over 1970–92, so T-bills
alone score an rf = 0 "Sharpe" of 9.0.

| Curve (1970-01 → 1992-12, monthly, 10 bps) | CAGR | Real CAGR | Vol | Sharpe (rf 0) | Excess Sharpe | Max DD | 1973-01 → 1974-09 bear | 1987-08 → 11 | 1990-06 → 10 | Stagflation 1973–81, real CAGR | 1982-08 → 1992 bull |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B1 daily (actual rule) | +11.1% | +4.8% | 15.6% | 0.75 | 0.27 | −41.0% | −41.0% | −24.0% | −15.4% | −2.6% | +420% |
| R3-1 daily (actual rule) | +10.4% | +4.2% | 13.0% | 0.83 | 0.24 | −22.7% | −15.3% | −19.9% | −9.2% | −2.2% | +299% |
| B1 monthly approx (12-month vol) | +9.8% | +3.6% | 15.6% | 0.68 | 0.19 | −46.5% | −46.5% | −24.4% | −16.9% | −4.4% | +402% |
| Trend sleeve, monthly (equity/bond/gold) | +11.5% | +5.3% | 6.1% | 1.83 | 0.58 | −7.0% | +20.8% | −3.0% | −2.6% | +2.4% | +201% |
| **Core proxy** | **+11.5%** | **+5.2%** | **9.5%** | 1.19 | **0.39** | **−16.5%** | **−9.0%** | −14.1% | −8.6% | +0.2% | +294% |
| Market (French, buy & hold) | +11.4% | +5.1% | 16.6% | 0.73 | 0.28 | −46.5% | −46.5% | −27.1% | −16.9% | −2.8% | +474% |
| 60/40 market / 10y bond (no costs) | +10.9% | +4.7% | 11.6% | 0.95 | 0.30 | −30.3% | −30.3% | −15.9% | −9.3% | −3.5% | +407% |
| T-bills | +7.8% | +1.8% | 0.8% | 9.05 | n/a | 0.0% | +14.4% | +2.1% | +3.3% | −0.3% | +110% |

Sub-periods (excess-of-cash Sharpe, core vs market):

| Period | Core CAGR / vol / max DD | Market CAGR / vol / max DD | Excess Sharpe core / market |
|---|---|---|---|
| 1970–1974 (gold not legally investable for US persons until 1975-01-01) | +5.5% / 6.9% / −9.0% | −4.6% / 18.0% / −46.5% | −0.08 / −0.51 |
| 1975–1981 | +13.3% / 9.7% / −8.8% | +16.6% / 16.0% / −13.1% | 0.43 / 0.49 |
| 1982–1992 | +13.1% / 10.4% / −16.5% | +16.0% / 16.2% / −29.9% | 0.52 / 0.54 |

Trend-sleeve return attribution, Σ w(t−1)·r(t), per year:

| Period | Equity | 10y bond | Gold | Cash |
|---|---|---|---|---|
| 1970–1992 | 2.2% | 2.2% | 2.9% | 4.2% |
| 1970–1974 | 0.7% | 0.6% | 6.2% | 3.9% |
| 1975–1981 | 2.1% | 0.3% | 4.3% | 5.2% |
| 1982–1992 | 3.0% | 4.1% | 0.5% | 3.7% |

Over the whole period, the trend sleeve sat 50% in cash on average.

What it says:

- **1973–74 bear:** core −9.0% vs market −46.5%. B1 alone barely helped (−41.0%). The decline was slow and
  moderately volatile, so the vol dial stayed mostly invested. R3-1's trend exit helped (−15.3%), and the trend
  sleeve gained +20.8%, mostly from gold and T-bills. That matches the 2000–02 and 2008 pattern: the
  trend parts, not the vol dial, handle slow bears.
- **Stagflation 1973–81:** real CAGR: core +0.2%/yr, market −2.8%, 60/40 −3.5%, T-bills −0.3%. The core was
  the only equity-containing curve that roughly held its purchasing power, and gold did most of that work.
- **The edge is concentrated:** the whole 1970–92 excess-Sharpe gap over the market (0.39 vs 0.28) comes from
  1970–74. In 1975–81 and 1982–92 the core roughly ties the market on excess Sharpe (0.43 vs 0.49, 0.52 vs 0.54)
  with ~60% of its vol and smaller drawdowns, at a lower CAGR (13% vs 16%). So the honest reading is
  "drawdown reducer, roughly market-like risk-adjusted return", which is the same reading as on 1993–2022.
- B1 and R3-1 on their own are **not** better than the market on an excess-of-cash basis here (0.27 and 0.24 vs
  0.28). Their 1993–2015 Sharpe edge is partly a low-rates artifact of the rf = 0 convention (cash-heavy rules
  look better when cash pays nothing).

## Correlated shocks (report only; not trials, not logged)

`backtest/stress.py` with per-symbol shock sizes (`shock_symbols` as a dict). Panels are 1980–2022 longhist, as in
the round-4 rehearsals, at 5 bps. **Base dates:** the first session of every quarter from 2008-01 to 2022-10, 60
dates in all, with every asset trading and no cherry-picking. The core is re-run from scratch on each shocked path.
*Shock loss* = shocked vs unshocked equity on the shock's last session (the loss the shock itself caused).

- **A. Correlation-1 day:** one close-to-close day with SPY −8%, EFA −8%, TLT −5%, IEF −3%, GLD −5%, DBC −6%
  and no rebound (`CORRELATION_ONE_DAY`).
- **B. 2022-style month:** 21 sessions compounding to the September 2022 moves. That was the 2022 month in which
  all six fell, with the worst average: SPY −9.2%, EFA −9.2%, TLT −8.2%, DBC −7.0%, IEF −4.7%, GLD −2.9%.

| Shock (60 base dates) | Core shock loss: median / 10th pct / worst | SPY shock loss | Core impact after 63 sessions: median / worst | Core max DD within 63 sessions: median / worst | SPY max DD within 63 sessions: median / worst | Core exposure going in: median / max |
|---|---|---|---|---|---|---|
| A. Correlation-1 day | −5.5% / −6.7% / −6.9% | −8.0% | −6.0% / −8.8% | −6.4% / −12.3% | −10.6% / −40.2% | 0.80 / 1.00 |
| B. 2022-style month | −6.4% / −7.8% / −8.2% | −9.2% | −6.9% / −9.1% | −6.6% / −13.8% | −10.2% / −41.0% | 0.80 / 1.00 |

Worst base date for both shocks: 2018-01-02 (87% invested, everything trending up). The −40% SPY rows are the
2008-10 base date, where the real crash follows the synthetic shock.

What it says:

- **On a correlated day the core loses ~70% of SPY's loss.** That's far more than its everyday vol ratio (~0.4×
  SPY) would suggest. Bonds and gold, which normally cushion equity falls, fall too, and only the cash share
  (median 20% going in) protects. One such day uses up more than half of the core's draft p99 quarterly demotion
  band (−12.2%; `reports/stress/core_portfolio.md`).
- **Within the month the rules don't help.** The trend sleeve decides at month-ends and the allocator quarterly,
  so neither can act inside a 21-session decline. The synthetic month also has constant daily moves (no vol
  spike), so B1 and R3-1 see *falling* realized vol and don't cut exposure. Real 2022-style months come with
  higher vol, so this overstates the loss for the equity sleeves a bit. Real 2022 (DEV, seen): core −8.1% for the
  year vs SPY −18.2%.
- This is the known weak spot listed in the R3-2 and R4-1 registrations: a persistent positive stock–bond
  correlation. It doesn't change the gates, but it belongs in the go-live sizing: size the live core so a −7% day
  and a −8% month are tolerable.

## Caveats and limitations

- **G-international isn't seven independent tests.** About 44% of the core's capital is the US-listed trend
  sleeve (SPY, EFA, IEF, TLT, GLD, DBC), and it's identical in every country run. EFA itself holds these
  countries. The 7/7 mostly shows that "equity timing on a single country + a multi-asset trend sleeve + T-bills"
  beats a single country's buy-and-hold on Sharpe. B1 alone did not (3/7). The window (2000–2022) also overlaps
  the periods on which the US sleeves were already seen (PRE_DEV 2003+ and DEV).
- **Currency:** USD-denominated ETFs, so each test mixes local equity and FX. A local-currency investor would
  see different numbers. Cash is US T-bills.
- **Plateau:** the gate window is nine years (2007–2015), one secular bond bull plus one crisis. Neighbors share
  most of their returns, so "all pass" is weaker evidence than seven independent tests.
- **Deep history** is a proxy, not a backtest of the tradable portfolio:
  - monthly data for bonds and gold, and monthly-average gold prices;
  - no EFA/DBC legs, and a 12-month vol window in the trend sleeve;
  - next-close fills for the daily rules;
  - R3-1's FDM was estimated on VFINX 1981–1992, so 1981–92 isn't clean out of sample for R3-1 (one scalar, 1.13);
  - gold wasn't legally investable for US persons before 1975.
- **Shocks** are synthetic level shifts with no rebound, at 5 bps, on base dates from 2008–2022 only. The month
  shock has no vol spike (see above).
- Both gates are judged on rf = 0 Sharpe (as pre-committed) **and** on excess-of-T-bills Sharpe (the
  amendment). The excess versions were computed from the saved daily return files after the run, with `CASH`
  forward-filled onto the strategy calendar. The verdicts agree: plateau worst neighbor 0.644 vs center 0.717,
  i.e. 0.90×; international 7/7.
