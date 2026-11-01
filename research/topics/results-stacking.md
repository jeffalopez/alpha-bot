# Results: return stacking (P7: STK-T / STK-G / STK-B / STK-MIX + LEV-0 control)

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (results); re-run from the frozen spec before relying on a number
> **Grade summary:** **B** against "SSO-built 100/50 stacks beat SPY" (pre-registered family FAIL, measured costs);
> **B** for "the overlays beat plain SSO leverage at equal vol (+0.7 to +1.4 pp/yr)"; stacking *ETFs* untested (C, live record only)
> **Related slots:** none (no slot proposed); R7-1 slot5 via the LEV-0 rule
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).

### P7 return stacking, run once 2026-11-01: ❌ all four members FAIL

Prereg [`research/prereg/p7_return_stacking.md`](../prereg/p7_return_stacking.md) (`f7c63f4`, before any run). Code
`strategies/stacking.py` (`ReturnStack`, `ConstantLeverageSpy`), `scripts/p7_return_stacking.py` (own family runner:
the research runner has no SSO-synthetic source). Full write-up and tables:
[`research/results/p7_return_stacking.md`](../results/p7_return_stacking.md). 40 registry rows (N 426 → 466).

**Spec.** 50% SSO (actual 2006-06+, synthetic before with the measured `worst` cost model: T-bill + TED + 0.10 ×
T-bill financing, 0.07·r² crash term, constant floored at the 0.89% ER) + 50% overlay, monthly. Overlays: the frozen
R3-2 trend sleeve (T), GLD (G; cash before 2004-11), IEF (B), inverse-63-day-vol mix of the three (MIX). Control
LEV-0: 1.25× / 1.5× SPY via SSO. One free param (MIX vol window 63; plateau 47/79 ✅).

**PRE_DEV 1993–2015, 10 bps** (SPY 8.94%, Sharpe(T-bill) 0.407, DD −55.2%):

| | CAGR | Sharpe(T-bill) | Max DD | PSR(ex) | Verdict |
|---|---|---|---|---|---|
| STK-T | 9.33% | 0.429 | −55.1% | 0.65 | ❌ (B1, B5, B6, B8) |
| STK-G | 9.08% | 0.405 | −53.9% | 0.57 | ❌ (B1, B3, B5, B7, B8) |
| STK-B | 9.19% | 0.438 | −54.1% | 0.49 | ❌ (B1, B5, B6, B8) |
| STK-MIX | 9.46% | 0.442 | −54.3% | 0.66 | ❌ (B1, B5, B6, B8) |
| LEV-0 1.25× / 1.5× | 9.34% / 9.58% | 0.386 / 0.373 | −65% / −75% | | control |

- Family SPA (12 series, vol_matched_rf) p = 0.30; plain excess p = 0.17 (best = LEV-0 1.5×). DSR ≈ 0.
- Every stack beats LEV-0 levered to its own vol: +1.14 / +0.70 / +1.25 / +1.38 pp/yr (T/G/B/MIX).
- The wrapper costs ≈ 1.5 pp/yr at 0.5 units (≈ 1.1 measured SSO costs + ≈ 0.5 daily-reset path drag, 1993–2001
  data check), so an overlay needs ≈ 3%/yr over T-bills just to break even.
- Unseen 1993–2001: all members ≤ SPY (T +0.05 pp). DEV (seen): only STK-G beats SPY (14.0% vs 11.6%, gold bull).
- Deep history 1970–92 (monthly proxies): every stack loses to the market (−0.2 to −2.8 pp/yr); the pre-stated gold
  flag fired (STK-G −3.4 pp/yr 1975–92).
- Crashes: a 50% overlay changes crash losses by a few points at most; bonds/gold *added* to 2022 and 1980–82.
- Tax: monthly rebalancing realizes ≈ 6–7%/yr of equity as gains (mostly long-term under FIFO; ST share 16% T,
  9% MIX, ≈ 0 G/B) vs none for SPY: a further ≈ 1 pp/yr drag in a taxable account.

**Implication.** Don't build stacks from SSO. Buying stacking ETFs directly (cheaper embedded leverage) can only be
judged forward (evidence map FWD-0). The LEV-0 rule stays: SSO leverage lowers Sharpe (0.37–0.39 vs 0.41).
