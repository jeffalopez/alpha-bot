# Pre-registration: C3 `b1_growth_trend` (CONFIRMATION track)

Registered 2026-10-31, **before any C3 run**. Results seen so far for this idea: none of this rule.
Seen on the same data: B1 (PRE_DEV and DEV), R3-1 `spy_carver`, Faber 10-month SMA sanity run on
PRE_DEV (RESEARCH.md → "Our backtest results"). DEV has been looked at heavily and contains only one
recession (2020), so **DEV is a non-inferiority check only; PRE_DEV 1993–2015 is the primary
evidence.** Source rule: "Growth-Trend Timing" (Philosophical Economics, 2016; RESEARCH.md → "Macro,
cross-asset, and options edges").
Code: `strategies/round4_macro.py → B1GrowthTrend`; data `data/alfred.py`; runner
`scripts/round4_macro_trials.py` (one run, `--log`).

## 1. Hypothesis
On SPY (long-only, no leverage), multiplying B1's vol-target weight by a growth-trend gate (out of
equities only when the real-time unemployment trend is rising **and** SPY is below its 10-month SMA)
raises PRE_DEV Sharpe to ≥ B1's and cuts PRE_DEV max drawdown to ≤ B1's (B1: 0.63, −44.9% at 5 bps),
because it avoids most of the 2000–02 and 2008 bear markets while not paying trend whipsaws in
non-recession corrections (1998, 2011, 2015).

## 2. Causal mechanism: who pays us, and why
- **Economic story.** Large, persistent equity drawdowns cluster in recessions, when earnings fall
  and risk premia reprice (Ilmanen, *Expected Returns*). A plain price-trend filter exits every
  correction and pays whipsaw costs outside recessions. Rising unemployment is a coincident-to-early
  recession marker (it is the base of the Sahm rule), so requiring both conditions restricts exits
  to corrections that coincide with a deteriorating labour market.
- **Who is on the other side.** Investors who sell or rebalance for non-profit reasons during
  recessions (forced deleveraging, redemptions, margin calls, mandate constraints) and under-react
  early, then chase, the trend (Hurst-Ooi-Pedersen; Moskowitz-Ooi-Pedersen). Long-only means we only
  collect the "be out of falling markets" half. Outside recessions we simply keep the equity risk
  premium, paid to whoever bears equity risk.
- **Survival.** The rule is slow (a handful of switches per decade), so costs are trivial, and it
  needs only public monthly data. It would disappear if recessions stop producing long drawdowns,
  or if equities start bottoming *before* unemployment rises by much more than they have (in which
  case we re-enter late, as in 2009 and 2020).
- **No post-outcome conditioning:** only ALFRED vintages as published on each decision date are
  used (no revised data), and month-end SPY prices before the decision.

## 3. Berkin-Swedroe criteria
| Criterion | Evidence (cite) |
|---|---|
| Persistent | GTT tested by its author on US data 1930s–2015 (philosophicaleconomics.com/2016/01/gtt); trend over a century (HOP 1880–2013). |
| Pervasive | Weak: the unemployment leg is US-specific; trend is pervasive (MOP, 58 futures). |
| Robust | Two independent conditions, each with a textbook default lookback; no tuning. |
| Investable | One ETF + T-bills; expected < 1 switch/yr from the gate plus B1's ~2.5×/yr. |
| Intuitive | §2. Caveat: the source study is in-sample for the rule (and includes 1993–2015). |

## 4. Exact spec (frozen)
- **Universe:** SPY (longhist Yahoo total return; VFINX proxy before 1993-01-29 for warm-up only)
  and `CASH` (3-month T-bills from FRED DTB3). Same data as the R3 runs.
- **Unemployment data:** FRED/ALFRED `UNRATE` (seasonally adjusted, monthly), **all vintages**.
  `as_known_on(UNRATE, d)` = the latest vintage with vintage date ≤ d (no later revisions). A
  vintage date is the Employment Situation release date (usually the first Friday; released
  08:30 ET, so known by the close of that day; we still wait a day, below).
- **Decision dates:** for each release that **adds a new observation month** (the monthly jobs
  report), the **first trading session strictly after the release date**. Pure revision vintages
  (no new month) do not create a decision date, but are used if they are the latest vintage on a
  decision date.
- **UE_bad(d)** = last value of `as_known_on(UNRATE, d)` **>** mean of its 12 most recent
  monthly values (that value included).
- **T_bad(d)** = SPY close at the last month-end **strictly before** d < mean of the 10 most
  recent month-end closes (that one included). Month-end = last trading session of the month.
- **Exposure E(d)** = 0 if UE_bad and T_bad, else 1; held until the next decision date. E is
  undefined (strategy holds B1, i.e. E = 1) only if it cannot be computed; see §8 for the window.
- **Weight:** SPY = E × B1 held weight, where B1 = `spy_voltarget` unchanged
  (w = min(1, 16%/σ̂₂₀), daily, 0.10 band). Rest in `CASH`. Rebalances = B1's change dates ∪ the
  decision dates on which E changes. Decide at close t, fill at open t+1 (vector engine).

| Parameter | Value | Source |
|---|---|---|
| Unemployment trend window | 12 months (mean incl. latest) | GTT (Philosophical Economics 2016) |
| Price trend window | 10 month-ends (SMA) | Faber 2007; GTT |
| Combination rule | out iff both bad | GTT |

B1's parameters (16%, 20d, 0.10 band) are inherited unchanged, not free here.
- Costs: 5 bps base; stress 10 and 20 bps (`kind="stress"`).

## 5. Plateau test
**Not run (no variants).** As in R3-1, this confirmation trial uses only published defaults; no
other windows, thresholds or rules are tested. If it fails, it fails; no re-run. (Deviation from
TEMPLATE §5, stated up front; listed as a limitation.)

## 6. Metrics
Primary: Sharpe and max drawdown vs B1 on identical data/windows/costs. Reported: CAGR, vol,
turnover, PSR of excess vs SPY, SPA vs SPY, time in market, calendar-year returns for 2001, 2008,
2020, 2022, the number of gate exits and the **false-signal count** (an exit episode — E 1→0 until
the next E 0→1, or window end — is *false* if SPY's total return over the episode exceeded CASH's).
Sharpe uses rf = 0 (house convention).

## 7. Pass bars (all must hold)
1. **PRE_DEV:** Sharpe(C3) ≥ Sharpe(B1) **and** |max DD(C3)| ≤ |max DD(B1)| at **5 and 10 bps**.
2. **Carver speed limit** at 10 bps (`validation.speed_limit_from_returns`, `basis="absolute"`, a
   risk-reduction overlay) on PRE_DEV: cost ≤ ⅓ × 0.75 × pre-cost Sharpe.
3. **DEV non-inferiority:** DEV Sharpe(C3) ≥ DEV Sharpe(B1) − 0.10 at 5 bps.

Reported, not bars: Hansen SPA vs SPY (`validation.spa_registry`, excess mode; family = this one
spec), DSR, 20-bps results.

## 8. Data windows
- **PRE_DEV (primary):** 1993-01-29 → 2015-12-31. Weights computed causally on all history ≤ window
  end; evaluation starts at the window's first session. B1 re-run on the identical window as the
  comparator (`kind="rerun"`: it duplicates the R3 B1 comparator spec).
- **ALFRED coverage rule (fixed now, before looking):** no pseudo-vintages are built from revised
  data. If ALFRED has no UNRATE vintage (with ≥ 12 observations) on or before a decision date, the
  evaluation window starts at the first decision date that has one, and B1 is evaluated on that
  identical window.
- **DEV (non-inferiority):** 2016-01-04 → 2022-12-30, same data.
- **Holdout:** not touched here. If C3 passes, a holdout look via `backtest/holdout.py` needs its own
  registration and is counted as a separate look.

## 9. Track
Confirmation. Passing still requires holdout + ≥ 3 months of paper incubation before capital.

## 10. Trial accounting
C3: PRE_DEV 5 (`robustness_predev`) + DEV 5 (`dev`) + 4 stress rows (10/20 bps × 2 windows) = 6
trials. B1 comparators: 6 `rerun` rows (not trials). All logged with daily returns saved.
