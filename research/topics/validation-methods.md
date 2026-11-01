# Validation methods: deflated Sharpe ratio

> **Last reviewed:** 2026-11-01 · **Re-verify by:** none (formulas); re-derived 2026-11-01
> **Grade summary:** A
> **Related slots:** all (validation gates)
> Part of the research knowledge base: read [RESEARCH.md](../../RESEARCH.md) first; conventions in [research/README.md](../README.md).
> Moved here from RESEARCH.md on 2026-11-01 (restructure, content unchanged): "Deflated Sharpe ratio (multiple-testing correction)". Results of the validation toolkit are in [results-round1.md](results-round1.md).

## Deflated Sharpe ratio (multiple-testing correction)

**Researched:** 2026-10-31 (from memory of the paper, then checked against its worked example) · **audited
2026-11-01:** formulas and the worked example re-derived independently (SR₀ = 1.789 annualized, DSR = 0.9004) [A]

- PSR (Bailey & López de Prado, *J. of Risk* 15(2), 2012, "The Sharpe Ratio Efficient Frontier"): `Φ((SR − SR*)·√(T−1) / √(1 − γ₃·SR + (γ₄−1)/4·SR²))`,
  with per-period SR, skewness γ₃, and raw kurtosis γ₄.
- DSR (Bailey & López de Prado 2014) is PSR with `SR* = SR₀ = √V[SR]·((1−γ)Φ⁻¹(1−1/N) +
  γΦ⁻¹(1−1/(N·e)))`, where N = number of trials, V = variance of the trials' Sharpe
  estimates, and γ = Euler–Mascheroni.
- Our implementation reproduces the paper's example: annual SR 2.5, T = 1250, skew −3,
  kurtosis 10, N = 100, V = 0.5 gives SR₀ = 0.1132 and DSR = 0.9004. This is a unit test.
- We use the **whole trial registry** as N (the conservative choice), and also report N
  for the single strategy family.
- **Counting rule (implemented in `trial_stats()`, 2026-10-31):** N = every registry row except
  `walk_forward` summaries and `rerun` rows (identical-spec re-runs); the Sharpe variance uses only
  daily-return strategy rows (`dev`, `exploration`, `robustness_predev`, plus `sweep`/`wf_candidate`).
  Consequence: the intraday DEV rows (Sharpe −2.6 … +0.2) dominate the variance, so DSR is ≈ 0 for
  every round-1 trial at N = 64 (see *Validation toolkit* below). DSR only tests "Sharpe > best of N
  unskilled"; the excess-vs-SPY question is answered by Hansen SPA (`backtest/validation.py`).
- Companion tools (`backtest/validation.py`): Hansen (2005) SPA / White (2000) Reality Check with
  the Politis-Romano (1994) stationary bootstrap and Politis-White (2004) block length (with the Patton-Politis-White
  2009 correction, as implemented); Harvey & Liu
  (2015) haircut Sharpe (Bonferroni, Holm, BHY); Bailey, Borwein, López de Prado & Zhu (2017)
  CSCV/PBO. Implemented from the papers' definitions; unit tests use synthetic data with known answers
  (noise → SPA rejects ≈ 5%, PBO ≈ 0.5; planted edge → p ≈ 0, PBO ≈ 0).
- Context: Harvey & Liu (JF 2020, "False (and missed) discoveries") tie the t-hurdle to a chosen false-discovery
  rate; Chen (2021 WP) argues most published factors are true at |t| > 2.6. Our SPA + DSR on the full registry is
  on the conservative side of that debate [B].

Sources: Bailey & López de Prado, "The Deflated Sharpe Ratio", *Journal of Portfolio
Management* 40(5), 2014 ·
[SSRN 2460551](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2460551)
