# Research result: `lottery-veto` (LOT-1) → **FAIL**

- Pre-registration: `research/prereg/lottery-veto.md` (sha256 `708ad8b3b0d4`, committed alone in `9e35ab3a`); kind
  `exploration`, family `lottery_veto` (3 counted variants). Spec: `research/topics/behavioral-psychology.md → H2`.
- Code `a6e377e7` (`strategies/rq_lottery_veto.py`, `scripts/rq_lottery_veto.py`), run once 2026-11-14 on
  `mac_sandbox` (normal HOME for the local Alpaca / EDGAR caches). **13 registry rows** (3 IC + 6 variant + 4
  comparator, all counted); registry N = 686 trials after logging. Raw output: `research/results/lottery-veto.json`.
- Window: DEV, first decision 2016-04-29 close → 2022-12-30 (6.7 years). Holdout not touched.
- Grade **C** (one DEV window, no pre-2016 universe, low power by design).

## Verdict
No variant clears its bars; the family SPA vs SPY is p 0.32. As the prereg said beforehand, an edge of the expected
size (+0.1–0.5 pp/yr) could not be detected here. What the run does show: in the top 500, removing lottery stocks
changed **nothing measurable**. MAX5 veto minus the unvetoed cap-weighted portfolio was −0.03 %/yr arithmetic
(t −0.04; tracking error 2.2 %/yr); the ST veto was −0.13 %/yr (t −0.19). Its Sharpe edge (0.628 vs 0.612) is lower
volatility, not return. Below the top 500 (ranks 501–2000) the veto added +1.9 %/yr vs its own cap-weighted universe
(t 1.02, PSR 0.85, IC t 2.2). That is consistent with the literature, where the effect lives in smaller stocks. But
that universe trails SPY by a wide margin after its ≈ 31 bps modeled costs, so it fails every bar vs SPY.

## Bars (pre-registered; a variant passes only if all hold)

| Bar | (i) MAX5 top-500 | (ii) ST top-500 | (iii) MAX5 ranks 501–2000 |
|---|---|---|---|
| 1. IC lag 1 > 0, t ≥ 2, NW(3) t ≥ 2 | ❌ +0.029 (t 1.22 / 1.16) | ❌ +0.016 (t 1.37 / 1.46) | ✅ +0.040 (t 2.18 / 2.18) |
| 2. Sharpe(T-bill) > unvetoed CW, base | ✅ 0.628 > 0.612 | ✅ 0.612 > 0.612 (by 0.0005) | ✅ 0.551 > 0.463 |
| 3. PSR(veto − CW) ≥ 0.80 | ❌ 0.48 | ❌ 0.42 | ✅ 0.85 |
| 4a. Sharpe(T-bill) > SPY, base | ✅ 0.628 > 0.615 | ❌ 0.612 < 0.615 | ❌ 0.551 < 0.615 |
| 4b. … at stress cost | ✅ 0.625 > 0.614 (10 bps) | ❌ 0.607 (10 bps) | ❌ 0.503 (2× cost) |
| 5. Sharpe(T-bill) > CW at stress | ✅ | ❌ | ✅ |
| 6. PSR(excess vs SPY) ≥ 0.80 | ❌ 0.76 | ❌ 0.68 | ❌ 0.62 |
| 7. DSR > 0.95 (N = 686) | ❌ 0.08 | ❌ 0.07 | ❌ 0.05 |
| 8. Family SPA vs SPY p ≤ 0.10 | ❌ 0.32 | ❌ 0.32 | ❌ 0.32 |
| 9. Speed limit 10 bps (excess) | ✅ cost 0.056 ≤ 0.076 | ❌ 0.096 > 0.057 | ✅ 0.028 ≤ 0.053; ❌ at modeled 31 bps |
| 10. BHY excess Sharpe > 0 | ❌ 0.0 | ❌ 0.0 | ❌ 0.0 |
| **Variant** | **FAIL** | **FAIL** | **FAIL** |

## Portfolios vs the unvetoed cap-weighted universe (CW) and SPY TR (same dates, base cost)

| Run | Sharpe(T-bill) | CAGR | Total return | Max DD | Vol | Beta | Turnover/yr | Cost bps |
|---|---|---|---|---|---|---|---|---|
| (i) MAX5 veto, top 500 | 0.628 | 12.12% | 114.4% | −34.0% | 19.4% | 1.02 | 1.02 | 5 |
| (ii) ST veto, top 500 | 0.612 | 11.93% | 112.1% | −34.3% | 19.7% | 1.03 | 2.15 | 5 |
| CW top 500 (no veto) | 0.612 | 12.03% | 113.3% | −33.5% | 20.0% | 1.04 | 0.45 | 5 |
| (iii) MAX5 veto, ranks 501–2000 | 0.551 | 12.21% | 115.6% | −44.3% | 24.2% | 1.06 | 3.81 | 31.4 (modeled) |
| CW ranks 501–2000 (no veto) | 0.463 | 10.00% | 88.7% | −44.3% | 24.7% | 1.08 | 2.76 | 31.6 (modeled) |
| **SPY TR** | **0.615** | **11.65%** | **108.4%** | **−33.8%** | | 1.00 | | 5 |

Stress: (i) 0.625 at 10 bps (SPY 0.614, CW 0.611); (ii) 0.607; (iii) 0.503 at 2× modeled cost (CW 0.430).
Veto minus CW (daily, arithmetic): (i) −0.03 %/yr, TE 2.2%, t −0.04; (ii) −0.13 %/yr, TE 1.8%, t −0.19;
(iii) +1.87 %/yr, TE 4.7%, t +1.02.
Reported only: SPA of each veto vs its own CW (K = 3) p 0.25. SPA vs SPY when each strategy is rescaled to SPY's
volatility (T-bill-financed) p 0.56.

Veto sets: (i) median 59 names vetoed (10% + buffer), 6.1% of cap on average (max 21.6%), ≈ 21 entries + exits a
month; (ii) 51 names, 8.2% of cap, ≈ 37 / month; (iii) 164 names, 8.3% of cap (max 52%), ≈ 72 / month.

Calendar-year returns, % (2016 = May–Dec):

| Year | (i) | (ii) | (iii) | CW 500 | CW 501–2000 | SPY |
|---|---|---|---|---|---|---|
| 2016 | 9.9 | 10.5 | 12.4 | 12.2 | 7.0 | 9.7 |
| 2017 | 22.6 | 23.5 | 12.4 | 22.5 | 6.3 | 21.7 |
| 2018 | −4.1 | −4.0 | −5.8 | −4.4 | −6.2 | −4.5 |
| 2019 | 30.4 | 31.0 | 35.2 | 31.3 | 32.7 | 31.1 |
| 2020 | 21.2 | 20.9 | 36.2 | 23.3 | 34.5 | 18.5 |
| 2021 | 30.2 | 28.8 | 17.9 | 27.8 | 21.5 | 28.6 |
| 2022 | −19.4 | −20.6 | −16.6 | −21.5 | −18.4 | −18.2 |

## Sanity checks (no too-good result to explain)
- The CW top-500 comparator tracks SPY closely: Sharpe 0.612 vs 0.615, CAGR 12.0% vs 11.7%. It holds US 10-K/10-Q
  filers only, about 456 of 500 members a month; foreign private issuers have no XBRL share count.
- The variant (iii) gain over its CW comes mostly from 2016–17 (+5 to +6 pp each year); 2021 was −3.6 pp. The
  ranks 501–2000 CW itself trails SPY by 1.7 pp/yr CAGR.
- Every number uses data ≤ the decision close (unit test `check_no_lookahead` on all three classes). Market caps use
  filings dated ≤ d − 1 day, and nothing filed after 2022 is used.

## What it means for the bot
- No change to any slot. The behavioural "avoid lottery stocks" idea does not help a top-500 / SPY-like book on DEV.
- The ranks-501–2000 result (+1.9 %/yr vs its own CW, t 1.0) is a weak hint, not evidence. It is one of 3 variants,
  and it fails vs SPY. Following it up would need a new hypothesis and unseen data (pre-2016 small/mid universe or
  forward paper), not a DEV re-run.
- Family `lottery_veto`: 3 trials used. Further MAX/ST definitions on the same DEV window would be forks of this family.
