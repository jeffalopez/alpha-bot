# EAP-1 earnings-announcement premium: results (EXPLORATION, DEV only, run once 2026-11-02)

Pre-registration: `research/prereg/explore_eap_8k.md` (committed alone in 090fee0 before any run). Runner:
`scripts/explore_eap_8k.py` (`--phase build`: EDGAR dates only; `--phase study`: one logged run; output
`~/alpha-bot/data/cache/explore/eap_8k_results.pkl`). Code: `strategies/explore_eap.py` (tests
`tests/test_explore_eap.py`: prediction rule, window rows, floor/fill, universe at entry, no-look-ahead check).
Registry: **9 rows** (1 event-screen row, base + 4 plateau at 5 bps, base at 10 / 20 bps and on the per-name spread
model), family tag `eap_8k`; registry N (`trial_stats()`) after the run: 646. No 2023+ data touched; no slot changed.

Execution note (no spec change): the first `study` call crashed when the portfolio step began, because the
predicted-date table was not a dated frame that `run_dev` could hard-clip. It had already printed the event-time
screen, which is unchanged in the logged run. The fix: the table is indexed by P (every P ≤ 2022-12-30). The
identical spec was then run once and logged. Nothing was tuned.

## Plain-English verdict (for Jeff)

**Question:** stocks tend to rise in the days around a company's scheduled earnings report (a well-known
academic finding). Can the bot earn that by holding each big company for the ~2 weeks around the date it reported
last year?

**Answer: no. In 2016–2022 large US stocks showed no earnings-announcement premium at all, and the strategy lost to
SPY.**
- Across 12,363 predicted windows the average stock beat SPY by **−0.04%** per window after costs (t −0.26,
  i.e. zero). Using the *actual* report dates (cheating on purpose, just to check) also gives about zero
  (−0.11%, t −0.64). So this is not a date-prediction problem: the premium simply isn't there for large caps in
  this period. Our "same date as last year" prediction was decent: 72% within 3 trading days of the real date.
- The portfolio made **8.6%/yr vs SPY 11.6%** (Sharpe excess of T-bills 0.42 vs 0.62, worst drop −39% vs −34%).
  It trades the whole book about **57 times a year**, so costs eat it: at 20 bps per trade it makes −0.4%/yr.
- Only one year (2020) was clearly positive (+18 points vs SPY). The book's beta is 1.11 (it holds equal-weighted
  stocks rather than SPY), so a high-beta rebound year helps it, but that is market exposure, not an announcement
  edge.

**Grade: C.** A clean null on DEV, inside the noise, and the event-time screen failed before any portfolio
number was seen. Nothing goes to the forward exam. Don't revisit unless the hypothesis is new (e.g. small caps
with a real spread model, which the literature says is where the premium lives).

## Setup
- Universe: point-in-time top-500 v2 (dq1, −30% delisting haircut), the A1/TM-1 panel; SPY added as the fill asset
  (dividend-patched benchmark bars). Window 2016-01-04 → 2022-12-30 (1,761 sessions); SPY total return on the same
  dates.
- Realized dates: 28,093 de-duplicated 8-K Item 2.02 announcements (2015-01 → 2022-12) from the cached submissions
  JSON of 1,175 CIKs. Predicted P = first session ≥ last year's d0 + 364 days: 23,730 in DEV mapped to an
  instrument, and **12,363** windows whose name was in the top 500 at the entry decision.
- Rule: hold from the open of P − 10 to the open of P + 2 (pre 10, post 1), 1/max(n, 30) each, the rest in SPY
  (SPY weight averaged 15%). Daily, band 0.2%, 5 bps base.

## Prediction quality (descriptive)
| Actual d0 vs P (sessions) | share |
|---|---|
| exactly P | 41% |
| within ±1 | 57% |
| within ±3 | 72% |
| inside the base window [P−10, P+1] | 66% |
| an actual 8-K within ±30 sessions | 99% |

## Event-time screen (bar 1; net 10 bps round trip, CR1 clustered by month, 81 clusters)
| Windows | n | mean net AR | t | hit rate |
|---|---|---|---|---|
| **Predicted, vs SPY (bar)** | 12,363 | **−0.042%** | **−0.26** | 49.1% |
| Predicted, vs EW top-500 | 12,363 | −0.024% | −0.17 | 49.8% |
| Oracle: actual d0, vs SPY (not tradeable) | 12,562 | −0.109% | −0.64 | 48.8% |
| Oracle: actual d0, vs EW | 12,562 | −0.093% | −0.63 | 49.6% |

By year, predicted vs SPY (mean net AR per window): 2016 +0.24%, 2017 −0.49%, 2018 −0.57%, 2019 +0.03%,
2020 +0.95%, 2021 −0.49%, 2022 +0.11%. Bar: mean > 0 and t ≥ 2.0, n ≥ 2,000 → **FAIL**.

## Portfolios (DEV, 2016-01-04 → 2022-12-30)
| Config | Sharpe xTB | CAGR | Max DD | Beta | Turnover/yr | Ann. excess vs SPY | PSR(excess) |
|---|---|---|---|---|---|---|---|
| **base (pre 10, post 1) @5** | **0.42** | **8.6%** | −38.6% | 1.11 | 56.9 | −1.8% | 0.33 |
| pre 8 @5 | 0.40 | 8.2% | −38.0% | 1.11 | 61.1 | −2.2% | 0.30 |
| pre 12 @5 | 0.46 | 9.5% | −38.5% | 1.12 | 52.4 | −0.9% | 0.41 |
| post 0 @5 | 0.35 | 6.9% | −39.1% | 1.11 | 58.9 | −3.3% | 0.21 |
| post 2 @5 | 0.43 | 8.9% | −37.8% | 1.11 | 54.2 | −1.4% | 0.36 |
| base @10 | 0.30 | 5.5% | −38.8% | 1.11 | 56.9 | −4.6% | 0.13 |
| base @20 | 0.06 | −0.4% | −44.9% | 1.11 | 56.9 | −10.3% | 0.01 |
| base @spread model (avg 23.8 bps) | −0.04 | −2.7% | −45.2% | 1.11 | 56.9 | −12.7% | 0.00 |
| EW top-500 (descriptive) @5 | 0.57 | 10.3% | −32.5% | 0.91 | 0.7 | −1.3% | 0.28 |
| **SPY** | **0.62** | **11.6%** | **−33.8%** | 1 | – | – | – |

Base minus the EW top-500 (both at 5 bps): −0.5%/yr, t −0.12. Per year (base minus SPY): 2016 +0.7%, 2017 −7.3%,
2018 −8.0%, 2019 −2.7%, 2020 +18.1%, 2021 −14.8%, 2022 −4.0%.

## Gates (N = 646 registry rows)
| Bar | Value | Pass |
|---|---|---|
| Event-time screen t ≥ 2 | t −0.26 | ❌ |
| PSR(excess) ≥ 0.80 | 0.33 | ❌ |
| DSR > 0.95 | 0.02 | ❌ |
| SPA (5 configs, excess) p_c ≤ 0.10 | 1.00 (best pre 12, still −0.9%/yr) | ❌ |
| Carver speed limit (excess, 10 bps) | cost 0.53 SR/yr vs limit 0.025 | ❌ |
| BHY excess Sharpe > 0 | −0.16 | ❌ |
| Sharpe > SPY at 20 bps | 0.06 vs 0.62 | ❌ |
| PBO < 0.5 | 0.55 | ❌ |
| Plateau neighbors PSR ≥ 0.70 | 0.21–0.41 | ❌ |

**Verdict: FAIL on every bar.** Pre-cost the excess Sharpe is only ≈ 0.10 (≈ +1%/yr, mostly beta 1.11 in a rising
market), and 57 turns a year cost ≈ 3%/yr at 5 bps.

## Why (interpretation)
- Frazzini-Lamont's and Savor-Wilson's premium is measured mostly on pre-2010 CRSP samples, much of it gross and
  long-short, monthly. For 2016–2022 top-500 names we find nothing in either the predicted or the actual windows.
  That fits post-publication decay (McLean-Pontiff) and the E-PEAD8K finding that large-cap earnings information
  is priced fast. The two results together say the large-cap earnings calendar carries no free edge in DEV.
- PRE_DEV, INTL and the holdout were not run: no free point-in-time pre-2016 stock panel. They are not needed, since
  the DEV screen failed.

## Trial accounting
9 rows logged at 2026-11-02T17:32Z (`eap_8k_window_event_screen`, `eap_8k_window` × 8). No other configuration was
run. The oracle and EW tables are descriptive, computed in the same run, and not logged as trials (not
strategies).
