# NS3-SHOCK-FREEZE: pre-registered post-run analysis

Computed by `research/prereg/ns3_shock_freeze_analysis.py` (prereg `ns3-shock-freeze.md` §7). Nothing logged.

## Family SPA bar (spy_vol_timing, 1993-01-29 → 2015-12-31 @10 bps)

- Members (7): `spy_carver|rerun|6b905497`, `spy_crash_only|rerun|6767027d`, `spy_crash_only|robustness_predev|51e29cd8`, `spy_voltarget_shockfreeze|robustness_predev|03d23653`, `spy_voltarget_shockfreeze|robustness_predev|a816883e`, `spy_voltarget|rerun|23482bf3`, `spy_voltarget|rerun|c0327483`
- Hansen SPA_c, vol_matched_rf: **p = 0.274** (bar ≤ 0.10: FAIL); best `spy_carver|rerun|6b905497`; 5773 days, block 25.3
- Raw excess SPA_c (report): p = 1.000
- Member rows with no saved series anywhere: none; rows logged before the return store (no hash, identical specs to members): 2

## Crash episodes (return / max DD / sessions trough → prior peak)

| Window | Episode | B1 | Freeze −3% | Freeze −2.5% | Market |
|---|---|---|---|---|---|
| DEEPHIST | 1929-32 crash | -68.4% / -68.6% / 3775 | -70.7% / -70.9% / 3805 | -70.7% / -70.9% / 3751 | -84.0% / -84.0% / 3798 |
| DEEPHIST | 1937-38 | -39.9% / -40.2% / 1867 | -38.3% / -38.6% / 1857 | -39.0% / -39.3% / 1791 | -50.8% / -51.0% / 1579 |
| DEEPHIST | 1940-05 France | -18.2% / -18.4% / 783 | -22.1% / -22.3% / 820 | -22.1% / -22.3% / 819 | -23.9% / -24.1% / 790 |
| DEEPHIST | 1946 | -23.0% / -23.2% / 892 | -22.7% / -23.6% / 914 | -24.2% / -24.3% / 900 | -25.7% / -25.8% / 902 |
| DEEPHIST | 1962 flash | -21.4% / -21.9% / 228 | -22.7% / -22.9% / 234 | -22.7% / -22.9% / 233 | -26.2% / -26.4% / 213 |
| DEEPHIST | 1969-70 | -25.3% / -25.8% / 160 | -25.3% / -25.8% / 151 | -25.3% / -25.8% / 151 | -27.5% / -28.0% / 162 |
| DEEPHIST | 1973-74 | -42.2% / -42.5% / 497 | -42.8% / -43.1% / 497 | -42.5% / -42.8% / 497 | -47.9% / -48.2% / 564 |
| DEEPHIST | 1987-10 crash | -29.0% / -29.5% / 363 | -27.2% / -29.7% / 380 | -27.2% / -29.7% / 380 | -32.6% / -33.1% / 364 |
| DEEPHIST | 1989-10 mini-crash | -5.3% / -6.5% / 156 | -4.8% / -6.1% / 152 | -4.8% / -6.1% / 152 | -5.5% / -7.0% / 146 |
| PRE_DEV | 1997-10 Asia | -9.1% / -11.2% / 92 | -5.2% / -11.2% / 67 | -5.2% / -11.2% / 67 | -5.2% / -11.2% / 28 |
| PRE_DEV | 1998 LTCM | -14.1% / -15.2% / 80 | -13.0% / -14.8% / 62 | -13.3% / -15.1% / 78 | -18.1% / -19.0% / 59 |
| PRE_DEV | 2000-02 dot-com | -43.4% / -44.1% / 1094 | -42.7% / -44.4% / 1135 | -43.2% / -44.9% / 1079 | -47.2% / -47.5% / 1020 |
| PRE_DEV | 2008 GFC | -34.7% / -35.3% / 462 | -35.7% / -36.3% / 462 | -36.4% / -37.0% / 469 | -54.8% / -55.2% / 869 |
| PRE_DEV | 2010 flash crash | -11.4% / -11.9% / 85 | -10.5% / -11.1% / 71 | -10.5% / -11.1% / 71 | -15.1% / -15.7% / 87 |
| PRE_DEV | 2011-08 debt ceiling | -15.3% / -16.1% / 111 | -14.7% / -16.3% / 150 | -14.7% / -16.3% / 150 | -17.5% / -18.4% / 85 |
| PRE_DEV | 2015-08 China | -8.0% / -9.9% / 48 | -8.5% / -10.6% / n/r | -8.5% / -10.6% / n/r | -9.1% / -11.1% / 48 |

## Per-event attribution (freeze minus B1, log return)

| Window / trial | Shocks | Return differs in frozen sessions | Total diff | Sum over frozen 5 sessions | Top-3 events (25-session diff) | Top-3 share |
|---|---|---|---|---|---|---|
| PRE_DEV/freeze_3 | 70 | 70 | +8.71% | +19.17% | 1997-10-27 +5.06%; 2008-09-17 -3.40%; 2008-10-27 +3.25% | 56% |
| PRE_DEV/freeze_2p5 | 129 | 129 | +10.25% | +21.40% | 1997-10-27 +5.06%; 2008-10-27 +3.25%; 2008-09-17 -2.81% | 54% |
| DEEPHIST/freeze_3 | 178 | 177 | -1.93% | +1.84% | 1929-11-13 +5.42%; 1987-10-26 +5.27%; 1940-05-13 -5.01% | -294% |
| DEEPHIST/freeze_2p5 | 292 | 292 | +4.09% | +8.39% | 1929-11-13 +7.02%; 1933-02-25 +6.88%; 1933-02-23 +6.03% | 487% |
