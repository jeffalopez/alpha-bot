# RESEARCH.md "What's new" lines rolled off

Superseded on 2026-11-15 by [RESEARCH.md → What's new](../../RESEARCH.md#whats-new) (10-line cap; the findings stay in the conclusions and topic files linked below). Text unchanged.

## Rolled off 2026-11-15

- 2026-11-02: EAP-1 earnings-announcement premium (top-500, predicted = last year's 8-K 2.02 date + 52 wk, hold P−10…P+1)
  ❌ FAIL: window AR vs SPY −0.04% (t −0.26; actual-date oracle ≈ 0 too), 8.6%/yr vs SPY 11.6%, 57 turns/yr → [explore_eap_8k](../results/explore_eap_8k.md) (C).
  Short interest (SI-a/b) **blocked**: FINRA's free files cover exchange-listed stocks only from 2021-06 → [alt-data-behavioral](../topics/alt-data-behavioral.md#short-interest-and-fails-to-deliver-free-point-in-time-data-check-2026-11-02);
  FWD-AI-1 can't be backtested (no fair DEV slice; post-cutoff slice is holdout) → [ai-ml-prediction](../topics/ai-ml-prediction.md#can-fwd-ai-1-be-backtested-on-20162022-data-question-2026-11-02).
- 2026-11-02: GitHub Actions schedules are best effort: on the first trading day no trading cron fired, two others came
  8-10 h late, dispatch worked → the Mac fallback now dispatches first → [broker-alpaca-live](../topics/broker-alpaca-live.md#github-actions-scheduled-runs-reliability-2026-11-02) (A facts, C cause).
- 2026-11-02: SB super-bot combinations (composition only): SB-1 growth + 25% SCV ❌ (DEV); SB-2 core + 20% gold ✅;
  SB-3 growth on core + gold + SCV ✅ (PRE_DEV 12.9%/0.60/−34% vs SPY 8.9%/0.41/−55%; DEV beats core_growth only thinly; SPA p 0.08,
  DSR ≈ 0) → [superbot_2026-11](../results/superbot_2026-11.md) (B− vs SPY, C "beats parent"; forward candidate).
- 2026-11-02: research queue run on the Mac (10 preregs + 1 rerun, N 523 → 606): ✅ core-lag1, core-tranche (core execution
  robust), b1-shy-riskoff (+0.3 pp/yr, B−); ❌ the rest (R3-1 = risk reducer only abroad/IWM; Halloween, QQQ, GEM, country
  momentum fail SPA) → [results-research-queue](../topics/results-research-queue.md).

## Pruned from RESEARCH.md → What's new on 2026-11-18 (size; topics keep the detail)

- 2026-11-14: news shocks + buy-the-dip (fresh search + own tables, Jeff's ask): no free dip edge over weeks–years (AQR
  196 rules, B); index 1–5 day reversal real but gross (Baltussen, B); news moves drift, no-news reverse (small caps, B);
  queued NS-1/2/3 → [news-shocks](../topics/news-shocks.md). Psychology: mispricing is overpricing in small retail
  names (short side, A/B); mood/anchoring effects dead for us; queued lottery-veto → [behavioral-psychology](../topics/behavioral-psychology.md).
- 2026-11-14: all four tests ❌ FAIL (ns1 MAC(5) tilt, ns2 8-K bad-news veto, ns3 B1 shock freeze, lottery-veto; 50 registry rows) → results in [news-shocks](../topics/news-shocks.md) / [behavioral-psychology](../topics/behavioral-psychology.md) (C).
- 2026-11-03: whole-internet sweep (18 ideas graded, fresh search): almost nothing clears the bar; anomaly profits are short-leg
  and die after borrow fees (MPP JF 2025, A), smart-beta indexes −0.44%/yr after launch (A); queued `factor-mom-styles`, 3 blocked → [sweep_2026-11](../topics/sweep_2026-11.md) (B/C).

## Pruned from RESEARCH.md → What's new on 2026-11-19 (10-line rule, EFR-1 session)

- 2026-11-03: CL-1 SEC comment letters (top-500, dated by EDGAR dissemination day, not the letter date) ❌ FAIL: day-1
  −0.2% then no 50-day drift (−0.34%, t −0.8); 50-day exit lowers EW and A1; SPA p 0.61 → [sec-comment-letters](../topics/sec-comment-letters.md) (C).

## Pruned from RESEARCH.md → What's new on 2026-11-18 (size, FP1 data-quality session)

- 2026-11-15: regret profile (G1, descriptive): B1 trails SPY ~75% of windows by ~0.3 pp/yr; core trails ~2/3 by 1–3 pp/yr, DD −17% vs −51%; growth beats SPY ~2/3 of 5y windows, ≈ same-risk mix → [regret_profile_2026-11](../results/regret_profile_2026-11.md) (C).
- 2026-11-15: weekly scout (risk/allocation/LETFs; fresh search, primary SEC + Fed docs): rule 18f-4 caps new LETFs at 2×;
  slot5's UPRO/TMF/TYD are grandfathered 3× and can't be replaced by a new 3× fund (A); no closure notice found (✎ 11-18: UGL files 424B3/8-K, not 497; weekly FTS check added); Fed FSR
  2026-11 flags stock + long-bond sell-off risk (A facts); vol/LETF/trend papers C; no drafts → [leverage-costs-taxes](../topics/leverage-costs-taxes.md#weekly-research-scout-2026-11-15-focus-risk--allocation--trend--vol-targeting--leveraged-etfs).
- 2026-11-14: gap analysis: signal coverage near saturated (long-only ≈ 0 after costs); biggest gaps are goal framing, IRA vs taxable, gate power and real execution → [gap-analysis-2026-11](../topics/gap-analysis-2026-11.md) (B/C).

## Pruned from RESEARCH.md → What's new on 2026-11-18 (size, X-MA-H session)

- 2026-11-18: gate power (G3, own simulation, synthetic, not a trial): a real +1 pp/yr edge at TE 4% passes SPA ≈ 27% on DEV, 53% on 1993+, 90% on 1926+; DEV fails say little below ≈ 2 pp/yr; return claims need ≥ 30y; implementation changes get a non-inferiority bar → [gate_power_2026-11](../results/gate_power_2026-11.md) (A arithmetic / B model).

## Pruned from RESEARCH.md → What's new on 2026-11-22 (size, weekly scout)

- 2026-11-18: G5 forward archive (fresh search + live files): FINRA short volume, EDGAR Form 144 index, SPDR ETF shares outstanding saved daily (monitor); SPDR funds DO have free shares history (✎ sweep #12); Alpaca options added same day (Jeff OK'd the key; free indicative feed has IV + greeks, OPRA 403, no free IV history) → [forward-data-archive](../topics/forward-data-archive.md) (A facts).
- 2026-11-18: GTAA-5 (Faber 5-ETF trend) closed as a duplicate of the etf_trend family, no run: no free DBC proxy before 2006, every reachable window already seen → [gtaa5-duplicate-check](../results/gtaa5-duplicate-check.md) (C).

## Pruned from RESEARCH.md → What's new on 2026-11-29 (size, weekly scout)

- 2026-11-18: audit follow-ups: Alpaca account/liquidity facts → [alpaca-accounts-liquidity](../topics/alpaca-accounts-liquidity.md) (B/A); LAB-TME-C registered (forward 2026-12 → 2029-11) → [prereg](../prereg/lab_tme_confirm.md).

## Pruned from RESEARCH.md → What's new on 2026-12-13 (size, weekly scout)

- 2026-11-18: FP1 staleness-fixed fundamentals → 65 reruns, **no verdict changed** → [fundamentals_panel_fix](../results/fundamentals_panel_fix_2026-11.md) (A); defaults → [survivorship-universe](../topics/survivorship-universe.md).
- 2026-11-19: LH near misses on unseen 1927–92: C3 ❌, GP ❌, TM-B ✅ (+4.6 pp/yr) but lost at period costs, decays after 2008 → [long-history-near-misses](../results/long-history-near-misses.md) (B).

## Pruned from RESEARCH.md on 2026-12-13 (size, weekly scout #2)

- 2026-11-19: TMB-I investable TM-B (PIT top-1000 momentum decile × vol brake, DEV) ❌: 6.7% vs SPY 10.4%, SPA 0.39 → [tmb-investable](research/results/tmb-investable.md) (C).
- 2026-11-19: EFR-1 sector-SPDR flow reversal (2006–22, 12 trials) ❌: −0.78 pp/yr vs SPY, SPA 0.73, IC ≈ 0 → [etf-flow-reversal](research/results/etf-flow-reversal.md) (A).
- (Open questions, answered) **Kalshi crypto perps (Jeff, 2026-11-19) ✓ 2026-11-22:** CFTC approved Kalshi's BTCPERP 2026-05-29, live 06-03 (B, press).
  Out of scope (no crypto in the IRA) → [leverage-costs-taxes](research/topics/leverage-costs-taxes.md).
