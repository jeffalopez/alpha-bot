# Results: downside-volatility sizing for B1 (B1-DOWNSIDE-VOL, 2026-12-20): ❌ FAIL, B1 stays

> **Last reviewed:** 2026-12-20 · **Re-verify by:** none (own result; re-run from the frozen prereg before relying on a number)
> **Grade summary:** literature **B** (Wang & Yan 2021, read in full; market-factor real-time gain not significant);
> our test **B** for "no reliable improvement over B1" (pre-registered, net of costs, two windows that disagree)
> **Related slots:** slot1 B1 `spy_voltarget` (unchanged)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).

**In one paragraph.** B1 holds SPY at `min(1, 16% / trailing 20-day volatility)` and T-bills for the rest. A 2021
paper says sizing by *downside* volatility (bad days only) beats sizing by total volatility. We read the paper,
pre-registered the swap as the only change, and ran it once. In 2016–2022 the downside version was a little better
(excess Sharpe 0.720 vs 0.672, CAGR 10.3% vs 9.6%), in 1993–2015 a little worse (0.398 vs 0.433, 7.4% vs 8.0%),
its drawdowns were slightly deeper in both, and it traded 40–50% more. That is noise around B1, not an
improvement. **Verdict FAIL; B1 stays; no forward ledger proposed.**

## 1. What the paper says (fresh reading 2026-12-20; RESEARCH.md had it only as an unread grade-C abstract)

**Wang & Yan, "Downside risk and the performance of volatility-managed portfolios", *Journal of Banking & Finance*
131 (2021) 106198.** Full published text read (authors' PDF; all sections and Tables 1–11).

- **Estimator (eq. 2–3).** Monthly, from daily returns of month t: total `σ = sqrt(Σ f_j²)`; downside
  `σ_Down = sqrt(Σ f_j² · 1[f_j < 0])`. Not demeaned. If a month has fewer than three negative days, months t and
  t−1 are used. The managed return is `(c*/σ_{t−1}) · f_t`, rebalanced monthly (they scale by volatility, not
  variance, for lower turnover).
- **Sample.** Nine equity factors (MKT, SMB, HML, MOM, RMW, CMA, ROE, IA, BAB; MKT from 1926-08) to 2018-12, plus
  94 long-short anomaly portfolios.
- **Market factor, in sample (c\* is a full-sample constant, leverage unlimited, gross of costs).** Spanning alpha
  4.83%/yr (t 4.10) downside vs 3.34% (t 3.39) total (Table 1). Sharpe 0.59 downside, 0.54 total, 0.42 unmanaged;
  downside − total = +0.05, p = 0.09 (Table 11). Downside regressed on total: alpha 1.53%/yr, t 2.53 (Table 3).
- **Market factor, real time (Table 7; Cederburg et al. design: expanding window from 120 months, real-time c\*,
  mean-variance mix with the unmanaged factor, leverage ≤ 5).** Sharpe 0.51 downside, 0.48 total, 0.46 unmanaged.
  Downside − unmanaged +0.05 (p 0.63); downside − total **+0.02 (p 0.65)**: not significant. With fixed 25–50%
  weights the market gain is +0.05–0.08 (p 0.03–0.08).
- **Costs (Table 4).** For the market, downside scaling trades about twice as much (mean |Δw| 0.69 vs 0.36 per
  month) and its break-even cost is *lower* (58 vs 78 bps). The paper's own summary: the edge over total volatility
  "evaporates at high levels of trading costs".
- **Why it should work (Table 5).** The extra alpha is return timing: for MKT, −0.09%/yr (total) vs +0.79%/yr
  (downside). Volatility from up days does not predict lower returns; volatility from down days does.
- **Broad sample.** Higher Sharpe than total-vol scaling in 8 of 9 factors and 80 of 94 anomalies; real-time
  combination beats the unmanaged factor in 70 of 103 (total vol: 50 of 103).
- **Not in the paper:** a long-only, capped (no-leverage) market test; anything after 2018.

**Replications and critiques.** Cederburg, O'Doherty, Wang, Yan (JFE 2020; RESEARCH.md conclusion 8, A): total-vol
management does not reliably beat the unmanaged market in real time; this paper is the same authors' follow-up and
uses the same design. Barroso & Detzel (JFE 2021; cited in the paper, not re-read): only the vol-managed *market*
survives costs. Qiao et al. (2020; cited, not read): downside-managed portfolios expand the frontier in spanning
tests. **No independent replication for the market factor was found** (one search round). ✎ Correction to the
2026-12-13 scout line: the citing paper it quoted for "much lower turnover" (Mao, Tang, Zhao, "Improving the
Performance of Volatility-Managed Portfolios", WP 2025-01, first pages read) is a *different* method (a logistic
"downside state" switch driven by total volatility), not downside-volatility scaling; Wang & Yan's own table shows
higher turnover.

**Grade: B** (one credible peer-reviewed study; in sample and gross for the headline; real time not significant
for the market; no long-only test; no independent replication). Good enough to justify one pre-registered test,
not good enough to expect a pass.

## 2. Exact spec ([prereg](../prereg/b1-downside-vol.md), committed `e858200d` before code and before any run)

`spy_downvol_target` (`strategies/rq_b1_downside_vol.py`, a new class; B1's code is untouched):
`σ̂⁻_t = sqrt(252 × 2 × mean over the last 20 daily returns of r² · 1[r < 0])`, `w = min(1, 0.16 / σ̂⁻)`,
evaluated daily, traded only when |Δw| > 0.10, remainder in T-bills; decision at close t, fill at open t+1. Fewer
than 3 negative days in the window → 40 days (the paper's rule). The factor 2 puts the downside estimate on the
scale of total volatility for symmetric returns, so the 16% target means what it means in B1; it was fixed before
the run (without it the rule is just B1 at a 22.6% target). Everything else is B1's: target, cap, band, cash leg,
engine, costs. Variants pre-declared: lookback 15 and 25 days (the runner's ±25% plateau), DEV only. A companion
[look-ahead diagnostic](../prereg/b1-downside-vol-lag1.md) delays the exposure one more session.

**Pre-registered bar for "better than B1"** (all, at 5 bps): on DEV *and* PRE_DEV, excess-of-T-bill Sharpe > B1's,
CAGR > B1's, max drawdown ≤ B1's, speed limit passes at 10 bps; on DEV max drawdown ≤ SPY's; both plateau neighbours
also above B1's Sharpe. Expectation written before the run: "no reliable difference; the most likely verdict is
FAIL"; a true +0.03–0.05 Sharpe would have had about 15–25% power on DEV (two sharp drawdowns in seven years).

## 3. Results ([generated results](../results/b1-downside-vol.md), one run, venue `mac_sandbox`)

5 bps per side; Sharpe in excess of T-bills; SPY buy-and-hold over the same days and costs.

| Window | Book | CAGR | Max DD | Excess Sharpe | Sharpe (rf 0) | Turnover /yr |
|---|---|---|---|---|---|---|
| DEV 2016–2022 | downside (candidate) | 10.27% | −19.6% | 0.720 | 0.805 | 3.95 |
| | B1 (total vol) | 9.62% | −19.5% | 0.672 | 0.755 | 2.69 |
| | SPY | 11.60% | −33.7% | n/a | 0.672 | 0 |
| | downside, 15 days | 10.03% | −20.1% | 0.713 | 0.798 | 5.12 |
| | downside, 25 days | 9.31% | −19.2% | 0.660 | 0.745 | 2.98 |
| PRE_DEV 1993–2015 | downside (candidate) | 7.44% | −47.4% | 0.398 | 0.592 | 3.39 |
| | B1 (total vol) | 7.97% | −44.9% | 0.433 | 0.626 | 2.48 |
| | SPY | 8.95% | −55.2% | n/a | 0.548 | 0 |

At 10 bps: DEV 0.705 vs 0.662 (CAGR 10.05% vs 9.47%); PRE_DEV 0.386 vs 0.424 (7.26% vs 7.83%).

**Bars: 5 of 9 pass → FAIL.** DEV: Sharpe ✅, CAGR ✅, drawdown vs B1 ❌ (−19.61% vs −19.53%), drawdown vs SPY ✅,
speed limit ✅. PRE_DEV: Sharpe ❌, CAGR ❌, drawdown ❌, speed limit ✅. Plateau rule ❌ (25 days is below B1).

**Uncertainty** (stationary bootstrap of the logged daily series, 2,000 draws, 63-day blocks, rf = 0 Sharpe):
candidate − B1 = **+0.049 on DEV (SE 0.046, 90% CI −0.03 … +0.12)** and **−0.034 on PRE_DEV (SE 0.022, 90% CI
−0.07 … 0.00)**. Daily returns correlate 0.990 / 0.991 with B1's; tracking error 1.9% / 1.8% a year. By calendar
year (candidate − B1): DEV 2020 +3.4 pp, 2016 +1.2, 2018 −2.1, the rest within ±1; PRE_DEV 2000 −4.5, 2010 −2.0,
2001 +2.4, and −0.7 to −1.7 in each of 1996–99 and 2012–15. Half of the DEV edge is 2020.

**Gates.** Speed limit (Carver, 10 bps, absolute basis): pass everywhere (cost 0.030 Sharpe units vs a limit of
0.205 on DEV). Hansen SPA vs SPY over the family: DEV p = 1.000 raw over all 7 series (0.147 vol-matched), PRE_DEV
p = 1.000 (0.121 vol-matched): nothing here beats SPY; every row's CAGR is below SPY's. DSR 0.62 (DEV), 0.33
(PRE_DEV). B1 comparator rows reproduce the registry bit for bit.

**Look-ahead check.** [Lag-1 diagnostic](../results/b1-downside-vol-lag1.md): PASS. One more session of delay
moves DEV excess Sharpe 0.720 → 0.694 and CAGR 10.27% → 9.94%, the size of an honest one-day delay. Synthetic
tests confirm that changing or removing future bars never changes an earlier weight. No "too good to be true" flag
fired (DEV Sharpe 0.81 < 1.5; excess Sharpe vs SPY negative; drawdown 0.58× SPY's; +0.049 over B1 < 0.15).

**Trials.** 15 registry rows: **9 trials** (candidate on 2 windows × 2 costs = 4, two neighbours × 2 costs = 4,
the lag-1 diagnostic = 1) and 6 `rerun` rows (B1 and the candidate as comparators). Registry N = 810. One run of
each prereg; no variant outside the prereg was run, on any data.

## 4. What it means

- **B1 stays exactly as it is** (slot1, the core's B1 sleeve). No virtual ledger is proposed: the pre-registered
  bar was not met, and a forward twin with a 0.99 correlation and a ±0.05 Sharpe difference could not be resolved
  in any useful time.
- The published effect does not carry over to a long-only, capped market book: where the downside estimator
  differs from total volatility it mostly adds noise and trading (turnover +37–47%); its worst year against B1 was
  2000 (−4.5 pp). The one period it clearly helped is 2020 (+3.4 pp; probably the rebound, when up-day volatility
  kept B1 under-invested; not decomposed), which is one event.
- **Do not retry** with other lookbacks, scale factors or blends: that would be a parameter search on seen data.
  Vol timing on SPY stays an exhausted family (≈ 140 rows before this round, research/QUEUE.md). Conclusion 8 holds: vol targeting is a drawdown
  tool, not a return or Sharpe edge, and the choice of estimator does not change that.

## 5. Second idea of the round: none qualified (nothing run)

The round allowed one more risk/allocation idea if it was graded A or B on a source actually read, untested, and
needed no new data. Checked 2026-12-20: `tom-oos`, stop-loss and SMA-leverage are C; the stock/bond/gold
vol-control paper is forward-only by design (its parameters were chosen on data through 2026); `factor-mom-styles`
is labelled B in the queue, but its source (Ehsani-Linnainmaa JF 2022) was only read as an abstract and the full
text could not be fetched today (nber.org and alphaarchitect.com blocked), which is C by the quality standard.
It stays queued for the daily engineer with its draft; nothing was invented to fill the slot.

## Sources

- Wang & Yan (2021), JBF 131, 106198: [authors' PDF](https://www.lehigh.edu/~xuy219/research/Downside.pdf) (read
  in full 2026-12-20); [RePEc record](https://ideas.repec.org/a/eee/jbfina/v131y2021ics0378426621001576.html).
- Mao, Tang, Zhao (2025-01), [*Improving the Performance of Volatility-Managed Portfolios*](https://www.efmaefm.org/0EFMAMEETINGS/EFMA%20ANNUAL%20MEETINGS/2025-Greece/papers/Downside_paper_r3.pdf)
  (abstract and introduction read; a different method).
- Cederburg, O'Doherty, Wang, Yan (JFE 2020): from RESEARCH.md conclusion 8 ([strategy-evidence](strategy-evidence.md)),
  not re-read. Barroso & Detzel (JFE 2021), Qiao et al. (2020): as cited by Wang & Yan, unverified.
- Own files: [prereg](../prereg/b1-downside-vol.md), [diagnostic prereg](../prereg/b1-downside-vol-lag1.md),
  [results](../results/b1-downside-vol.md), [diagnostic results](../results/b1-downside-vol-lag1.md),
  `research/trials.csv` rows tagged `[family:b1_downside_vol]`.
