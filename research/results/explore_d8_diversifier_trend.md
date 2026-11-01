# D8 results: diversifier-first trend sleeve (EXPLORATION)

Prereg: `research/prereg/explore_d8_diversifier_trend.md` (committed fad5a29 before any run). Runner:
`scripts/explore_d8_diversifier_trend.py --log` (run once, 2026-11-01). Registry: 22 rows appended to
`research/trials.csv` (14 `exploration` trials + 8 `rerun` comparators), all with daily returns saved; N
after the run = 311. Data: longhist Yahoo + FRED DTB3, `extend=True`, loaded to 2022-12-31 only. **No 2023+
data was read.** Comparator check before the run: frozen core 2007-02-28 → 2015 on this panel reproduces the
registry exactly (Sharpe 0.8189, CAGR 6.43%, max DD −10.18%).

## Plain-English summary (for Jeff)

1. The rule for picking "crash hedges" kept only **short-term Treasuries (SHY) and the US dollar (UUP)**.
   Long Treasuries, TIPS, gold, credit and commodities all failed it: over 1993–2015 they tended to move
   *with* stocks in stocks' worst months.
2. So the new sleeve is mostly a cash-like bond fund. Swapping it into the core (D8-A) or adding it (D8-B)
   makes the core lose less in every crash, but mainly because the whole book holds less risk (volatility
   about 5.5% instead of 7.9%), and it earns less (CAGR about 6.0–6.5% instead of 7.8% over 1993–2015).
3. Formally, D8-A **fails** (its risk-adjusted return is lower than the core's over 1993–2015) and D8-B
   **passes** every pre-registered bar. But when the current core is simply held with more T-bills to the
   same risk, it does about as well. D8-A does worse than that. D8-B is a little better, by less than
   1 point per crash, and mostly in 2022, from the dollar. The Sharpe gain is +0.01, well inside the noise.
4. Verdict: **no real edge found; grade C.** The pass comes from de-risking, which we already get for free
   by holding more cash. Not worth a confirmation registration. Nothing changes in the live or paper books.

## Step 1: the asset rule (1993-02 → 2015-12, 28 worst SPY months, threshold −4.50%)

| ETF | Worst months with data | Corr with SPY in those months | Mean return in them | Selected |
|---|---|---|---|---|
| SHY (VFISX proxy before 2002) | 28 | −0.26 | +0.66% | ✅ |
| IEF (VFITX proxy) | 28 | +0.18 | +1.79% | ❌ |
| TLT (VUSTX proxy) | 28 | +0.20 | +2.91% | ❌ |
| TIP | 14 | +0.88 | −0.22% | ❌ |
| LQD | 16 | +0.48 | −0.22% | ❌ |
| HYG | 14 | +0.80 | −4.48% | ❌ |
| GLD | 14 | +0.58 | +2.33% | ❌ |
| SLV | 14 | +0.41 | −1.37% | ❌ |
| DBC | 14 | +0.58 | −6.13% | ❌ |
| UUP | 14 | −0.57 | +2.29% | ✅ |
| DBMF, KMLM | 0 (launched 2019/2020) | — | — | not testable; excluded |

Note: IEF/TLT had *positive* average returns in crash months (+1.8% / +2.9%) but a slightly positive
correlation *within* those months. The brief's correlation rule is not the same as "pays off in crashes". It
removes the long bonds that a "pays off" rule (mean ≥ 0) would have kept. This is a property of the brief's
rule, found after the run. It must not be used to re-pick the list here. A different rule would be a new
hypothesis on a window that has now been seen.

Mean sleeve weights: 1993–2015 SHY 69%, UUP 2%, cash 29%; DEV SHY 43%, UUP 9%, cash 48%.

## Headline (5 bps; xT-bill = excess-of-T-bill Sharpe)

| Run | CAGR | Sharpe (rf 0) | xT-bill Sharpe | Vol | Max DD | Mean crash DD | SPY xT-bill / max DD |
|---|---|---|---|---|---|---|---|
| Core, PRE_DEV 1993–2015 | 7.80% | 0.986 | **0.652** | 7.9% | −12.5% | −8.9% | 0.407 / −55.2% |
| D8-A swap, PRE_DEV | 6.02% | 1.103 | **0.615** | 5.4% | −8.1% | −6.0% | |
| D8-B add, PRE_DEV | 6.49% | 1.123 | **0.661** | 5.8% | −7.1% | −5.8% | |
| Core, DEV 2016–22 | 6.69% | 0.899 | **0.751** | 7.5% | −11.3% | −10.0% | 0.614 / −33.7% |
| D8-A, DEV | 5.02% | 0.976 | **0.760** | 5.2% | −7.3% | −6.1% | |
| D8-B, DEV | 5.25% | 0.962 | **0.758** | 5.5% | −8.2% | −6.8% | |
| D8 sleeve alone, PRE_DEV / DEV | 3.85% / 1.53% | 2.08 / 1.30 | 0.628 / 0.351 | 1.8% / 1.2% | −2.4% / −1.6% | | |
| R3-2 sleeve alone, PRE_DEV / DEV | 6.81% / 3.55% | 1.21 / 0.75 | 0.735 / 0.516 | 5.6% / 4.8% | −9.2% / −6.3% | | |

Costs: at 10 bps, PRE_DEV xT-bill is core 0.631, D8-A 0.591, D8-B 0.637. At 20 bps it is 0.590 / 0.543 / 0.589.
Paired bootstrap 95% CI of the xT-bill Sharpe difference vs the core: D8-A [−0.12, +0.05] PRE_DEV and
[−0.17, +0.20] DEV; D8-B [−0.03, +0.05] PRE_DEV and [−0.09, +0.11] DEV. Average capital: D8-A puts 55–57% in
the near-cash sleeve, against the core's 44–47% in R3-2. Because the sleeve's volatility is so low, the
allocator's inverse-vol half gives it a lot of capital. The vol-matched, rf-financed SPA vs SPY over {core, D8-A,
D8-B} (report only): PRE_DEV p = 0.018, DEV 0.195. Raw excess vs SPY: p = 1.0 in both windows.

## Pass bars (prereg §7)

| Bar | D8-A | D8-B |
|---|---|---|
| PRE_DEV mean crash DD ≥ core's at 5 / 10 bps | ✅ / ✅ | ✅ / ✅ |
| PRE_DEV no crash > 2 pp deeper | ✅ | ✅ |
| PRE_DEV xT-bill Sharpe ≥ core's at 5 / 10 bps | ❌ / ❌ | ✅ / ✅ (+0.010 / +0.006) |
| DEV mean crash DD ≥ core's | ✅ | ✅ |
| DEV xT-bill Sharpe ≥ core's − 0.05 | ✅ | ✅ |
| Speed limit at 10 bps | ✅ | ✅ |
| **Verdict** | **FAIL** | **PASS (secondary; cannot rescue D8-A)** |

## Per-crash behaviour (within-episode max drawdown / episode return, 5 bps)

| Episode | SPY DD | Core | D8-A | D8-B | D8 sleeve | R3-2 sleeve |
|---|---|---|---|---|---|---|
| E1 LTCM 1998 | −19.0% | −7.6 / −6.2 | −5.4 / −4.1 | −5.6 / −4.2 | −0.5 / +3.7 | −2.4 / +2.3 |
| E2 dot-com 2000–02 | −47.5% | −12.5 / −9.3 | −8.1 / −5.8 | −7.1 / −3.6 | −2.2 / +22.6 | −6.9 / +21.9 |
| E3 GFC 2007–09 | −55.2% | −10.2 / −8.9 | −7.7 / −7.7 | −6.6 / −5.9 | −1.7 / +10.3 | −6.2 / +16.4 |
| E4 2010 | −15.7% | −6.8 / −6.8 | −4.3 / −4.3 | −4.3 / −4.3 | −0.5 / +1.5 | −2.1 / −0.6 |
| E5 2011 | −18.6% | −8.9 / −7.9 | −6.0 / −6.0 | −5.7 / −5.2 | −0.3 / +0.8 | −3.8 / +2.8 |
| E6 2015 | −11.9% | −7.4 / −7.4 | −4.4 / −4.3 | −5.3 / −5.3 | −0.4 / −0.0 | −4.6 / −4.5 |
| E7 2018 Q4 | −19.4% | −8.8 / −8.7 | −5.6 / −5.6 | −6.4 / −6.4 | −0.1 / +0.9 | −3.4 / −3.1 |
| E8 COVID 2020 | −33.7% | −11.3 / −10.1 | −7.3 / −7.1 | −8.2 / −7.7 | −0.6 / +2.5 | −5.6 / −0.7 |
| E9 2022 bear | −24.5% | −9.8 / −9.6 | −5.4 / −4.6 | −5.7 / −5.4 | −0.8 / +4.7 | −3.7 / −0.5 |

The D8 sleeve stays nearly flat in every crash. It gains in the slow bears (+22.6% in 2000–02 from SHY
carry, +10.3% in the GFC) and also in 2022 (+4.7%, from UUP plus cash). Where R3-2 holds long bonds it earns
more in crashes than D8 does (GFC +16.4% vs +10.3%). In 2022 R3-2 is flat while D8 gains. Correlation with
SPY in SPY's worst decile of months: D8 sleeve −0.53 (PRE_DEV) and −0.66 (DEV); R3-2 sleeve +0.13 and −0.60.

## Is the crash improvement more than de-leveraging? (report-only diagnostic, no new trials)

From the logged series, the frozen core was scaled ex post to each D8 variant's vol, financed at T-bills
(rf + k(r − rf)):

| Window | Variant (k) | Max DD: D8 / vol-matched core | Crash DDs: D8 vs vol-matched core |
|---|---|---|---|
| PRE_DEV | D8-A (0.68) | −8.1% / **−6.8%** | worse in E1, E2, E3; better in E4, E5, E6 |
| PRE_DEV | D8-B (0.72) | **−7.1%** / −7.5% | better in E2–E6 by 0.2–0.9 pp; E1 −0.2 pp worse |
| DEV | D8-A (0.69) | **−7.3%** / −7.9% | better in all 3 (2022: −5.4 vs −6.5) |
| DEV | D8-B (0.73) | **−8.2%** / −8.3% | E7 −0.1 pp worse; E8 +0.1; E9 2022 +1.2 pp |

At equal risk, D8-A is worse than just holding the core with more T-bills in the two big bears. It loses
the long-bond and SPY/EFA trend gains that the R3-2 sleeve earns there. D8-B is marginally better: under 1 pp
in most episodes, and 1.2 pp in 2022, where the dollar helped. That is consistent with its +0.01 Sharpe
difference, whose CI spans 0.

## Grade and recommendation

- **Crash protection from D8: C.** The bars passed for D8-B, but the bars were not risk-normalized. Most of
  the gain is a lower risk level, which costs about 1.3–1.8 pp/yr of CAGR (1993–2015) and can be had by holding
  cash.
- **The one real signal:** UUP (the dollar) is the only candidate that was a crash hedge in 2022 as well as in
  2008. If anyone pursues it, it needs a **new** confirmation hypothesis, such as "a small UUP trend sleeve
  improves the core's 2022-type behaviour at equal vol". Its asset choice would have to be fixed outside
  1993–2022, and it would be judged on vol-matched bars. It must not be re-tuned from these numbers.
- DBMF/KMLM remain untested. Do not add them live on the basis of this study.
- No change to `config/paper_slots.yml`, execution code or the virtual books.

## Caveats

- The asset rule used 1993–2015 outcomes (disclosed in the prereg), so even D8-B's pass is in-sample on asset
  choice.
- The registry rows' `git_sha` reads `fad5a29-dirty`: the module, runner and test were not committed yet when
  the run happened (they are committed with this file, unchanged since the run). The test file was written
  after the run.
- SHY before 2002-07 is VFISX (active, ~2y duration). UUP enters in 2008 (252-session warm-up), so the D8
  sleeve before 2008 is SHY plus cash.
