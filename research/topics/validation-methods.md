# Validation methods: deflated Sharpe ratio, gate power

> **Last reviewed:** 2026-11-18 (gate power added) · **Re-verify by:** none (formulas, own simulation); DSR re-derived 2026-11-01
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

## Gate power (gap G3, 2026-11-18, own simulation; synthetic data, not a trial)

**Run:** `scripts/gate_power.py` → [gate_power_2026-11](../results/gate_power_2026-11.md) (all cells:
[tables](../results/gate_power_2026-11_tables.md)). SPY (bootstrapped DEV / 1993–2022 / French 1926–2022 paths) plus a
known after-cost edge and fat-tailed, crash-scaled tracking noise, through the frozen gates (Hansen SPA p ≤ 0.10,
Sharpe vs SPY, Carver speed limit at 10 bps), 1,000 reps per cell. Monte Carlo matches Φ(IR·√years − 1.28) and the
zero-edge false-positive rate is 8–13% for a 10% test [A, arithmetic; B as a model of our books].

- **SPA power for a +1 pp/yr edge, one strategy:** TE 2%: 53% DEV / 94% 30y / 100% 96y; **TE 4%: 27% / 53% / 90%**;
  TE 6%: 21% / 34% / 66%. +2 pp at TE 4%: 53% / 93% / 100%. +3 pp: 77% on DEV.
- **History needed for +1 pp at TE 4%:** ≈ 26 years for 50% power, ≈ 72 for 80% (TE 2%: 7 / 18 years).
- **Family penalty** (ρ 0.9, only the candidate has the edge, +1 pp, TE 4%): N = 3 → 20%, 10 → 16%, 40 → 15% on DEV
  (73% at 96y for N = 40); ρ 0.5 and N = 40 at +2 pp: 17%. No penalty when the variants share the edge.
- **Speed limit (excess basis) = a minimum edge of ≈ 0.35 pp/yr per unit of annual turnover** (turnover 4 → 1.4 pp),
  whatever the history length. **Max DD ≤ SPY** is ≈ a coin flip for a β ≈ 1 book even with a real edge.
  **Vol-matched SPA** has less power than the excess SPA for a return claim (it tests Sharpe, not money).
- **So:** DEV failures say little about edges < 2 pp/yr ("underpowered", not "no edge"); return claims need ≥ 30
  years of history; implementation changes get a non-inferiority + expected-value bar instead (rule in
  [the results file](../results/gate_power_2026-11.md#rule-return-claims-vs-implementation-changes-claude-2026-11-18),
  ISSUES.md → Decisions 2026-11-18). Context: Harvey & Liu (JF 2020) argue hurdles should weigh misses against false
  discoveries, not the false-discovery rate alone [A as method; their numbers not read].
