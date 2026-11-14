# NS-2 `ns2-news-veto`: 8-K-dated bad-news veto on A1: results (EXPLORATION, DEV only, run once 2026-11-14)

Pre-registration: `research/prereg/ns2-news-veto.md` (committed alone in 25a2348b, before any code or data). Code:
`strategies/rq_news_veto.py` (event builder + `A1NewsShockVeto`, reusing CL-1's `_ExitOverlay`; tests
`tests/test_news_veto.py`), `scripts/explore_news_veto.py` (`--phase build`: EDGAR only; `--phase study`: the one logged
run; `--phase report` reprints the saved pickle). Outputs (new files only): `~/alpha-bot/data/cache/explore/ns2_news_veto/`
(`ns2_8k_dev.pkl`, `ns2_results_dev.pkl`). Registry: **4 counted rows** (2 trials `exploration` @5 bps + the same 2 as
`stress` @10 bps) + 2 `rerun` A1 parents (@5, @10), family `news_shock_veto`; registry N 673 → 677. Venue `mac_sandbox`.
No 2023+ data touched; no slot or config changed. Literature: `research/topics/news-shocks.md` → NS-2.

## Plain-English verdict (for Jeff)
**FAIL.** When a big US stock falls 5%+ more than the market on a day it filed an 8-K, it did *not* keep falling over the
next 60 sessions in 2016–2022; on average it bounced back slightly. So keeping A1 out of such names for 60 sessions
made A1 a little worse (about −0.9 %/yr) and did not help it against the S&P 500. Nothing to build.

## Data (point-in-time, verified)
- 8-Ks: cached EDGAR submissions JSON of the 1,175 CIKs mapped to top-500 v2 instruments; 86,790 form-8-K rows (0
  without an acceptance time) → 84,425 filings / 85,645 filing × instrument rows on 1,081 instruments, accepted
  2015-12-30 → 2022-12-30 07:54 ET. JSON acceptance time = SEC header time to ≤ 1 s in E-PEAD8K / E-FRI8K's checks.
  Item mix: 2.02 26,395; 8.01 20,422; 7.01 20,196; 5.02 15,979; 4.02 74; 1.05 0 (the item starts 2023-12).
- Events (SPY-adjusted close-to-close ≤ −5%, in the top-500 universe on s, ≥ 1 8-K known at s's close). Every event's
  8-K was re-checked to lie in [prior close, s close) (assertion in `check_dating`).

| Item set | Events | Names | Held by A1 at s | A1 names touched | Held-days masked | 8-K timing (after prior close / pre-open / intraday) |
|---|---|---|---|---|---|---|
| `any` | 2,762 | 681 | 372 | 129 | 19,823 | 1,574 / 1,082 / 106 |
| `items` (5.02/4.02/8.01/1.05) | 745 | 351 | 88 | 53 | 4,941 | 443 / 256 / 46 |

Events per year (`any`): 2016 252, 2017 289, 2018 370, 2019 347, 2020 564, 2021 457, 2022 483.

## Descriptive: CAR of vetoed names vs SPY from the s+1 open (gross; t clustered by month; not a trial)

| Set | n (h60) | CAR1 | CAR5 | CAR20 | **CAR60** |
|---|---|---|---|---|---|
| `any`, all events | 2,629 | −0.13% (t −1.36) | +0.10% (0.41) | +0.10% (0.15) | **+0.95% (t +0.70)** |
| `any`, held by A1 at s | 355 | −0.04% | +0.11% | +0.67% (0.81) | **+2.93% (t +1.40)** |
| `items`, all events | 713 | −0.07% | −0.12% | +0.89% (0.63) | **+2.41% (t +1.09)** |
| `items`, held by A1 at s | 85 | +0.11% | +0.00% | +3.54% (1.81) | **+5.89% (t +1.53)** |

CAR60 by year (`any`): 2016 +1.5%, 2017 −0.3%, 2018 −0.7%, 2019 +0.1%, **2020 +10.1%**, **2021 −7.4%**, 2022 +0.3%.
No drift: the median CAR60 is positive and the only big years are the 2020 crash rebound and the 2021 give-back. The
news-drift result of Chan (2003) / Jiang-Li-Wang (2021) does not show up for 2016–2022 large caps keyed by 8-K date; it
matches E-VETO (pooled red-flag CAR60 +0.9%).

## Overlay vs A1 and SPY (DEV 2016-03-31 → 2022-12-30, 1,701 days)

| Run | Sharpe (T-bill excess) | CAGR | Max DD | Vol | Turnover | PSR excess vs SPY | Veto − A1 (ann., t) |
|---|---|---|---|---|---|---|---|
| A1 `quality_core` @5 (rerun; = CL-1's parent) | 0.547 | 11.44% | −38.9% | 22.3% | 2.01 | 0.55 | |
| **veto `any` @5** | 0.541 | 10.75% | −35.8% | 20.8% | 5.16 | 0.44 | −0.94% (t −0.59) |
| **veto `items` @5** | 0.524 | 10.65% | −38.5% | 21.6% | 2.76 | 0.45 | −0.86% (t −1.17) |
| A1 @10 | 0.544 | 11.35% | | | | 0.55 | |
| veto `any` / `items` @10 | 0.529 / 0.514 | 10.46% / 10.41% | | | | 0.41 / 0.43 | −1.13% / −1.00% |
| SPY total return, same days | 0.620 | 11.70% | | | | | |

Per-year return A1 / any / items: 2016 +4.5/+2.9/+4.2, 2017 +24.9/+22.6/+23.6, 2018 +3.9/−0.2/+3.2, 2019 +32.3/+33.6/
+34.7, 2020 +22.1/+20.4/+17.0, 2021 +24.2/+27.5/+23.2, 2022 −23.7/−22.8/−23.3. The lower vol / drawdown of `any` is
mechanical: vetoed proceeds sit in cash until A1's next month-end (pre-registered rule), not skill; it more than doubles
turnover.

**Gates:** family SPA vs SPY (K = 2, excess, 5,000 draws): **p 1.00**. DSR 0.05 / 0.04 (N 677). Speed limit (excess
basis, 10 bps) FAIL for both (pre-cost excess Sharpe −0.03). PSR(excess) 0.44 / 0.45.

**Bars (both trials):** V1 ❌ (Sharpe and CAGR below A1), V2 ❌, G1 ❌, G2 ❌, G3 ❌, G4 ❌. **Verdict: FAIL** (not even
veto-promising). Nothing looks too good; A1 reproduces CL-1's parent exactly (0.547, 11.44%).

## What it means
- A news-plus-shock veto does not help A1: on 2016–2022 large caps a ≤ −5% 8-K day is, if anything, followed by a mild
  rebound (strongest for quality names A1 holds), the opposite of the hypothesized drift. Same pattern as E-VETO,
  E-FRI8K, E-PEAD8K, EAP-1 and CL-1: large caps price 8-K news within days.
- NS-4 (no-filed-news reversal) shares this event plumbing; this run says nothing about it (its condition is the
  *absence* of an 8-K), but DEV `any`-8-K shock days are now seen.
- Lead closed on DEV for top-500 names. Don't add a news-shock veto to slot3.
