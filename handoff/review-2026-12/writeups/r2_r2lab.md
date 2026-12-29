# r2lab: three allocation ideas pre-registered, run once, then attacked (Dec 29 2026)

Nothing dated 2023+ was loaded. Rules were written and hashed at 08:41 UTC, before any strategy number (`r2lab_scripts/prereg_lock.txt`):
[common](prereg_r2lab_common.md), [paid duration](prereg_paid_duration.md), [trend overlay](prereg_trend_overlay.md), [steady 2x](prereg_steady2x.md).
Code: `r2lab_scripts/` (`build_data.py`, `core.py`, `run_all.py` = the registered runs, `kill2.py` = extra attacks written after seeing results).

## Answer
- **Nothing is proven. Nothing here deserves a paper slot or money.**
- **Best lead: 100% equity + a 30% long/short trend overlay.** +1.95 pp/yr over 58 years, and it survived every return attack. But it **fails one of its own
  bars** (worst 3 years -3.6 pp/yr against a -2.5 limit), and since the rule was published in 2012 the gain is **+0.4 pp/yr with a 95% range of -2.2 to +2.9**.
- **Paid duration passes every registered bar and I still say park it.** The gate isn't shown to beat an always-on overlay, and it has lost 0.6 pp/yr since mid-2012.
- **Steady 2x core is dead by its rule** (two very narrow misses). It is a crash-protection book: without its five best years it only ties with equity.
- Forward data can't settle any of them: 110 to 420 years for 80% power at half the measured gap. These are choices about priors, not tests to wait for.

## What could and couldn't be tested
| Idea | Tested? | Why |
|---|---|---|
| D3 paid duration | Yes, 1965-2022 | added daily 10-year yields from 1962 (public HF copy of FRED) |
| D1 trend stack | **Only a 3-market stand-in** | no AQR factor file or CTA index in an open source; the futures sets on Hugging Face are gated and I left them alone |
| alloc's steady 2x core | **Cut-down core** | no EFA, DBC or daily gold before 2008; sleeve = equity, 10-year Treasury, GLD from 2008 |
| D2 futures financing | Not a test | leveraged-fund series missing; financing sensitivity is shown below |
| D4 leverage hurdle | No | needs Shiller earnings (CAPE); not found |
| Stock ideas 1-4, odd lots | No | need stock-level opens, French 2x4x4 files, Open Source Asset Pricing or EDGAR events |

## All 8 runs, 1965-2022, after costs (5 bp a side + financing)
Equity: 9.97%/yr, max fall -50.8% (month ends). Bills 4.45%. "Same-risk" = equity and bills mixed to the run's volatility.

| Run | CAGR | Gap vs equity [95% CI] | Max fall | Fall gap [95% CI], + = shallower | vs same-risk | Family p (equity / same-risk) |
|---|---|---|---|---|---|---|
| **PD** slope + bond trend | 10.85 | +0.88 [0.1, 1.7] | -47.0 | +3.8 [-1.5, 6.8] | +0.81 | 0.086 / 0.116 |
| PD-S slope only | 10.73 | +0.77 [-0.3, 1.9] | -48.1 | +2.7 [-6.4, 7.1] | +0.63 | 0.31 / 0.41 |
| PD-A always on (control) | 10.57 | +0.60 [-0.6, 1.9] | -49.6 | +1.2 [-8.4, 6.7] | +0.41 | 0.49 / 0.62 |
| **TO** 12-month trend, 30% | 11.92 | **+1.95 [0.7, 3.2]** | -46.6 | +4.1 [-2.9, 13.3] | +1.82 | **0.007 / 0.017** |
| TO-B 1/3/12-month blend | 11.27 | +1.31 [0.4, 2.2] | -47.7 | +3.1 [-1.5, 11.1] | +1.30 | 0.016 / 0.017 |
| TO-X bonds and gold only | 11.47 | +1.50 [0.4, 2.7] | -49.7 | +1.1 [-2.7, 8.4] | +1.47 | 0.032 / 0.036 |
| **S2** core-lite at 2.0x | 11.90 | +1.93 [-0.1, 4.1] | **-33.5** | +17.3 [-6.8, 29.3] | +1.73 | 0.16 / 0.23 |
| S2.5 at 2.5x | 12.99 | +3.02 [0.3, 5.9] | -42.0 | +8.8 [-18.5, 19.8] | +2.05 | 0.081 / 0.27 |

12-month blocks, 10,000 draws. Longer blocks (24, 60 months) give the same answer. No drawdown gap is statistically clear.

**The family p is too kind.** It counts my 8 runs, not the repo's ~800 trials or the literature that picked the 12-month rule partly on these markets and years.
Multiplying TO's single-run p (0.001) by 800 leaves nothing. The only span clean of that is after 2012, below.

## By period: gap vs equity, pp/yr
| Window | PD | PD-A | TO | TO-B | TO-X | S2 | S2.5 |
|---|---|---|---|---|---|---|---|
| 1965-1981 (yields rising) | -0.10 | -1.87 | +1.78 | +1.89 | +1.51 | -0.54 | -1.31 |
| 1965-1992 | +0.91 | +0.03 | +1.82 | +1.41 | +1.82 | +0.86 | +1.09 |
| 1993-2022 | +0.86 | +1.14 | +2.07 | +1.21 | +1.21 | +2.93 | +4.83 |
| Post-publication, PD: 1997-2022 | +0.88 | +1.15 | | | | | |
| Post-publication, TO: 2012-06 to 2022 | -0.58 | -0.50 | **+0.41** | -0.04 | +0.05 | -0.09 | +2.31 |
| Without 2000-02 and 2008 | +0.63 | +0.21 | +1.80 | +1.29 | +1.52 | +0.96 | +2.47 |
| ... same, vs the **same-risk** mix | +0.42 | -0.25 | +1.43 | +1.21 | +1.41 | **+0.28** | +0.23 |

## Registered bars and kill tests
| Test (bar) | PD | TO | S2 |
|---|---|---|---|
| a. gap >= +0.3 | +0.88 ok | +1.95 ok | +1.93 ok |
| b. both sub-periods >= 0 | +0.88 / +0.88 ok | +2.28 / +0.41 ok | +0.86 / +2.93 ok |
| c. fall <= 1 pt deeper | ok | ok | ok |
| d. same-risk >= +0.3, full and ex-crisis | +0.81 / +0.42 ok | +1.82 / +1.43 ok | +1.73 / **+0.28 FAIL** |
| e. signal one month late (S2: one day) | +0.96 | +1.83 | +1.81 |
| e. all costs doubled | +0.71 | +1.33 | +0.88 |
| e. without its 5 best years | +0.11 | +1.08 | **-0.01 FAIL** |
| e. 8 later starts, 1970-2005 | 8 of 8 positive (low +0.60) | 8 of 8 (low +1.42) | 8 of 8 (low +2.01) |
| Extra bar | beats PD-A: ok | halved premium +0.61 ok; worst 3 years **-3.58 vs -2.5 FAIL** | daily fall -36.7 vs -55.2: ok |
| **By the rule** | **LEAD, not PROOF** | **not a LEAD** (1 miss) | **dead** (2 misses) |

S2's misses are 0.02 and 0.01 pp. I don't round them up, and the other evidence points the same way.

## Further attacks (after seeing the results; diagnostics only)
**Trend overlay (TO)**
- A second, loop-written version matches to 1e-16, so no look-ahead between the two codes.
- *Real timing or a hidden long position?* Timing: 1.93 of the 2.42 pp gross; constant tilts add 0.50. Shifting the same positions to other
  dates gives 0.37 on average, and almost none of the ~650 shifts did as well.
- Drop any one market: still +1.26 to +1.36. Use gold only after GLD prices exist (2008+): +1.26. From 1983, once the futures existed: +2.01.
- Late signal, double cost and no best five years together: +0.26.
- **What does hurt it is time:** the overlay's gross Sharpe is 0.59 over the full period but 0.27 since June 2012. That fits the CFM paper in round 1 (slow trend 0.70 to 0.40).
  At 0.27-0.40 it earns about 1.1-1.6 pp gross and costs 0.56: **my forward guess is +0.5 to +1.1 pp/yr** [judgement], close to round 1's +0.2 to +1.1.
- It trailed in 25% of 3-year spans; the worst ended January 2019 (-4.0 pp/yr on compounded returns).
- Jeff can't run this version: it shorts, and one 10-year note future is about $100k against an average bond leg of 0.32 x the account.
  Only a fund with futures inside can, and three markets say little about RSST: trend managers have differed by up to 10 pp/yr (round 1).

**Paid duration (PD)**
- Gate vs always-on: **+0.28 [-0.5, +1.1]**. Vs a constant overlay of the same average size (0.23): +0.58 [0.1, 1.1]. Placebo shifts do as well 0.5% of the time.
- 10-year yields began at 4.2% and ended at 3.9%, so the full-period gap isn't a falling-yield windfall. But the gain sits in 1982-2012.
- My bond model runs about 0.5 pp/yr below IEF (no roll-down). Adding that back: +1.01. Real IEF returns from 2008: +0.95 overall, still -0.30 since mid-2012.
- It did its job in 2022: off all year, against a -31% fall for the slope-only and always-on versions in 2021-22 (equity -24%).

**Steady 2x (S2)**
- 2008 alone supplied +28.9 pp and 1974 +17.8. Best and worst five years both removed: -0.02. Mid-2012 to 2022: -0.09. 2016-22: -0.15.
- Gap by borrowing spread over bills: 0% +2.79, 0.8% +2.33, 1.5% +1.93, 2.6% (margin) +1.30. So cheaper financing (the D2 idea) is worth about 0.6 pp per 1% here
  (average borrowing 0.51 of equity). That is arithmetic, not an edge.
- It never fell more than -36.7% (daily) against -55.2%. As "about equity's return, about two-thirds of the fall" it is the best fit of the three to Jeff's goal,
  which supports alloc's reading. As "beats SPY" it is not supported. S2.5's higher return is mostly more risk (same-risk ex-crisis +0.23).

## What to do
| Idea | Verdict | Years for 80% power: half the gap / full gap |
|---|---|---|
| Trend overlay | **No slot.** Free option: the bot's FWD-0 virtual rows already track RSST, so write down now that "70% SPY + 30% RSST, monthly" will be computed from those rows and read once, as a check of the fund and its costs, never as proof | 110 / 28 (at the post-2012 gap: ~600) |
| Paid duration | **Park.** Revisit only with other countries' yields (6+ markets), which is the one test with real power | 242 / 61 |
| Steady 2x core | **Dead as a SPY-beater.** Reopen only if the goal becomes "less fall for about the same return" | 422 / 106 |

A better next step than any forward test is more *independent* history: AQR's 58-market trend factor for D1, multi-country yields for PD. Both need a person to download a file.

## Tries counted
8 registered runs, 1 look each (one restart after a print-format crash; same code and seed, same numbers). Kill tests: 3 registered stresses x 3 ideas. After the fact: about 20 diagnostics in
`kill2.py`, none selectable. For the repo's ledger: +8.

## Limits
- Equity before 1993 is the CRSP market, not SPY. Bills are the 1-month series. Falls use month-end values unless marked daily.
- Gold before 2008 is a monthly average (signals lagged one extra month, volatility scaled up). A trader could only approximate that price.
- Costs of 5 bp and 0.5-1.5% spreads are generous to the 1960s-70s, when the futures did not exist.
- I knew the broad history when I chose the rules. 1965-79 was new to the repo, not to finance.
- FF/SPY/GLD data come from the repl reviewer's folder. New files: `r2lab_dgs10_1962_1996.csv`, `r2lab_gold_monthly_avg_1970_2013.csv` (sources in the data README). Don't commit Yahoo-derived ones.
